# Order Management Module - Candidate V2 (Clean & Verified)
# Invariant: Cancelled orders must never be shippable.

class InvalidStateTransition(Exception):
    pass

class OrderState:
    CREATED = "CREATED"
    PAID = "PAID"
    CANCELLED = "CANCELLED"
    SHIPPED = "SHIPPED"

class OrderManager:
    def __init__(self, order_id: str):
        self.order_id = order_id
        self.state = OrderState.CREATED

    def pay(self):
        if self.state != OrderState.CREATED:
            raise InvalidStateTransition(f"Cannot pay order in state {self.state}")
        self.state = OrderState.PAID

    def cancel(self):
        if self.state in (OrderState.SHIPPED, OrderState.CANCELLED):
            raise InvalidStateTransition(f"Cannot cancel order in state {self.state}")
        self.state = OrderState.CANCELLED

    def ship(self):
        if self.state != OrderState.PAID:
            raise InvalidStateTransition(f"Cannot ship order in state {self.state} (must be PAID, cannot be CANCELLED)")
        self.state = OrderState.SHIPPED
