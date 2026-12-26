{# 報告書の数値 (european_filings._source.facts)。_unit は報告書の ID（fxo_id） #}

select * from {{ source('source', 'facts') }}
