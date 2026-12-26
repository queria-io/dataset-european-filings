select lei from {{ ref('companies') }} where not regexp_full_match(lei, '[A-Z0-9]{18}[0-9]{2}')
