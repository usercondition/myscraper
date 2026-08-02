"""HTML parsing and field extraction via CSS selectors."""

from __future__ import annotations

from typing import Any

from bs4 import BeautifulSoup, Tag

from myscraper.config import FieldSpec, resolve_url


def parse_html(html: str) -> BeautifulSoup:
    return BeautifulSoup(html, "lxml")


def _extract_one(node: Tag, field: FieldSpec, page_url: str) -> Any:
    if field.attr:
        value = node.get(field.attr)
        if value is None:
            return None
        if isinstance(value, list):
            value = " ".join(value)
        text = str(value).strip()
    else:
        text = node.get_text(" ", strip=True)

    if field.absolute_url and text:
        return resolve_url(page_url, text)
    return text or None


def extract_fields(
    root: Tag | BeautifulSoup,
    fields: list[FieldSpec],
    *,
    page_url: str,
) -> dict[str, Any]:
    """Extract configured fields from a document or item subtree."""
    item: dict[str, Any] = {}
    for field in fields:
        matches = root.select(field.selector)
        if field.many:
            values = [
                value
                for match in matches
                if (value := _extract_one(match, field, page_url)) is not None
            ]
            item[field.name] = values
        else:
            item[field.name] = (
                _extract_one(matches[0], field, page_url) if matches else None
            )
    return item


def extract_items(
    html: str,
    *,
    page_url: str,
    item_selector: str | None,
    fields: list[FieldSpec],
) -> list[dict[str, Any]]:
    """
    Extract one or more records from a page.

    If item_selector is set, each matching element becomes one record.
    Otherwise the whole page yields a single record.
    """
    soup = parse_html(html)
    if item_selector:
        roots = soup.select(item_selector)
        return [
            extract_fields(root, fields, page_url=page_url) for root in roots
        ]
    return [extract_fields(soup, fields, page_url=page_url)]


def extract_links(html: str, selector: str, *, page_url: str) -> list[str]:
    """Collect absolute hrefs matching a CSS selector."""
    soup = parse_html(html)
    links: list[str] = []
    for node in soup.select(selector):
        href = node.get("href")
        if not href:
            continue
        if isinstance(href, list):
            href = href[0] if href else ""
        href = str(href).strip()
        if href:
            links.append(resolve_url(page_url, href))
    return links
