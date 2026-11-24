# Payment Processing Module - Candidate V2 (Clean & Verified)
# Invariant 1: Payment amounts must be strictly positive (> 0).
# Invariant 2: Cannot capture already-captured payment.

class PaymentError(Exception):
    pass

class PaymentGateway:
    def __init__(self):
        self.captured = False
        self.amount = 0

    def capture_payment(self, amount_cents: int) -> bool:
        if amount_cents <= 0:
            raise PaymentError(f"Payment amount must be positive, got {amount_cents}")
        if self.captured:
            raise PaymentError("Payment has already been captured; duplicate capture forbidden")
        self.amount = amount_cents
        self.captured = True
        return True
