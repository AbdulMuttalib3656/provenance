"""Numeric tasks."""
import calendar
import statistics

from hypothesis import given, strategies as st

from . import Task

# ---------------------------------------------------------------- clamp


def _clamp_props(f):
    num = st.floats(min_value=-1e6, max_value=1e6, allow_nan=False)

    @given(num, num, num)
    def check(x, a, b):
        lo, hi = min(a, b), max(a, b)
        r = f(x, lo, hi)
        assert lo <= r <= hi
        if x < lo:
            assert r == lo
        elif x > hi:
            assert r == hi
        else:
            assert r == x

    check()


CLAMP = Task(
    id="clamp",
    entry="clamp",
    spec="clamp(x, lo, hi): return x limited to the closed range [lo, hi]. lo <= hi. "
    "x, lo and hi may be ints or floats; the result must be x itself when it is already in range. "
    "Examples: clamp(5, 0, 10) == 5, clamp(-3, 0, 10) == 0, clamp(15, 0, 10) == 10.",
    correct="def clamp(x, lo, hi):\n    return max(lo, min(x, hi))\n",
    bugs={
        "swapped_min_max": "def clamp(x, lo, hi):\n    return min(lo, max(x, hi))\n",
        "truncates_floats": "def clamp(x, lo, hi):\n    return int(max(lo, min(x, hi)))\n",
    },
    examples=[((5, 0, 10), 5), ((-3, 0, 10), 0), ((15, 0, 10), 10)],
    properties=_clamp_props,
)

# ---------------------------------------------------------------- leap year


def _leap_props(f):
    @given(st.integers(min_value=1, max_value=10_000))
    def check(y):
        assert f(y) == calendar.isleap(y)

    check()


LEAP = Task(
    id="is_leap_year",
    entry="is_leap_year",
    spec="is_leap_year(y): Gregorian leap year test for y >= 1. Divisible by 4, except centuries, "
    "which are leap years only when divisible by 400. "
    "Examples: is_leap_year(2024) is True, is_leap_year(2023) is False, is_leap_year(2000) is True.",
    correct="def is_leap_year(y):\n    return y % 4 == 0 and (y % 100 != 0 or y % 400 == 0)\n",
    bugs={
        "missing_century_rule": "def is_leap_year(y):\n    return y % 4 == 0\n",
        "missing_400_rule": "def is_leap_year(y):\n    return y % 4 == 0 and y % 100 != 0\n",
    },
    examples=[((2024,), True), ((2023,), False), ((2000,), True)],
    properties=_leap_props,
)

# ---------------------------------------------------------------- median


def _median_props(f):
    @given(st.lists(st.integers(min_value=-1000, max_value=1000), min_size=1, max_size=30))
    def check(xs):
        before = list(xs)
        r = f(xs)
        assert xs == before, "input list was modified"
        assert r == statistics.median(before)

    check()


MEDIAN = Task(
    id="median",
    entry="median",
    spec="median(xs): median of a non-empty list of numbers. For an even length return the mean of the "
    "two middle values. The input list must not be modified. "
    "Examples: median([3, 1, 2]) == 2, median([5]) == 5, median([1, 2, 3, 4]) == 2.5.",
    correct=(
        "def median(xs):\n"
        "    s = sorted(xs)\n"
        "    n = len(s)\n"
        "    mid = n // 2\n"
        "    if n % 2:\n"
        "        return s[mid]\n"
        "    return (s[mid - 1] + s[mid]) / 2\n"
    ),
    bugs={
        "even_length_upper_middle": (
            "def median(xs):\n"
            "    s = sorted(xs)\n"
            "    return s[len(s) // 2]\n"
        ),
        "sorts_input_in_place": (
            "def median(xs):\n"
            "    xs.sort()\n"
            "    n = len(xs)\n"
            "    mid = n // 2\n"
            "    if n % 2:\n"
            "        return xs[mid]\n"
            "    return (xs[mid - 1] + xs[mid]) / 2\n"
        ),
    },
    examples=[(([3, 1, 2],), 2), (([5],), 5), (([1, 2, 3, 4],), 2.5)],
    properties=_median_props,
)

# ---------------------------------------------------------------- safe divide


def _divide_props(f):
    @given(st.integers(-10_000, 10_000), st.integers(-50, 50))
    def check(a, b):
        r = f(a, b)
        if b == 0:
            assert r is None
        else:
            assert r == a / b

    check()


SAFE_DIVIDE = Task(
    id="safe_divide",
    entry="safe_divide",
    spec="safe_divide(a, b): true division a / b, or None when b == 0. "
    "Examples: safe_divide(10, 2) == 5.0, safe_divide(1, 0) is None.",
    correct="def safe_divide(a, b):\n    if b == 0:\n        return None\n    return a / b\n",
    bugs={
        "floor_division": "def safe_divide(a, b):\n    if b == 0:\n        return None\n    return a // b\n",
        "zero_instead_of_none": "def safe_divide(a, b):\n    if b == 0:\n        return 0\n    return a / b\n",
    },
    examples=[((10, 2), 5.0), ((1, 0), None)],
    properties=_divide_props,
)

