from __future__ import annotations

import re
from pathlib import Path
from urllib.parse import urlparse


_ALLOWED_HOSTS = {"drive.google.com", "docs.google.com"}
_FILE_ID = re.compile(r"^[A-Za-z0-9_-]{10,200}$")


def validate_drive_link(url: str) -> str:
    """Accept public Google Drive file-sharing URLs only; reject arbitrary URLs."""
    parsed = urlparse(url.strip())
    if parsed.scheme != "https" or parsed.hostname not in _ALLOWED_HOSTS:
        raise ValueError("Use an HTTPS Google Drive sharing link.")
    if parsed.hostname == "drive.google.com":
        match = re.search(r"/file/d/([A-Za-z0-9_-]+)", parsed.path)
        if not match:
            match = re.search(r"(?:^|&)id=([A-Za-z0-9_-]+)", parsed.query)
    else:
        match = re.search(r"/document/d/([A-Za-z0-9_-]+)", parsed.path)
    if not match or not _FILE_ID.fullmatch(match.group(1)):
        raise ValueError("This does not look like a supported Google Drive file link.")
    return f"https://drive.google.com/uc?id={match.group(1)}"


def download_public_drive_video(url: str, destination: Path, max_bytes: int) -> dict:
    """Download a public, link-shared Drive file. No login, private links or bypasses."""
    normalized = validate_drive_link(url)
    try:
        import gdown
    except ImportError as exc:
        raise RuntimeError("Google Drive link support is not installed. Install requirements-drive.txt.") from exc

    downloaded = gdown.download(normalized, str(destination), quiet=True, fuzzy=True)
    if not downloaded or not destination.exists():
        raise RuntimeError(
            "Google Drive could not provide this file. Set General access to 'Anyone with the link' as Viewer."
        )
    size = destination.stat().st_size
    if size <= 0:
        destination.unlink(missing_ok=True)
        raise RuntimeError("The Google Drive file was empty.")
    if size > max_bytes:
        destination.unlink(missing_ok=True)
        raise ValueError(f"Google Drive video exceeds the configured {max_bytes // (1024 * 1024)} MB limit.")
    return {"provider": "google_drive", "file_size_bytes": size, "source_url": normalized}
