from app.core.config import settings


# Лицензия выключена
def test_license_disabled_by_default() -> None:
    assert settings.license_enabled is False


# Поля лицензии существуют
def test_license_fields_present() -> None:
    assert hasattr(settings, "license_server_url")
    assert hasattr(settings, "license_key")
    assert hasattr(settings, "license_public_key")
    assert isinstance(settings.license_refresh_interval, int)
