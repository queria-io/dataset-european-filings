# ビルドと更新

```bash
git clone https://github.com/queria-io/dataset-shared.git shared  # 更新は git -C shared pull
uv sync
scripts/build.sh   # fdl clone → python main.py → fdl commit
```

公開せずに確かめるときは、一覧と 5 件の報告書だけを取得し、手元の DuckDB ファイルに作ります。

```bash
uv run python -m unittest pipelines.test_european_filings
uv run python -c "import main; main.fetch()"
uv run dbt build --profiles-dir ci
```

- 配布元の応答は 1 件に数十秒かかることがあります。`EUROPEAN_FILINGS_MAX_MINUTES`（既定は 120 分）を超えた分は、次の回に取得します
- 取得済みの xBRL-JSON があるときは、`<一覧の sha256>.json.gz` の名前で置いたフォルダを `EUROPEAN_FILINGS_RAW` に指定すると、取得せずに読みます
- robots.txt は要求の間を 2 秒空けるよう求めています。同時に 2 本以上の接続を使わないでください
- 年次の財務の列に使う科目は `seeds/financial_items.csv` にあります
