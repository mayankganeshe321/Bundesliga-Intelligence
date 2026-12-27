from app import db


def test_database_url_prefers_environment(monkeypatch):
    monkeypatch.setenv("DATABASE_URL", "postgresql://env-host/db")
    monkeypatch.setattr(db.st, "secrets", {"DATABASE_URL": "postgresql://secret-host/db"})

    assert db._database_url() == "postgresql://env-host/db"


def test_database_url_reads_streamlit_secrets_when_environment_is_missing(monkeypatch):
    monkeypatch.delenv("DATABASE_URL", raising=False)
    monkeypatch.setattr(db.st, "secrets", {"DATABASE_URL": "postgresql://secret-host/db"})

    assert db._database_url() == "postgresql://secret-host/db"


def test_database_url_is_missing_when_no_secrets_file_exists(monkeypatch):
    class MissingSecrets:
        def get(self, key):
            raise FileNotFoundError("No secrets configured")

    monkeypatch.delenv("DATABASE_URL", raising=False)
    monkeypatch.setattr(db.st, "secrets", MissingSecrets())

    assert db._database_url() is None
