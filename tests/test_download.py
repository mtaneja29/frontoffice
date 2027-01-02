"""Tests that a changed source file is noticed. Nothing is downloaded here."""

import hashlib

import pytest

from pipelines import download

OTHER_FILE = "rosters_2016.csv"
CURRENT_FILE = f"rosters_{download.CURRENT_SEASON}.csv"


@pytest.fixture
def recorded(tmp_path, monkeypatch):
    """Record a version of three files, and return what is served for a test to change."""
    served = {download.TRADES_FILE: b"old", OTHER_FILE: b"old", CURRENT_FILE: b"old"}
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


@pytest.mark.parametrize("file_name", [download.TRADES_FILE, CURRENT_FILE])
def test_new_rows_in_a_growing_file_are_expected(recorded, file_name):
    before = download.MANIFEST.read_text(encoding="utf-8")
    recorded[file_name] = b"old and new"
    download.download_all()
    assert (download.RAW_DIR / file_name).read_bytes() == b"old and new"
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


def test_refresh_replaces_growing_files_and_keeps_finished_seasons(recorded):
    download.download_all()
    recorded.update(dict.fromkeys(recorded, b"old and new"))
    download.download_all()
    assert (download.RAW_DIR / CURRENT_FILE).read_bytes() == b"old"

    download.download_all(refresh=True)
    saved = {name: (download.RAW_DIR / name).read_bytes() for name in recorded}
    assert saved == {
        download.TRADES_FILE: b"old and new",
        CURRENT_FILE: b"old and new",
        OTHER_FILE: b"old",
    }
    newest = hashlib.sha256(b"old and new").hexdigest()
    assert download.read_manifest()[CURRENT_FILE]["sha256"] == newest


def test_refresh_still_stops_when_a_finished_season_changed(recorded):
    recorded[OTHER_FILE] = b"changed"
    with pytest.raises(SystemExit, match=OTHER_FILE):
        download.download_all(refresh=True)
