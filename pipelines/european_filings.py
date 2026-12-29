"""filings.xbrl.org から、欧州の上場企業の年次報告書（ESEF・UKSEF）の一覧と XBRL の値を取得する。

1. 一覧: 期末の年ごとの索引（/indexes/filings-<年>.json）を毎回すべて取り、data/filings.parquet に書く
2. 値: 報告書ごとの xBRL-JSON から数値だけを取り出し、european_filings._source.facts に入れる。
   取得の単位は報告書（fxo_id）で、バージョンは索引の sha256。sha256 が変わらない報告書は取り直さない

配布元は 1 件の応答に数十秒かかることがあり、robots.txt は要求の間を 2 秒空けるよう求めている。1 件ずつ取得し、
MAX_MINUTES 分を超えたら残りを次の回に回す。会社ごと・期末の月ごとの最新の報告書から先に取得する。

ウクライナの報告書は、上場していない会社が大半で、会社の ID も LEI ではないため、取得しない。

EUROPEAN_FILINGS_RAW に、取得済みの <sha256>.json.gz を置いたフォルダを指定すると、そのファイルは取得せずに読む。

取得元: filings.xbrl.org（XBRL International） https://filings.xbrl.org/
"""

import gzip
import json
import logging
import os
import time
from collections.abc import Iterator
from datetime import date, datetime, timedelta
from pathlib import Path

import pyarrow as pa
import pyarrow.parquet as pq

from shared.fetch import fetch
from shared.ingest import Result, ingest, write_rows

logger = logging.getLogger("pipelines")

SITE = "https://filings.xbrl.org"
USER_AGENT = "queria-dataset-european-filings (+https://queria.io/)"
TABLE = "european_filings._source.facts"
FILINGS = Path("data/filings.parquet")
RAW = Path(os.environ.get("EUROPEAN_FILINGS_RAW", "data/raw"))
FIRST_YEAR = 2018
MAX_MINUTES = int(os.environ.get("EUROPEAN_FILINGS_MAX_MINUTES", "120"))
INTERVAL_SECONDS = 2.0
EXCLUDED_COUNTRIES = {"UA"}

LEI_SCHEME = "http://standards.iso.org/iso/17442"
CURRENCY = "http://www.xbrl.org/2003/iso4217"
INSTANCE = "http://www.xbrl.org/2003/instance"
# 期末が 2022 年ごろまでの報告書は http、その後は https で書いている
IFRS = ("http://xbrl.ifrs.org/taxonomy/", "https://xbrl.ifrs.org/taxonomy/")
# 値の意味を分けない項目。これ以外の dimensions は、セグメントなどの内訳を表す
CORE_DIMENSIONS = {"concept", "entity", "period", "unit", "noteId"}

FILING_SCHEMA = pa.schema(
    [(name, pa.string()) for name in (
        "id", "fxo_id", "lei", "name", "country", "period_end", "date_added", "processed", "sha256",
        "viewer_url", "package_url", "report_url", "json_url",
    )]
    + [(name, pa.int64()) for name in ("error_count", "warning_count", "inconsistency_count")]
)
FACT_SCHEMA = pa.schema([
    ("taxonomy", pa.string()),
    ("tag", pa.string()),
    ("unit", pa.string()),
    ("period_start", pa.date32()),
    ("period_end", pa.date32()),
    ("value", pa.float64()),
    ("decimals", pa.int32()),
    ("dimensions", pa.string()),
])


def get(path: str, **options) -> bytes | None:
    time.sleep(INTERVAL_SECONDS)
    body = fetch(
        SITE + path, headers={"Accept-Encoding": "gzip"}, user_agent=USER_AGENT, timeout=180, retries=4, **options
    )
    return gzip.decompress(body) if body and body[:2] == b"\x1f\x8b" else body


def filing_rows(index: dict) -> Iterator[dict]:
    """索引の 1 件に、会社の ID（LEI）と名前を足した行。"""
    entities = {each["id"]: each["attributes"] for each in index["included"] if each["type"] == "entity"}
    for each in index["data"]:
        attributes = each["attributes"]
        entity = entities[each["relationships"]["entity"]["data"]["id"]]
        if attributes["country"] not in EXCLUDED_COUNTRIES:
            row = {**attributes, "id": each["id"], "lei": entity["identifier"], "name": entity["name"]}
            yield {name: row.get(name) for name in FILING_SCHEMA.names}


def fetch_filings() -> list[dict]:
    """全部の年の索引。報告書の無い年は 404 になる。"""
    bodies = [get(f"/indexes/filings-{year}.json", not_found_ok=True) for year in range(FIRST_YEAR, date.today().year + 2)]
    rows = [row for body in bodies if body for row in filing_rows(json.loads(body))]
    if len({row["fxo_id"] for row in rows}) != len(rows):
        raise RuntimeError("索引の fxo_id が重複している")
    return rows


