"""Data-quality checks, run with: python -m app.quality

Each file in quality_checks/ is one SQL query that selects the codes of links breaking a
rule. A healthy database returns no rows. The exit code is 1 if any check finds a problem.
"""

import sys
from pathlib import Path

from sqlalchemy import text
from sqlalchemy.orm import Session

from app.db import SessionLocal

CHECKS_DIR = Path(__file__).parent / "quality_checks"


def run_checks(session: Session) -> dict[str, list[str]]:
    """Return the offending link codes for every check, keyed by check name."""
    return {
        path.stem: list(session.scalars(text(path.read_text(encoding="utf-8"))))
        for path in sorted(CHECKS_DIR.glob("*.sql"))
    }


def main() -> int:
    with SessionLocal() as session:
        results = run_checks(session)
    for name, codes in results.items():
        if codes:
            print(f"FAIL {name}: {len(codes)} rows, starting with {', '.join(codes[:10])}")
        else:
            print(f"ok   {name}")
    return 1 if any(results.values()) else 0


if __name__ == "__main__":
    sys.exit(main())
