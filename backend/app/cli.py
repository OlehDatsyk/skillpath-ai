"""Small administration commands.

python -m app.cli seed                 # (re)apply the curated catalogue
python -m app.cli make-admin EMAIL     # let an existing account curate the shared catalogue
python -m app.cli remove-admin EMAIL
"""

from __future__ import annotations

import sys

from sqlalchemy import func, select

from app.catalog.seed import seed_catalog
from app.db import session_scope
from app.models import Role, User


def main(argv: list[str]) -> int:
    if not argv:
        print(__doc__)
        return 2
    command = argv[0]
    with session_scope() as db:
        if command == "seed":
            print(seed_catalog(db))
            return 0
        if command in ("make-admin", "remove-admin") and len(argv) == 2:
            user = db.scalar(select(User).where(func.lower(User.email) == argv[1].lower()))
            if user is None:
                print("No account with that email.")
                return 1
            user.role = Role.ADMIN.value if command == "make-admin" else Role.LEARNER.value
            user.token_version += 1
            print(f"{argv[1]} is now {user.role}.")
            return 0
    print(__doc__)
    return 2


if __name__ == "__main__":
    raise SystemExit(main(sys.argv[1:]))
