"""拷贝漫画 JSON/HTML 解析器"""

import json
import logging
import re
from typing import Any, Dict, List
from urllib.parse import urljoin

from bs4 import BeautifulSoup, Tag

from libs.copymanga.aes_decoder import decrypt_copy_payload
from models.comic_detail import ChapterItem, ComicDetail
from models.comic_item import ComicItem

logger: logging.Logger = logging.getLogger(__name__)


class CopymangaParser:
    """拷贝漫画搜索、详情与章节解析器"""

    BASE_URL: str = "https://www.2026copy.com"

    def parse_search_json(self, data: dict, keyword: str) -> List[ComicItem]:
        """解析搜索 API JSON 并返回漫画条目

        Args:
            data: 搜索接口 JSON 数据
            keyword: 搜索关键词

        Returns:
            漫画条目列表
        """
        items: List[ComicItem] = []
        if data.get("code") != 200:
            logger.warning(f"拷贝漫画搜索失败: {data.get('message', '')}")
            return items
        results: dict = data.get("results") or {}
        comic_list: list = results.get("list") or []
        seen: set[str] = set()
        for raw in comic_list:
            if not isinstance(raw, dict):
                continue
            path_word: str = str(raw.get("path_word", "")).strip()
            title: str = str(raw.get("name", "")).strip()
            cover_url: str = str(raw.get("cover", "")).strip()
            if not path_word or not title or path_word in seen:
                continue
            items.append(ComicItem(
                comic_id=path_word,
                title=title,
                cover_url=cover_url,
                latest_chapter="",
                source="copymanga",
            ))
            seen.add(path_word)
        logger.info(f"搜索[{keyword}]获得{len(items)}条结果")
        return items

    def parse_detail_html(self, html: str, comic_id: str) -> ComicDetail:
        """解析详情页 SSR HTML 中的漫画元数据

        Args:
            html: 详情页 HTML
            comic_id: 漫画 path_word

        Returns:
            不含章节列表的漫画详情
        """
        soup: BeautifulSoup = BeautifulSoup(html, "html.parser")
        title_node: Tag | None = soup.select_one(".comicParticulars-title-right h6")
        cover_node: Tag | None = soup.select_one(".comicParticulars-left-img img")
        intro_node: Tag | None = soup.select_one("p.intro")
        author_links: List[Tag] = soup.select(".comicParticulars-title-right a[href*='/author/']")
        tag_links: List[Tag] = soup.select(".comicParticulars-tag a[href*='theme=']")
        status_text: str = ""
        for li in soup.select(".comicParticulars-title-right li"):
            text: str = li.get_text(" ", strip=True)
            if text.startswith("狀態：") or text.startswith("状态："):
                status_text = text.split("：", 1)[-1].strip()
                break
        cover_url: str = ""
        if cover_node:
            cover_url = str(cover_node.get("data-src") or cover_node.get("src") or "").strip()
        return ComicDetail(
            comic_id=comic_id,
            title=title_node.get_text(" ", strip=True) if title_node else "",
            author=" / ".join(link.get_text(" ", strip=True) for link in author_links if link.get_text(strip=True)),
            cover_url=cover_url,
            description=intro_node.get_text(" ", strip=True) if intro_node else "",
            tags=[link.get_text(" ", strip=True).lstrip("#") for link in tag_links if link.get_text(strip=True)],
            status=status_text,
            chapters=[],
            source="copymanga",
        )

    def extract_decrypt_key(self, html: str, variable_name: str) -> str:
        """从页面脚本中提取 ccz/cct 解密密钥

        Args:
            html: 页面 HTML
            variable_name: 变量名，例如 ccz 或 cct

        Returns:
            解密密钥字符串
        """
        pattern: str = rf"var\s+{re.escape(variable_name)}\s*=\s*'([^']+)'"
        match: re.Match[str] | None = re.search(pattern, html)
        if not match:
            raise ValueError(f"未在页面中找到 {variable_name} 密钥")
        return match.group(1)

    def parse_chapters_payload(self, encrypted: str, key_text: str, comic_id: str) -> List[ChapterItem]:
        """解密章节列表并转换为 ChapterItem

        Args:
            encrypted: 章节接口返回的 results 密文
            key_text: 详情页 ccz 密钥
            comic_id: 漫画 path_word

        Returns:
            从新到旧排序的章节列表
        """
        plain: str = decrypt_copy_payload(encrypted, key_text)
        data: dict = json.loads(plain)
        groups: dict = data.get("groups") or {}
        if not groups and isinstance(data.get("build"), dict):
            # 部分响应会把 groups 嵌套在 build 节点下。
            groups = data["build"].get("groups") or {}
        default_group: dict = groups.get("default") or next(iter(groups.values()), {})
        chapter_rows: list = default_group.get("chapters") or []
        chapters: List[ChapterItem] = []
        for row in chapter_rows:
            if not isinstance(row, dict):
                continue
            chapter_uuid: str = str(row.get("id", "")).strip()
            chapter_title: str = str(row.get("name", "")).strip()
            if not chapter_uuid or not chapter_title:
                continue
            chapter_url: str = f"{self.BASE_URL}/comic/{comic_id}/chapter/{chapter_uuid}"
            chapters.append(ChapterItem(
                chapter_id=f"{comic_id}/{chapter_uuid}",
                title=chapter_title,
                url=chapter_url,
            ))
        # 接口按正序返回，阅读器约定章节从新到旧排列。
        chapters.reverse()
        return chapters

    def parse_chapter_images_html(self, html: str) -> List[str]:
        """从章节页 HTML 中解密图片地址列表

        Args:
            html: 章节阅读页 HTML

        Returns:
            章节图片 URL 列表
        """
        key_text: str = self.extract_decrypt_key(html, "cct")
        content_match: re.Match[str] | None = re.search(r"(?:var\s+)?contentKey\s*=\s*'([^']*)'", html)
        if not content_match or not content_match.group(1).strip():
            raise ValueError("章节页未内嵌 contentKey，可能触发站点限流或需登录后阅读")
        plain: str = decrypt_copy_payload(content_match.group(1), key_text)
        payload: Any = json.loads(plain)
        images: List[str] = []
        if isinstance(payload, list):
            for row in payload:
                if isinstance(row, dict):
                    url: str = str(row.get("url", "")).strip()
                    if url:
                        images.append(url)
        elif isinstance(payload, dict):
            for row in payload.get("images") or payload.get("contents") or []:
                if isinstance(row, dict):
                    url = str(row.get("url", "")).strip()
                    if url:
                        images.append(url)
                elif isinstance(row, str) and row.strip():
                    images.append(row.strip())
        logger.info(f"章节图片解密完成，共 {len(images)} 张")
        return images

    def build_search_referer(self, keyword: str) -> str:
        """构造搜索页 Referer

        Args:
            keyword: 搜索关键词

        Returns:
            搜索页 URL
        """
        from urllib.parse import quote
        encoded: str = quote(keyword.strip(), safe="")
        return f"{self.BASE_URL}/search?q={encoded}&q_type="

    def build_comic_url(self, comic_id: str) -> str:
        """构造漫画详情页 URL

        Args:
            comic_id: 漫画 path_word

        Returns:
            详情页 URL
        """
        return urljoin(self.BASE_URL + "/", f"comic/{comic_id.strip('/')}")
