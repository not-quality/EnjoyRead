"""mycomic.com HTML 解析器"""

import json
import logging
import re
from typing import List
from bs4 import BeautifulSoup, Tag

from models.comic_item import ComicItem
from models.comic_detail import ComicDetail, ChapterItem

logger: logging.Logger = logging.getLogger(__name__)


class MycomicParser:
    """mycomic.com 页面 HTML 解析器"""

    BASE_URL: str = "https://mycomic.com"
    IMAGE_HOST: str = "https://biccam.com"

    def parse_search(self, html: str, keyword: str) -> List[ComicItem]:
        """解析搜索页 HTML，提取漫画条目列表"""
        soup: BeautifulSoup = BeautifulSoup(html, "html.parser")
        items: List[ComicItem] = []
        for card in soup.select(".group.relative"):
            link: Tag | None = card.select_one("a[href*='/comics/']")
            img: Tag | None = card.select_one("img")
            title_div: Tag | None = card.select_one("[data-flux-subheading]")
            if not link or not img or not title_div:
                continue
            href: str = str(link.get("href", ""))
            match: re.Match[str] | None = re.search(r"/comics/(\d+)", href)
            if not match:
                continue
            comic_id: str = match.group(1)
            src: str = str(img.get("src") or "")
            data_src: str = str(img.get("data-src") or "")
            cover_url: str = src if src.startswith("http") else data_src
            title: str = title_div.get_text(strip=True)
            if not title:
                continue
            chapter_div: Tag | None = link.select_one(".text-white")
            latest_chapter: str = chapter_div.get_text(strip=True) if chapter_div else ""
            items.append(ComicItem(
                comic_id=comic_id, title=title, cover_url=cover_url,
                latest_chapter=latest_chapter, source="mycomic",
            ))
        logger.info(f"搜索[{keyword}]获得{len(items)}条结果")
        return items

    def parse_detail(self, html: str, comic_id: str) -> ComicDetail:
        """解析漫画详情页 HTML，提取漫画信息和章节列表"""
        soup: BeautifulSoup = BeautifulSoup(html, "html.parser")
        title: str = self._extract_title(soup)
        author: str = self._extract_author(soup)
        cover_url: str = self._extract_cover_url(soup)
        description: str = self._extract_description(soup)
        tags: List[str] = self._extract_tags(soup)
        country: str = self._extract_country(soup)
        year: str = self._extract_year(soup)
        status: str = self._extract_status(soup)
        chapters: List[ChapterItem] = self._extract_chapters_from_json(html)
        return ComicDetail(
            comic_id=comic_id, title=title, author=author, cover_url=cover_url,
            description=description, tags=tags, country=country,
            year=year, status=status, chapters=chapters, source="mycomic",
        )

    def parse_chapter_images(self, html: str, comic_title: str = "", chapter_title: str = "") -> List[str]:
        """解析章节页 HTML，提取漫画图片URL列表（含懒加载的data-src）"""
        images: List[str] = []
        for match in re.finditer(
            r'(?:src|data-src)=["\'](https?://biccam\.com/chapters/\d+/\d+-[a-f0-9]+\.(?:jpg|png|webp))["\']',
            html,
        ):
            url: str = match.group(1)
            if url not in images:
                images.append(url)
        prefix = f"[{comic_title}] [{chapter_title}] " if comic_title else ""
        logger.info(f"{prefix}从网络提取到{len(images)}张漫画图片")
        return images

    def _extract_title(self, soup: BeautifulSoup) -> str:
        """从面包屑或og:title提取标题"""
        title_meta: Tag | None = soup.select_one("meta[property='og:title']")
        if title_meta:
            content: str = str(title_meta.get("content", ""))
            parts: List[str] = content.split(" - ")
            if parts:
                return parts[0].strip()
        return ""

    def _extract_author(self, soup: BeautifulSoup) -> str:
        """提取作者"""
        for label in soup.find_all("label"):
            if "原創作者" in label.get_text(strip=True):
                parent: Tag | None = label.find_parent()
                if parent:
                    link: Tag | None = parent.find("a")
                    if link:
                        return link.get_text(strip=True)
        return ""

    def _extract_cover_url(self, soup: BeautifulSoup) -> str:
        """提取封面图URL"""
        for img in soup.select("img[src*='comics/']"):
            src: str = str(img.get("src") or img.get("data-src") or "")
            if f"{self.IMAGE_HOST}/comics/" in src:
                return src
        return ""

    def _extract_description(self, soup: BeautifulSoup) -> str:
        """提取漫画描述（优先从JSON-LD获取完整描述，fallback到og:description）"""
        for script in soup.select("script[type='application/ld+json']"):
            try:
                data: dict = json.loads(script.string or "")
                if isinstance(data, dict) and data.get("description"):
                    return str(data["description"])
            except (json.JSONDecodeError, TypeError):
                continue
        desc_meta: Tag | None = soup.select_one("meta[property='og:description']")
        if desc_meta:
            return str(desc_meta.get("content", ""))
        return ""

    def _extract_tags(self, soup: BeautifulSoup) -> List[str]:
        """提取标签"""
        tags: List[str] = []
        exclude: set[str] = {"日本", "港台", "歐美", "內地", "韓國", "其他",
                              "少年", "少女", "青年", "兒童", "通用",
                              "連載中", "已完結"}
        for label in soup.find_all("label"):
            if "作品類型" in label.get_text(strip=True):
                parent: Tag | None = label.find_parent()
                if parent:
                    for a in parent.find_all("a"):
                        tag_text: str = a.get_text(strip=True)
                        if tag_text and tag_text not in exclude:
                            tags.append(tag_text)
                break
        return tags

    def _extract_country(self, soup: BeautifulSoup) -> str:
        """提取地区"""
        for label in soup.find_all("label"):
            if "作品地區" in label.get_text(strip=True):
                parent: Tag | None = label.find_parent()
                if parent:
                    for a in parent.find_all("a"):
                        text: str = a.get_text(strip=True)
                        if text in ["日本", "港台", "歐美", "內地", "韓國"]:
                            return text
        return ""

    def _extract_year(self, soup: BeautifulSoup) -> str:
        """提取年份"""
        for div in soup.find_all(["div", "p", "span"]):
            text: str = div.get_text(strip=True)
            match: re.Match[str] | None = re.search(r"\b(19|20)\d{2}\b", text)
            if match and ("共" in text and "話" in text):
                return match.group(0)
        return ""

    def _extract_status(self, soup: BeautifulSoup) -> str:
        """提取连载状态"""
        body: str = str(soup)
        if "連載中" in body:
            return "連載中"
        if "已完結" in body:
            return "已完結"
        return ""

    def _extract_chapters_from_json(self, html: str) -> List[ChapterItem]:
        """从x-data属性中的JSON提取章节列表"""
        chapters: List[ChapterItem] = []
        match: re.Match[str] | None = re.search(
            r"chapters:\s*(\[[^\]]*?\{[^}]*817597[^}]*\}.*?\])", html, re.DOTALL
        )
        if not match:
            match = re.search(
                r"chapters:\s*(\[[^\]]+\])", html
            )
        if not match:
            logger.warning("未找到章节JSON数据")
            return chapters
        json_str: str = match.group(1)
        try:
            data: list = json.loads(json_str)
            for item in data:
                chapter_id: str = str(item.get("id", ""))
                title: str = str(item.get("title", ""))
                if chapter_id and title:
                    chapters.append(ChapterItem(
                        chapter_id=chapter_id,
                        title=title,
                        url=f"{self.BASE_URL}/chapters/{chapter_id}",
                    ))
            logger.info(f"从JSON提取到{len(chapters)}个章节")
        except json.JSONDecodeError as e:
            logger.error(f"解析章节JSON失败: {e}")
        return chapters
