from bson import ObjectId
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from app.core.security import (
    compute_webhook_signature,
    hash_password,
    normalize_mobile,
    verify_password,
    verify_webhook_signature,
)
from app.services.allocation_engine import _order_optional_from_cursor


def test_optional_rotation_fairness_service_1():
    p2, p3, p4 = ObjectId(), ObjectId(), ObjectId()
    optional = [p2, p3, p4]

    # Round 1: no previous -> [P2, P3, P4] -> picks P2, P3 (last=P3)
    r1 = _order_optional_from_cursor(optional, None, 0)
    assert r1 == [p2, p3, p4]

    # Round 2: after P3 -> [P4, P2, P3] -> picks P4, P2 (last=P2)
    r2 = _order_optional_from_cursor(optional, p3, 2)
    assert r2 == [p4, p2, p3]

    # Round 3: after P2 -> [P3, P4, P2] -> picks P3, P4 (last=P4)
    r3 = _order_optional_from_cursor(optional, p2, 1)
    assert r3 == [p3, p4, p2]

    # Round 4: wraps back to [P2, P3, P4]
    r4 = _order_optional_from_cursor(optional, p4, 0)
    assert r4 == [p2, p3, p4]


def test_optional_rotation_handles_removed_last_provider():
    p2, p3, p5 = ObjectId(), ObjectId(), ObjectId()
    removed = ObjectId()
    rotated = _order_optional_from_cursor([p2, p3, p5], removed, 1)
    assert rotated == [p3, p5, p2]


def test_webhook_hmac_verification():
    body = b'{"event_id":"evt_1","payment_ref":"PAY-1"}'
    good_sig = compute_webhook_signature(body)
    bad_sig = compute_webhook_signature(body, secret="wrong-secret")

    assert verify_webhook_signature(body, good_sig) is True
    assert verify_webhook_signature(body, bad_sig) is False
    assert verify_webhook_signature(body, None) is False
    assert verify_webhook_signature(body + b" ", good_sig) is False


def test_mobile_normalization():
    assert normalize_mobile("9876543210") == "9876543210"
    assert normalize_mobile("+91 98765 43210") == "9876543210"
    assert normalize_mobile("098765-43210") == "9876543210"


def test_password_hashing_argon2id():
    pw = "StrongPassword@2026!"
    hashed = hash_password(pw)
    assert hashed.startswith("$argon2id$")
    assert verify_password(pw, hashed) is True
    assert verify_password("WrongPassword", hashed) is False


def test_login_request_accepts_email_or_phone():
    from app.schemas.auth import LoginRequest

    req_email = LoginRequest(identifier="admin@prowider.local", password="secret")
    assert req_email.identifier == "admin@prowider.local"

    req_phone = LoginRequest(identifier="9876543210", password="secret")
    assert req_phone.identifier == "9876543210"
