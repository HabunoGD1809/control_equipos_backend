from sqlalchemy import text

from app.core import backup
from app.db.session import engine


def test_backup_keeps_file_writers_blocked_until_archive_is_complete(tmp_path, monkeypatch):
    archive = tmp_path / "backup.zip"
    try_writer = text("SELECT pg_try_advisory_xact_lock_shared(hashtext('control_equipos.uploads'))")

    def collect_archive():
        with engine.begin() as writer:
            assert writer.scalar(try_writer) is False
        return archive

    monkeypatch.setattr(backup, "_archive_system_backup", collect_archive)
    assert backup.create_system_backup() == archive
    with engine.begin() as writer:
        assert writer.scalar(try_writer) is True
