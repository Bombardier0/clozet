"""Garment tags.

Tags are grouped, e.g. ``{"colour": ["navy"], "season": ["autumn", "winter"]}``.
The Describe step of the ingest workflow fills them in on upload (mocked for
now, a vision LLM later) and the owner can change them in the garment dialog.
The closet filters by them.
"""

import colorsys


# The groups, in the order the app shows them.
TAG_GROUPS = ["colour", "season", "material", "occasion", "style", "other"]
SEASONS = ["spring", "summer", "autumn", "winter"]

MAX_TAGS_PER_GROUP = 12
MAX_TAG_LENGTH = 30


def clean_tags(tags: dict[str, list[str]]) -> dict[str, list[str]]:
    """Lower-case, trim and dedupe tags; reject unknown groups."""
    out: dict[str, list[str]] = {}
    for group, values in tags.items():
        if group not in TAG_GROUPS:
            raise ValueError(f"tag group must be one of {', '.join(TAG_GROUPS)}")
        seen: list[str] = []
        for value in values:
            v = " ".join(str(value).lower().split())
            if not v:
                continue
            if len(v) > MAX_TAG_LENGTH:
                raise ValueError(f"tags can be at most {MAX_TAG_LENGTH} characters")
            if v not in seen:
                seen.append(v)
        if len(seen) > MAX_TAGS_PER_GROUP:
            raise ValueError(f"at most {MAX_TAGS_PER_GROUP} tags per group")
        out[group] = seen
    return out


def merge_tags(current: dict[str, list[str]], update: dict[str, list[str]]) -> dict[str, list[str]]:
    """Replace the groups in ``update``; drop groups left empty."""
    merged = {**(current or {}), **update}
    return {g: merged[g] for g in TAG_GROUPS if merged.get(g)}


def seasons_for_colour(r: int, g: int, b: int) -> list[str]:
    """A rough guess the mock uses until the real model reads fabric and cut.

    Light or bright colours lean spring/summer, dark or muted ones
    autumn/winter, and mid tones go with anything.
    """
    _, lightness, saturation = colorsys.rgb_to_hls(r / 255, g / 255, b / 255)
    if lightness > 0.65 or (saturation > 0.55 and lightness > 0.45):
        return ["spring", "summer"]
    if lightness < 0.35:
        return ["autumn", "winter"]
    return list(SEASONS)


_CATEGORY_WORDS = {
    "outerwear": ["jacket", "coat", "blazer", "hoodie", "parka", "cardigan", "puffer", "vest"],
    "dress": ["dress", "gown", "jumpsuit", "romper"],
    "bottom": ["jean", "pant", "trouser", "skirt", "shorts", "legging", "chino", "jogger"],
    "shoes": ["shoe", "sneaker", "trainer", "boot", "heel", "sandal", "loafer"],
    "accessory": ["hat", "cap", "beanie", "scarf", "bag", "necklace", "glasses"],
    "top": ["shirt", "tee", "top", "blouse", "sweater", "jumper", "polo", "tank"],
}


def category_from_name(filename: str | None) -> str | None:
    """Category from words in a file name, e.g. "blue_jeans.jpg" -> "bottom"."""
    stem = (filename or "").lower()
    for category, words in _CATEGORY_WORDS.items():
        if any(w in stem for w in words):
            return category
    return None
