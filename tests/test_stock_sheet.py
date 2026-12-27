"""One-page stock sheet (F-018): as-of dates, record and disclaimer are on it; the app's controls are not printed."""
from appsource import WEB


def test_sheet_carries_dates_record_and_disclaimer():
    source = (WEB / "stock.js").read_text()
    sheet = source[source.index("export function sheetParts"):source.index("export async function stock(")]
    for part in ("v.data_date", "d.disclaimer", "stayed inside its range", "d.range_held", "not available in this copy", 'class: "report"'):
        assert part in sheet, part
    assert 'class: "primary noprint"' in sheet and "sheet" in (WEB / "app.js").read_text()
