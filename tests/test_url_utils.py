from app.utils.url import canonicalize_url, get_domain


def test_canonicalize_url_basic():
    url = "HTTP://EXAMPLE.COM:80/about/us/?b=2&a=1#section1"
    expected = "http://example.com/about/us?a=1&b=2"
    assert canonicalize_url(url) == expected


def test_canonicalize_url_relative_resolution():
    base = "https://news.ycombinator.com/item?id=100"
    relative = "/news?p=2"
    expected = "https://news.ycombinator.com/news?p=2"
    assert canonicalize_url(relative, base_url=base) == expected


def test_canonicalize_url_default_ports():
    assert canonicalize_url("https://example.com:443/test") == "https://example.com/test"
    assert canonicalize_url("http://example.com:80/test") == "http://example.com/test"


def test_get_domain():
    assert get_domain("https://sub.example.com:8080/path?q=1") == "https://sub.example.com:8080"
