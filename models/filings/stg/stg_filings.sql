{# 報告書の一覧を型付けし、URL を絶対パスにする #}

{% set site = 'https://filings.xbrl.org' %}

select
    fxo_id as filing_id,
    lei,
    trim(name) as name,
    country as country_code,
    try_cast(period_end as date) as listed_period_end,
    cast(date_added as timestamp) as added_at,
    cast(processed as timestamp) as processed_at,
    error_count,
    warning_count,
    inconsistency_count,
    '{{ site }}/filing/' || id as source_url,
    '{{ site }}' || viewer_url as viewer_url,
    '{{ site }}' || report_url as document_url,
    '{{ site }}' || package_url as package_url,
    '{{ site }}' || json_url as json_url,
    sha256 as source_sha256
from {{ ref('raw_filings') }}
