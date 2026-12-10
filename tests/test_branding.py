"""The Media2API logo files are served and every page points at them."""

import asyncio
import re
from pathlib import Path

import httpx
import pytest

from src.main import app

ROOT = Path(__file__).resolve().parents[1]
STATIC = ROOT / "static"
PAGES = ["login.html", "manage.html", "test.html", "console/index.html"]
ASSETS = [
    ("media2api-icon.svg", "image/svg+xml"), ("media2api-mark.svg", "image/svg+xml"),
    ("favicon-32.png", "image/png"), ("favicon-192.png", "image/png"), ("apple-touch-icon.png", "image/png"),
]


def get(path):
    async def run():
        async with httpx.AsyncClient(transport=httpx.ASGITransport(app=app), base_url="http://localhost") as client:
            return await client.get(path)
    return asyncio.run(run())


@pytest.mark.parametrize("name,media_type", ASSETS)
def test_logo_files_are_served_without_a_session(name, media_type):
    response = get("/static/" + name)
    assert response.status_code == 200
    assert response.headers["content-type"].startswith(media_type)
    assert len(response.content) > 100


@pytest.mark.parametrize("page", PAGES)
def test_each_page_names_the_product_and_links_icons_that_exist(page):
    html = (STATIC / page).read_text(encoding="utf-8")
    title = re.search(r"<title[^>]*>(.*?)</title>", html, re.S).group(1)
    assert "Media2API" in title
    icons = re.findall(r'<link rel="(?:icon|apple-touch-icon)"[^>]*href="(/static/[^"]+)"', html)
    assert "/static/media2api-icon.svg" in icons and len(icons) == 3
    for href in icons:
        assert get(href).status_code == 200


def test_the_logo_svgs_keep_the_brand_colours_and_a_readable_name():
    for name in ("media2api-icon.svg", "media2api-mark.svg"):
        svg = (STATIC / name).read_text(encoding="utf-8")
        assert 'aria-label="Media2API"' in svg and "<title>Media2API</title>" in svg
        assert "#1C1F43" in svg and "#FF6A52" in svg
