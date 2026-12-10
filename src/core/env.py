"""Environment variables of the service: MEDIA2API_<NAME>, with the old FLOW2API_<NAME> still accepted."""

import os
from typing import Optional

# The first prefix that is set wins, so a deployment can move to the new names one variable at a time.
PREFIXES = ("MEDIA2API_", "FLOW2API_")


def get_env(name: str, default: Optional[str] = None) -> Optional[str]:
    """Value of MEDIA2API_<name>, else FLOW2API_<name>, else ``default`` (``name`` is given without a prefix)."""
    for prefix in PREFIXES:
        value = os.environ.get(prefix + name)
        if value is not None:
            return value
    return default
