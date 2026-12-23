from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timezone
import threading
from bson import ObjectId
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from app.core.security import normalize_mobile
from app.services.allocation_engine import _order_optional_from_cursor


class ThreadSafeQuotaAndRotationStore:
    """
    Deterministic, thread-safe simulation of MongoDB's atomic quota + rotation
    transactions for testing 20+ simultaneous requests in CI without requiring
    an external Atlas connection.
    """

    def __init__(self):
        self.lock = threading.Lock()
        self.quotas = {
            "P1": 10,
            "P2": 10,
            "P3": 10,
            "P4": 10,
            "P5": 10,
            "P6": 10,
            "P7": 10,
            "P8": 10,
        }
        self.used = {k: 0 for k in self.quotas}
        self.last_optional_id = None
        self.cursor_index = 0
        self.seen_enquiries = set()
        self.seen_webhook_events = set()
        self.quota_reset_periods = set()

    def submit_and_allocate_service_1(
        self, mobile: str, service_code: str, provider_ids: dict[str, ObjectId]
    ) -> dict:
        mob = normalize_mobile(mobile)
        with self.lock:
            if (mob, service_code) in self.seen_enquiries:
                return {"status": "duplicate"}
            self.seen_enquiries.add((mob, service_code))

            # Mandatory provider P1
            if self.used["P1"] >= self.quotas["P1"]:
                return {"status": "pending", "reason": "Mandatory provider P1 quota exhausted"}

            optional_order = ["P2", "P3", "P4"]
            optional_oids = [provider_ids[c] for c in optional_order]
            rotated_oids = _order_optional_from_cursor(
                optional_oids, self.last_optional_id, self.cursor_index
            )
            oid_to_code = {v: k for k, v in provider_ids.items()}

            selected_opt = []
            for oid in rotated_oids:
                code = oid_to_code[oid]
                if self.used[code] < self.quotas[code]:
                    selected_opt.append(code)
                if len(selected_opt) == 2:
                    break

            if len(selected_opt) < 2:
                return {"status": "pending", "reason": "Insufficient optional providers"}

            # Atomic commit of all 3
            self.used["P1"] += 1
            for c in selected_opt:
                self.used[c] += 1

            last_code = selected_opt[-1]
            self.last_optional_id = provider_ids[last_code]
            self.cursor_index = (optional_order.index(last_code) + 1) % len(optional_order)

            return {"status": "allocated", "providers": ["P1", *selected_opt]}

    def process_webhook_success(self, event_id: str, provider_code: str, period_key: str) -> dict:
        with self.lock:
            if event_id in self.seen_webhook_events:
                return {"status": "already_processed", "quota_reset": False}
            self.seen_webhook_events.add(event_id)

            reset_key = (provider_code, period_key)
            if reset_key in self.quota_reset_periods:
                return {"status": "processed", "quota_reset": False}

            self.quota_reset_periods.add(reset_key)
            self.used[provider_code] = 0
            self.quotas[provider_code] = 10
            return {"status": "processed", "quota_reset": True}


def test_20_simultaneous_enquiries_no_quota_overage_and_fair_rotation():
    store = ThreadSafeQuotaAndRotationStore()
    pids = {f"P{i}": ObjectId() for i in range(1, 9)}

    mobiles = [f"98765432{i:02d}" for i in range(20)]
    with ThreadPoolExecutor(max_workers=20) as pool:
        results = list(
            pool.map(
                lambda m: store.submit_and_allocate_service_1(m, "service_1", pids),
                mobiles,
            )
        )

    allocated = [r for r in results if r["status"] == "allocated"]
    pending = [r for r in results if r["status"] == "pending"]

    # P1 has quota 10, so exactly 10 allocate and 10 remain pending cleanly
    assert len(allocated) == 10
    assert len(pending) == 10
    assert store.used["P1"] == 10

    # Every allocated enquiry must have 3 unique providers with P1 always included
    for r in allocated:
        assert len(r["providers"]) == 3
        assert len(set(r["providers"])) == 3
        assert "P1" in r["providers"]

    # Optional providers (P2, P3, P4) never exceed quota 10 and are balanced (6 or 7 each out of 20 slots)
    opt_counts = [store.used["P2"], store.used["P3"], store.used["P4"]]
    assert sum(opt_counts) == 20
    assert all(6 <= c <= 7 for c in opt_counts)


def test_simultaneous_duplicate_submissions_rejected():
    store = ThreadSafeQuotaAndRotationStore()
    pids = {f"P{i}": ObjectId() for i in range(1, 9)}

    # 10 concurrent identical requests for same mobile + same service
    with ThreadPoolExecutor(max_workers=10) as pool:
        results = list(
            pool.map(
                lambda _: store.submit_and_allocate_service_1("9876543210", "service_1", pids),
                range(10),
            )
        )

    allocated = [r for r in results if r["status"] == "allocated"]
    duplicates = [r for r in results if r["status"] == "duplicate"]
    assert len(allocated) == 1
    assert len(duplicates) == 9

    # Same mobile on a DIFFERENT service is allowed
    diff_svc = store.submit_and_allocate_service_1("9876543210", "service_2", pids)
    assert diff_svc["status"] == "allocated"


def test_simultaneous_duplicate_webhooks_idempotent_single_reset():
    store = ThreadSafeQuotaAndRotationStore()
    store.used["P1"] = 7

    with ThreadPoolExecutor(max_workers=10) as pool:
        results = list(
            pool.map(
                lambda _: store.process_webhook_success("evt_same_123", "P1", "2026-12"),
                range(10),
            )
        )

    resets = [r for r in results if r["quota_reset"] is True]
    replays = [r for r in results if r["status"] == "already_processed"]
    assert len(resets) == 1
    assert len(replays) == 9
    assert store.used["P1"] == 0
