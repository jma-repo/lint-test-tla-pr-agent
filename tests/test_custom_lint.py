"""A checker that never fires is worse than none, so the checker has tests too."""

from tools.custom_lint import check_source


def test_float_is_reported():
    assert "CONV001" in check_source("x = float('1.10')", "transform.py")[0]


def test_writing_to_invoice_outside_the_loader_is_reported():
    source = 'db.execute("INSERT INTO invoice VALUES (1)")'
    assert "CONV002" in check_source(source, "report.py")[0]
    assert check_source(source, "loader.py") == []


def test_other_tables_and_reads_are_fine():
    source = (
        'db.execute("INSERT INTO invoice_note VALUES (1)")\ndb.execute("SELECT 1 FROM invoice")'
    )
    assert check_source(source, "report.py") == []
