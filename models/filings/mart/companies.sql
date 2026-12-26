{# 会社の一覧。1 行が 1 社。名前と国は、最後に登録された報告書のもの #}

select
    lei,
    arg_max(name, (added_at, filing_id)) as name,
    arg_max(country_code, (added_at, filing_id)) as country_code,
    count(*) as filing_count,
    min(period_end) as first_period_end,
    max(period_end) as latest_period_end,
    'https://filings.xbrl.org/entity/' || lei as source_url
from {{ ref('filings') }}
group by lei
order by lei
