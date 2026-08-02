from myscraper.config import FieldSpec
from myscraper.parser import extract_items, extract_links

HTML = """
<html><body>
  <div class="quote">
    <span class="text">"Hello"</span>
    <small class="author">Ada</small>
    <div class="tags">
      <a class="tag" href="/tag/a">a</a>
      <a class="tag" href="/tag/b">b</a>
    </div>
    <span><a href="/author/ada">Ada</a></span>
  </div>
  <div class="quote">
    <span class="text">"World"</span>
    <small class="author">Grace</small>
    <div class="tags"><a class="tag" href="/tag/c">c</a></div>
    <span><a href="/author/grace">Grace</a></span>
  </div>
  <li class="next"><a href="/page/2/">Next</a></li>
</body></html>
"""

FIELDS = [
    FieldSpec(name="text", selector="span.text"),
    FieldSpec(name="author", selector="small.author"),
    FieldSpec(name="tags", selector="div.tags a.tag", many=True),
    FieldSpec(
        name="author_url",
        selector="span a",
        attr="href",
        absolute_url=True,
    ),
]


def test_extract_items_with_item_selector():
    items = extract_items(
        HTML,
        page_url="https://quotes.toscrape.com/",
        item_selector="div.quote",
        fields=FIELDS,
    )
    assert len(items) == 2
    assert items[0]["text"] == '"Hello"'
    assert items[0]["author"] == "Ada"
    assert items[0]["tags"] == ["a", "b"]
    assert items[0]["author_url"] == "https://quotes.toscrape.com/author/ada"
    assert items[1]["author"] == "Grace"


def test_extract_links_resolves_relative():
    links = extract_links(
        HTML,
        "li.next a",
        page_url="https://quotes.toscrape.com/",
    )
    assert links == ["https://quotes.toscrape.com/page/2/"]


def test_page_level_extract_without_item_selector():
    items = extract_items(
        HTML,
        page_url="https://example.com/",
        item_selector=None,
        fields=[FieldSpec(name="author", selector="small.author")],
    )
    assert len(items) == 1
    assert items[0]["author"] == "Ada"
