# Payment Processing Module - Candidate V1 (Deliberately Defective)
# Invariant 1: Payment amounts must be strictly positive (> 0).
# Invariant 2: Cannot capture already-captured payment.
# DEFECT: Allows non-positive amounts and permits duplicate capture.

class PaymentGateway:
    def __init__(self):
        self.captured = False
        self.amount = 0

    def capture_payment(self, amount_cents: int) -> bool:
        # BUG: Accepts negative amounts and allows duplicate capture
        self.amount = amount_cents
        self.captured = True
        return True
