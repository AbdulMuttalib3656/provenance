"""String tasks."""
from hypothesis import given, strategies as st

from . import Task

# ---------------------------------------------------------------- word count


def _wc_props(f):
    @given(st.text(alphabet="ab \t\n", max_size=30))
    def check(s):
        assert f(s) == len(s.split())

    check()


WORD_COUNT = Task(
    id="word_count",
    entry="word_count",
    spec="word_count(text): number of words, where words are separated by any run of whitespace "
    "(spaces, tabs, newlines). Examples: word_count('hello world') == 2, word_count('one') == 1.",
    correct="def word_count(text):\n    return len(text.split())\n",
    bugs={
        "splits_on_single_space": "def word_count(text):\n    return len(text.split(' '))\n",
        "counts_spaces": "def word_count(text):\n    return text.count(' ') + 1 if text else 0\n",
    },
    examples=[(("hello world",), 2), (("one",), 1)],
    properties=_wc_props,
)

# ---------------------------------------------------------------- fizzbuzz


def _fb_props(f):
    @given(st.integers(1, 10_000))
    def check(n):
        expected = ("Fizz" * (n % 3 == 0) + "Buzz" * (n % 5 == 0)) or str(n)
        assert f(n) == expected

    check()


FIZZBUZZ = Task(
    id="fizzbuzz",
    entry="fizzbuzz",
    spec="fizzbuzz(n): for n >= 1 return 'FizzBuzz' if n is divisible by 15, 'Fizz' if by 3, 'Buzz' if "
    "by 5, otherwise str(n). Examples: fizzbuzz(3) == 'Fizz', fizzbuzz(5) == 'Buzz', fizzbuzz(7) == '7'.",
    correct=(
        "def fizzbuzz(n):\n"
        "    if n % 15 == 0:\n"
        "        return 'FizzBuzz'\n"
        "    if n % 3 == 0:\n"
        "        return 'Fizz'\n"
        "    if n % 5 == 0:\n"
        "        return 'Buzz'\n"
        "    return str(n)\n"
    ),
    bugs={
        "checks_three_first": (
            "def fizzbuzz(n):\n"
            "    if n % 3 == 0:\n"
            "        return 'Fizz'\n"
            "    if n % 5 == 0:\n"
            "        return 'Buzz'\n"
            "    if n % 15 == 0:\n"
            "        return 'FizzBuzz'\n"
            "    return str(n)\n"
        ),
        "returns_int": (
            "def fizzbuzz(n):\n"
            "    if n % 15 == 0:\n"
            "        return 'FizzBuzz'\n"
            "    if n % 3 == 0:\n"
            "        return 'Fizz'\n"
            "    if n % 5 == 0:\n"
            "        return 'Buzz'\n"
            "    return n\n"
        ),
    },
    examples=[((3,), "Fizz"), ((5,), "Buzz"), ((7,), "7")],
    properties=_fb_props,
)

# ---------------------------------------------------------------- parse bool

_TRUE = ["true", "1", "yes"]
_FALSE = ["false", "0", "no"]


def _pb_props(f):
    pad = st.text(alphabet=" \t", max_size=2)

    @given(st.sampled_from(_TRUE + _FALSE), pad, pad, st.booleans())
    def known(word, left, right, upper):
        s = left + (word.upper() if upper else word) + right
        assert f(s) is (word in _TRUE)

    @given(st.sampled_from(["maybe", "", "2", "y", "n", "on", "off"]))
    def unknown(s):
        try:
            f(s)
        except ValueError:
            return
        raise AssertionError(f"expected ValueError for {s!r}")

    known()
    unknown()


PARSE_BOOL = Task(
    id="parse_bool",
    entry="parse_bool",
    spec="parse_bool(s): return True for 'true', '1' or 'yes' and False for 'false', '0' or 'no', "
    "ignoring case and surrounding whitespace. Raise ValueError for anything else. "
    "Examples: parse_bool('true') is True, parse_bool('No') is False, parse_bool('1') is True.",
    correct=(
        "def parse_bool(s):\n"
        "    v = s.strip().lower()\n"
        "    if v in ('true', '1', 'yes'):\n"
        "        return True\n"
        "    if v in ('false', '0', 'no'):\n"
        "        return False\n"
        "    raise ValueError(f'not a boolean: {s!r}')\n"
    ),
    bugs={
        "ignores_whitespace_rule": (
            "def parse_bool(s):\n"
            "    v = s.lower()\n"
            "    if v in ('true', '1', 'yes'):\n"
            "        return True\n"
            "    if v in ('false', '0', 'no'):\n"
            "        return False\n"
            "    raise ValueError(f'not a boolean: {s!r}')\n"
        ),
        "unknown_is_false": (
            "def parse_bool(s):\n"
            "    return s.strip().lower() in ('true', '1', 'yes')\n"
        ),
    },
    examples=[(("true",), True), (("No",), False), (("1",), True)],
    properties=_pb_props,
)

