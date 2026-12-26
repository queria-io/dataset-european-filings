{# 報告書の一覧。1 行が 1 件。period_end は、報告書の貸借対照表の日付。
   索引の期末は、1 年ずれているものなどがあるので使わず、listed_period_end として残す #}

with balance_sheet as (
    select filing_id, max(period_end) as period_end
    from {{ ref('stg_company_facts') }}
    where taxonomy = 'ifrs-full' and tag in ('Assets', 'EquityAndLiabilities', 'Equity')
      and dimensions is null and period_start is null
    group by filing_id
)

select
    f.filing_id,
    f.lei,
    f.name,
    f.country_code,
    b.period_end,
    f.listed_period_end,
    f.added_at,
    f.processed_at,
    f.error_count,
    f.warning_count,
    f.inconsistency_count,
    f.source_url,
    f.viewer_url,
    f.document_url,
    f.package_url,
    f.json_url,
    f.source_sha256
from {{ ref('stg_filings') }} as f
left join balance_sheet as b using (filing_id)
order by f.lei, f.listed_period_end, f.filing_id
