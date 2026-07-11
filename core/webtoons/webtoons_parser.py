"""LINE WEBTOON HTML/JSON 解析器"""

import logging
import re
from typing import Dict, List, Set
from urllib.parse import urljoin

from bs4 import BeautifulSoup, Tag

from models.comic_detail import ChapterItem, ComicDetail
from models.comic_item import ComicItem

logger: logging.Logger = logging.getLogger(__name__)


class WebtoonsParser:
    """LINE WEBTOON 页面与 JSON 解析器"""

    BASE_URL: str = "https://www.webtoons.com"
    CDN_URL: str = "https://webtoon-phinf.pstatic.net"
    LOCALE: str = "zh-hant"

    def parse_search_json(self, data: dict, keyword: str) -> List[ComicItem]:
        """解析即时搜索 JSON 响应

        Args:
            data: 搜索接口 JSON 数据
            keyword: 搜索关键词

        Returns:
            漫画条目列表
        """
        items: List[ComicItem] = []
        result: dict = data.get("result") or {}
        searched_list: list = result.get("searchedList") or []
        seen: Set[str] = set()
        for raw in searched_list:
            if not isinstance(raw, dict):
                continue
            if raw.get("searchMode") != "TITLE":
                continue
            title_no: str = str(raw.get("titleNo", "")).strip()
            title: str = str(raw.get("title", "")).strip()
            if not title_no or not title or title_no in seen:
                continue
            cover_path: str = str(raw.get("thumbnailMobile", "")).strip()
            cover_url: str = urljoin(self.CDN_URL, cover_path) if cover_path else ""
            items.append(ComicItem(
                comic_id=title_no,
                title=title,
                cover_url=cover_url,
                latest_chapter="",
                source="webtoons",
            ))
            seen.add(title_no)
        logger.info(f"搜索[{keyword}]获得{len(items)}条结果")
        return items

    def parse_detail(self, html: str, comic_id: str, detail_url: str) -> ComicDetail:
        """解析漫画详情页 HTML

        Args:
            html: 详情页 HTML
            comic_id: 作品编号 titleNo
            detail_url: 详情页 URL

        Returns:
            漫画详情对象
        """
        soup: BeautifulSoup = BeautifulSoup(html, "html.parser")
        title: str = self._extract_title(soup)
        author: str = self._extract_author(soup)
        cover_url: str = self._extract_cover(soup)
        description: str = self._text(soup.select_one(".aside.detail .summary"))
        status: str = self._text(soup.select_one(".aside.detail .day_info"))
        tags: List[str] = [self._text(tag) for tag in soup.select(".detail_header .genre") if self._text(tag)]
        chapters: List[ChapterItem] = self._extract_chapters(soup, detail_url)
        return ComicDetail(
            comic_id=comic_id,
            title=title,
            author=author,
            cover_url=cover_url,
            description=description,
            tags=tags,
            status=status,
            chapters=chapters,
            source="webtoons",
        )

    def parse_chapter_page(self, html: str, comic_title: str, chapter_title: str) -> List[str]:
        """解析阅读页图片 URL 列表

        Args:
            html: 阅读页 HTML
            comic_title: 漫画名（用于日志）
            chapter_title: 章节名（用于日志）

        Returns:
            图片 URL 列表
        """
        soup: BeautifulSoup = BeautifulSoup(html, "html.parser")
        urls: List[str] = []
        seen: Set[str] = set()
        for img in soup.select("#_imageList img._images"):
            data_url: str = str(img.get("data-url", "")).strip()
            if not data_url:
                data_url = str(img.get("src", "")).strip()
            if not data_url or "bg_transparency" in data_url or "warning" in data_url.lower():
                continue
            if data_url in seen:
                continue
            urls.append(data_url)
            seen.add(data_url)
        logger.info(f"从网络提取到 {len(urls)} 张漫画图片 [{comic_title}/{chapter_title}]")
        return urls

    def parse_episode_page(self, html: str, detail_url: str) -> List[ChapterItem]:
        """解析单页章节列表

        Args:
            html: 章节列表页 HTML
            detail_url: 详情页基础 URL

        Returns:
            章节条目列表
        """
        soup: BeautifulSoup = BeautifulSoup(html, "html.parser")
        return self._extract_chapters(soup, detail_url)

    def _extract_chapters(self, soup: BeautifulSoup, detail_url: str) -> List[ChapterItem]:
        """从详情页提取章节列表（从新到旧）

        Args:
            soup: BeautifulSoup 对象
            detail_url: 详情页 URL

        Returns:
            章节条目列表
        """
        chapters: List[ChapterItem] = []
        seen: Set[str] = set()
        for item in soup.select("li._episodeItem"):
            link: Tag | None = item.select_one("a.detail_list_link[href]")
            if not link:
                continue
            href: str = str(link.get("href", "")).strip()
            if not href:
                continue
            chapter_url: str = urljoin(detail_url, href)
            if chapter_url in seen:
                continue
            title_node: Tag | None = item.select_one(".subj > span")
            title: str = self._text(title_node) or self._text(item.select_one(".subj"))
            if not title:
                continue
            chapters.append(ChapterItem(chapter_id=chapter_url, title=title, url=chapter_url))
            seen.add(chapter_url)
        return chapters

    def _extract_title(self, soup: BeautifulSoup) -> str:
        """提取漫画标题"""
        og_title: Tag | None = soup.select_one('meta[property="og:title"]')
        if og_title and og_title.get("content"):
            return str(og_title["content"]).strip()
        return self._text(soup.select_one("h1.subj"))

    def _extract_author(self, soup: BeautifulSoup) -> str:
        """提取作者信息"""
        author_area: Tag | None = soup.select_one(".detail_header .author_area")
        if author_area:
            return self._text(author_area)
        return self._text(soup.select_one(".author"))

    def _extract_cover(self, soup: BeautifulSoup) -> str:
        """提取封面图 URL"""
        og_image: Tag | None = soup.select_one('meta[property="og:image"]')
        if og_image and og_image.get("content"):
            return str(og_image["content"]).strip()
        img: Tag | None = soup.select_one(".detail_header .thmb img")
        if img and img.get("src"):
            return urljoin(self.BASE_URL, str(img["src"]).strip())
        return ""

    def _text(self, node: Tag | None) -> str:
        """安全提取节点文本"""
        if not node:
            return ""
        return node.get_text(" ", strip=True)

    def extract_episode_numbers(self, chapters: List[ChapterItem]) -> Set[str]:
        """从章节 URL 提取 episode_no 集合，用于分页去重

        Args:
            chapters: 章节列表

        Returns:
            episode_no 集合
        """
        numbers: Set[str] = set()
        for chapter in chapters:
            match: re.Match[str] | None = re.search(r"episode_no=(\d+)", chapter.url)
            if match:
                numbers.add(match.group(1))
        return numbers
