from tools.verify import decide

GREEN = [{"ok": True}, {"ok": True}]
RED = [{"ok": True}, {"ok": False}]


def test_verdicts():
    assert decide(GREEN, []) == "PASS"
    assert decide(GREEN, ["tests/test_transform.py"]) == "NEEDS_HUMAN"
    assert decide(RED, []) == "FAIL"
    assert decide(RED, ["tests/test_transform.py"]) == "FAIL"
