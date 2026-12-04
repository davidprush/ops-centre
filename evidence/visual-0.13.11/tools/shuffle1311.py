"""pytest plugin (work-folder only, not shipped): shuffle the collected tests with OPS_SHUFFLE_SEED, so an
order-dependent test shows up. Usage: PYTHONPATH=<dir> pytest -p shuffle1311 ..."""
import os
import random


def pytest_collection_modifyitems(session, config, items):
    seed = os.environ.get("OPS_SHUFFLE_SEED")
    if seed:
        random.Random(int(seed)).shuffle(items)


def pytest_report_header(config):
    return f"shuffle1311 seed={os.environ.get('OPS_SHUFFLE_SEED') or 'off'}"
