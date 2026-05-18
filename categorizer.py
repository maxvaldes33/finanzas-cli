from typing import Dict, List
import yaml
from pathlib import Path

CONFIG_PATH = Path(__file__).parent / "config.yaml"
_config_cache = None


def _load_config() -> dict:
    global _config_cache
    if _config_cache is None:
        with open(CONFIG_PATH) as f:
            _config_cache = yaml.safe_load(f)
    return _config_cache


def get_categories() -> Dict[str, dict]:
    return _load_config().get("categories", {})


def categorize(description: str, overrides: Dict[str, str] = None) -> str:
    """Classify a transaction description. Checks overrides first, then keyword rules."""
    desc_lower = description.lower()

    if overrides:
        for pattern, cat in overrides.items():
            if pattern in desc_lower:
                return cat

    categories = get_categories()
    for cat_name, cat_data in categories.items():
        if cat_name == "Otros":
            continue
        for kw in cat_data.get("keywords", []):
            if kw.lower() in desc_lower:
                return cat_name

    return "Otros"


def categorize_batch(descriptions: List[str], overrides: Dict[str, str] = None) -> List[str]:
    return [categorize(d, overrides) for d in descriptions]


def get_category_meta(name: str) -> dict:
    cats = get_categories()
    return cats.get(name, {"icon": "📦", "color": "white"})


def reload_config() -> None:
    global _config_cache
    _config_cache = None
