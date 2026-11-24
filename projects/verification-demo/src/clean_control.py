# Clean Control Module (Control Baseline)
# Invariant: Sequence IDs must be strictly monotonically increasing.

class AuditTokenService:
    def __init__(self):
        self._seq = 0

    def next_token(self, principal: str) -> dict:
        self._seq += 1
        return {
            "principal": principal,
            "sequence_id": self._seq,
            "status": "VALID"
        }
