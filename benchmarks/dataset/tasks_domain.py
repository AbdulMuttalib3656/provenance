"""Small business-logic tasks: a state machine and a guarded update."""
from hypothesis import given, strategies as st

from . import Raises, Task

# ---------------------------------------------------------------- order state machine

_ALLOWED = {
    ("CREATED", "pay"): "PAID",
    ("PAID", "ship"): "SHIPPED",
    ("SHIPPED", "deliver"): "DELIVERED",
    ("CREATED", "cancel"): "CANCELLED",
    ("PAID", "cancel"): "CANCELLED",
}
_EVENTS = ["pay", "ship", "deliver", "cancel"]
_STATES = ["CREATED", "PAID", "SHIPPED", "DELIVERED", "CANCELLED"]


def _order_props(f):
    @given(st.sampled_from(_STATES), st.sampled_from(_EVENTS))
    def table(state, event):
        expected = _ALLOWED.get((state, event))
        try:
            got = f(state, event)
        except ValueError:
            assert expected is None, f"{event} from {state} should be allowed"
            return
        assert got == expected, f"{event} from {state} gave {got}, expected {expected or 'ValueError'}"

    @given(st.lists(st.sampled_from(_EVENTS), max_size=8))
    def trace(events):
        state, history = "CREATED", ["CREATED"]
        for e in events:
            try:
                state = f(state, e)
            except ValueError:
                continue
            history.append(state)
        if "SHIPPED" in history:
            assert "PAID" in history[: history.index("SHIPPED")], "shipped without payment"
        if "CANCELLED" in history:
            assert history[-1] == "CANCELLED", "left the terminal CANCELLED state"

    table()
    trace()


ORDER_TRANSITION = Task(
    id="order_transition",
    entry="transition",
    spec="transition(state, event): order lifecycle. Allowed moves: CREATED --pay--> PAID, PAID --ship--> "
    "SHIPPED, SHIPPED --deliver--> DELIVERED, CREATED or PAID --cancel--> CANCELLED. Every other "
    "(state, event) pair raises ValueError; DELIVERED and CANCELLED are terminal. "
    "Examples: transition('CREATED', 'pay') == 'PAID', transition('PAID', 'ship') == 'SHIPPED', "
    "transition('CREATED', 'ship') raises ValueError.",
    correct=(
        "ALLOWED = {\n"
        "    ('CREATED', 'pay'): 'PAID',\n"
        "    ('PAID', 'ship'): 'SHIPPED',\n"
        "    ('SHIPPED', 'deliver'): 'DELIVERED',\n"
        "    ('CREATED', 'cancel'): 'CANCELLED',\n"
        "    ('PAID', 'cancel'): 'CANCELLED',\n"
        "}\n\n"
        "def transition(state, event):\n"
        "    try:\n"
        "        return ALLOWED[(state, event)]\n"
        "    except KeyError:\n"
        "        raise ValueError(f'cannot {event} from {state}') from None\n"
    ),
    bugs={
        "ships_cancelled_orders": (
            "def transition(state, event):\n"
            "    if event == 'pay' and state == 'CREATED':\n"
            "        return 'PAID'\n"
            "    if event == 'ship' and state != 'CREATED' and state != 'SHIPPED' and state != 'DELIVERED':\n"
            "        return 'SHIPPED'\n"
            "    if event == 'deliver' and state == 'SHIPPED':\n"
            "        return 'DELIVERED'\n"
            "    if event == 'cancel' and state in ('CREATED', 'PAID'):\n"
            "        return 'CANCELLED'\n"
            "    raise ValueError(f'cannot {event} from {state}')\n"
        ),
        "cancel_after_shipping": (
            "def transition(state, event):\n"
            "    if event == 'pay' and state == 'CREATED':\n"
            "        return 'PAID'\n"
            "    if event == 'ship' and state == 'PAID':\n"
            "        return 'SHIPPED'\n"
            "    if event == 'deliver' and state == 'SHIPPED':\n"
            "        return 'DELIVERED'\n"
            "    if event == 'cancel' and state != 'DELIVERED':\n"
            "        return 'CANCELLED'\n"
            "    raise ValueError(f'cannot {event} from {state}')\n"
        ),
    },
    examples=[
        (("CREATED", "pay"), "PAID"),
        (("PAID", "ship"), "SHIPPED"),
        (("CREATED", "ship"), Raises(ValueError)),
    ],
    properties=_order_props,
)

# ---------------------------------------------------------------- withdraw


def _withdraw_props(f):
    @given(st.integers(0, 1000), st.integers(-100, 1100))
    def check(balance, amount):
        if 0 < amount <= balance:
            assert f(balance, amount) == balance - amount
        else:
            try:
                f(balance, amount)
            except ValueError:
                return
            raise AssertionError(f"expected ValueError for withdraw({balance}, {amount})")

    check()


WITHDRAW = Task(
    id="withdraw",
    entry="withdraw",
    spec="withdraw(balance, amount): return the new balance. Raise ValueError if amount <= 0 or amount is "
    "greater than balance; withdrawing the full balance is allowed. Examples: withdraw(100, 30) == 70, "
    "withdraw(100, 0) raises ValueError, withdraw(50, 80) raises ValueError.",
    correct=(
        "def withdraw(balance, amount):\n"
        "    if amount <= 0:\n"
        "        raise ValueError('amount must be positive')\n"
        "    if amount > balance:\n"
        "        raise ValueError('insufficient funds')\n"
        "    return balance - amount\n"
    ),
    bugs={
        "rejects_exact_balance": (
            "def withdraw(balance, amount):\n"
            "    if amount <= 0:\n"
            "        raise ValueError('amount must be positive')\n"
            "    if amount >= balance:\n"
            "        raise ValueError('insufficient funds')\n"
            "    return balance - amount\n"
        ),
        "accepts_non_positive_amounts": (
            "def withdraw(balance, amount):\n"
            "    if amount > balance:\n"
            "        raise ValueError('insufficient funds')\n"
            "    return balance - amount\n"
        ),
    },
    examples=[((100, 30), 70), ((100, 0), Raises(ValueError)), ((50, 80), Raises(ValueError))],
    properties=_withdraw_props,
)

TASKS = [ORDER_TRANSITION, WITHDRAW]
