"""baozimh.org HTML/API 解析器"""

import json
import logging
import re
from typing import Any, List
from urllib.parse import urljoin

from bs4 import BeautifulSoup, Tag

from models.comic_detail import ChapterItem, ComicDetail
from models.comic_item import ComicItem
from libs.baozimh.chapter_decoder import decode_chapter_images

logger: logging.Logger = logging.getLogger(__name__)


class BaozimhParser:
    """包子漫画页面与 API 解析器"""

    BASE_URL: str = "https://baozimh.org"
    IMAGE_HOST_DEFAULT: str = "https://t40-1-4.g-mh.online"
    IMAGE_HOST_LINE2: str = "https://f40-1-4.g-mh.online"

    def parse_search(self, html: str, keyword: str) -> List[ComicItem]:
        soup: BeautifulSoup = BeautifulSoup(html, "html.parser")
        items: List[ComicItem] = []
        seen: set[str] = set()

        for link in soup.select(".cardlist a[href^='/manga/']"):
            href: str = str(link.get("href", "")).split("?", 1)[0]
            match: re.Match[str] | None = re.match(r"/manga/([^/]+)/?$", href)
            if not match:
                continue
            comic_id: str = match.group(1)
            if comic_id in seen:
                continue

            title: str = self._text(link.select_one("h3.cardtitle"))
            if not title:
                img_alt = link.select_one("img")
                title = str(img_alt.get("alt", "")).strip() if img_alt else ""
            if not title:
                continue

            img: Tag | None = link.select_one("img")
            cover_url: str = ""
            if img:
                cover_url = urljoin(self.BASE_URL, str(img.get("src", "")).strip())

            items.append(ComicItem(
                comic_id=comic_id,
                title=title,
                cover_url=cover_url,
                latest_chapter="",
                source="baozimh",
            ))
            seen.add(comic_id)

        logger.info(f"搜索[{keyword}]获得{len(items)}条结果")
        return items

    def parse_detail(self, html: str, comic_id: str, api_data: dict | None = None) -> ComicDetail:
        soup: BeautifulSoup = BeautifulSoup(html, "html.parser")
        ld: dict = self._extract_json_ld(soup, "ComicSeries")
        data: dict = api_data or {}

        title: str = str(data.get("title") or ld.get("name") or "").strip()
        author: str = self._extract_author(ld.get("author"))
        cover_url: str = str(data.get("cover") or ld.get("image") or "").strip()
        description: str = str(data.get("desc") or ld.get("description") or "").strip()
        status: str = str(ld.get("creativeWorkStatus") or data.get("status") or "").strip()
        tags: List[str] = self._extract_tags(ld.get("genre"))
        mid: str = str(data.get("id") or self.extract_mid(html) or "").strip()
        chapters: List[ChapterItem] = self.parse_chapters(data, comic_id, mid)

        return ComicDetail(
            comic_id=comic_id,
            title=title,
            author=author,
            cover_url=cover_url,
            description=description,
            tags=tags,
            status=status,
            chapters=chapters,
            source="baozimh",
        )

    def extract_mid(self, html: str) -> str:
        soup: BeautifulSoup = BeautifulSoup(html, "html.parser")
        for selector in (
            "#mangachapters[data-mid]",
            "#allchapters[data-mid]",
            "#firstchap[data-mid]",
            "#chaplistlast[data-mid]",
            "[data-mid]",
        ):
            config: Tag | None = soup.select_one(selector)
            if config:
                mid: str = str(config.get("data-mid", "")).strip()
                if mid:
                    return mid
        match: re.Match[str] | None = re.search(r'data-mid=["\'](\d+)["\']', html)
        return match.group(1) if match else ""

    def parse_chapters(self, api_data: dict, comic_id: str, mid: str) -> List[ChapterItem]:
        chapters: List[ChapterItem] = []
        raw_chapters = api_data.get("chapters", []) if isinstance(api_data, dict) else []
        if not isinstance(raw_chapters, list):
            return chapters

        for item in reversed(raw_chapters):
            if not isinstance(item, dict):
                continue
            chapter_api_id: str = str(item.get("id", "")).strip()
            attrs: dict = item.get("attributes") or {}
            if not chapter_api_id or not isinstance(attrs, dict):
                continue
            title: str = str(attrs.get("title", "")).strip()
            slug: str = str(attrs.get("slug", "")).strip()
            if not title or not slug:
                continue
            chapters.append(ChapterItem(
                chapter_id=f"{mid}/{chapter_api_id}",
                title=title,
                url=f"{self.BASE_URL}/manga/{comic_id}/{slug}",
            ))

        logger.info(f"漫画[{comic_id}]提取到{len(chapters)}个章节")
        return chapters

    def parse_chapter_images(self, data: dict, comic_title: str = "", chapter_title: str = "") -> List[str]:
        info: dict = data.get("info", {}) if isinstance(data, dict) else {}
        image_info: Any = info.get("images", {})
        line: int = 0
        raw_images: Any = []

        if isinstance(image_info, dict):
            line = int(image_info.get("line") or 0)
            raw_images = image_info.get("images", [])
        elif isinstance(image_info, list):
            raw_images = image_info

        if isinstance(raw_images, str):
            raw_images = decode_chapter_images(raw_images)
        if not isinstance(raw_images, list):
            raw_images = []

        host: str = self.IMAGE_HOST_LINE2 if line == 2 else self.IMAGE_HOST_DEFAULT
        images: List[str] = []
        for item in sorted(raw_images, key=lambda x: int(x.get("order", 0)) if isinstance(x, dict) else 0):
            if not isinstance(item, dict):
                continue
            path: str = str(item.get("url", "")).strip()
            if not path:
                continue
            url: str = path if path.startswith("http") else host + path
            if url not in images:
                images.append(url)

        prefix = f"[{comic_title}] [{chapter_title}] " if comic_title else ""
        logger.info(f"{prefix}从网络提取到{len(images)}张漫画图片")
        return images

    def _extract_json_ld(self, soup: BeautifulSoup, schema_type: str) -> dict:
        for script in soup.select("script[type='application/ld+json']"):
            try:
                data = json.loads(script.get_text(strip=True))
            except json.JSONDecodeError:
                continue
            if isinstance(data, dict) and data.get("@type") == schema_type:
                return data
        return {}

    def _extract_author(self, author_data: Any) -> str:
        if isinstance(author_data, list):
            names: List[str] = []
            for item in author_data:
                if isinstance(item, dict) and item.get("name"):
                    names.append(str(item["name"]).strip())
            return ", ".join(name for name in names if name)
        if isinstance(author_data, dict):
            return str(author_data.get("name", "")).strip()
        return str(author_data or "").strip()

    def _extract_tags(self, genre: Any) -> List[str]:
        if isinstance(genre, list):
            return [str(item).strip() for item in genre if str(item).strip()]
        if isinstance(genre, str) and genre.strip():
            return [genre.strip()]
        return []

    def _text(self, tag: Tag | None) -> str:
        if not tag:
            return ""
        return re.sub(r"\s+", " ", tag.get_text(" ", strip=True)).strip()

