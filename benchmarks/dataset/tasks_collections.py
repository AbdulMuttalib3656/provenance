"""Tasks over lists."""
from collections import Counter

from hypothesis import given, strategies as st

from . import Task

small_ints = st.integers(min_value=-50, max_value=50)

# ---------------------------------------------------------------- binary search


def _bsearch_props(f):
    @given(st.lists(small_ints, max_size=30).map(sorted), st.integers(-60, 60))
    def check(xs, target):
        r = f(xs, target)
        if r == -1:
            assert target not in xs
        else:
            assert 0 <= r < len(xs) and xs[r] == target

    check()


BINARY_SEARCH = Task(
    id="binary_search",
    entry="binary_search",
    spec="binary_search(xs, target): xs is sorted ascending. Return an index i with xs[i] == target, "
    "or -1 if target is not present. "
    "Examples: binary_search([1, 3, 5, 7], 5) == 2, binary_search([1, 3, 5, 7], 4) == -1, binary_search([], 1) == -1.",
    correct=(
        "def binary_search(xs, target):\n"
        "    lo, hi = 0, len(xs) - 1\n"
        "    while lo <= hi:\n"
        "        mid = (lo + hi) // 2\n"
        "        if xs[mid] == target:\n"
        "            return mid\n"
        "        if xs[mid] < target:\n"
        "            lo = mid + 1\n"
        "        else:\n"
        "            hi = mid - 1\n"
        "    return -1\n"
    ),
    bugs={
        "loop_condition_off_by_one": (
            "def binary_search(xs, target):\n"
            "    lo, hi = 0, len(xs) - 1\n"
            "    while lo < hi:\n"
            "        mid = (lo + hi) // 2\n"
            "        if xs[mid] == target:\n"
            "            return mid\n"
            "        if xs[mid] < target:\n"
            "            lo = mid + 1\n"
            "        else:\n"
            "            hi = mid - 1\n"
            "    return -1\n"
        ),
        "returns_insertion_point": (
            "def binary_search(xs, target):\n"
            "    lo, hi = 0, len(xs) - 1\n"
            "    while lo <= hi:\n"
            "        mid = (lo + hi) // 2\n"
            "        if xs[mid] == target:\n"
            "            return mid\n"
            "        if xs[mid] < target:\n"
            "            lo = mid + 1\n"
            "        else:\n"
            "            hi = mid - 1\n"
            "    return lo\n"
        ),
    },
    examples=[(([1, 3, 5, 7], 5), 2), (([1, 3, 5, 7], 4), -1), (([], 1), -1)],
    properties=_bsearch_props,
)

# ---------------------------------------------------------------- dedupe


def _dedupe_props(f):
    @given(st.lists(small_ints, max_size=30))
    def check(xs):
        assert f(xs) == list(dict.fromkeys(xs))

    check()


DEDUPE = Task(
    id="dedupe",
    entry="dedupe",
    spec="dedupe(xs): remove duplicates from a list, keeping the first occurrence of each value and the "
    "original order. Examples: dedupe([1, 2, 2, 3]) == [1, 2, 3], dedupe([]) == [].",
    correct=(
        "def dedupe(xs):\n"
        "    seen = set()\n"
        "    out = []\n"
        "    for x in xs:\n"
        "        if x not in seen:\n"
        "            seen.add(x)\n"
        "            out.append(x)\n"
        "    return out\n"
    ),
    bugs={
        "set_loses_order": "def dedupe(xs):\n    return list(set(xs))\n",
        "keeps_last_occurrence": "def dedupe(xs):\n    return list(reversed(list(dict.fromkeys(reversed(xs)))))\n",
    },
    examples=[(([1, 2, 2, 3],), [1, 2, 3]), (([],), [])],
    properties=_dedupe_props,
)

# ---------------------------------------------------------------- rolling sum


def _rolling_props(f):
    @given(st.lists(small_ints, max_size=20), st.integers(1, 6))
    def check(xs, k):
        assert f(xs, k) == [sum(xs[i:i + k]) for i in range(max(0, len(xs) - k + 1))]

    check()


ROLLING_SUM = Task(
    id="rolling_sum",
    entry="rolling_sum",
    spec="rolling_sum(xs, k): sums of every contiguous window of length k (k >= 1), in order. "
    "Return [] when k > len(xs). Examples: rolling_sum([1, 2, 3, 4], 2) == [3, 5, 7], rolling_sum([5], 1) == [5].",
    correct="def rolling_sum(xs, k):\n    return [sum(xs[i:i + k]) for i in range(len(xs) - k + 1)]\n",
    bugs={
        "misses_last_window": "def rolling_sum(xs, k):\n    return [sum(xs[i:i + k]) for i in range(len(xs) - k)]\n",
        "short_input_sums_all": (
            "def rolling_sum(xs, k):\n"
            "    if k > len(xs):\n"
            "        return [sum(xs)]\n"
            "    return [sum(xs[i:i + k]) for i in range(len(xs) - k + 1)]\n"
        ),
    },
    examples=[(([1, 2, 3, 4], 2), [3, 5, 7]), (([5], 1), [5])],
    properties=_rolling_props,
)

# ---------------------------------------------------------------- chunk


def _chunk_props(f):
    @given(st.lists(small_ints, max_size=30), st.integers(1, 7))
    def check(xs, n):
        r = f(xs, n)
        assert [x for c in r for x in c] == xs
        assert all(1 <= len(c) <= n for c in r)
        assert all(len(c) == n for c in r[:-1])

    check()


