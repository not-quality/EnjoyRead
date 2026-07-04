"""patternrecognition.cn HTML 解析器"""

import logging
import re
from typing import List
from urllib.parse import urljoin

from bs4 import BeautifulSoup, Tag

from models.comic_detail import ChapterItem, ComicDetail
from models.comic_item import ComicItem

logger: logging.Logger = logging.getLogger(__name__)


class PatternRecognitionParser:
    """patternrecognition.cn 页面 HTML 解析器"""

    BASE_URL: str = "https://www.patternrecognition.cn"

    def parse_search(self, html: str, keyword: str) -> List[ComicItem]:
        """解析搜索页 HTML，提取漫画条目列表"""
        soup: BeautifulSoup = BeautifulSoup(html, "html.parser")
        items: List[ComicItem] = []
        seen: set[str] = set()

        for card in soup.select("section.box .mh-list .mh-item"):
            link: Tag | None = card.select_one("a[href^='/book/']")
            if not link:
                continue

            href: str = str(link.get("href", ""))
            match: re.Match[str] | None = re.search(r"/book/(\d+)/", href)
            if not match:
                continue

            comic_id: str = match.group(1)
            if comic_id in seen:
                continue

            title_link: Tag | None = card.select_one(".title a[href^='/book/']")
            title: str = ""
            if title_link:
                title = title_link.get_text(strip=True) or str(title_link.get("title", "")).strip()
            if not title:
                title = str(link.get("title", "")).strip()
            if not title:
                continue

            cover_url: str = self._extract_style_image(card)
            latest_chapter: str = self._extract_search_latest(card)
            items.append(ComicItem(
                comic_id=comic_id,
                title=title,
                cover_url=cover_url,
                latest_chapter=latest_chapter,
                source="patternrecognition",
            ))
            seen.add(comic_id)

        logger.info(f"搜索[{keyword}]获得{len(items)}条结果")
        return items

    def parse_detail(self, html: str, comic_id: str) -> ComicDetail:
        """解析漫画详情页 HTML，提取漫画信息和章节列表"""
        soup: BeautifulSoup = BeautifulSoup(html, "html.parser")
        info: Tag | None = soup.select_one(".banner_detail_form")

        title: str = self._extract_title(soup, info)
        author: str = self._extract_author(info)
        cover_url: str = self._extract_cover(info)
        description: str = self._extract_description(soup, info)
        status: str = self._extract_status(info)
        tags: List[str] = self._extract_tags(info)
        chapters: List[ChapterItem] = self._extract_chapters(soup, comic_id)

        return ComicDetail(
            comic_id=comic_id,
            title=title,
            author=author,
            cover_url=cover_url,
            description=description,
            tags=tags,
            status=status,
            chapters=chapters,
            source="patternrecognition",
        )

    def parse_chapter_images(self, html: str, comic_title: str = "", chapter_title: str = "") -> List[str]:
        """解析阅读页 HTML，提取所有漫画图片 URL"""
        soup: BeautifulSoup = BeautifulSoup(html, "html.parser")
        images: List[str] = []

        for img in soup.select(".comicpage img"):
            src: str = str(img.get("data-original") or img.get("src") or "").strip()
            if not src or "loding.jpg" in src:
                continue
            url: str = urljoin(self.BASE_URL, src)
            if url not in images:
                images.append(url)

        prefix = f"[{comic_title}] [{chapter_title}] " if comic_title else ""
        logger.info(f"{prefix}从网络提取到{len(images)}张漫画图片")
        return images

    def _extract_style_image(self, tag: Tag) -> str:
        cover: Tag | None = tag.select_one(".mh-cover")
        if not cover:
            return ""
        style: str = str(cover.get("style", ""))
        match: re.Match[str] | None = re.search(r"url\((['\"]?)(.*?)\1\)", style)
        if not match:
            return ""
        return urljoin(self.BASE_URL, match.group(2).strip())

    def _extract_search_latest(self, card: Tag) -> str:
        chapter: Tag | None = card.select_one(".chapter")
        if not chapter:
            return ""
        text: str = " ".join(chapter.get_text(" ", strip=True).split())
        return text.replace("更新时间: ", "更新:").replace("更新时间:", "更新:")

    def _extract_title(self, soup: BeautifulSoup, info: Tag | None) -> str:
        if info:
            h1: Tag | None = info.select_one("h1")
            if h1:
                title: str = h1.get_text(strip=True)
                if title:
                    return title
        meta: Tag | None = soup.select_one("meta[name='keywords']")
        if meta:
            return str(meta.get("content", "")).strip()
        return ""

    def _extract_author(self, info: Tag | None) -> str:
        if not info:
            return ""
        subtitle: Tag | None = info.select_one(".subtitle")
        if not subtitle:
            return ""
        text: str = subtitle.get_text(" ", strip=True)
        return re.sub(r"^作者[:：]\s*", "", text).strip()

    def _extract_cover(self, info: Tag | None) -> str:
        if not info:
            return ""
        img: Tag | None = info.select_one(".cover img")
        if not img:
            return ""
        return urljoin(self.BASE_URL, str(img.get("src", "")).strip())

    def _extract_description(self, soup: BeautifulSoup, info: Tag | None) -> str:
        if info:
            content: Tag | None = info.select_one(".content")
            if content:
                desc: str = content.get_text(" ", strip=True)
                if desc:
                    return desc
        meta: Tag | None = soup.select_one("meta[name='description']")
        if meta:
            return str(meta.get("content", "")).strip()
        return ""

    def _extract_status(self, info: Tag | None) -> str:
        if not info:
            return ""
        text: str = info.get_text(" ", strip=True)
        match: re.Match[str] | None = re.search(r"状态[:：]\s*(\S+)", text)
        return match.group(1) if match else ""

    def _extract_tags(self, info: Tag | None) -> List[str]:
        if not info:
            return []
        tags: List[str] = []
        for tip in info.select(".tip"):
            text: str = tip.get_text(" ", strip=True)
            if "标签" not in text:
                continue
            for a in tip.select("a[href^='/category/']"):
                tag: str = a.get_text(strip=True)
                if tag:
                    tags.append(tag)
            break
        return tags

    def _extract_chapters(self, soup: BeautifulSoup, comic_id: str) -> List[ChapterItem]:
        chapters: List[ChapterItem] = []
        seen: set[str] = set()
        selector: str = f"#detail-list-select a[href^='/chapter/{comic_id}/']"
        links: List[Tag] = soup.select(selector)
        if not links:
            links = soup.select(f".left-bar a[href^='/chapter/{comic_id}/']")

        for link in links:
            href: str = str(link.get("href", ""))
            match: re.Match[str] | None = re.search(r"/chapter/\d+/(\d+)\.html", href)
            if not match:
                continue
            chapter_id: str = match.group(1)
            if chapter_id in seen:
                continue
            title: str = link.get_text(" ", strip=True).replace("", "").strip()
            if not title:
                title = str(link.get("title", "")).strip()
            if not title:
                continue
            chapters.append(ChapterItem(
                chapter_id=f"{comic_id}/{chapter_id}",
                title=title,
                url=urljoin(self.BASE_URL, href),
            ))
            seen.add(chapter_id)

        logger.info(f"漫画[{comic_id}]提取到{len(chapters)}个章节")
        return chapters
