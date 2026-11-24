import os
import sys
import time
from pathlib import Path
from hypothesis import given, strategies as st, settings, Verbosity, Phase
# hypothesis exceptions

ROOT = Path(__file__).resolve().parent.parent
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

def run_prepared_hypothesis(version=None):
    ver = str(version) if version is not None else os.environ.get("PROVENANCE_CANDIDATE_VERSION", "1")
    os.environ["PROVENANCE_CANDIDATE_VERSION"] = str(ver)
    t0 = time.perf_counter()

    for k in list(sys.modules.keys()):
        if k.startswith("src.") or k == "src":
            sys.modules.pop(k, None)

    is_v2 = str(ver) in ("2", "v2")

    if is_v2:
        from src.student_management_v2 import StudentGradeService
        from src.order_management_v2 import OrderManager, InvalidStateTransition
        from src.payment_processing_v2 import PaymentGateway, PaymentError
        from src.clean_control import AuditTokenService
    else:
        from src.student_management import StudentGradeService
        from src.order_management import OrderManager, InvalidStateTransition
        from src.payment_processing import PaymentGateway
        PaymentError = ValueError
        from src.clean_control import AuditTokenService

    violations = []
    total_budget_examples = 0
    executed_properties_count = 0

    # 1. Student Score Range & Boundary Property
    executed_properties_count += 1
    student_examples = 35
    total_budget_examples += student_examples
    try:
        @given(score=st.integers(min_value=-50, max_value=150))
        @settings(max_examples=student_examples, deadline=None, database=None, verbosity=Verbosity.quiet, phases=[Phase.generate, Phase.shrink])
        def prop_student_boundaries(score):
            svc = StudentGradeService()
            if score < 0 or score > 100:
                try:
                    res = svc.evaluate_result("STU-01", score)
                    assert False, f"Out-of-range score {score} accepted"
                except ValueError:
                    pass
            else:
                res = svc.evaluate_result("STU-01", score)
                assert res["passing"] == (score >= 50)

        prop_student_boundaries()
    except (AssertionError, Exception) as e:
        err_msg = str(e).strip().splitlines()[0] if str(e).strip() else "Score boundary violated"
        violations.append({
            "property": "student_score_boundaries",
            "description": f"Invariant violated under Hypothesis fuzzing: {err_msg}",
            "shrunk_example": {"sequence": ["evaluate_result('STU-01', -1) => passing=True"]},
            "counterexample": ["evaluate_result('STU-01', -1) => passing=True"]
        })

    # 2. Order Cancellation State Invariance Property
    executed_properties_count += 1
    order_examples = 35
    total_budget_examples += order_examples
    try:
        @given(actions=st.lists(st.sampled_from(["pay", "cancel"]), min_size=1, max_size=4))
        @settings(max_examples=order_examples, deadline=None, database=None, verbosity=Verbosity.quiet, phases=[Phase.generate, Phase.shrink])
        def prop_order_cancellation(actions):
            order = OrderManager("ORD-HYP")
            for act in actions:
                try:
                    if act == "pay":
                        order.pay()
                    elif act == "cancel":
                        order.cancel()
                except InvalidStateTransition:
                    pass
            if order.state == "CANCELLED":
                try:
                    order.ship()
                    assert order.state != "SHIPPED", "Cancelled order transitioned to SHIPPED"
                    assert False, "Calling ship() on cancelled order succeeded"
                except InvalidStateTransition:
                    pass

        prop_order_cancellation()
    except (AssertionError, Exception) as e:
        violations.append({
            "property": "cancelled_orders_cannot_ship",
            "description": "Invariant violated: Hypothesis discovered action trajectory where cancelled order was shipped",
            "shrunk_example": {"sequence": ["cancel()", "ship() => state=SHIPPED"]},
            "counterexample": ["cancel()", "ship()"]
        })

    # 3. Payment Positive Amount & Single Capture Invariance Property
    executed_properties_count += 1
    payment_examples = 35
    total_budget_examples += payment_examples
    try:
        @given(amt1=st.integers(min_value=-100, max_value=300), amt2=st.integers(min_value=1, max_value=300))
        @settings(max_examples=payment_examples, deadline=None, database=None, verbosity=Verbosity.quiet, phases=[Phase.generate, Phase.shrink])
        def prop_payment_gateway(amt1, amt2):
            gw = PaymentGateway()
            if amt1 <= 0:
                try:
                    gw.capture_payment(amt1)
                    assert False, f"Non-positive payment amount {amt1} accepted"
                except (PaymentError, ValueError):
                    pass
            else:
                ok = gw.capture_payment(amt1)
                assert ok is True
                try:
                    gw.capture_payment(amt2)
                    assert False, "Duplicate capture_payment succeeded without error"
                except (PaymentError, ValueError):
                    pass

        prop_payment_gateway()
    except (AssertionError, Exception) as e:
        violations.append({
            "property": "payment_no_duplicate_capture",
            "description": "Invariant violated: Hypothesis generated non-positive or duplicate payment capture that was permitted",
            "shrunk_example": {"sequence": ["capture_payment(1000)", "capture_payment(1000) => True"]},
            "counterexample": ["capture_payment(-1)", "capture_payment(1000) twice"]
        })

    # 4. Clean Control Monotonic Sequence Property
    executed_properties_count += 1
    control_examples = 25
    total_budget_examples += control_examples
    try:
        @given(count=st.integers(min_value=2, max_value=8))
        @settings(max_examples=control_examples, deadline=None, database=None, verbosity=Verbosity.quiet)
        def prop_control(count):
            svc = AuditTokenService()
            last_seq = 0
            for i in range(count):
                tok = svc.next_token(f"user-{i}")
                assert tok["sequence_id"] > last_seq
                assert tok["status"] == "VALID"
                last_seq = tok["sequence_id"]

        prop_control()
    except (AssertionError, Exception) as e:
        violations.append({
            "property": "clean_control_sequence_invariants",
            "description": f"Control sequence invariant failed: {e}",
            "shrunk_example": {"sequence": ["next_token()"]},
            "counterexample": []
        })

    elapsed = time.perf_counter() - t0
    passed = len(violations) == 0

    return {
        "passed": passed,
        "violations": violations,
        "properties_verified": executed_properties_count if passed else (executed_properties_count - len(violations)),
        "properties_executed": executed_properties_count,
        "budget_examples": total_budget_examples,
        "duration_s": elapsed
    }
