"""mangabz.com HTML/API 解析器"""

import ast
import logging
import re
from typing import List
from urllib.parse import urljoin

from bs4 import BeautifulSoup, Tag

from models.comic_detail import ChapterItem, ComicDetail
from models.comic_item import ComicItem

logger: logging.Logger = logging.getLogger(__name__)


class MangabzParser:
    """mangabz.com 页面解析器"""

    BASE_URL: str = "https://www.mangabz.com"

    def parse_search(self, html: str, keyword: str) -> List[ComicItem]:
        soup: BeautifulSoup = BeautifulSoup(html, "html.parser")
        items: List[ComicItem] = []
        seen: set[str] = set()

        for card in soup.select(".mh-list .mh-item"):
            link: Tag | None = card.select_one("a[href$='bz/']")
            if not link:
                continue
            href: str = str(link.get("href", ""))
            match: re.Match[str] | None = re.search(r"/(\d+)bz/", href)
            if not match:
                continue
            comic_id: str = match.group(1)
            if comic_id in seen:
                continue

            title_link: Tag | None = card.select_one(".title a[href$='bz/']")
            title: str = ""
            if title_link:
                title = title_link.get_text(strip=True) or str(title_link.get("title", "")).strip()
            if not title:
                title = str(link.get("title", "")).strip()
            if not title:
                continue

            img: Tag | None = card.select_one("img.mh-cover")
            cover_url: str = urljoin(self.BASE_URL, str(img.get("src", "")).strip()) if img else ""
            latest_chapter: str = self._extract_search_latest(card)
            items.append(ComicItem(
                comic_id=comic_id,
                title=title,
                cover_url=cover_url,
                latest_chapter=latest_chapter,
                source="mangabz",
            ))
            seen.add(comic_id)

        logger.info(f"搜索[{keyword}]获得{len(items)}条结果")
        return items

    def parse_detail(self, html: str, comic_id: str) -> ComicDetail:
        soup: BeautifulSoup = BeautifulSoup(html, "html.parser")
        title: str = self._text(soup.select_one(".detail-info-title"))
        author: str = self._extract_author(soup)
        cover_url: str = self._extract_attr(soup.select_one(".detail-info-cover"), "src")
        description: str = self._text(soup.select_one(".detail-info-content"))
        status: str = self._extract_status(soup)
        tags: List[str] = [self._text(tag) for tag in soup.select(".detail-info-tip .item") if self._text(tag)]
        chapters: List[ChapterItem] = self._extract_chapters(soup)

        return ComicDetail(
            comic_id=comic_id,
            title=title,
            author=author,
            cover_url=urljoin(self.BASE_URL, cover_url),
            description=description,
            tags=tags,
            status=status,
            chapters=chapters,
            source="mangabz",
        )

    def parse_chapter_meta(self, html: str) -> tuple[int, str, str]:
        """提取阅读页图片数量、章节 ID、章节 Referer"""
        count: int = self._extract_int_var(html, "MANGABZ_IMAGE_COUNT")
        cid: str = str(self._extract_int_var(html, "MANGABZ_CID"))
        curl_match: re.Match[str] | None = re.search(r'var\s+MANGABZ_CURL\s*=\s*"([^"]+)"', html)
        referer_path: str = curl_match.group(1) if curl_match else (f"/m{cid}/" if cid else "")
        return count, cid, urljoin(self.BASE_URL, referer_path)

    def parse_chapter_image_response(self, script: str) -> List[str]:
        """解析 chapterimage.ashx 返回的 packed JS，提取 d 数组中的图片 URL"""
        unpacked: str = self._unpack_packer(script)
        if not unpacked:
            unpacked = script

        match: re.Match[str] | None = re.search(r"pvalue\s*=\s*(\[[^\]]+\])", unpacked)
        if not match:
            match = re.search(r"var\s+d\s*=\s*(\[[^\]]+\])", unpacked)
        if not match:
            return []

        try:
            values = ast.literal_eval(match.group(1))
        except (SyntaxError, ValueError):
            return []

        urls: List[str] = [str(value) for value in values if value]
        pix_match: re.Match[str] | None = re.search(r'pix\s*=\s*"([^"]+)"', unpacked)
        cid_match: re.Match[str] | None = re.search(r"cid\s*=\s*(\d+)", unpacked)
        key_match: re.Match[str] | None = re.search(r"key\s*=\s*'([^']*)'", unpacked)
        if pix_match and cid_match:
            pix: str = pix_match.group(1)
            cid: str = cid_match.group(1)
            key: str = key_match.group(1) if key_match else ""
            urls = [
                url if url.startswith("http") else f"{pix}{url}?cid={cid}&key={key}&uk="
                for url in urls
            ]
        return urls

    def _extract_search_latest(self, card: Tag) -> str:
        chapter: Tag | None = card.select_one(".chapter")
        if not chapter:
            return ""
        status: Tag | None = chapter.select_one("span")
        link: Tag | None = chapter.select_one("a")
        parts: List[str] = []
        if status:
            parts.append(status.get_text(strip=True))
        if link:
            parts.append(link.get_text(strip=True))
        return " ".join(parts).strip()

    def _extract_author(self, soup: BeautifulSoup) -> str:
        tip: Tag | None = soup.select_one(".detail-info-tip")
        if not tip:
            return ""
        text: str = tip.get_text(" ", strip=True)
        match: re.Match[str] | None = re.search(r"作者[:：]\s*(.*?)\s*狀態", text)
        if match:
            return match.group(1).strip()
        return ""

    def _extract_status(self, soup: BeautifulSoup) -> str:
        tip: Tag | None = soup.select_one(".detail-info-tip")
        if not tip:
            return ""
        text: str = tip.get_text(" ", strip=True)
        match: re.Match[str] | None = re.search(r"狀態[:：]\s*(\S+)", text)
        return match.group(1) if match else ""

    def _extract_chapters(self, soup: BeautifulSoup) -> List[ChapterItem]:
        chapters: List[ChapterItem] = []
        seen: set[str] = set()
        for link in soup.select("#chapterlistload a.detail-list-form-item[href^='/m']"):
            href: str = str(link.get("href", ""))
            match: re.Match[str] | None = re.search(r"/m(\d+)/", href)
            if not match:
                continue
            chapter_id: str = match.group(1)
            if chapter_id in seen:
                continue
            title: str = link.get_text(" ", strip=True)
            title = re.sub(r"\s+", " ", title).strip()
            if not title:
                continue
            chapters.append(ChapterItem(
                chapter_id=chapter_id,
                title=title,
                url=urljoin(self.BASE_URL, href),
            ))
            seen.add(chapter_id)
        logger.info(f"提取到{len(chapters)}个章节")
        return chapters

    def _unpack_packer(self, script: str) -> str:
        match: re.Match[str] | None = re.search(
            r"eval\(function\(p,a,c,k,e,d\).*?\}\('(?P<payload>(?:\\.|[^'])*)',"
            r"(?P<base>\d+),(?P<count>\d+),'(?P<words>(?:\\.|[^'])*)'\.split\('\|'\)",
            script,
            re.DOTALL,
        )
        if not match:
            return ""

        payload: str = self._js_string(match.group("payload"))
        base: int = int(match.group("base"))
        count: int = int(match.group("count"))
        words: List[str] = self._js_string(match.group("words")).split("|")

        def encode(num: int) -> str:
            alphabet = "0123456789abcdefghijklmnopqrstuvwxyz"
            if num < base:
                return alphabet[num] if num < 36 else chr(num + 29)
            return encode(num // base) + encode(num % base)

        for i in range(count - 1, -1, -1):
            word = words[i] if i < len(words) else ""
            if not word:
                continue
            payload = re.sub(r"\b" + re.escape(encode(i)) + r"\b", word, payload)
        return payload

    def _js_string(self, value: str) -> str:
        try:
            return ast.literal_eval("'" + value + "'")
        except (SyntaxError, ValueError):
            return value

    def _extract_int_var(self, html: str, name: str) -> int:
        match: re.Match[str] | None = re.search(rf"var\s+{re.escape(name)}\s*=\s*(\d+)", html)
        return int(match.group(1)) if match else 0

    def _extract_attr(self, tag: Tag | None, attr: str) -> str:
        if not tag:
            return ""
        return str(tag.get(attr, "")).strip()

    def _text(self, tag: Tag | None) -> str:
        if not tag:
            return ""
        return re.sub(r"\s+", " ", tag.get_text(" ", strip=True)).strip()
