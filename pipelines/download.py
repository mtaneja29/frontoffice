"""Download the raw source files and check them against the recorded hashes."""

import argparse
import csv
import hashlib
import time
import urllib.request
from datetime import UTC, datetime
from pathlib import Path

RAW_DIR = Path("data/raw")
MANIFEST = Path("data/manifest.csv")
MANIFEST_FIELDS = ["file", "url", "bytes", "sha256", "downloaded_at"]

RELEASES = "https://github.com/sportsdataverse/sportsdataverse-data/releases/download"
TRADES_URL = "https://stats.nba.com/js/data/playermovement/NBA_Player_Movement.json"

# Seasons are named by the year they end in: 2016 means 2015-16.
SEASONS = range(2016, 2027)
SEASON_FILES = {
    "nba_stats_player_game_logs": "player_game_logs_{season}.csv",
    "nba_stats_team_game_logs": "team_game_logs_{season}.csv",
    "nba_stats_schedules": "nba_schedule_{season}.csv.gz",
    "nba_stats_rosters": "rosters_{season}.csv",
    "nba_stats_game_rosters": "game_rosters_{season}.csv",
}


def source_urls() -> dict[str, str]:
    """Map each local file name to the address it comes from."""
    urls = {"NBA_Player_Movement.json": TRADES_URL}
    for release, pattern in SEASON_FILES.items():
        for season in SEASONS:
            file_name = pattern.format(season=season)
            urls[file_name] = f"{RELEASES}/{release}/{file_name}"
    return urls


def read_manifest() -> dict[str, dict[str, str]]:
    """Return the recorded entry for each file, keyed by file name."""
    if not MANIFEST.exists():
        return {}
    with MANIFEST.open(newline="", encoding="utf-8") as handle:
        return {row["file"]: row for row in csv.DictReader(handle)}


def write_manifest(entries: dict[str, dict[str, str]]) -> None:
    """Save the entries in file-name order so changes are easy to read in Git."""
    with MANIFEST.open("w", newline="", encoding="utf-8") as handle:
        writer = csv.DictWriter(handle, MANIFEST_FIELDS, lineterminator="\n")
        writer.writeheader()
        for file_name in sorted(entries):
            writer.writerow(entries[file_name])


def fetch(url: str, attempts: int = 4) -> bytes:
    """Download one file, waiting longer after each failure."""
    # NBA.com leaves requests hanging when they do not look like a browser's.
    request = urllib.request.Request(
        url, headers={"User-Agent": "Mozilla/5.0", "Referer": "https://www.nba.com/"}
    )
    for attempt in range(1, attempts + 1):
        try:
            with urllib.request.urlopen(request, timeout=60) as response:
                return response.read()
        except OSError:
            if attempt == attempts:
                raise
            time.sleep(5 * attempt)
    raise AssertionError("unreachable")


def download_all(accept_changes: bool) -> None:
    """Fetch missing files. Stop if a file no longer matches its recorded hash."""
    RAW_DIR.mkdir(parents=True, exist_ok=True)
    entries = read_manifest()
    for file_name, url in source_urls().items():
        path = RAW_DIR / file_name
        content = path.read_bytes() if path.exists() else fetch(url)
        sha256 = hashlib.sha256(content).hexdigest()
        recorded = entries.get(file_name)
        if recorded and recorded["sha256"] != sha256 and not accept_changes:
            raise SystemExit(
                f"{file_name} differs from the version in {MANIFEST}. "
                "Rerun with --accept-changes to use the new version."
            )
        if not path.exists():
            path.write_bytes(content)
            print(f"downloaded {file_name} ({len(content):,} bytes)")
        if not recorded or recorded["sha256"] != sha256:
            entries[file_name] = {
                "file": file_name,
                "url": url,
                "bytes": str(len(content)),
                "sha256": sha256,
                "downloaded_at": datetime.now(UTC).strftime("%Y-%m-%d"),
            }
            write_manifest(entries)
    print(f"{len(entries)} files match {MANIFEST}")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--accept-changes", action="store_true")
    download_all(parser.parse_args().accept_changes)
