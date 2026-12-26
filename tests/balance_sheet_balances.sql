{{ config(severity='warn') }}
-- 総資産が、負債の合計と資本の合計の和と 1% より大きく違う報告書。会社が符号や桁を誤ったときのほか、
-- 負債の一部だけに Liabilities を付けたときにも出る
select lei, period_end, total_assets, total_liabilities, net_assets, source_url
from {{ ref('company_financials') }}
where abs(total_assets - total_liabilities - net_assets) > abs(total_assets) * 0.01
