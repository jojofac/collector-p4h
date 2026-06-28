import json
import re
import unicodedata


def slugify_part(value: str) -> str:
    if not value:
        return ""
    value = value.strip().lower()
    value = unicodedata.normalize("NFKD", value).encode("ascii", "ignore").decode("ascii")
    value = re.sub(r"[^a-z0-9]+", "-", value)
    return value.strip("-")


def seller_profile_url_from_raw(raw_json: str) -> str:
    return seller_profile_url(json.loads(raw_json))


def seller_profile_url(user: dict) -> str:
    user_id = user["id"]
    general = user.get("generalInformations") or {}
    company = (
        general.get("companyName")
        or general.get("charityName")
        or general.get("profileName")
        or ""
    )
    if company:
        prefix = slugify_part(company)
    else:
        parts = [
            slugify_part(general.get("firstName") or ""),
            slugify_part(general.get("lastName") or ""),
        ]
        prefix = "-".join(part for part in parts if part) or "user"
    return f"https://www.pets4homes.co.uk/user/{prefix}-{user_id}/"
