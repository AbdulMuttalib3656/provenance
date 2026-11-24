"""Order & Payment Service — CORRECTED implementation (V2).

A hand-written reference fix used as the benchmark control. It passes the
project test suite, the Hypothesis properties and the bounded Z3 model; that is
evidence within those checks, not an unbounded proof of correctness.

The `ship()` guard requires PAID status, covering both cancelled-order and
unpaid-order shipping scenarios. `capture_payment()` also requires PENDING
payment status to prevent double-capture.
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
      - SHIP: PAID -> SHIPPED (only if payment captured)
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
        """Ship a PAID order.

        FIXED: Now correctly requires status == PAID before shipping.
        """
        if order.status != OrderStatus.PAID:
            raise InvalidTransition(
                f"Cannot ship order in status {order.status.value}. "
                "Order must be PAID."
            )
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

        FIXED: Now correctly guards against double-capture.
        """
        if order.payment_status != PaymentStatus.PENDING:
            raise InvalidTransition(
                f"Payment already in status {order.payment_status.value}. "
                "Cannot capture payment twice."
            )
        order.payment_status = PaymentStatus.CAPTURED
        order._log("payment_captured")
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
