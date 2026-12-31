"""A checker that never fires is worse than none, so the checker has tests too."""

from pathlib import Path

import pytest

from tools.custom_lint import RULES, check_source

BAD = {
    "CONV001": "x = float('1.10')",
    "CONV002": 'db.execute("INSERT INTO invoice VALUES (1)")',
    "CONV003": "try:\n    convert()\nexcept ValueError:\n    pass",
    "CONV004": "stamp = datetime.datetime.now()",
    "CONV005": 'db.execute("INSERT OR IGNORE INTO account VALUES (1)")',
}

GOOD = [
    "x = Decimal('1.10')",
    'db.execute("INSERT INTO invoice_note VALUES (1)")',
    'db.execute("SELECT 1 FROM invoice")',
    "try:\n    convert()\nexcept ValueError as error:\n    reject(error)",
    "stamp = now",
    "wait = timer.time()",
    'db.execute("INSERT INTO account VALUES (1) ON CONFLICT (account_no) DO NOTHING")',
]


@pytest.mark.parametrize("code", RULES)
def test_every_rule_fires_on_its_bad_example(code):
    found = check_source(BAD[code], "report.py")
    assert len(found) == 1
    assert code in found[0]


@pytest.mark.parametrize("source", GOOD)
def test_good_code_is_left_alone(source):
    assert check_source(source, "report.py") == []


def test_the_loader_itself_may_write_to_invoice():
    assert check_source(BAD["CONV002"], "loader.py") == []


@pytest.mark.parametrize("code", RULES)
def test_every_rule_is_explained_in_the_docs(code):
    docs = Path(__file__).parents[1] / "docs/lint-rules.md"
    assert f"## {code}" in docs.read_text(encoding="utf-8")
