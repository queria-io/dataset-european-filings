{# 会社×決算期で 1 行の年次の財務。同じ決算期の報告書が複数あるときは、配布元が最後に処理したもの。

   値は、内訳（セグメントなど）の付かない、報告書の期末（filings の period_end）に終わる期間の値。期間の値は
   300〜400 日の期間のものだけを使う（四半期・半期の値を混ぜない）。前期の値（ROE・ROA・増収率の計算に使う）は、
   同じ報告書の 330〜400 日前に終わる期間の値。科目は seeds/financial_items.csv の priority の小さいもの。
   金額は、報告書で最も多く使われている通貨の値だけを使う。
   売上高と利益のどちらも無い報告書（四半期・半期の報告書など）は含めない #}

{% set instants = ['total_assets', 'current_assets', 'total_liabilities', 'current_liabilities', 'net_assets',
                   'owners_equity', 'cash_and_equivalents', 'total_issued_shares'] %}
{% set durations = ['revenue', 'cost_of_sales', 'gross_profit', 'sga_expenses', 'operating_income',
                    'profit_before_tax', 'net_income', 'operating_cash_flow', 'investing_cash_flow',
                    'financing_cash_flow', 'capital_expenditure', 'depreciation',
                    'research_and_development_expenses', 'basic_eps'] %}
{# 総資産と親会社の持分を補うときに読むだけで、列にはしない #}
{% set helpers = ['non_controlling_interests', 'noncurrent_assets', 'noncurrent_liabilities'] %}
{% set priors = ['revenue', 'total_assets', 'current_assets', 'current_liabilities', 'net_assets',
                 'owners_equity'] + helpers %}

with facts as (
    select
        a.filing_id,
        f.is_separate,
        i.item,
        i.priority,
        f.unit,
        f.value,
        f.decimals,
        f.period_start,
        case
            when f.period_end = a.period_end then 'current'
            when f.period_end between a.period_end - 400 and a.period_end - 330 then 'prior'
        end as period,
        date_diff('day', f.period_start, f.period_end) as days
    from {{ ref('int_statement_facts') }} as f
    inner join {{ ref('filings') }} as a using (filing_id)
    inner join {{ ref('financial_items') }} as i on f.taxonomy = i.taxonomy and f.tag = i.tag
),

currencies as (
    -- 数が同じ通貨があるときは通貨コードの順で決める（mode は同数のとき結果が定まらない）
    select filing_id, arg_max(unit, (n, unit)) as currency
    from (
        select filing_id, unit, count(*) as n
        from facts
        where unit similar to '[A-Z]{3}'
        group by filing_id, unit
    )
    group by filing_id
),

picked as (
    select
        f.filing_id,
        f.item,
        f.period,
        bool_or(f.is_separate) as is_separate,
        -- 同じ科目・同じ期間に丸めの違う値があるときは、細かいほう。decimals が無い値は丸めていない
        {% for column in ['value', 'period_start'] %}
        arg_min(
            f.{{ column }}, (f.priority, abs(coalesce(f.days, 0) - 365), -coalesce(f.decimals, 99), f.value)
        ) as {{ column }}{{ "," if not loop.last }}
        {% endfor %}
    from facts as f
    inner join currencies as c using (filing_id)
    where f.period is not null
      and case
          when f.item in ({{ "'" ~ (instants + helpers) | join("', '") ~ "'" }}) then f.period_start is null
          else f.days between 300 and 400
      end
      and case
          when f.item = 'total_issued_shares' then f.unit = 'shares'
          when f.item = 'basic_eps' then f.unit = c.currency || '/shares'
          else f.unit = c.currency
      end
    group by f.filing_id, f.item, f.period
),

wide as (
    select
        filing_id,
        bool_or(is_separate) as is_separate,
        min(period_start) filter (where item = 'revenue' and period = 'current') as revenue_period_start,
        min(period_start) filter (where period = 'current') as any_period_start,
        {% for item in instants + durations + helpers %}
        max(value) filter (where item = '{{ item }}' and period = 'current') as {{ item }},
        {% endfor %}
        {% for item in priors %}
        max(value) filter (where item = '{{ item }}' and period = 'prior') as {{ item }}_prior{{ "," if not loop.last }}
        {% endfor %}
    from picked
    group by filing_id
),

-- 英国には、貸借対照表に総資産を書かない会社が多い。固定資産と流動資産の和が、資本と負債の和に合うときは、その和を総資産とする
-- （丸めの差として 0.1% まで認める）。
-- 非支配持分のある会社が親会社の持分を書いていないときは、資本合計から引く。非支配持分の無い会社の多くは資本合計だけを書く
completed as (
    select * replace (
        {% for p in ['', '_prior'] %}
        coalesce(
            total_assets{{ p }},
            case when abs(noncurrent_assets{{ p }} + current_assets{{ p }} - net_assets{{ p }} - noncurrent_liabilities{{ p }} - current_liabilities{{ p }})
                <= 0.001 * abs(noncurrent_assets{{ p }} + current_assets{{ p }})
                then noncurrent_assets{{ p }} + current_assets{{ p }}
            end
        ) as total_assets{{ p }},
        coalesce(
            owners_equity{{ p }}, net_assets{{ p }} - coalesce(non_controlling_interests{{ p }}, 0)
        ) as owners_equity{{ p }}{{ "," if not loop.last }}
        {% endfor %}
    )
    from wide
)

select
    a.lei,
    c.name,
    c.country_code,
    coalesce(w.revenue_period_start, w.any_period_start) as period_start,
    a.period_end,
    'ifrs-full' as accounting_standard,
    if(w.is_separate, false, null) as is_consolidated,
    u.currency,
    {% for item in instants + durations %}
    w.{{ item }},
    {% endfor %}
    round(w.operating_income / nullif(w.revenue, 0), 4) as operating_margin,
    round(w.net_income / nullif((w.owners_equity + w.owners_equity_prior) / 2, 0), 4) as roe,
    round(w.net_income / nullif((w.total_assets + w.total_assets_prior) / 2, 0), 4) as roa,
    round(w.owners_equity / nullif(w.total_assets, 0), 4) as equity_ratio,
    round(w.revenue / nullif(w.revenue_prior, 0) - 1, 4) as revenue_growth,
    a.filing_id,
    a.source_url
from {{ ref('filings') }} as a
inner join completed as w using (filing_id)
inner join currencies as u using (filing_id)
inner join {{ ref('companies') }} as c using (lei)
where coalesce(w.revenue, w.profit_before_tax, w.net_income) is not null
qualify row_number() over (partition by a.lei, a.period_end order by a.processed_at desc, a.filing_id desc) = 1
order by a.lei, a.period_end
