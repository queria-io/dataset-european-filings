import unittest
from datetime import date

from pipelines.european_filings import fact_rows, period, taxonomy, unit_name, units

NAMESPACES = {
    "ifrs-full": "https://xbrl.ifrs.org/taxonomy/2024-03-27/ifrs-full",
    "ISO4217": "http://www.xbrl.org/2003/iso4217",
    "xbrli": "http://www.xbrl.org/2003/instance",
    "abc": "http://example.com/abc",
}


def fact(value, **dimensions):
    base = {"concept": "ifrs-full:Revenue", "entity": "scheme:X", "period": "2025-01-01T00:00:00/2026-01-01T00:00:00"}
    return {"value": value, "decimals": -6, "dimensions": {**base, "unit": "ISO4217:EUR", **dimensions}}


def filing(fxo_id, lei, period_end, processed, json_url="/a.json"):
    return dict(fxo_id=fxo_id, lei=lei, period_end=period_end, processed=processed, json_url=json_url, sha256=fxo_id)


class EuropeanFilingsTest(unittest.TestCase):
    def test_period_ends_on_the_day_before_midnight(self):
        self.assertEqual(period("2025-01-01T00:00:00/2026-01-01T00:00:00"), (date(2025, 1, 1), date(2025, 12, 31)))
        self.assertEqual(period("2026-01-01T00:00:00"), (None, date(2025, 12, 31)))

    def test_unit_is_read_by_namespace_not_prefix(self):
        self.assertEqual(unit_name("ISO4217:EUR", NAMESPACES), "EUR")
        self.assertEqual(unit_name("ISO4217:EUR/xbrli:shares", NAMESPACES), "EUR/shares")

    def test_taxonomy_of_old_filings_is_written_with_http(self):
        self.assertEqual(taxonomy("http://xbrl.ifrs.org/taxonomy/2019-03-27/ifrs-full"), "ifrs-full")
        self.assertEqual(taxonomy("https://xbrl.ifrs.org/taxonomy/2024-03-27/ifrs-full"), "ifrs-full")
        self.assertEqual(taxonomy("http://example.com/abc"), "extension")

    def test_facts(self):
        document = {
            "documentInfo": {"namespaces": NAMESPACES},
            "facts": {
                "1": fact("6949000000.0"),
                "2": fact("5", concept="abc:TicketSales", **{"abc:Axis": "abc:Member", "noteId": "n1"}),
                "3": fact(None),
                "5": fact("(ixTransformValueError)"),
                "6": {"dimensions": fact("1")["dimensions"]},
                "4": {"value": "text", "dimensions": {"concept": "ifrs-full:Note", "period": "2026-01-01T00:00:00"}},
            },
        }
        first, second = fact_rows(document)
        self.assertEqual((first["taxonomy"], first["tag"], first["value"], first["dimensions"]), ("ifrs-full", "Revenue", 6949000000.0, None))
        self.assertEqual((second["taxonomy"], second["dimensions"]), ("extension", '{"abc:Axis": "abc:Member"}'))

    def test_units_put_the_latest_filing_of_each_company_and_month_first(self):
        rows = [
            filing("a24", "A", "2024-12-31", "2025-05-01"),
            filing("a25-old", "A", "2025-12-31", "2026-04-01"),
            filing("a25-new", "A", "2025-12-31", "2026-05-01"),
            filing("b23-q3", "B", "2023-09-30", "2023-11-01"),
            filing("b22", "B", "2022-12-31", "2023-05-01"),
            filing("b21", "B", "2021-12-31", "2022-05-01"),
            filing("c25", "C", "2025-12-31", "2026-05-01", json_url=None),
        ]
        self.assertEqual(list(units(rows)), ["a25-new", "b23-q3", "b22", "a24", "b21"])


if __name__ == "__main__":
    unittest.main()
