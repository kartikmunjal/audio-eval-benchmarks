"""Fetch the CMUdict files pinned by the pronunciation-label inventory."""

from __future__ import annotations

import hashlib
import time
from pathlib import Path
from urllib.error import URLError
from urllib.request import urlopen

REVISION = "74790861f652b15e4ac49015a90074ad62a27690"
BASE_URL = f"https://raw.githubusercontent.com/cmusphinx/cmudict/{REVISION}"
FILES = {
    "cmudict.dict": "81917843c7f44ce2b094ac63873c2c7a4cf802040792c455ba3ca406891c3d22",
    "LICENSE": "bd4ce8e44170a5f9f481310ca85c51de3c4f851a65e679b40e603b143bd3542a",
}


def fetch(destination: Path = Path("data/external/cmudict")) -> None:
    destination.mkdir(parents=True, exist_ok=True)
    for filename, expected_sha256 in FILES.items():
        target = destination / filename
        if target.is_file() and hashlib.sha256(target.read_bytes()).hexdigest() == expected_sha256:
            continue
        url = f"{BASE_URL}/{filename}"
        for attempt in range(5):
            try:
                with urlopen(url, timeout=90) as response:
                    data = response.read()
                actual = hashlib.sha256(data).hexdigest()
                if actual != expected_sha256:
                    raise ValueError(f"SHA-256 mismatch for {filename}: {actual}")
                target.write_bytes(data)
                break
            except (OSError, URLError):
                if attempt == 4:
                    raise
                time.sleep(2 ** attempt)
        print(f"Verified {filename}: {expected_sha256}")


if __name__ == "__main__":
    fetch()
