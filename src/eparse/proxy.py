import re
import secrets

SSID_TOKEN = "{ssid}"


def proxy_with_ssid(template: str, ssid: str | None = None) -> str:
    """Build a proxy URL, substituting a unique ssid for IP rotation."""
    if SSID_TOKEN not in template:
        return template
    token = ssid or secrets.token_hex(6)
    return template.replace(SSID_TOKEN, token)


def is_rotating_template(template: str) -> bool:
    return SSID_TOKEN in template