# ---------------------------------------------------------------- normalize whitespace


def _nw_props(f):
    @given(st.text(alphabet="ab \t\n", max_size=30))
    def check(s):
        r = f(s)
        assert r == r.strip()
        assert "  " not in r and "\t" not in r and "\n" not in r
        assert r.split(" ") == s.split() or (r == "" and s.split() == [])

    check()


NORMALIZE_WS = Task(
    id="normalize_whitespace",
    entry="normalize_whitespace",
    spec="normalize_whitespace(s): replace every run of whitespace with a single space and strip leading "
    "and trailing whitespace. Example: normalize_whitespace('  a  b ') == 'a b'.",
    correct="def normalize_whitespace(s):\n    return ' '.join(s.split())\n",
    bugs={
        "single_replace_pass": "def normalize_whitespace(s):\n    return s.replace('  ', ' ').strip()\n",
        "spaces_only": (
            "import re\n\n"
            "def normalize_whitespace(s):\n"
            "    return re.sub(' +', ' ', s).strip()\n"
        ),
    },
    examples=[(("  a  b ",), "a b")],
    properties=_nw_props,
)

# ---------------------------------------------------------------- count vowels


def _cv_props(f):
    @given(st.text(alphabet="aeiouyAEIOUYbcxz ", max_size=30))
    def check(s):
        assert f(s) == sum(c in "aeiouAEIOU" for c in s)

    check()


COUNT_VOWELS = Task(
    id="count_vowels",
    entry="count_vowels",
    spec="count_vowels(s): number of vowels a, e, i, o, u in s, case-insensitive ('y' is not a vowel). "
    "Examples: count_vowels('hello') == 2, count_vowels('xyz') == 0.",
    correct="def count_vowels(s):\n    return sum(1 for c in s.lower() if c in 'aeiou')\n",
    bugs={
        "case_sensitive": "def count_vowels(s):\n    return sum(1 for c in s if c in 'aeiou')\n",
        "counts_y_after_consonant": (
            "def count_vowels(s):\n"
            "    s = s.lower()\n"
            "    n = 0\n"
            "    for i, c in enumerate(s):\n"
            "        if c in 'aeiou' or (c == 'y' and i > 0 and s[i - 1] not in 'aeiou '):\n"
            "            n += 1\n"
            "    return n\n"
        ),
    },
    examples=[(("hello",), 2), (("xyz",), 0)],
    properties=_cv_props,
)

# ---------------------------------------------------------------- palindrome


def _pal_props(f):
    @given(st.text(alphabet="abAB ,.", max_size=20))
    def check(s):
        t = [c.lower() for c in s if c.isalnum()]
        assert f(s) is (t == t[::-1])

    check()


PALINDROME = Task(
    id="is_palindrome",
    entry="is_palindrome",
    spec="is_palindrome(s): True if s reads the same backwards, ignoring case and any character that is "
    "not a letter or digit. Examples: is_palindrome('racecar') is True, is_palindrome('hello') is False, "
    "is_palindrome('Level') is True.",
    correct=(
        "def is_palindrome(s):\n"
        "    t = [c.lower() for c in s if c.isalnum()]\n"
        "    return t == t[::-1]\n"
    ),
    bugs={
        "no_character_filter": "def is_palindrome(s):\n    s = s.lower()\n    return s == s[::-1]\n",
        "case_sensitive": (
            "def is_palindrome(s):\n"
            "    t = [c for c in s if c.isalnum()]\n"
            "    return t == t[::-1]\n"
        ),
    },
    examples=[(("racecar",), True), (("hello",), False), (("Level",), True)],
    properties=_pal_props,
)

# ---------------------------------------------------------------- roman numerals


def _to_roman(n):
    out = []
    for value, sym in ((1000, "M"), (900, "CM"), (500, "D"), (400, "CD"), (100, "C"), (90, "XC"),
                       (50, "L"), (40, "XL"), (10, "X"), (9, "IX"), (5, "V"), (4, "IV"), (1, "I")):
        while n >= value:
            out.append(sym)
            n -= value
    return "".join(out)


def _roman_props(f):
    @given(st.integers(1, 3999))
    def check(n):
        assert f(_to_roman(n)) == n

    check()


_ROMAN_HEAD = "VALUES = {'I': 1, 'V': 5, 'X': 10, 'L': 50, 'C': 100, 'D': 500, 'M': 1000}\n\n"

