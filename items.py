import os
import zlib
import json

from bundle import XML_DIR, CACHE_DIR

# --------------------------------------------------
# Optional pyamf import (MATCHES server.py behavior)
# --------------------------------------------------
try:
    import pyamf
    from pyamf.amf3 import Decoder, TYPE_OBJECT
    PYAMF_AVAILABLE = True
except ImportError:
    PYAMF_AVAILABLE = False
    pyamf = None
    Decoder = None
    TYPE_OBJECT = None

# --------------------------------------------------
# Paths
# --------------------------------------------------
ITEMS_AMF = os.path.join(XML_DIR, "gz/v855038/items_opt.amf")
CACHE_ITEMS_JSON = os.path.join(CACHE_DIR, "gz_v855038_items_opt.json")

_cached_items: dict = None

# --------------------------------------------------
# Internal helpers
# --------------------------------------------------
def _cache_items() -> None:
    if not PYAMF_AVAILABLE:
        raise RuntimeError(
            "pyamf is required to generate the items cache, "
            "but it is not installed."
        )

    # Read .amf file
    obj: bytes = open(ITEMS_AMF, "rb").read()

    # Decompress
    obj_decomp: bytes = zlib.decompress(obj)

    # Assert that it's an AMF object
    assert obj_decomp[:1] == TYPE_OBJECT

    # Decode object
    dec: Decoder = pyamf.get_decoder(pyamf.AMF3, obj_decomp)
    arr: dict = dec.readElement()

    # Save to cache as JSON
    if not os.path.exists(CACHE_DIR):
        os.makedirs(CACHE_DIR)

    json.dump(arr, open(CACHE_ITEMS_JSON, "w"))

# --------------------------------------------------
# Public API
# --------------------------------------------------
def load_items() -> None:
    global _cached_items

    # If cache doesn't exist, try to create it
    if not os.path.exists(CACHE_ITEMS_JSON):
        if not PYAMF_AVAILABLE:
            print(" [!] Items cache missing and pyamf unavailable — skipping item load")
            _cached_items = None
            return

        print(" * No items cache found. Caching items...")
        _cache_items()

    # Load cache
    print(" * Loading items cache...")
    _cached_items = json.load(open(CACHE_ITEMS_JSON, "r"))

def get_items() -> list:
    if _cached_items is None:
        return []
    return _cached_items["settings"]["items"]["item"]

def get_item_by_id(id: int) -> dict:
    raise NotImplementedError

def get_item_by_name(name: str) -> dict:
    for item in get_items():
        if item.get("name") == name:
            return item
    return None

def get_item_by_code(code: str) -> dict:
    for item in get_items():
        if item.get("code") == code:
            return item
    return None

