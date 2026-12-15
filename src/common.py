import os
from pathlib import Path

import yaml

ROOT = Path(__file__).resolve().parents[1]
DATA = ROOT / "data"
# SHELF_DEMO=1 switches every script to the synthetic sandbox, so demo data
# can never mix with real results.
_OUT = DATA / "demo" if os.environ.get("SHELF_DEMO") == "1" else DATA
RAW = _OUT / "raw"
PROCESSED = _OUT / "processed"


def load_config() -> dict:
    return yaml.safe_load((ROOT / "config.yaml").read_text())


def load_brands() -> dict:
    return yaml.safe_load((DATA / "brands.yaml").read_text())


def load_sources() -> dict:
    """domain -> (source_type, owner)"""
    raw = yaml.safe_load((DATA / "sources.yaml").read_text())
    return {d: (t, owner) for t, m in raw.items() for d, owner in m.items()}
