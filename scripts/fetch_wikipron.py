"""Fetch the pinned WikiPron broad-transcription TSVs used for label lookup."""

from __future__ import annotations

import time
from pathlib import Path
from urllib.error import URLError
from urllib.request import Request, urlopen

REVISION = "d282e848a211ea31cfd730f0ced8bc8cdab9e83d"
REPOSITORY = "https://github.com/CUNY-CL/wikipron"
FILES = (
    "eng_latn_us_broad.tsv",
    "eng_latn_uk_broad.tsv",
    "gle_latn_broad.tsv",
    "pol_latn_broad.tsv",
    "spa_latn_ca_broad.tsv",
    "spa_latn_la_broad.tsv",
    "eus_latn_broad.tsv",
    "dan_latn_broad.tsv",
    "swe_latn_broad.tsv",
    "deu_latn_broad.tsv",
    "fra_latn_broad.tsv",
    "cmn_hani_standard_broad.tsv",
    "ell_grek_broad.tsv",
    "zul_latn_broad.tsv",
    "yor_latn_broad.tsv",
    "hin_deva_broad.tsv",
)


def fetch(destination: Path = Path("data/external/wikipron")) -> None:
    destination.mkdir(parents=True, exist_ok=True)
    for filename in FILES:
        target = destination / filename
        if target.is_file():
            continue
        url = f"https://raw.githubusercontent.com/CUNY-CL/wikipron/{REVISION}/data/scrape/tsv/{filename}"
        with urlopen(Request(url, method="HEAD"), timeout=30) as response:
            size = int(response.headers["Content-Length"])
        temporary = target.with_suffix(target.suffix + ".part")
        with temporary.open("wb") as output:
            for start in range(0, size, 1_000_000):
                end = min(size, start + 1_000_000) - 1
                for attempt in range(5):
                    try:
                        request = Request(url, headers={"Range": f"bytes={start}-{end}"})
                        with urlopen(request, timeout=90) as response:
                            chunk = response.read()
                        if len(chunk) != end - start + 1:
                            raise OSError(f"short WikiPron range response for {filename}")
                        output.write(chunk)
                        break
                    except (OSError, URLError):
                        if attempt == 4:
                            raise
                        time.sleep(2 ** attempt)
        temporary.replace(target)
        print(f"Fetched {filename}")


if __name__ == "__main__":
    fetch()
