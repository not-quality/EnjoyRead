"""mangabz.com 爬虫实现"""

import logging
from typing import Dict, List

from curl_cffi import requests

from models.comic_detail import ComicDetail
from models.comic_item import ComicItem
from src.spider.base_spider import BaseSpider
from .mangabz_parser import MangabzParser

logger: logging.Logger = logging.getLogger(__name__)


class MangabzSpider(BaseSpider):
    """mangabz.com 漫画源爬虫"""

    BASE_URL: str = "https://www.mangabz.com"

    def __init__(self, timeout: int = 15, retry: int = 3, user_agent: str = "") -> None:
        self._timeout: int = timeout
        self._retry: int = retry
        self._parser: MangabzParser = MangabzParser()
        self._ua: str = user_agent or (
            "Mozilla/5.0 (Windows NT 10.0; Win64; x64) "
            "AppleWebKit/537.36 (KHTML, like Gecko) "
            "Chrome/136.0.0.0 Safari/537.36"
        )
        self._image_referers: Dict[str, str] = {}

    @property
    def source_name(self) -> str:
        return "mangabz"

    def get_image_headers(self, url: str) -> Dict[str, str]:
        if "mangabz.com" in url:
            referer: str = self._image_referers.get(url, self.BASE_URL + "/")
            return {"Referer": referer}
        return {}

    def search(self, keyword: str) -> List[ComicItem]:
        html: str = self._fetch(f"{self.BASE_URL}/search", params={"title": keyword})
        return self._parser.parse_search(html, keyword)

    def get_detail(self, comic_id: str) -> ComicDetail:
        html: str = self._fetch(f"{self.BASE_URL}/{comic_id}bz/")
        return self._parser.parse_detail(html, comic_id)

    def get_chapter_images(self, chapter_id: str, comic_title: str = "", chapter_title: str = "") -> List[str]:
        chapter_url: str = f"{self.BASE_URL}/m{chapter_id}/"
        html: str = self._fetch(chapter_url)
        image_count, cid, referer = self._parser.parse_chapter_meta(html)
        if not cid:
            cid = chapter_id
        if image_count <= 0:
            return []

        images: List[str] = []
        for page in range(1, image_count + 1):
            script: str = self._fetch(
                f"{chapter_url}chapterimage.ashx",
                params={"cid": cid, "page": page},
                referer=referer,
            )
            page_images: List[str] = self._parser.parse_chapter_image_response(script)
            if page_images:
                image_url = page_images[0]
                if image_url not in images:
                    images.append(image_url)
                    self._image_referers[image_url] = referer

        prefix = f"[{comic_title}] [{chapter_title}] " if comic_title else ""
        logger.info(f"{prefix}从网络提取到{len(images)}张漫画图片")
        return images

    def _fetch(self, url: str, params: dict | None = None, referer: str | None = None) -> str:
        for attempt in range(self._retry):
            try:
                resp = requests.get(
                    url,
                    params=params,
                    impersonate="chrome136",
                    timeout=self._timeout,
                    headers={
                        "User-Agent": self._ua,
                        "Accept": "text/html,application/xhtml+xml,application/xml;q=0.9,*/*;q=0.8",
                        "Accept-Language": "zh-CN,zh;q=0.9,en;q=0.8",
                        "Referer": referer or self.BASE_URL + "/",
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
