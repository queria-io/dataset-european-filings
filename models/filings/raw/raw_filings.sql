{# 索引の 1 件が 1 行。pipelines/european_filings.py が data/filings.parquet に書く。取得したままの形 #}

select * from read_parquet('data/filings.parquet')
