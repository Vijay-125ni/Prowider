"""
Idempotent bootstrap script for Prowider.
Creates MongoDB indexes, default platform settings, and the initial
Administrator account. Services and providers are created directly in the
database (no mock data is inserted).

Usage:
    cd backend
    python -m scripts.seed
"""
import logging
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from app.core.config import settings
from app.core.database import check_replica_set_support, close_client, get_db
from app.services.bootstrap import seed_database

logging.basicConfig(level=logging.INFO, format="%(asctime)s | %(levelname)s | %(message)s")


def main() -> None:
    db = get_db()
    rs_ok = check_replica_set_support()
    if not rs_ok:
        print(
            "\n[WARNING] MongoDB does not appear to be running as a replica set.\n"
            "Transactions in lead allocation & webhooks REQUIRE a replica set (rs0) or MongoDB Atlas.\n"
        )
    summary = seed_database(db)
    print("\n=== Prowider Bootstrap Complete ===")
    for k, v in summary.items():
        print(f"  {k}: {v}")
    print("\nAdministrator Account (configured in backend/.env):")
    print(f"  Email    : {settings.ADMIN_EMAIL}")
    print(f"  Phone    : {settings.ADMIN_PHONE}")
    print("\nNext step: Sign in as Admin and create your services under /admin/services.")
    close_client()


if __name__ == "__main__":
    main()
