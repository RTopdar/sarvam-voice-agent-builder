from decimal import Decimal
from pathlib import Path

from scripts.live.run_all import run_all


def _check(tmp_path: Path, name: str, body: str) -> Path:
    path = tmp_path / f"{name}.py"
    path.write_text(body)
    return path


def test_statuses_spend_and_cap(tmp_path: Path) -> None:
    checks = [
        _check(tmp_path, "check_a", "print('spent_inr=0.25')"),
        _check(tmp_path, "check_b", "print('SKIP check_b')"),
        _check(tmp_path, "check_c", "raise SystemExit(1)"),  # no report: counted at its INR 1 cap
        _check(tmp_path, "check_d", "print('never runs')"),
    ]
    results, spent = run_all(checks, cap=Decimal("2"))
    assert results == {"check_a": "PASS", "check_b": "SKIP", "check_c": "FAIL", "check_d": "SKIP"}
    assert spent == Decimal("1.25")
