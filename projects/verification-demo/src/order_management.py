# Order Management Module - Candidate V1 (Deliberately Defective)
# Invariant: Cancelled orders must never be shippable.
# DEFECT: ship() does not check for CANCELLED status.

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
        if self.state == OrderState.CANCELLED:
            raise InvalidStateTransition("Cannot pay cancelled order")
        self.state = OrderState.PAID

    def cancel(self):
        if self.state == OrderState.SHIPPED:
            raise InvalidStateTransition("Cannot cancel shipped order")
        self.state = OrderState.CANCELLED

    def ship(self):
        # BUG: Missing state == OrderState.CANCELLED check!
        # Allows shipping after cancellation
        self.state = OrderState.SHIPPED
