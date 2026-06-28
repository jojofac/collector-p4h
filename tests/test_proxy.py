from eparse.proxy import is_rotating_template, proxy_with_ssid


def test_proxy_with_ssid_substitutes():
    url = proxy_with_ssid(
        "socks5://user-country-GB-ssid-{ssid}-sst-120:pass@host:17521",
        ssid="abc123",
    )
    assert "abc123" in url
    assert "{ssid}" not in url


def test_proxy_with_ssid_generates_random():
    template = "socks5://user-ssid-{ssid}@host:1"
    a = proxy_with_ssid(template)
    b = proxy_with_ssid(template)
    assert a != b


def test_is_rotating_template():
    assert is_rotating_template("socks5://x-ssid-{ssid}@h")
    assert not is_rotating_template("socks5://static@h")
