"""dongmanhi.com HTML 解析器"""

import logging
import re
from typing import List
from urllib.parse import urljoin

from bs4 import BeautifulSoup, Tag

from models.comic_detail import ChapterItem, ComicDetail
from models.comic_item import ComicItem

logger: logging.Logger = logging.getLogger(__name__)


class DongmanhiParser:
    """动漫嗨搜索页、详情页和阅读页解析器"""

    BASE_URL: str = "https://www.dongmanhi.com"

    def parse_search(self, html: str, keyword: str) -> List[ComicItem]:
        """解析搜索页 HTML 并返回漫画条目"""
        soup: BeautifulSoup = BeautifulSoup(html, "html.parser")
        items: List[ComicItem] = []
        seen: set[str] = set()

        # 每个搜索结果由封面、标题和连载状态组成。
        for card in soup.select(".mh-list .mh-item"):
            link: Tag | None = card.select_one(".title a[href*='/manhua/']")
            if not link:
                continue
            href: str = str(link.get("href", "")).strip()
            match: re.Match[str] | None = re.search(r"/manhua/(\d+)/?", href)
            if not match or match.group(1) in seen:
                continue
            comic_id: str = match.group(1)
            title: str = link.get_text(" ", strip=True)
            cover: Tag | None = card.select_one("img.mh-cover")
            cover_url: str = urljoin(self.BASE_URL, str(cover.get("src", "")).strip()) if cover else ""
            chapter: Tag | None = card.select_one(".chapter")
            latest_chapter: str = chapter.get_text(" ", strip=True) if chapter else ""
            if title:
                items.append(ComicItem(comic_id, title, cover_url, latest_chapter, "dongmanhi"))
                seen.add(comic_id)

        logger.info(f"搜索[{keyword}]获得{len(items)}条结果")
        return items

    def parse_detail(self, html: str, comic_id: str) -> ComicDetail:
        """解析漫画详情信息和完整章节列表"""
        soup: BeautifulSoup = BeautifulSoup(html, "html.parser")
        info: Tag | None = soup.select_one(".detail-info")
        title_node: Tag | None = soup.select_one(".detail-info-title")
        cover: Tag | None = soup.select_one("img.detail-info-cover")
        description: Tag | None = soup.select_one(".detail-info-content")

        # 详情提示区依次包含作者、状态和类型。
        author: str = ""
        status: str = ""
        tags: List[str] = []
        tip: Tag | None = info.select_one(".detail-info-tip") if info else None
        if tip:
            text: str = tip.get_text(" ", strip=True)
            author_match: re.Match[str] | None = re.search(r"作者[：:]\s*(.*?)\s+状态[：:]", text)
            status_match: re.Match[str] | None = re.search(r"状态[：:]\s*(.*?)\s+类型[：:]", text)
            author = author_match.group(1).strip() if author_match else ""
            status = status_match.group(1).strip() if status_match else ""
            tag_node: Tag | None = tip.select_one(".item")
            tags = [item.strip() for item in tag_node.get_text(strip=True).split(",") if item.strip()] if tag_node else []

        chapters: List[ChapterItem] = self._parse_chapters(soup, comic_id)
        return ComicDetail(
            comic_id=comic_id,
            title=title_node.get_text(" ", strip=True) if title_node else "",
            author=author,
            cover_url=urljoin(self.BASE_URL, str(cover.get("src", "")).strip()) if cover else "",
            description=description.get_text(" ", strip=True) if description else "",
            tags=tags,
            status=status,
            chapters=chapters,
            source="dongmanhi",
        )

    def parse_chapter_images(self, html: str, comic_title: str = "", chapter_title: str = "") -> List[str]:
        """解析阅读页中按页面顺序排列的图片 URL"""
        soup: BeautifulSoup = BeautifulSoup(html, "html.parser")
        images: List[str] = []

        # data-original 是懒加载原图，src 作为兼容回退。
        for image in soup.select(".readForm img.lazyload"):
            source: str = str(image.get("data-original") or image.get("src") or "").strip()
            url: str = urljoin(self.BASE_URL, source)
            if source and url not in images:
                images.append(url)

        prefix: str = f"[{comic_title}] [{chapter_title}] " if comic_title else ""
        logger.info(f"{prefix}从网络提取到{len(images)}张漫画图片")
        return images

    def _parse_chapters(self, soup: BeautifulSoup, comic_id: str) -> List[ChapterItem]:
        """解析详情页完整章节列表并去除重复入口"""
        chapters: List[ChapterItem] = []
        seen: set[str] = set()

        # 仅读取章节列表容器，排除“阅读最新章节”的重复链接。
        for link in soup.select(".detail-list-form-con .detail-list-form-item a[href$='.html']"):
            href: str = str(link.get("href", "")).strip()
            match: re.Match[str] | None = re.search(rf"/manhua/{re.escape(comic_id)}/(\d+)\.html", href)
            if not match or match.group(1) in seen:
                continue
            chapter_number: str = match.group(1)
            title: str = link.get_text(" ", strip=True) or str(link.get("title", "")).strip()
            if not title:
                continue
            chapters.append(ChapterItem(
                chapter_id=f"{comic_id}/{chapter_number}",
                title=title,
                url=urljoin(self.BASE_URL, href),
            ))
            seen.add(chapter_number)

        logger.info(f"漫画[{comic_id}]提取到{len(chapters)}个章节")
        return chapters
