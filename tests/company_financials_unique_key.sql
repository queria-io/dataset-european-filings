select lei, period_end from {{ ref('company_financials') }} group by all having count(*) > 1