def units(rows: list[dict]) -> dict[str, str]:
    """取得する報告書とバージョン。会社ごと・期末の月ごとの最新を先に、それぞれ新しい順に並べる。

    四半期や半期の報告書も出す会社があり、年次の報告書がどれかは索引から分からない。月ごとに最新を取れば、年次の報告書も入る。

    同じ会社・同じ期末の報告書（言語違い・出し直し）は、配布元が最後に処理した 1 件だけにする。
    """
    newest = sorted((row for row in rows if row["json_url"]), key=lambda row: row["processed"], reverse=True)
    picked: dict[tuple, dict] = {}
    for row in newest:
        picked.setdefault((row["lei"], row["period_end"]), row)
    ordered = sorted(picked.values(), key=lambda row: row["period_end"], reverse=True)
    latest: dict[tuple, str] = {}
    for row in ordered:
        latest.setdefault((row["lei"], row["period_end"][5:7]), row["fxo_id"])
    first = set(latest.values())
    ordered.sort(key=lambda row: row["fxo_id"] not in first)  # 安定なので、新しい順のまま
    return {row["fxo_id"]: row["sha256"] for row in ordered}


def qualified(name: str, namespaces: dict[str, str]) -> tuple[str, str]:
    """接頭辞の付いた名前を、名前空間の URI と名前に分ける。接頭辞の文字は書類ごとに違う。"""
    prefix, _, local = name.partition(":")
    return namespaces.get(prefix, prefix), local


def taxonomy(uri: str) -> str:
    return "ifrs-full" if uri.startswith(IFRS) and uri.endswith("/ifrs-full") else "extension"


def unit_name(unit: str, namespaces: dict[str, str]) -> str:
    """iso4217:EUR/xbrli:shares を EUR/shares にする。"""
    parts = [qualified(part, namespaces) for part in unit.split("/")]
    return "/".join(local if uri in (CURRENCY, INSTANCE) else part for (uri, local), part in zip(parts, unit.split("/")))


def period(text: str) -> tuple[date | None, date]:
    """期首と期末。xBRL-JSON は、期末を翌日の 0 時で書く。時点の値は期首が無い。"""
    start, _, end = text.rpartition("/")
    last = datetime.fromisoformat(end) - timedelta(seconds=1)
    return (datetime.fromisoformat(start).date() if start else None), last.date()


def number(text: str | None) -> float | None:
    """数値。値が無いものと、配布元が変換に失敗して (ixTransformValueError) と書いたものは None。"""
    try:
        return None if text is None else float(text)
    except ValueError:
        return None


def fact_rows(document: dict) -> Iterator[dict]:
    """数値の値だけを取り出す。文章の値、空の値、数値として読めない値は含めない。"""
    namespaces = document["documentInfo"]["namespaces"]
    for fact in document["facts"].values():
        dimensions = fact["dimensions"]
        value = number(fact.get("value")) if "unit" in dimensions and "period" in dimensions else None
        if value is None:
            continue
        uri, tag = qualified(dimensions["concept"], namespaces)
        start, end = period(dimensions["period"])
        rest = {key: value for key, value in dimensions.items() if key not in CORE_DIMENSIONS}
        yield {
            "taxonomy": taxonomy(uri),
            "tag": tag,
            "unit": unit_name(dimensions["unit"], namespaces),
            "period_start": start,
            "period_end": end,
            "value": value,
            "decimals": fact.get("decimals"),
            "dimensions": json.dumps(rest, ensure_ascii=False, sort_keys=True) if rest else None,
        }


def read_document(row: dict) -> dict:
    saved = RAW / f"{row['sha256']}.json.gz"
    return json.loads(gzip.decompress(saved.read_bytes()) if saved.exists() else get(row["json_url"]))


def fetch_facts(rows: list[dict]) -> Result:
    by_id = {row["fxo_id"]: row for row in rows}
    return ingest(
        TABLE,
        units(rows),
        lambda unit, out: write_rows(fact_rows(read_document(by_id[unit])), out, FACT_SCHEMA),
        max_minutes=MAX_MINUTES,
        batch=100,
        sample=5,
    )


def fetch_all() -> None:
    logger.info("報告書の一覧")
    rows = fetch_filings()
    FILINGS.parent.mkdir(parents=True, exist_ok=True)
    pq.write_table(pa.Table.from_pylist(rows, FILING_SCHEMA), FILINGS, compression="zstd")
    logger.info("  %d 件", len(rows))
    logger.info("XBRL の値")
    result = fetch_facts(rows)
    logger.info("  取得 %d 件、次の回に残した %d 件、失敗 %d 件", len(result.loaded), len(result.remaining), len(result.failed))
