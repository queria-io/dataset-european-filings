{{ config(severity='warn') }}
-- 値を取り込んだのに、IFRS の科目が 1 つも無い報告書。IFRS を使わない会社のほか、
-- 配布元が IFRS の名前空間の書き方を変えたときにも出る
select filing_id, count(*) as facts
from {{ ref('stg_company_facts') }}
group by filing_id
having not bool_or(taxonomy = 'ifrs-full')
