"""Shared route dependencies.

Authentication is skipped for now (local use only). Protected routes already
depend on `current_user`, so adding auth later means changing only this function.
"""


def current_user() -> None:
    """Placeholder: returns no user. Replace with real auth (e.g. a bearer token check)."""
    return None
