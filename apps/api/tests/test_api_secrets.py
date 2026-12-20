"""Weak session-signing secrets are refused in production."""

import pytest

from app.core.config import Settings
from app.security.auth import _secret

WEAK = "change-me-in-env"  # noqa: S105 - the documented placeholder


def test_weak_jwt_secret_refused_in_prod():
    with pytest.raises(RuntimeError):
        _secret(Settings(app_env="prod", jwt_secret=WEAK))
    with pytest.raises(RuntimeError):
        _secret(Settings(app_env="prod", jwt_secret="short"))  # noqa: S106 - deliberately too short
    assert len(_secret(Settings(app_env="prod", jwt_secret="x" * 40))) == 32
    assert len(_secret(Settings(app_env="dev"))) == 32
