"""欧州の上場企業の年次報告書のデータパイプライン。

1. european_filings: 報告書の一覧と、XBRL の値を取得する
2. dbt: dbt ビルド
"""

import logging

from dbt.cli.main import dbtRunner

from pipelines import european_filings

# dbt を読み込むとルートロガーが先に設定されるので、force で上書きする
logging.basicConfig(level=logging.INFO, format="%(message)s", force=True)


def dbt_build():
    dbt = dbtRunner()
    for command in (["deps"], ["build"], ["docs", "generate"]):
        if not dbt.invoke(command).success:
            raise SystemExit(f"dbt {' '.join(command)} failed")


def fetch():
    european_filings.fetch_all()


def main():
    fetch()
    dbt_build()


if __name__ == "__main__":
    main()
