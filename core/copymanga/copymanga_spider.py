"""2026copy.com 拷贝漫画爬虫实现"""

import logging
import time
from typing import Dict, List

from curl_cffi import requests

from models.comic_detail import ComicDetail
from models.comic_item import ComicItem
from src.spider.base_spider import BaseSpider
from .copymanga_parser import CopymangaParser

logger: logging.Logger = logging.getLogger(__name__)


class CopymangaSpider(BaseSpider):
    """拷贝漫画 API + HTML 混合爬虫"""

    BASE_URL: str = "https://www.2026copy.com"
    SEARCH_API: str = "https://www.2026copy.com/api/kb/web/searchci/comics"
    SEARCH_LIMIT: int = 12
    SEARCH_MAX_RESULTS: int = 60
    PLATFORM: int = 2

    def __init__(self, timeout: int = 15, retry: int = 3, user_agent: str = "") -> None:
        """初始化请求配置和解析器"""
        self._timeout: int = timeout
        self._retry: int = retry
        self._parser: CopymangaParser = CopymangaParser()
        self._session = requests.Session(impersonate="chrome136")
        self._ua: str = user_agent or (
            "Mozilla/5.0 (Windows NT 10.0; Win64; x64) "
            "AppleWebKit/537.36 (KHTML, like Gecko) "
            "Chrome/136.0.0.0 Safari/537.36"
        )

    @property
    def source_name(self) -> str:
        """返回数据源唯一名称"""
        return "copymanga"

    def search(self, keyword: str) -> List[ComicItem]:
        """通过搜索 API 按关键词检索漫画

        Args:
            keyword: 搜索关键词

        Returns:
            漫画条目列表
        """
        clean_keyword: str = keyword.strip()
        if not clean_keyword:
            return []
        referer: str = self._parser.build_search_referer(clean_keyword)
        merged: List[ComicItem] = []
        seen: set[str] = set()
        offset: int = 0
        total: int = 0
        while offset < self.SEARCH_MAX_RESULTS:
            data: dict = self._fetch_json(
                self.SEARCH_API,
                params={
                    "offset": offset,
                    "platform": self.PLATFORM,
                    "limit": self.SEARCH_LIMIT,
                    "q": clean_keyword,
                    "q_type": "",
                },
                referer=referer,
            )
            page_items: List[ComicItem] = self._parser.parse_search_json(data, clean_keyword)
            if not page_items:
                break
            for item in page_items:
                if item.comic_id in seen:
                    continue
                merged.append(item)
                seen.add(item.comic_id)
            results: dict = data.get("results") or {}
            total = int(results.get("total") or 0)
            offset += self.SEARCH_LIMIT
            if offset >= total or len(merged) >= self.SEARCH_MAX_RESULTS:
                break
        logger.info(f"搜索[{clean_keyword}]合并获得{len(merged)}条结果")
        return merged

    def get_detail(self, comic_id: str) -> ComicDetail:
        """获取漫画详情与完整章节列表

        Args:
            comic_id: 漫画 path_word

        Returns:
            漫画详情对象
        """
        normalized_id: str = comic_id.strip().strip("/")
        detail_url: str = self._parser.build_comic_url(normalized_id)
        html: str = self._fetch_html(detail_url, referer=self.BASE_URL + "/")
        detail: ComicDetail = self._parser.parse_detail_html(html, normalized_id)
        ccz_key: str = self._parser.extract_decrypt_key(html, "ccz")
        chapter_resp: dict = self._fetch_json(
            f"{self.BASE_URL}/comicdetail/{normalized_id}/chapters",
            referer=detail_url,
        )
        encrypted: str = str((chapter_resp or {}).get("results", ""))
        if chapter_resp.get("code") == 200 and encrypted:
            detail.chapters = self._parser.parse_chapters_payload(encrypted, ccz_key, normalized_id)
        if not detail.chapters and self._retry > 1:
            # 章节接口偶发返回空列表，短暂等待后重试一次。
            time.sleep(1.5)
            chapter_resp = self._fetch_json(
                f"{self.BASE_URL}/comicdetail/{normalized_id}/chapters",
                referer=detail_url,
            )
            encrypted = str((chapter_resp or {}).get("results", ""))
            if chapter_resp.get("code") == 200 and encrypted:
                detail.chapters = self._parser.parse_chapters_payload(encrypted, ccz_key, normalized_id)
        if not detail.chapters:
            logger.warning(f"拷贝漫画章节列表为空: {normalized_id}")
        return detail

    def get_chapter_images(self, chapter_id: str, comic_title: str = "", chapter_title: str = "") -> List[str]:
        """获取章节阅读页中的全部图片地址

        Args:
            chapter_id: 章节 ID，格式为 path_word/chapter_uuid
            comic_title: 漫画名（用于日志）
            chapter_title: 章节名（用于日志）

        Returns:
            图片 URL 列表
        """
        parts: List[str] = chapter_id.strip("/").split("/", 1)
        if len(parts) != 2 or not parts[0] or not parts[1]:
            raise ValueError("copymanga 章节 ID 需要使用 path_word/chapter_uuid 格式")
        comic_path, chapter_uuid = parts
        chapter_url: str = f"{self.BASE_URL}/comic/{comic_path}/chapter/{chapter_uuid}"
        html: str = self._fetch_html(chapter_url, referer=self._parser.build_comic_url(comic_path))
        images: List[str] = self._parser.parse_chapter_images_html(html)
        if comic_title or chapter_title:
            logger.info(f"从网络提取到 {len(images)} 张漫画图片: {comic_title} / {chapter_title}")
        return images

    def get_image_headers(self, url: str) -> Dict[str, str]:
        """为拷贝漫画 CDN 图片提供来源页请求头"""
        if "mangafunb.fun" in url:
            return {"Referer": self.BASE_URL + "/", "User-Agent": self._ua}
        return {}

    def _fetch_html(self, url: str, params: Dict[str, str] | None = None, referer: str | None = None) -> str:
        """发送可重试的 HTML GET 请求"""
        for attempt in range(self._retry):
            try:
                response = self._session.get(
                    url,
                    params=params,
                    headers=self._headers(referer=referer, accept_json=False),
                    timeout=self._timeout,
                )
                response.raise_for_status()
                response.encoding = "utf-8"
                return response.text
            except requests.RequestsError as error:
                logger.warning(f"请求失败(第{attempt + 1}次): {url} - {error}")
                if attempt == self._retry - 1:
                    raise error
        raise RuntimeError("unreachable")

    def _fetch_json(self, url: str, params: Dict[str, str] | int | None = None, referer: str | None = None) -> dict:
        """发送可重试的 JSON GET 请求"""
        for attempt in range(self._retry):
            try:
                response = self._session.get(
                    url,
                    params=params,
                    headers=self._headers(referer=referer, accept_json=True),
                    timeout=self._timeout,
                )
                response.raise_for_status()
                data = response.json()
                return data if isinstance(data, dict) else {}
            except (requests.RequestsError, ValueError) as error:
                logger.warning(f"API请求失败(第{attempt+1}次): {url} - {error}")
                if attempt == self._retry - 1:
                    raise error
        raise RuntimeError("unreachable")

    def _headers(self, referer: str | None = None, accept_json: bool = False) -> Dict[str, str]:
        """构造拷贝漫画通用请求头"""
        accept: str = "application/json, text/plain, */*" if accept_json else (
            "text/html,application/xhtml+xml,application/xml;q=0.9,*/*;q=0.8"
        )
        headers: Dict[str, str] = {
            "User-Agent": self._ua,
            "Accept": accept,
            "Accept-Language": "zh-CN,zh;q=0.9,en;q=0.8",
            "Referer": referer or self.BASE_URL + "/",
        }
        if accept_json:
            headers["Content-Type"] = "application/x-www-form-urlencoded;charset=UTF-8"
        return headers
