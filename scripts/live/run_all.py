"""Run every live check in order under one INR 15 cap. VAP_LIVE=1; exits non-zero on any FAIL."""

import re
import subprocess
import sys
from decimal import Decimal
from pathlib import Path

CAP_INR = Decimal("15")
CHECK_CAP_INR = Decimal("1")  # every check's own SpendGuard cap


def run_all(checks: list[Path], cap: Decimal = CAP_INR) -> tuple[dict[str, str], Decimal]:
    results: dict[str, str] = {}
    spent = Decimal("0")
    for path in checks:
        if spent + CHECK_CAP_INR > cap:
            results[path.stem] = "SKIP"
            continue
        proc = subprocess.run(  # noqa: S603  # our own scripts
            [sys.executable, str(path)], capture_output=True, text=True, timeout=180, check=False
        )
        out = proc.stdout + proc.stderr
        print(out.rstrip())
        skipped = proc.returncode == 0 and f"SKIP {path.stem}" in out
        results[path.stem] = "SKIP" if skipped else "PASS" if proc.returncode == 0 else "FAIL"
        reported = re.findall(r"spent_inr=([\d.]+)", out)
        # a check that died before reporting may have spent up to its own cap
        spent += Decimal(reported[-1]) if reported else Decimal("0") if skipped else CHECK_CAP_INR
    return results, spent


def main() -> int:
    results, spent = run_all(sorted(Path(__file__).parent.glob("check_*.py")))
    for name, status in results.items():
        print(f"{status}  {name}")
    print(f"spent_inr={spent} (cap {CAP_INR})")
    return 1 if "FAIL" in results.values() else 0


if __name__ == "__main__":
    sys.exit(main())
