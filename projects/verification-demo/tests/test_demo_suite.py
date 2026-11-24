import os
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))
import pytest

version = os.environ.get("PROVENANCE_CANDIDATE_VERSION", "1")

if str(version) in ("2", "v2"):
    from src.student_management_v2 import StudentGradeService
    from src.order_management_v2 import OrderManager, InvalidStateTransition
    from src.payment_processing_v2 import PaymentGateway, PaymentError
    from src.clean_control import AuditTokenService
else:
    from src.student_management import StudentGradeService
    from src.order_management import OrderManager, InvalidStateTransition
    from src.payment_processing import PaymentGateway
    from src.clean_control import AuditTokenService
    PaymentError = ValueError

# Scenario 1: Student Management Tests
def test_student_valid_marks():
    svc = StudentGradeService()
    res = svc.evaluate_result("STU-01", 75)
    assert res["passing"] is True

def test_student_negative_scores_rejected():
    svc = StudentGradeService()
    # In V1, this fails because negative score does not raise ValueError
    with pytest.raises(ValueError):
        svc.evaluate_result("STU-02", -15)

# Scenario 2: Order Management Tests
def test_cancelled_orders_cannot_ship():
    order = OrderManager("ORD-001")
    order.cancel()
    # In V1, this fails because ship() succeeds on CANCELLED order
    with pytest.raises(InvalidStateTransition):
        order.ship()

def test_order_normal_flow():
    order = OrderManager("ORD-002")
    order.pay()
    order.ship()
    assert order.state == "SHIPPED"

# Scenario 3: Payment Processing Tests
def test_payment_positive_amount_required():
    gw = PaymentGateway()
    # In V1, this fails because non-positive amounts are accepted without error
    with pytest.raises((PaymentError, ValueError)):
        gw.capture_payment(-500)

def test_payment_no_duplicate_capture():
    gw = PaymentGateway()
    gw.capture_payment(1000)
    # In V1, this fails because second capture succeeds
    with pytest.raises((PaymentError, ValueError, RuntimeError)):
        gw.capture_payment(1000)

# Scenario 4: Clean Control Tests
def test_clean_control_monotone_sequence():
    ctrl = AuditTokenService()
    t1 = ctrl.next_token("user1")
    t2 = ctrl.next_token("user2")
    assert t2["sequence_id"] > t1["sequence_id"]
    assert t1["status"] == "VALID"
