{# 財務諸表の本体の値。セグメントなどの内訳の付かない値で、IFRS の科目だけ。
   親会社だけの決算を出す会社は、すべての値に「個別の決算」（SeparateMember）の印を付けることがある。
   印の無い値が 1 つも無い報告書に限って、その印だけが付いた値を本体の値とする。連結と個別の両方を書いた報告書では、連結の値になる #}

{% set separate = '^\{"[^":]+:ConsolidatedAndSeparateFinancialStatementsAxis": "[^":]+:SeparateMember"\}$' %}

select * exclude (dimensions)
from (
    select *, dimensions is not null as is_separate
    from {{ ref('stg_company_facts') }}
    where taxonomy = 'ifrs-full' and (dimensions is null or regexp_matches(dimensions, '{{ separate }}'))
)
qualify is_separate = bool_and(is_separate) over (partition by filing_id)
