{# 報告書の数値。同じ値を本文の 2 か所以上に書いた書類があるので、同じ行は 1 つにする #}

select distinct
    _unit as filing_id,
    taxonomy,
    tag,
    unit,
    period_start,
    period_end,
    value,
    decimals,
    dimensions
from {{ ref('raw_company_facts') }}
