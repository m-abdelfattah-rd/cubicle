"""Global budget coordination for parallel class B jobs.

The daily budget lives in one file (public/usage.json) which parallel matrix jobs cannot
share safely. So the plan job computes the remaining budget ONCE and gives every element
job a fixed slice; each job enforces its own slice locally (element_draft.SliceBudget) and
reports actual usage as an artifact; the merge job re-aggregates artifacts into usage.json.
Safety invariant: n_elements * slice <= remaining, so parallel execution can never exceed
the daily cap even if every job spends its whole slice.
"""
import os
import sys

ROOT = os.path.abspath(os.path.join(os.path.dirname(os.path.abspath(__file__)), ".."))
sys.path.insert(0, ROOT + "/exp")

PER_ELEMENT_CAP = 2  # 1 draft + 1 regeneration


def remaining_calls(path=None, now=None):
    import usage_lib
    u = usage_lib._load(path or usage_lib.PATH)
    g = usage_lib._fresh(u, usage_lib.today(now))
    return max(0, usage_lib.CAP - g.get("calls_today", 0))


def allocate(remaining, n_elements, per_element_cap=PER_ELEMENT_CAP):
    """Per-element slice. Sum of all slices never exceeds remaining."""
    if n_elements <= 0 or remaining <= 0:
        return 0
    return min(per_element_cap, remaining // n_elements)


if __name__ == "__main__":
    import elements_registry
    n = len(elements_registry.ids("B"))
    rem = remaining_calls()
    slice_n = allocate(rem, n)
    print("remaining=%d elements=%d slice=%d worst_case=%d" % (rem, n, slice_n, slice_n * n))


def slice_for_ref(ref_name, remaining, n_elements, per_element_cap=PER_ELEMENT_CAP, budget_ref="main"):
    """Fail closed across refs: usage.json lives per-branch, so a reservation on one ref is
    invisible to planners on another. Model calls under reservation are allowed only on the
    budget-owning ref; everywhere else the slice is 0 (no calls)."""
    if ref_name != budget_ref:
        return 0
    return allocate(remaining, n_elements, per_element_cap)
