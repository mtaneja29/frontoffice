"""Tests that a changed source file is noticed. Nothing is downloaded here."""

import hashlib

import pytest

from pipelines import download

OTHER_FILE = "rosters_2016.csv"


@pytest.fixture
def recorded(tmp_path, monkeypatch):
    """Record a version of two files, then return what the addresses serve, for a test to change."""
    served = {download.TRADES_FILE: b"old", OTHER_FILE: b"old"}
    monkeypatch.setattr(download, "RAW_DIR", tmp_path / "raw")
    monkeypatch.setattr(download, "MANIFEST", tmp_path / "manifest.csv")
    monkeypatch.setattr(download, "source_urls", lambda: {name: name for name in served})
    monkeypatch.setattr(download, "fetch", lambda url: served[url])
    download.write_manifest(
        {
            name: dict.fromkeys(download.MANIFEST_FIELDS, "")
            | {"file": name, "sha256": hashlib.sha256(b"old").hexdigest()}
            for name in served
        }
    )
    return served


def test_new_rows_in_the_trades_file_are_expected(recorded):
    before = download.MANIFEST.read_text(encoding="utf-8")
    recorded[download.TRADES_FILE] = b"old and new"
    download.download_all(accept_changes=False)
    assert (download.RAW_DIR / download.TRADES_FILE).read_bytes() == b"old and new"
    assert download.MANIFEST.read_text(encoding="utf-8") == before


def test_a_change_in_any_other_file_stops_the_download(recorded):
    recorded[OTHER_FILE] = b"changed"
    with pytest.raises(SystemExit, match=OTHER_FILE):
        download.download_all(accept_changes=False)
    assert not (download.RAW_DIR / OTHER_FILE).exists()


def test_accepted_changes_are_recorded(recorded):
    recorded[OTHER_FILE] = b"changed"
    download.download_all(accept_changes=True)
    changed = hashlib.sha256(b"changed").hexdigest()
    assert download.read_manifest()[OTHER_FILE]["sha256"] == changed
