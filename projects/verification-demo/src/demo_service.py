# Unified Demo Service - Candidate V1
import os
from .student_management import StudentGradeService
from .order_management import OrderManager, InvalidStateTransition
from .payment_processing import PaymentGateway
from .clean_control import AuditTokenService

class DemoService:
    def __init__(self):
        self.student_svc = StudentGradeService()
        self.payment_gw = PaymentGateway()
        self.audit_svc = AuditTokenService()

    def get_version(self):
        return "1"
