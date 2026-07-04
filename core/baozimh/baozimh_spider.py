"""baozimh.org 爬虫实现"""

import logging
from typing import Dict, List
from urllib.parse import quote

from curl_cffi import requests

from models.comic_detail import ComicDetail
from models.comic_item import ComicItem
from src.spider.base_spider import BaseSpider
from .baozimh_parser import BaozimhParser

logger: logging.Logger = logging.getLogger(__name__)


class BaozimhSpider(BaseSpider):
    """包子漫画爬虫"""

    BASE_URL: str = "https://baozimh.org"
    API_URL: str = "https://v2.apikk.top"

    def __init__(self, timeout: int = 15, retry: int = 3, user_agent: str = "") -> None:
        self._timeout: int = timeout
        self._retry: int = retry
        self._parser: BaozimhParser = BaozimhParser()
        self._ua: str = user_agent or (
            "Mozilla/5.0 (Windows NT 10.0; Win64; x64) "
            "AppleWebKit/537.36 (KHTML, like Gecko) "
            "Chrome/136.0.0.0 Safari/537.36"
        )

    @property
    def source_name(self) -> str:
        return "baozimh"

    def get_image_headers(self, url: str) -> Dict[str, str]:
        if any(host in url for host in ("g-mh.online", "1.6wm.top", "baozimh.org")):
            return {"Referer": self.BASE_URL + "/"}
        return {}

    def search(self, keyword: str) -> List[ComicItem]:
        encoded_keyword: str = quote(keyword.strip(), safe="")
        html: str = self._fetch_html(f"{self.BASE_URL}/s/{encoded_keyword}")
        return self._parser.parse_search(html, keyword)

    def get_detail(self, comic_id: str) -> ComicDetail:
        html: str = self._fetch_html(f"{self.BASE_URL}/manga/{comic_id}")
        mid: str = self._parser.extract_mid(html)
        api_data: dict | None = None
        if mid:
            resp: dict = self._fetch_json(
                f"{self.API_URL}/api/manga/get",
                params={"mid": mid},
                referer=f"{self.BASE_URL}/manga/{comic_id}",
            )
            if resp.get("status") and isinstance(resp.get("data"), dict):
                api_data = resp["data"]
        return self._parser.parse_detail(html, comic_id, api_data)

    def get_chapter_images(self, chapter_id: str, comic_title: str = "", chapter_title: str = "") -> List[str]:
        parts: list[str] = chapter_id.split("/", 1)
        if len(parts) != 2 or not parts[0] or not parts[1]:
            raise ValueError("baozimh 章节 ID 需要使用 {mid}/{chapter_id} 格式")
        mid, cid = parts
        resp: dict = self._fetch_json(
            f"{self.API_URL}/api/v2/chapter/getinfo",
            params={"m": mid, "c": cid},
            referer=self.BASE_URL + "/",
        )
        if not resp.get("status") or not isinstance(resp.get("data"), dict):
            return []
        return self._parser.parse_chapter_images(resp["data"], comic_title, chapter_title)

    def _fetch_html(self, url: str, params: dict | None = None, referer: str | None = None) -> str:
        for attempt in range(self._retry):
            try:
                resp = requests.get(
                    url,
                    params=params,
                    impersonate="chrome136",
                    timeout=self._timeout,
                    headers=self._headers(referer=referer, accept_json=False),
                )
                resp.raise_for_status()
                resp.encoding = "utf-8"
                return resp.text
            except requests.RequestsError as e:
                logger.warning(f"请求失败(第{attempt+1}次): {url} - {e}")
                if attempt == self._retry - 1:
                    raise e
        raise RuntimeError("unreachable")

    def _fetch_json(self, url: str, params: dict | None = None, referer: str | None = None) -> dict:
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
                logger.warning(f"API请求失败(第{attempt+1}次): {url} - {e}")
                if attempt == self._retry - 1:
                    raise e
        raise RuntimeError("unreachable")

    def _headers(self, referer: str | None = None, accept_json: bool = False) -> Dict[str, str]:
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
            headers["Origin"] = self.BASE_URL
        return headers

