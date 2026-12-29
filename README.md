# 欧州企業の年次報告書

英国・フランス・北欧など 27 か国の上場企業が、XBRL（ESEF・UKSEF）で出した年次報告書の財務の値を収録した Queria のデータセット（`queria/european_filings`）です。

| テーブル | 内容 |
| --- | --- |
| `filings.companies` | 会社の一覧。1 行が 1 社。ID は LEI |
| `filings.filings` | 報告書の一覧。1 行が 1 件 |
| `filings.company_facts` | 報告書に XBRL で書かれた数値の全部。セグメントなどの内訳もある |
| `filings.company_financials` | 売上高・利益・総資産などを並べた年次の財務。1 行が 1 社の 1 決算期 |
| `filings.financial_items` | 年次の財務の列と、XBRL の科目の対応 |

```sql
-- 売上高の大きい英国の会社（報告の通貨がポンドのもの）
SELECT name, period_end, revenue, net_income, roe, source_url
FROM european_filings.filings.company_financials
WHERE country_code = 'GB' AND currency = 'GBP' AND period_end >= DATE '2025-06-30'
ORDER BY revenue DESC NULLS LAST
LIMIT 20
```

## 収録していないもの

- ドイツとアイルランド。配布元が収録していません
- ウクライナ。上場していない会社が大半で、会社の ID も LEI ではありません
- 文章の値（注記など）
- 同じ会社・同じ期末の報告書が複数あるときの、最後に処理された 1 件より前の報告書の値

配布元からの取得に時間がかかるため、会社ごと・決算月ごとの最新の報告書から順に、日をまたいで値を取り込みます。まだ値の無い報告書は、`filings.filings` の `period_end` が NULL です。

## 値の扱い

- 期末は、配布元の一覧の日付ではなく、報告書の貸借対照表の日付です。一覧の日付には、1 年先になっているものなどがあります
- 総資産を書いていない報告書は、固定資産と流動資産の和が資本と負債の和に合うときだけ、その和を総資産とします。英国の会社に多くあります
- 親会社だけの決算を出す会社の値は、`is_consolidated` が false です。連結と個別の両方を書いた報告書では、連結の値を使います
- 会社が科目・符号・桁を誤って書いた値は直していません。`source_url` の報告書で確かめてください

## 出典と利用条件

[filings.xbrl.org](https://filings.xbrl.org/)（XBRL International）のデータを加工して作成しています。配布元は、データの使い方に現時点で制限は無いとしています（[About](https://filings.xbrl.org/about.html)、2026-12-26 確認）。XBRL International がこのデータセットを支援・承認しているものではありません。

## ライセンス

このリポジトリのコードのライセンスは [MIT](LICENSE.md) です。データには適用されません。データの利用条件は、出典の説明を確認してください。
