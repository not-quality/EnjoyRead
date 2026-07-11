"""LINE WEBTOON 爬虫实现"""

import logging
from typing import Dict, List
from urllib.parse import urlencode, urlparse, parse_qs, urlunparse

from curl_cffi import requests

from models.comic_detail import ChapterItem, ComicDetail
from models.comic_item import ComicItem
from src.spider.base_spider import BaseSpider
from utils.chinese_converter import to_traditional
from .webtoons_parser import WebtoonsParser

logger: logging.Logger = logging.getLogger(__name__)


class WebtoonsSpider(BaseSpider):
    """LINE WEBTOON 漫画源爬虫"""

    BASE_URL: str = "https://www.webtoons.com"
    LOCALE: str = "zh-hant"
    SEARCH_API: str = "https://www.webtoons.com/zh-hant/search/immediate"
    EPISODE_LIST_API: str = "https://www.webtoons.com/episodeList"
    MAX_CHAPTER_PAGES: int = 80

    def __init__(self, timeout: int = 15, retry: int = 3, user_agent: str = "", s2t_search: bool = True) -> None:
        self._timeout: int = timeout
        self._retry: int = retry
        self._s2t_search: bool = s2t_search
        self._parser: WebtoonsParser = WebtoonsParser()
        self._ua: str = user_agent or (
            "Mozilla/5.0 (Windows NT 10.0; Win64; x64) "
            "AppleWebKit/537.36 (KHTML, like Gecko) "
            "Chrome/136.0.0.0 Safari/537.36"
        )

    @property
    def source_name(self) -> str:
        return "webtoons"

    def get_image_headers(self, url: str) -> Dict[str, str]:
        """返回 WEBTOON CDN 图片防盗链请求头"""
        if "pstatic.net" in url or "webtoons.com" in url:
            return {"Referer": f"{self.BASE_URL}/"}
        return {}

    def search(self, keyword: str) -> List[ComicItem]:
        """搜索漫画

        Args:
            keyword: 搜索关键词

        Returns:
            漫画条目列表
        """
        keyword = keyword.strip()
        if not keyword:
            return []
        search_keyword: str = to_traditional(keyword) if self._s2t_search else keyword
        if search_keyword != keyword:
            logger.info(f"搜索词简转繁: {keyword} -> {search_keyword}")
        data: dict = self._fetch_json(self.SEARCH_API, params={"keyword": search_keyword})
        if not data.get("success"):
            logger.warning(f"WEBTOON 搜索失败: {keyword}")
            return []
        return self._parser.parse_search_json(data, keyword)

    def get_detail(self, comic_id: str) -> ComicDetail:
        """获取漫画详情

        Args:
            comic_id: 作品编号 titleNo

        Returns:
            漫画详情对象
        """
        detail_url: str = self._resolve_detail_url(comic_id)
        chapters: List[ChapterItem] = self._fetch_all_chapters(detail_url)
        html: str = self._fetch_html(detail_url)
        detail: ComicDetail = self._parser.parse_detail(html, comic_id, detail_url)
        detail.chapters = chapters
        return detail

    def get_chapter_images(self, chapter_id: str, comic_title: str = "", chapter_title: str = "") -> List[str]:
        """获取章节图片 URL 列表

        Args:
            chapter_id: 章节阅读页完整 URL
            comic_title: 漫画名（用于日志）
            chapter_title: 章节名（用于日志）

        Returns:
            图片 URL 列表
        """
        html: str = self._fetch_html(chapter_id, referer=chapter_id)
        return self._parser.parse_chapter_page(html, comic_title, chapter_title)

    def _resolve_detail_url(self, comic_id: str) -> str:
        """通过 titleNo 获取详情页最终 URL"""
        for attempt in range(self._retry):
            try:
                resp = requests.get(
                    self.EPISODE_LIST_API,
                    params={"titleNo": comic_id},
                    impersonate="chrome136",
                    timeout=self._timeout,
                    allow_redirects=True,
                    headers=self._headers(referer=f"{self.BASE_URL}/{self.LOCALE}/ranking/popular"),
                )
                resp.raise_for_status()
                return str(resp.url)
            except requests.RequestsError as e:
                logger.warning(f"获取详情URL失败(第{attempt + 1}次): titleNo={comic_id} - {e}")
                if attempt == self._retry - 1:
                    raise e
        raise RuntimeError("unreachable")

    def _fetch_all_chapters(self, detail_url: str) -> List[ChapterItem]:
        """分页抓取全部章节，遇到重复 episode_no 时终止"""
        all_chapters: List[ChapterItem] = []
        seen_urls: set[str] = set()
        seen_episode_nos: set[str] = set()
        for page in range(1, self.MAX_CHAPTER_PAGES + 1):
            page_url: str = self._build_page_url(detail_url, page)
            html: str = self._fetch_html(page_url, referer=detail_url)
            page_chapters: List[ChapterItem] = self._parser.parse_episode_page(html, detail_url)
            if not page_chapters:
                break
            episode_nos: set[str] = self._parser.extract_episode_numbers(page_chapters)
            if episode_nos and episode_nos.issubset(seen_episode_nos):
                break
            added: int = 0
            for chapter in page_chapters:
                if chapter.url in seen_urls:
                    continue
                all_chapters.append(chapter)
                seen_urls.add(chapter.url)
                added += 1
            seen_episode_nos.update(episode_nos)
            if added == 0:
                break
        return all_chapters

    def _build_page_url(self, detail_url: str, page: int) -> str:
        """构造带 page 参数的详情页 URL"""
        parsed = urlparse(detail_url)
        query: dict = parse_qs(parsed.query)
        query["page"] = [str(page)]
        new_query: str = urlencode(query, doseq=True)
        return urlunparse((parsed.scheme, parsed.netloc, parsed.path, parsed.params, new_query, parsed.fragment))

    def _fetch_html(self, url: str, params: dict | None = None, referer: str | None = None) -> str:
        """发送 GET 请求获取 HTML"""
        for attempt in range(self._retry):
            try:
                resp = requests.get(
                    url,
                    params=params,
                    impersonate="chrome136",
                    timeout=self._timeout,
                    headers=self._headers(referer=referer),
                )
                resp.raise_for_status()
                resp.encoding = "utf-8"
                return resp.text
            except requests.RequestsError as e:
                logger.warning(f"请求失败(第{attempt + 1}次): {url} - {e}")
                if attempt == self._retry - 1:
                    raise e
        raise RuntimeError("unreachable")

    def _fetch_json(self, url: str, params: dict | None = None, referer: str | None = None) -> dict:
        """发送 GET 请求获取 JSON"""
        for attempt in range(self._retry):
            try:
                resp = requests.get(
                    url,
                    params=params,
                    impersonate="chrome136",
                    timeout=self._timeout,
                    headers=self._headers(referer=referer, accept_json=True),
                )
                resp.raise_for_status()
                data = resp.json()
                return data if isinstance(data, dict) else {}
            except (requests.RequestsError, ValueError) as e:
                logger.warning(f"JSON请求失败(第{attempt + 1}次): {url} - {e}")
                if attempt == self._retry - 1:
                    raise e
        raise RuntimeError("unreachable")

    def _headers(self, referer: str | None = None, accept_json: bool = False) -> Dict[str, str]:
        """构造请求头"""
        accept: str = "application/json, text/plain, */*" if accept_json else (
            "text/html,application/xhtml+xml,application/xml;q=0.9,*/*;q=0.8"
        )
        return {
            "User-Agent": self._ua,
            "Accept": accept,
            "Accept-Language": "zh-TW,zh;q=0.9,en;q=0.8",
            "Referer": referer or f"{self.BASE_URL}/{self.LOCALE}/ranking/popular",
        }
