import pytest

import app as app_module


@pytest.fixture(autouse=True)
def fresh_limits():
    """כל בדיקה מתחילה עם מכסה מלאה"""
    for limit in [app_module.AI_BUDGET, *(l for group in app_module.LIMITS.values() for l in group)]:
        limit.reset()
