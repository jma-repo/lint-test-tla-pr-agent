from tools.verify import PROTECTED, ROOT, decide

GREEN = [{"ok": True}, {"ok": True}]
RED = [{"ok": True}, {"ok": False}]


def test_verdicts():
    assert decide(GREEN, []) == "PASS"
    assert decide(GREEN, ["tests/test_transform.py"]) == "NEEDS_HUMAN"
    assert decide(RED, []) == "FAIL"
    assert decide(RED, ["tests/test_transform.py"]) == "FAIL"


def test_every_protected_path_exists():
    """A renamed file would silently drop out of the list."""
    assert [path for path in PROTECTED if not (ROOT / path).exists()] == []
