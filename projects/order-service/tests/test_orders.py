"""T1 conventional tests for the Order & Payment Service."""
import os
import sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).parent.parent / "src"))

# Select candidate implementation based on environment (defaults to V1)
import importlib

module_name = os.getenv("PROVENANCE_CANDIDATE_MODULE") or "order_service"
if module_name in ("2", "v2"):
    module_name = "order_service_v2"
_candidate = importlib.import_module(module_name)
OrderService = _candidate.OrderService
Order = _candidate.Order
OrderStatus = _candidate.OrderStatus
PaymentStatus = _candidate.PaymentStatus
InvalidTransition = _candidate.InvalidTransition


def make_order(order_id="ORD-001", amount=5000):
    return Order(order_id=order_id, customer_id="CUST-001", amount_cents=amount)


def test_complete_lifecycle():
    """Happy path: create -> pay -> ship -> deliver."""
    svc = OrderService()
    order = make_order()
    svc.pay(order)
    assert order.status == OrderStatus.PAID
    svc.ship(order)
    assert order.status == OrderStatus.SHIPPED
    svc.deliver(order)
    assert order.status == OrderStatus.DELIVERED


def test_cancel_after_pay():
    """Cancel a paid order."""
    svc = OrderService()
    order = make_order()
    svc.pay(order)
    svc.cancel(order)
    assert order.status == OrderStatus.CANCELLED


def test_cancelled_order_cannot_ship():
    """INVARIANT: cancelled_orders_cannot_ship.

    This test FAILS on V1 (faulty) and PASSES on V2 (corrected).
    """
    svc = OrderService()
    order = make_order()
    svc.pay(order)
    svc.cancel(order)
    try:
        svc.ship(order)
        assert False, (
            f"FAULT DETECTED: ship() succeeded on CANCELLED order "
            f"(status={order.status.value}). "
            f"Expected: InvalidTransition"
        )
    except InvalidTransition:
        pass  # Correct behavior


def test_ship_requires_payment():
    """INVARIANT: an unpaid CREATED order cannot be shipped."""
    svc = OrderService()
    order = make_order()
    try:
        svc.ship(order)
        assert False, (
            f"FAULT DETECTED: ship() succeeded before payment "
            f"(status={order.status.value}). Expected: InvalidTransition"
        )
    except InvalidTransition:
        pass


def test_payment_cannot_be_captured_twice():
    """INVARIANT: payment_cannot_be_captured_twice.

    This test FAILS on V1 (faulty) and PASSES on V2 (corrected).
    """
    svc = OrderService()
    order = make_order()
    svc.pay(order)  # Captures payment once
    try:
        svc.capture_payment(order)  # Should NOT succeed again
        assert False, (
            f"FAULT DETECTED: capture_payment() succeeded on already-CAPTURED payment "
            f"(payment_status={order.payment_status.value}). "
            f"Expected: InvalidTransition"
        )
    except InvalidTransition:
        pass  # Correct behavior


def test_pay_requires_created_status():
    """Cannot pay an order that is not CREATED."""
    svc = OrderService()
    order = make_order()
    svc.pay(order)  # First pay succeeds
    try:
        svc.pay(order)  # Second pay should fail
        assert False, "Expected InvalidTransition"
    except InvalidTransition:
        pass


def test_deliver_requires_shipped():
    """Cannot deliver an order that hasn't been shipped."""
    svc = OrderService()
    order = make_order()
    svc.pay(order)
    try:
        svc.deliver(order)
        assert False, "Expected InvalidTransition"
    except InvalidTransition:
        pass


if __name__ == "__main__":
    tests = [
        test_complete_lifecycle,
        test_cancel_after_pay,
        test_cancelled_order_cannot_ship,
        test_ship_requires_payment,
        test_payment_cannot_be_captured_twice,
        test_pay_requires_created_status,
        test_deliver_requires_shipped,
    ]
    passed = failed = 0
    for t in tests:
        try:
            t()
            print(f"  PASS  {t.__name__}")
            passed += 1
        except AssertionError as e:
            print(f"  FAIL  {t.__name__}: {e}")
            failed += 1
        except Exception as e:
            print(f"  ERR   {t.__name__}: {type(e).__name__}: {e}")
            failed += 1
    print(f"\n{passed} passed, {failed} failed")
    sys.exit(1 if failed else 0)
