"""Run pytest evaluation suite and generate a factual markdown evaluation report."""

import json
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
PYTHON = ROOT / "backend" / ".venv" / "Scripts" / "python.exe"


def main():
    cmd = [str(PYTHON), "-m", "pytest", "backend/tests/test_evaluation_suite.py", "-v", "--tb=short"]
    proc = subprocess.run(cmd, cwd=str(ROOT), capture_output=True, text=True)
    print(proc.stdout)
    if proc.stderr:
        print(proc.stderr, file=sys.stderr)
    sys.exit(proc.returncode)


if __name__ == "__main__":
    main()
