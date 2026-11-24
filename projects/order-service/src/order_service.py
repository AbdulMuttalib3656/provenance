"""Order & Payment Service — FAULTY implementation (V1).

This is the candidate code under verification. Two faulty methods violate
three contract scenarios:

1. cancelled_orders_cannot_ship: A cancelled order can be shipped.
2. ship_requires_payment: An unpaid CREATED order can be shipped.
3. payment_cannot_be_captured_twice: An already-captured payment can be captured again.

T1 (tests/test_orders.py), T2 (verification/hypothesis_harness.py) and
T3-G (verification/smt_model.py) are all configured for this project and each
reports these violations with a counterexample.
"""
from __future__ import annotations
from dataclasses import dataclass, field
from enum import Enum


class OrderStatus(Enum):
    CREATED = "CREATED"
    PAID = "PAID"
    SHIPPED = "SHIPPED"
    DELIVERED = "DELIVERED"
    CANCELLED = "CANCELLED"
    REFUNDED = "REFUNDED"


class PaymentStatus(Enum):
    PENDING = "PENDING"
    CAPTURED = "CAPTURED"
    REFUNDED = "REFUNDED"


@dataclass
class Order:
    order_id: str
    customer_id: str
    amount_cents: int
    status: OrderStatus = OrderStatus.CREATED
    payment_status: PaymentStatus = PaymentStatus.PENDING
    shipped: bool = False
    events: list[str] = field(default_factory=list)

    def _log(self, event: str) -> None:
        self.events.append(event)


class OrderService:
    """Manages order lifecycle transitions.

    Specification:
      - PAY: CREATED -> PAID (captures payment)
      - SHIP: PAID -> SHIPPED (only if payment captured)      [FAULT: guard missing]
      - DELIVER: SHIPPED -> DELIVERED
      - CANCEL: CREATED or PAID -> CANCELLED
      - REFUND: CANCELLED -> REFUNDED
    """

    def pay(self, order: Order) -> Order:
        """Capture payment for a CREATED order."""
        if order.status != OrderStatus.CREATED:
            raise InvalidTransition(
                f"Cannot pay order in status {order.status.value}"
            )
        order.payment_status = PaymentStatus.CAPTURED
        order.status = OrderStatus.PAID
        order._log("payment_captured")
        return order

    def ship(self, order: Order) -> Order:
        """Ship an order.

        BUG: The required `order.status == OrderStatus.PAID` guard is missing.
        Cancelled and unpaid orders proceed through the shipping path.
        """
        # FAULT 1: Missing the required PAID-state guard.
        if order.status == OrderStatus.DELIVERED:
            raise InvalidTransition("Cannot ship a delivered order")
        order.status = OrderStatus.SHIPPED
        order.shipped = True
        order._log("shipped")
        return order

    def deliver(self, order: Order) -> Order:
        """Mark an order as delivered."""
        if order.status != OrderStatus.SHIPPED:
            raise InvalidTransition(
                f"Cannot deliver order in status {order.status.value}"
            )
        order.status = OrderStatus.DELIVERED
        order._log("delivered")
        return order

    def cancel(self, order: Order) -> Order:
        """Cancel a CREATED or PAID order."""
        if order.status not in (OrderStatus.CREATED, OrderStatus.PAID):
            raise InvalidTransition(
                f"Cannot cancel order in status {order.status.value}"
            )
        order.status = OrderStatus.CANCELLED
        order._log("cancelled")
        return order

    def capture_payment(self, order: Order) -> Order:
        """Capture payment (payment processor callback).

        BUG: Does not check if payment is already CAPTURED.
        A PAID order can have its payment captured a second time.
        """
        # FAULT 2: Should check `order.payment_status == PaymentStatus.PENDING`
        order.payment_status = PaymentStatus.CAPTURED
        order._log("payment_captured_again")
        return order

    def refund(self, order: Order) -> Order:
        """Refund a cancelled order."""
        if order.status != OrderStatus.CANCELLED:
            raise InvalidTransition(
                f"Cannot refund order in status {order.status.value}"
            )
        order.payment_status = PaymentStatus.REFUNDED
        order.status = OrderStatus.REFUNDED
        order._log("refunded")
        return order


class InvalidTransition(Exception):
    """Raised when a requested state transition is not allowed."""
    pass