ROMAN = Task(
    id="roman_to_int",
    entry="roman_to_int",
    spec="roman_to_int(s): value of a valid Roman numeral between 1 and 3999, including subtractive "
    "pairs such as IV, IX, XL, XC, CD and CM. Examples: roman_to_int('III') == 3, roman_to_int('LVIII') == 58.",
    correct=_ROMAN_HEAD + (
        "def roman_to_int(s):\n"
        "    total = 0\n"
        "    for i, c in enumerate(s):\n"
        "        v = VALUES[c]\n"
        "        if i + 1 < len(s) and VALUES[s[i + 1]] > v:\n"
        "            total -= v\n"
        "        else:\n"
        "            total += v\n"
        "    return total\n"
    ),
    bugs={
        "ignores_subtractive_pairs": _ROMAN_HEAD + "def roman_to_int(s):\n    return sum(VALUES[c] for c in s)\n",
        "subtractive_i_only": _ROMAN_HEAD + (
            "def roman_to_int(s):\n"
            "    total = 0\n"
            "    for i, c in enumerate(s):\n"
            "        if c == 'I' and i + 1 < len(s) and s[i + 1] in 'VX':\n"
            "            total -= 1\n"
            "        else:\n"
            "            total += VALUES[c]\n"
            "    return total\n"
        ),
    },
    examples=[(("III",), 3), (("LVIII",), 58)],
    properties=_roman_props,
)

# ---------------------------------------------------------------- password rule


def _pw_props(f):
    @given(st.text(alphabet="aZ1!xY9", max_size=14))
    def check(p):
        expected = (
            len(p) >= 8
            and any(c.isupper() for c in p)
            and any(c.islower() for c in p)
            and any(c.isdigit() for c in p)
        )
        assert f(p) is expected

    check()


PASSWORD = Task(
    id="validate_password",
    entry="validate_password",
    spec="validate_password(p): True if p has at least 8 characters and contains an uppercase letter, a "
    "lowercase letter and a digit. Examples: validate_password('Passw0rd1') is True, "
    "validate_password('short1A') is False, validate_password('alllowercase1') is False.",
    correct=(
        "def validate_password(p):\n"
        "    return (\n"
        "        len(p) >= 8\n"
        "        and any(c.isupper() for c in p)\n"
        "        and any(c.islower() for c in p)\n"
        "        and any(c.isdigit() for c in p)\n"
        "    )\n"
    ),
    bugs={
        "length_strictly_greater": (
            "def validate_password(p):\n"
            "    return (\n"
            "        len(p) > 8\n"
            "        and any(c.isupper() for c in p)\n"
            "        and any(c.islower() for c in p)\n"
            "        and any(c.isdigit() for c in p)\n"
            "    )\n"
        ),
        "missing_digit_check": (
            "def validate_password(p):\n"
            "    return len(p) >= 8 and any(c.isupper() for c in p) and any(c.islower() for c in p)\n"
        ),
    },
    examples=[(("Passw0rd1",), True), (("short1A",), False), (("alllowercase1",), False)],
    properties=_pw_props,
)

# ---------------------------------------------------------------- caesar shift


def _caesar_props(f):
    @given(st.text(alphabet="abxyzABXYZ ,!", max_size=20), st.integers(-60, 60))
    def check(s, k):
        r = f(s, k)
        assert len(r) == len(s)
        assert f(r, -k) == s
        for a, b in zip(s, r, strict=True):
            if not a.isalpha():
                assert a == b
            else:
                assert a.isupper() == b.isupper()
                base = 65 if a.isupper() else 97
                assert (ord(b) - base) % 26 == (ord(a) - base + k) % 26, f"{a!r} shifted by {k} gave {b!r}"
        assert f(s, k + 26) == r

    check()


CAESAR = Task(
    id="caesar_shift",
    entry="caesar_shift",
    spec="caesar_shift(s, k): shift each ASCII letter k places through the alphabet, wrapping around and "
    "keeping its case; leave every other character unchanged. k may be negative or larger than 26. "
    "Examples: caesar_shift('abc', 1) == 'bcd', caesar_shift('Hello', 1) == 'Ifmmp'.",
    correct=(
        "def caesar_shift(s, k):\n"
        "    out = []\n"
        "    for c in s:\n"
        "        if 'a' <= c <= 'z':\n"
        "            out.append(chr((ord(c) - 97 + k) % 26 + 97))\n"
        "        elif 'A' <= c <= 'Z':\n"
        "            out.append(chr((ord(c) - 65 + k) % 26 + 65))\n"
        "        else:\n"
        "            out.append(c)\n"
        "    return ''.join(out)\n"
    ),
    bugs={
        "no_wraparound": (
            "def caesar_shift(s, k):\n"
            "    return ''.join(chr(ord(c) + k) if c.isalpha() else c for c in s)\n"
        ),
        "lowercase_only": (
            "def caesar_shift(s, k):\n"
            "    out = []\n"
            "    for c in s:\n"
            "        if 'a' <= c <= 'z':\n"
            "            out.append(chr((ord(c) - 97 + k) % 26 + 97))\n"
            "        else:\n"
            "            out.append(c)\n"
            "    return ''.join(out)\n"
        ),
    },
    examples=[(("abc", 1), "bcd"), (("Hello", 1), "Ifmmp")],
    properties=_caesar_props,
)

TASKS = [WORD_COUNT, FIZZBUZZ, PARSE_BOOL, NORMALIZE_WS, COUNT_VOWELS, PALINDROME, ROMAN, PASSWORD, CAESAR]
