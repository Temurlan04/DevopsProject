import re
import secrets


def slugify(text: str, add_suffix: bool = False) -> str:
    slug = re.sub(r"[^a-zA-Z0-9]+", "-", text.lower()).strip("-")
    slug = slug[:240] or "event"
    if add_suffix:
        slug = f"{slug}-{secrets.token_hex(3)}"
    return slug
