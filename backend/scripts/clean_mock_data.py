"""
Remove mock/seeded demo data from MongoDB while preserving indexes,
platform_settings, and Administrator accounts.

Usage:
    cd backend
    python -m scripts.clean_mock_data           # Removes seeded mock users/providers/services & their related docs
    python -m scripts.clean_mock_data --all     # Clears ALL non-admin data across all collections
"""
import argparse
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from app.core.database import close_client, get_db
from app.services.bootstrap import seed_database

MOCK_EMAILS = [
    "customer@prowider.local",
    *(f"provider{i}@prowider.local" for i in range(1, 9)),
]
MOCK_PROVIDER_CODES = [f"P{i}" for i in range(1, 9)]
MOCK_SERVICE_CODES = ["service_1", "service_2", "service_3"]


def clean_all_non_admin(db) -> dict[str, int]:
    collections_to_clear = [
        "provider_profiles",
        "services",
        "provider_services",
        "provider_quotas",
        "enquiries",
        "lead_assignments",
        "allocation_rotations",
        "subscriptions",
        "payments",
        "payment_events",
        "notifications",
        "notification_logs",
        "user_sessions",
        "password_reset_tokens",
        "rate_limits",
    ]
    counts: dict[str, int] = {}
    for col in collections_to_clear:
        res = db[col].delete_many({})
        counts[col] = res.deleted_count

    u_res = db.users.delete_many({"role": {"$ne": "admin"}})
    counts["users_non_admin"] = u_res.deleted_count
    return counts


def clean_seeded_mock_only(db) -> dict[str, int]:
    counts: dict[str, int] = {}

    mock_users = list(db.users.find({"email": {"$in": MOCK_EMAILS}}, {"_id": 1}))
    mock_user_ids = [u["_id"] for u in mock_users]

    mock_provs = list(
        db.provider_profiles.find(
            {"$or": [{"provider_code": {"$in": MOCK_PROVIDER_CODES}}, {"user_id": {"$in": mock_user_ids}}]},
            {"_id": 1},
        )
    )
    mock_prov_ids = [p["_id"] for p in mock_provs]

    mock_svcs = list(db.services.find({"code": {"$in": MOCK_SERVICE_CODES}}, {"_id": 1}))
    mock_svc_ids = [s["_id"] for s in mock_svcs]

    mock_enqs = list(
        db.enquiries.find(
            {"$or": [{"customer_user_id": {"$in": mock_user_ids}}, {"service_id": {"$in": mock_svc_ids}}]},
            {"_id": 1},
        )
    )
    mock_enq_ids = [e["_id"] for e in mock_enqs]

    mock_notifs = list(
        db.notifications.find(
            {"$or": [{"recipient_user_id": {"$in": mock_user_ids}}, {"enquiry_id": {"$in": mock_enq_ids}}]},
            {"_id": 1},
        )
    )
    mock_notif_ids = [n["_id"] for n in mock_notifs]

    counts["notification_logs"] = db.notification_logs.delete_many({"notification_id": {"$in": mock_notif_ids}}).deleted_count
    counts["notifications"] = db.notifications.delete_many({"_id": {"$in": mock_notif_ids}}).deleted_count
    counts["lead_assignments"] = db.lead_assignments.delete_many(
        {"$or": [{"enquiry_id": {"$in": mock_enq_ids}}, {"provider_id": {"$in": mock_prov_ids}}]}
    ).deleted_count
    counts["enquiries"] = db.enquiries.delete_many({"_id": {"$in": mock_enq_ids}}).deleted_count
    counts["allocation_rotations"] = db.allocation_rotations.delete_many({"service_id": {"$in": mock_svc_ids}}).deleted_count
    counts["provider_services"] = db.provider_services.delete_many(
        {"$or": [{"provider_id": {"$in": mock_prov_ids}}, {"service_id": {"$in": mock_svc_ids}}]}
    ).deleted_count
    counts["provider_quotas"] = db.provider_quotas.delete_many({"provider_id": {"$in": mock_prov_ids}}).deleted_count
    counts["subscriptions"] = db.subscriptions.delete_many({"provider_id": {"$in": mock_prov_ids}}).deleted_count

    mock_pays = list(db.payments.find({"provider_id": {"$in": mock_prov_ids}}, {"payment_ref": 1}))
    mock_pay_refs = [p["payment_ref"] for p in mock_pays]
    counts["payment_events"] = db.payment_events.delete_many({"payment_ref": {"$in": mock_pay_refs}}).deleted_count
    counts["payments"] = db.payments.delete_many({"provider_id": {"$in": mock_prov_ids}}).deleted_count

    counts["services"] = db.services.delete_many({"_id": {"$in": mock_svc_ids}}).deleted_count
    counts["provider_profiles"] = db.provider_profiles.delete_many({"_id": {"$in": mock_prov_ids}}).deleted_count
    counts["user_sessions"] = db.user_sessions.delete_many({"user_id": {"$in": mock_user_ids}}).deleted_count
    counts["password_reset_tokens"] = db.password_reset_tokens.delete_many({"user_id": {"$in": mock_user_ids}}).deleted_count
    counts["users"] = db.users.delete_many({"_id": {"$in": mock_user_ids}}).deleted_count
    return counts


def main() -> None:
    parser = argparse.ArgumentParser(description="Remove mock data from Prowider MongoDB.")
    parser.add_argument(
        "--all",
        action="store_true",
        help="Remove ALL non-admin data (all services, providers, customers, enquiries, etc.).",
    )
    args = parser.parse_args()

    db = get_db()
    db.command("ping")

    if args.all:
        counts = clean_all_non_admin(db)
        mode = "ALL non-admin data"
    else:
        counts = clean_seeded_mock_only(db)
        mode = "Seeded mock data only"

    # Re-ensure indexes, settings, and Admin user exist
    seed_database(db)

    print(f"\n=== Prowider Cleanup Complete ({mode}) ===")
    for k, v in counts.items():
        print(f"  deleted {k}: {v}")
    close_client()


if __name__ == "__main__":
    main()
