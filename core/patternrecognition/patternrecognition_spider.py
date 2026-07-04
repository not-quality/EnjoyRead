"""patternrecognition.cn 爬虫实现"""

import logging
from typing import Dict, List
from urllib.parse import quote

from curl_cffi import requests

from models.comic_detail import ComicDetail
from models.comic_item import ComicItem
from src.spider.base_spider import BaseSpider
from .patternrecognition_parser import PatternRecognitionParser

logger: logging.Logger = logging.getLogger(__name__)


class PatternRecognitionSpider(BaseSpider):
    """patternrecognition.cn 漫画源爬虫"""

    BASE_URL: str = "https://www.patternrecognition.cn"

    def __init__(self, timeout: int = 15, retry: int = 3, user_agent: str = "") -> None:
        self._timeout: int = timeout
        self._retry: int = retry
        self._parser: PatternRecognitionParser = PatternRecognitionParser()
        self._ua: str = user_agent or (
            "Mozilla/5.0 (Windows NT 10.0; Win64; x64) "
            "AppleWebKit/537.36 (KHTML, like Gecko) "
            "Chrome/136.0.0.0 Safari/537.36"
        )

    @property
    def source_name(self) -> str:
        return "patternrecognition"

    def get_image_headers(self, url: str) -> Dict[str, str]:
        if "content.mkzcdn.com" in url:
            return {}
        if "patternrecognition.cn" in url:
            return {"Referer": self.BASE_URL + "/"}
        return {}

    def search(self, keyword: str) -> List[ComicItem]:
        encoded_keyword: str = quote(keyword.strip(), safe="")
        url: str = f"{self.BASE_URL}/search/{encoded_keyword}/"
        html: str = self._fetch(url)
        return self._parser.parse_search(html, keyword)

    def get_detail(self, comic_id: str) -> ComicDetail:
        url: str = f"{self.BASE_URL}/book/{comic_id}/"
        html: str = self._fetch(url)
        return self._parser.parse_detail(html, comic_id)

    def get_chapter_images(self, chapter_id: str, comic_title: str = "", chapter_title: str = "") -> List[str]:
        if "/" in chapter_id:
            path: str = chapter_id
        else:
            raise ValueError("patternrecognition 章节 ID 需要包含 book_id/chapter_id")
        url: str = f"{self.BASE_URL}/chapter/{path}.html"
        html: str = self._fetch(url)
        return self._parser.parse_chapter_images(html, comic_title, chapter_title)

    def _fetch(self, url: str) -> str:
        """发送 GET 请求获取 HTML"""
        for attempt in range(self._retry):
            try:
                resp = requests.get(
                    url,
                    impersonate="chrome136",
                    timeout=self._timeout,
                    headers={
                        "User-Agent": self._ua,
                        "Accept": "text/html,application/xhtml+xml,application/xml;q=0.9,*/*;q=0.8",
                        "Accept-Language": "zh-CN,zh;q=0.9,en;q=0.8",
                        "Referer": self.BASE_URL + "/",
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
