"""
Scrape S17 champion shop icons from Community Dragon (Riot public CDN mirror).

Reads champion names from s17_meta.json and downloads each champion's TFT
square shop icon into hero_assets/raw_icons/<name>.png.
"""

import json
import os
import re
import time
import unicodedata
from pathlib import Path

import requests

ROOT = Path(__file__).parent
META_PATH = ROOT / "s17_meta.json"
OUT_DIR = ROOT / "hero_assets" / "raw_icons"

CDRAGON_TFT_JSON = "https://raw.communitydragon.org/latest/cdragon/tft/en_us.json"
CDRAGON_GAME_BASE = "https://raw.communitydragon.org/latest/game/"

HEADERS = {
    "User-Agent": "Mozilla/5.0 (TFT_AI asset fetcher; educational use)"
}

REQUEST_DELAY = 0.4  # seconds between downloads to be polite

# Aliases: meta name -> actual name used in Community Dragon data
NAME_ALIASES = {
    "nunu": "nunuwillump",
}


def normalize(name: str) -> str:
    """Normalize a champion display name for matching and filenames."""
    s = unicodedata.normalize("NFKD", name)
    s = s.encode("ascii", "ignore").decode("ascii")
    s = s.lower()
    s = re.sub(r"[^a-z0-9]+", "", s)
    return s


def file_slug(name: str) -> str:
    """Filesystem-safe slug: lowercase, spaces -> underscores, apostrophes removed."""
    s = unicodedata.normalize("NFKD", name)
    s = s.encode("ascii", "ignore").decode("ascii")
    s = s.lower()
    s = re.sub(r"[^a-z0-9]+", "_", s).strip("_")
    return s


def icon_path_to_url(icon_path: str) -> str:
    """Convert a Community Dragon asset path to a fetchable URL."""
    p = icon_path.lower().replace("\\", "/")
    if p.endswith(".dds") or p.endswith(".tex"):
        p = p.rsplit(".", 1)[0] + ".png"
    if p.startswith("assets/"):
        p = "assets/" + p[len("assets/"):]
    return CDRAGON_GAME_BASE + p


def build_set17_lookup(tft_data: dict) -> dict:
    """Return {normalized_name: squareIcon path} for set 17 champions."""
    lookup: dict[str, str] = {}
    sets = tft_data.get("sets", {})
    set17 = sets.get("17") or {}
    champions = set17.get("champions", [])
    for c in champions:
        name = c.get("name")
        icon = c.get("squareIcon")
        if not name or not icon:
            continue
        lookup[normalize(name)] = icon

    if not lookup:
        for c in tft_data.get("setData", []):
            if c.get("number") != 17:
                continue
            for champ in c.get("champions", []):
                name = champ.get("name")
                icon = champ.get("squareIcon")
                if name and icon:
                    lookup[normalize(name)] = icon
    return lookup


def download(url: str, dest: Path) -> bool:
    try:
        r = requests.get(url, headers=HEADERS, timeout=15)
        if r.status_code != 200 or not r.content:
            print(f"    HTTP {r.status_code} for {url}")
            return False
        dest.write_bytes(r.content)
        return True
    except requests.RequestException as e:
        print(f"    request error: {e}")
        return False


def main() -> None:
    with open(META_PATH, "r", encoding="utf-8") as f:
        meta = json.load(f)
    champions = meta["champions"]
    print(f"Loaded {len(champions)} champions from s17_meta.json")

    OUT_DIR.mkdir(parents=True, exist_ok=True)

    print(f"Fetching Community Dragon TFT catalog...")
    try:
        r = requests.get(CDRAGON_TFT_JSON, headers=HEADERS, timeout=30)
        r.raise_for_status()
        tft_data = r.json()
    except Exception as e:
        print(f"Failed to fetch cdragon catalog: {e}")
        return

    lookup = build_set17_lookup(tft_data)
    print(f"Built set-17 lookup with {len(lookup)} entries")

    ok, missing, failed = 0, [], []
    for champ in champions:
        name = champ["name"]
        key = normalize(name)
        slug = file_slug(name)
        out_file = OUT_DIR / f"{slug}.png"

        if out_file.exists() and out_file.stat().st_size > 0:
            print(f"[skip] {name} already downloaded")
            ok += 1
            continue

        icon_path = lookup.get(key) or lookup.get(NAME_ALIASES.get(key, ""))
        if not icon_path:
            print(f"[miss] {name}: no icon path in cdragon set-17 data")
            missing.append(name)
            continue

        url = icon_path_to_url(icon_path)
        print(f"[get ] {name} -> {out_file.name}")
        if download(url, out_file):
            ok += 1
        else:
            failed.append(name)

        time.sleep(REQUEST_DELAY)

    print("\n" + "=" * 40)
    print(f"Success : {ok}/{len(champions)}")
    if missing:
        print(f"Missing ({len(missing)}): {', '.join(missing)}")
    if failed:
        print(f"Failed  ({len(failed)}): {', '.join(failed)}")
    print(f"Saved to: {OUT_DIR}")


if __name__ == "__main__":
    main()
