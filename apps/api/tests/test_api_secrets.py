import pytest
from app.core.config import Settings
from app.security.auth import _secret
def test_weak_jwt_secret_refused_in_prod():
    with pytest.raises(RuntimeError):
        _secret(Settings(app_env="prod", jwt_secret="change-me-in-env"))
    with pytest.raises(RuntimeError):
        _secret(Settings(app_env="prod", jwt_secret="short"))
    assert len(_secret(Settings(app_env="prod", jwt_secret="x" * 40))) == 32
    assert len(_secret(Settings(app_env="dev"))) == 32
