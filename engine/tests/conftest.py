"""`--shard k/n` runs every n-th test from the k-th on, so that n jobs share the suite (D483)."""

import os

# Before anything loads numpy: the processes of `-n auto` share the cores, and matrix routines that each start a
# thread per core then wait for each other. Four runs of one example at once took minutes instead of 4 s (D492).
os.environ.setdefault("OPENBLAS_NUM_THREADS", "1")

import pytest  # noqa: E402

pytest_plugins = ["campaign_plugin"]


def pytest_addoption(parser):
    parser.addoption("--shard", default="1/1", help="k/n: run part k of n")


def pytest_collection_modifyitems(config, items):
    k, n = map(int, config.getoption("--shard").split("/"))
    if not 1 <= k <= n:
        raise pytest.UsageError(f"--shard {k}/{n}: the part must lie between 1 and {n}")
    config.hook.pytest_deselected(items=[item for i, item in enumerate(items) if i % n != k - 1])
    items[:] = items[k - 1 :: n]