# ---------------------------------------------------------------- percent change


def _pct_props(f):
    @given(st.integers(-10_000, 10_000), st.integers(-10_000, 10_000))
    def check(old, new):
        if old == 0:
            try:
                f(old, new)
            except ValueError:
                return
            raise AssertionError("expected ValueError for old == 0")
        assert f(old, new) == round((new - old) / old * 100, 2)

    check()


PERCENT_CHANGE = Task(
    id="percent_change",
    entry="percent_change",
    spec="percent_change(old, new): percentage change from old to new, (new - old) / old * 100, "
    "rounded to 2 decimal places. Raise ValueError when old == 0. "
    "Examples: percent_change(100, 110) == 10.0, percent_change(200, 100) == -50.0.",
    correct=(
        "def percent_change(old, new):\n"
        "    if old == 0:\n"
        "        raise ValueError('old must be non-zero')\n"
        "    return round((new - old) / old * 100, 2)\n"
    ),
    bugs={
        "divides_by_new": (
            "def percent_change(old, new):\n"
            "    if new == 0:\n"
            "        raise ValueError('new must be non-zero')\n"
            "    return round((new - old) / new * 100, 2)\n"
        ),
        "zero_returns_zero": (
            "def percent_change(old, new):\n"
            "    if old == 0:\n"
            "        return 0.0\n"
            "    return round((new - old) / old * 100, 2)\n"
        ),
    },
    examples=[((100, 110), 10.0), ((200, 100), -50.0)],
    properties=_pct_props,
)

# ---------------------------------------------------------------- days in month


def _dim_props(f):
    @given(st.integers(1, 9999), st.integers(1, 12))
    def check(y, m):
        assert f(y, m) == calendar.monthrange(y, m)[1]

    check()


DAYS_IN_MONTH = Task(
    id="days_in_month",
    entry="days_in_month",
    spec="days_in_month(year, month): number of days in the Gregorian month (month 1-12, year >= 1). "
    "Examples: days_in_month(2023, 2) == 28, days_in_month(2024, 1) == 31, days_in_month(2023, 4) == 30.",
    correct=(
        "def days_in_month(year, month):\n"
        "    if month == 2:\n"
        "        leap = year % 4 == 0 and (year % 100 != 0 or year % 400 == 0)\n"
        "        return 29 if leap else 28\n"
        "    return 30 if month in (4, 6, 9, 11) else 31\n"
    ),
    bugs={
        "february_always_28": (
            "def days_in_month(year, month):\n"
            "    if month == 2:\n"
            "        return 28\n"
            "    return 30 if month in (4, 6, 9, 11) else 31\n"
        ),
        "simplified_leap_rule": (
            "def days_in_month(year, month):\n"
            "    if month == 2:\n"
            "        return 29 if year % 4 == 0 else 28\n"
            "    return 30 if month in (4, 6, 9, 11) else 31\n"
        ),
    },
    examples=[((2023, 2), 28), ((2024, 1), 31), ((2023, 4), 30)],
    properties=_dim_props,
)

# ---------------------------------------------------------------- apply discount


def _discount_props(f):
    @given(st.integers(0, 1_000_000), st.integers(-20, 120))
    def check(price, pct):
        if not 0 <= pct <= 100:
            try:
                f(price, pct)
            except ValueError:
                return
            raise AssertionError("expected ValueError for percent outside 0..100")
        assert f(price, pct) == price * (100 - pct) // 100

    check()


APPLY_DISCOUNT = Task(
    id="apply_discount",
    entry="apply_discount",
    spec="apply_discount(price_cents, percent): price after a percent discount, in whole cents, rounded "
    "down. percent must be in 0..100 inclusive, otherwise raise ValueError. "
    "Examples: apply_discount(1000, 10) == 900, apply_discount(999, 0) == 999, apply_discount(100, 100) == 0.",
    correct=(
        "def apply_discount(price_cents, percent):\n"
        "    if not 0 <= percent <= 100:\n"
        "        raise ValueError('percent out of range')\n"
        "    return price_cents * (100 - percent) // 100\n"
    ),
    bugs={
        "float_rounding": (
            "def apply_discount(price_cents, percent):\n"
            "    if not 0 <= percent <= 100:\n"
            "        raise ValueError('percent out of range')\n"
            "    return round(price_cents * (1 - percent / 100))\n"
        ),
        "no_range_check": (
            "def apply_discount(price_cents, percent):\n"
            "    return price_cents * (100 - percent) // 100\n"
        ),
    },
    examples=[((1000, 10), 900), ((999, 0), 999), ((100, 100), 0)],
    properties=_discount_props,
)

TASKS = [CLAMP, LEAP, MEDIAN, SAFE_DIVIDE, PERCENT_CHANGE, DAYS_IN_MONTH, APPLY_DISCOUNT]
