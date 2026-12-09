"""Make browser tests behave the same alone as in the full suite.

Importing ``src.services.browser_captcha`` (which the application does) sets
PLAYWRIGHT_BROWSERS_PATH=0, i.e. "use the browsers bundled inside the playwright package". In the full
suite that import happens before the first browser test, so they find Chromium; run on its own, a
browser test used Playwright's default cache, found no Chromium and was skipped or failed. Setting
the same value up front removes the difference.
"""

import os

os.environ.setdefault("PLAYWRIGHT_BROWSERS_PATH", "0")

import pytest


@pytest.fixture
def before_flow_retirement(monkeypatch):
    """The registry's clock pinned to 2026-12-04, the day before Flow retired Veo 3.1 Fast/Quality and Omni 1.1.

    Those families stay in MODEL_CONFIG with their ``retires_on`` date, and the code that resolves, lists and
    validates them is still worth covering; without this pin such a test goes red the moment the date passes.
    A test of what the retirement does passes an explicit ``today`` instead.
    """
    from datetime import date

    from src.api import routes
    from src.core import model_resolver

    real = model_resolver.is_model_retired

    def pinned(config, today=None):
        return real(config, today or date(2026, 12, 4))

    monkeypatch.setattr(model_resolver, "is_model_retired", pinned)
    monkeypatch.setattr(routes, "is_model_retired", pinned)
