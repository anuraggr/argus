from app.crawler.parser import html_parser


def test_html_parser_extraction():
    html_content = """
    <!DOCTYPE html>
    <html>
    <head>
        <title>Argus Crawl Test Page</title>
        <script>var secret = "hidden";</script>
        <style>body { background: red; }</style>
    </head>
    <body>
        <h1>Main Heading</h1>
        <p>This is visible text paragraph one.</p>
        <a href="/about">About Us</a>
        <a href="https://external.org/doc">External Doc</a>
        <a href="#invalid-hash">Hash link</a>
    </body>
    </html>
    """

    parsed = html_parser.parse(html_content, base_url="https://example.com/start")

    assert parsed.title == "Argus Crawl Test Page"
    assert "hidden" not in parsed.visible_text
    assert "Main Heading" in parsed.visible_text
    assert "This is visible text paragraph one." in parsed.visible_text

    # Links should be canonicalized and resolved
    assert "https://example.com/about" in parsed.links
    assert "https://external.org/doc" in parsed.links
    assert len(parsed.links) == 2
