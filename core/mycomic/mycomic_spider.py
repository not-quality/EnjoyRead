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

    def __init__(self, timeout: int = 15, retry: int = 3, user_agent: str = "") -> None:
        self._timeout: int = timeout
        self._retry: int = retry
        self._parser: MycomicParser = MycomicParser()
        self._ua: str = user_agent or (
            "Mozilla/5.0 (Windows NT 10.0; Win64; x64) "
            "AppleWebKit/537.36 (KHTML, like Gecko) "
            "Chrome/120.0.0.0 Safari/537.36"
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
        """发送GET请求获取HTML，使用curl_cffi绕过Cloudflare

        Args:
            url: 请求URL
            params: 查询参数

        Returns:
            HTML源码
        """
        for attempt in range(self._retry):
            try:
                resp = requests.get(
                    url, params=params, impersonate="chrome136",
                    timeout=self._timeout,
                    headers={
                        "User-Agent": self._ua,
                        "Accept": "text/html,application/xhtml+xml,application/xml;q=0.9,*/*;q=0.8",
                        "Accept-Language": "zh-CN,zh;q=0.9,en;q=0.8",
                    },
                )
                resp.raise_for_status()
                resp.encoding = "utf-8"
                return resp.text
            except requests.RequestsError as e:
                logger.warning(f"请求失败(第{attempt+1}次): {url} - {e}")
                if attempt == self._retry - 1:
                    raise e
        raise RuntimeError("unreachable")
