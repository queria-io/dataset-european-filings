{# XBRL の値。1 行が 1 件の報告書の 1 科目・1 単位・1 期間・1 内訳の値 #}

select
    f.lei,
    v.*,
    f.source_url,
    f.source_sha256
from {{ ref('stg_company_facts') }} as v
inner join {{ ref('stg_filings') }} as f using (filing_id)
order by f.lei, v.filing_id, v.taxonomy, v.tag, v.unit, v.period_end, v.period_start, v.dimensions
