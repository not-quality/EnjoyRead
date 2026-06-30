"""komiic.com GraphQL API 解析器"""

import logging
from typing import Any, Dict, List, Tuple

from models.comic_item import ComicItem
from models.comic_detail import ComicDetail, ChapterItem

logger: logging.Logger = logging.getLogger(__name__)


class KomiicParser:
    """komiic.com GraphQL API 响应解析器"""

    BASE_URL: str = "https://komiic.com"

    def parse_search(self, data: dict, keyword: str) -> List[ComicItem]:
        """解析搜索结果 JSON，提取 ComicItem 列表

        输入为 searchComicsAndAuthors 查询的 data 部分
        """
        items: List[ComicItem] = []
        search_result: dict = data.get("searchComicsAndAuthors", {})
        comics: list = search_result.get("comics", [])
        for c in comics:
            comic_id: str = str(c.get("id", ""))
            title: str = str(c.get("title", ""))
            image_url: str = str(c.get("imageUrl", ""))
            if not comic_id or not title:
                continue
            last_book: str = str(c.get("lastBookUpdate", ""))
            last_chapter: str = str(c.get("lastChapterUpdate", ""))
            latest: str = ""
            if last_chapter:
                latest = f"{last_chapter}话"
            elif last_book:
                latest = f"{last_book}卷"
            items.append(ComicItem(
                comic_id=comic_id,
                title=title,
                cover_url=image_url,
                latest_chapter=latest,
                source="komiic",
            ))
        logger.info(f"搜索[{keyword}]获得{len(items)}条结果")
        return items

    def parse_detail(
        self,
        comic_data: dict,
        detail_data: dict | None,
        chapters_raw: List[dict],
    ) -> ComicDetail:
        """解析漫画详情（组合 comicById + comicDetailedInfo + chaptersByComicId 结果）

        只提取 type='chapter'（话）的章节，过滤 type='book'（卷）
        """
        c: dict = (comic_data.get("comicById", {}) or comic_data)
        comic_id: str = str(c.get("id", ""))
        title: str = str(c.get("title", ""))
        status_val: str = str(c.get("status", ""))
        status: str = ""
        if status_val == "ONGOING":
            status = "连载中"
        elif status_val == "END":
            status = "已完结"
        year: str = str(c.get("year", ""))
        image_url: str = str(c.get("imageUrl", ""))

        authors: List[str] = []
        for a in c.get("authors", []) or []:
            name: str = str(a.get("name", ""))
            if name:
                authors.append(name)

        tags: List[str] = []
        for cat in c.get("categories", []) or []:
            name: str = str(cat.get("name", ""))
            if name:
                tags.append(name)

        description: str = ""
        if detail_data:
            detail: dict = detail_data.get("comicById", {}) or {}
            description = str(detail.get("description", ""))

        chapters: List[ChapterItem] = []
        for ch in chapters_raw:
            ch_type: str = str(ch.get("type", ""))
            if ch_type != "chapter":
                continue
            chapter_id: str = str(ch.get("id", ""))
            serial: str = str(ch.get("serial", ""))
            size: int = int(ch.get("size", 0))
            if not chapter_id or not serial:
                continue
            chapter_title: str = serial
            if size:
                chapter_title = f"{serial} ({size}p)"
            chapters.append(ChapterItem(
                chapter_id=chapter_id,
                title=chapter_title,
                url=f"{self.BASE_URL}/comic/{comic_id}/chapter/{chapter_id}/images/all",
            ))
        chapters.reverse()

        logger.info(f"漫画[{title}]提取到{len(chapters)}个话章节")
        return ComicDetail(
            comic_id=comic_id,
            title=title,
            author=", ".join(authors),
            cover_url=image_url,
            description=description,
            tags=tags,
            country="",
            year=year,
            status=status,
            chapters=chapters,
            source="komiic",
        )

    def parse_chapter_images(
        self,
        images_data: List[dict],
        tickets: List[dict],
        comic_title: str = "",
        chapter_title: str = "",
    ) -> Tuple[List[str], Dict[str, str]]:
        """从 imagesByChapterId + getImageTickets 结果提取图片URL和ticket映射

        Args:
            images_data: imagesByChapterId 返回的图片列表
            tickets: getImageTickets 返回的 ticket 列表

        Returns:
            (urls, ticket_map) - urls列表和url→ticket的映射字典
        """
        ticket_map: Dict[str, str] = {}
        for t in tickets:
            kid: str = str(t.get("kid", ""))
            url: str = str(t.get("url", ""))
            ticket: str = str(t.get("ticket", ""))
            if kid and url and ticket:
                ticket_map[url] = ticket

        urls: List[str] = []
        for img in images_data:
            kid: str = str(img.get("kid", ""))
            url: str = str(img.get("url", "")) if img.get("url") else ""
            if not url:
                for t in tickets:
                    if str(t.get("kid", "")) == kid:
                        url = str(t.get("url", ""))
                        break
            if url:
                urls.append(url)

        prefix = f"[{comic_title}] [{chapter_title}] " if comic_title else ""
        logger.info(f"{prefix}从网络提取到{len(urls)}张漫画图片")
        return urls, ticket_map