CHUNK = Task(
    id="chunk",
    entry="chunk",
    spec="chunk(xs, n): split xs into consecutive lists of length n (n >= 1); the last list may be "
    "shorter. No empty lists. Example: chunk([1, 2, 3, 4], 2) == [[1, 2], [3, 4]].",
    correct="def chunk(xs, n):\n    return [xs[i:i + n] for i in range(0, len(xs), n)]\n",
    bugs={
        "drops_remainder": "def chunk(xs, n):\n    return [xs[i:i + n] for i in range(0, len(xs) - n + 1, n)]\n",
        "trailing_empty_chunk": "def chunk(xs, n):\n    return [xs[i:i + n] for i in range(0, len(xs) + 1, n)]\n",
    },
    examples=[(([1, 2, 3, 4], 2), [[1, 2], [3, 4]])],
    properties=_chunk_props,
)

# ---------------------------------------------------------------- merge sorted


def _merge_props(f):
    lists = st.lists(small_ints, max_size=15).map(sorted)

    @given(lists, lists)
    def check(a, b):
        assert f(a, b) == sorted(a + b)

    check()


MERGE_SORTED = Task(
    id="merge_sorted",
    entry="merge_sorted",
    spec="merge_sorted(a, b): merge two ascending lists into one ascending list containing every "
    "element of both (duplicates kept). Example: merge_sorted([1, 3], [2, 4]) == [1, 2, 3, 4].",
    correct=(
        "def merge_sorted(a, b):\n"
        "    i = j = 0\n"
        "    out = []\n"
        "    while i < len(a) and j < len(b):\n"
        "        if a[i] <= b[j]:\n"
        "            out.append(a[i]); i += 1\n"
        "        else:\n"
        "            out.append(b[j]); j += 1\n"
        "    out.extend(a[i:])\n"
        "    out.extend(b[j:])\n"
        "    return out\n"
    ),
    bugs={
        "drops_tail_of_first_list": (
            "def merge_sorted(a, b):\n"
            "    i = j = 0\n"
            "    out = []\n"
            "    while i < len(a) and j < len(b):\n"
            "        if a[i] <= b[j]:\n"
            "            out.append(a[i]); i += 1\n"
            "        else:\n"
            "            out.append(b[j]); j += 1\n"
            "    out.extend(b[j:])\n"
            "    return out\n"
        ),
        "removes_duplicates": "def merge_sorted(a, b):\n    return sorted(set(a + b))\n",
    },
    examples=[(([1, 3], [2, 4]), [1, 2, 3, 4])],
    properties=_merge_props,
)

# ---------------------------------------------------------------- second largest


def _second_props(f):
    @given(st.lists(small_ints, max_size=20))
    def check(xs):
        d = sorted(set(xs))
        assert f(xs) == (d[-2] if len(d) >= 2 else None)

    check()


SECOND_LARGEST = Task(
    id="second_largest",
    entry="second_largest",
    spec="second_largest(xs): the second largest distinct value in a list of ints, or None if there are "
    "fewer than two distinct values. Examples: second_largest([1, 3, 2]) == 2, second_largest([5]) is None.",
    correct=(
        "def second_largest(xs):\n"
        "    d = sorted(set(xs))\n"
        "    return d[-2] if len(d) >= 2 else None\n"
    ),
    bugs={
        "ignores_distinctness": (
            "def second_largest(xs):\n"
            "    s = sorted(xs)\n"
            "    return s[-2] if len(s) >= 2 else None\n"
        ),
        "zero_initialised": (
            "def second_largest(xs):\n"
            "    first = second = 0\n"
            "    for x in xs:\n"
            "        if x > first:\n"
            "            second, first = first, x\n"
            "        elif first > x > second:\n"
            "            second = x\n"
            "    return second if second != 0 else None\n"
        ),
    },
    examples=[(([1, 3, 2],), 2), (([5],), None)],
    properties=_second_props,
)

# ---------------------------------------------------------------- top k frequent


def _topk_props(f):
    @given(st.lists(st.sampled_from(["a", "b", "c", "d"]), max_size=20), st.integers(1, 4))
    def check(words, k):
        c = Counter(words)
        expected = [w for w, _ in sorted(c.items(), key=lambda kv: (-kv[1], kv[0]))[:k]]
        assert f(words, k) == expected

    check()


TOP_K = Task(
    id="top_k_frequent",
    entry="top_k_frequent",
    spec="top_k_frequent(words, k): the k most frequent words, most frequent first; ties are broken "
    "alphabetically. Return fewer than k words if there are fewer distinct words. "
    "Example: top_k_frequent(['a', 'b', 'a'], 1) == ['a'].",
    correct=(
        "from collections import Counter\n\n"
        "def top_k_frequent(words, k):\n"
        "    counts = Counter(words)\n"
        "    ranked = sorted(counts.items(), key=lambda kv: (-kv[1], kv[0]))\n"
        "    return [w for w, _ in ranked[:k]]\n"
    ),
    bugs={
        "no_alphabetical_tiebreak": (
            "from collections import Counter\n\n"
            "def top_k_frequent(words, k):\n"
            "    return [w for w, _ in Counter(words).most_common(k)]\n"
        ),
        "ascending_frequency": (
            "from collections import Counter\n\n"
            "def top_k_frequent(words, k):\n"
            "    counts = Counter(words)\n"
            "    ranked = sorted(counts.items(), key=lambda kv: (kv[1], kv[0]))\n"
            "    return [w for w, _ in ranked[:k]]\n"
        ),
    },
    examples=[((["a", "b", "a"], 1), ["a"])],
    properties=_topk_props,
)

TASKS = [BINARY_SEARCH, DEDUPE, ROLLING_SUM, CHUNK, MERGE_SORTED, SECOND_LARGEST, TOP_K]
