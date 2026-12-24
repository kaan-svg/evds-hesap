import pytest


@pytest.fixture(autouse=True)
def isolated_env(tmp_path, monkeypatch):
    """Testler gerçek .env dosyasını ya da ortamdaki gerçek anahtarı görmesin."""
    monkeypatch.chdir(tmp_path)
    monkeypatch.delenv("EVDS_API_KEY", raising=False)
