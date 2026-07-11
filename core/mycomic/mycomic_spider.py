"""mycomic.com 爬虫实现"""

import logging
from typing import List

from curl_cffi import requests

from src.spider.base_spider import BaseSpider
from models.comic_item import ComicItem
from models.comic_detail import ComicDetail
from .mycomic_parser import MycomicParser

logger: logging.Logger = logging.getLogger(__name__)


class MycomicSpider(BaseSpider):
    """mycomic.com 漫画源爬虫"""

    BASE_URL: str = "https://mycomic.com"
    IMPERSONATE: str = "safari18_0"

    def __init__(self, timeout: int = 15, retry: int = 3, user_agent: str = "") -> None:
        self._timeout: int = timeout
        self._retry: int = retry
        self._parser: MycomicParser = MycomicParser()
        self._session = requests.Session(impersonate=self.IMPERSONATE)
        self._ua: str = user_agent or (
            "Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) "
            "AppleWebKit/605.1.15 (KHTML, like Gecko) "
            "Version/18.0 Safari/605.1.15"
        )

    @property
    def source_name(self) -> str:
        return "mycomic"

    def search(self, keyword: str) -> List[ComicItem]:
        """搜索漫画

        Args:
            keyword: 搜索关键词

        Returns:
            漫画条目列表
        """
        url: str = f"{self.BASE_URL}/comics"
        params: dict = {"q": keyword}
        html: str = self._fetch(url, params=params)
        return self._parser.parse_search(html, keyword)

    def get_detail(self, comic_id: str) -> ComicDetail:
        """获取漫画详情

        Args:
            comic_id: 漫画ID

        Returns:
            漫画详情对象
        """
        url: str = f"{self.BASE_URL}/comics/{comic_id}"
        html: str = self._fetch(url)
        return self._parser.parse_detail(html, comic_id)

    def get_chapter_images(self, chapter_id: str, comic_title: str = "", chapter_title: str = "") -> List[str]:
        """获取章节图片URL列表

        Args:
            chapter_id: 章节ID
            comic_title: 漫画名（用于日志）
            chapter_title: 章节名（用于日志）

        Returns:
            图片URL列表
        """
        url: str = f"{self.BASE_URL}/chapters/{chapter_id}"
        html: str = self._fetch(url)
        return self._parser.parse_chapter_images(html, comic_title, chapter_title)

    def _fetch(self, url: str, params: dict | None = None) -> str:
        """发送GET请求获取HTML，使用 Safari 指纹绕过 Cloudflare

        Args:
            url: 请求URL
            params: 查询参数

        Returns:
            HTML源码
        """
        for attempt in range(self._retry):
            try:
                if attempt == 0 and url != self.BASE_URL + "/":
                    # 先访问首页建立会话，降低 Managed Challenge 触发概率。
                    self._session.get(
                        self.BASE_URL + "/",
                        timeout=self._timeout,
                        headers=self._headers(referer=None),
                    )
                resp = self._session.get(
                    url,
                    params=params,
                    timeout=self._timeout,
                    headers=self._headers(referer=self.BASE_URL + "/"),
                )
                resp.raise_for_status()
                if b"just a moment" in resp.content.lower():
                    raise requests.RequestsError("Cloudflare challenge page")
                resp.encoding = "utf-8"
                return resp.text
            except requests.RequestsError as e:
                logger.warning(f"请求失败(第{attempt+1}次): {url} - {e}")
                if attempt == self._retry - 1:
                    raise e
        raise RuntimeError("unreachable")

    def _headers(self, referer: str | None = None) -> dict[str, str]:
        """构造 mycomic 通用请求头"""
        headers: dict[str, str] = {
            "User-Agent": self._ua,
            "Accept": "text/html,application/xhtml+xml,application/xml;q=0.9,*/*;q=0.8",
            "Accept-Language": "zh-CN,zh;q=0.9,en;q=0.8",
        }
        if referer:
            headers["Referer"] = referer
        return headers
