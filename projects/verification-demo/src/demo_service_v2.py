# Unified Demo Service - Candidate V2 (Repaired)
import os
from .student_management_v2 import StudentGradeService
from .order_management_v2 import OrderManager, InvalidStateTransition
from .payment_processing_v2 import PaymentGateway, PaymentError
from .clean_control import AuditTokenService

class DemoService:
    def __init__(self):
        self.student_svc = StudentGradeService()
        self.payment_gw = PaymentGateway()
        self.audit_svc = AuditTokenService()

    def get_version(self):
        return "2"
