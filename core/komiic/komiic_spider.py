"""komiic.com 爬虫实现"""

import logging
from typing import Any, Dict, List, Optional

import requests

from src.spider.base_spider import BaseSpider
from models.comic_item import ComicItem
from models.comic_detail import ComicDetail
from store.cookie_manager import CookieManager
from .komiic_parser import KomiicParser

logger: logging.Logger = logging.getLogger(__name__)


class QuotaExceededError(requests.RequestException):
    """日图片配额超限异常"""

    def __init__(self, current: int, limit: int) -> None:
        self.current: int = current
        self.limit: int = limit
        super().__init__(
            f"日图片配额已用完（已查看 {current}/{limit} 页）。"
            f"未登录状态下每个IP每天只能查看 {limit} 页，"
            f"已查看 {current} 页。"
        )

GRAPHQL_QUERIES: Dict[str, str] = {
    "search": """
query searchComicAndAuthorQuery($keyword: String!) {
  searchComicsAndAuthors(keyword: $keyword) {
    comics {
      id title status year imageUrl
      authors { id name __typename }
      categories { id name __typename }
      dateUpdated monthViews views favoriteCount recommendationCount
      lastBookUpdate lastChapterUpdate contentType imageCount isFavorite warnings
      __typename
    }
    __typename
  }
}""",
    "comicById": """
query comicById($comicId: ID!) {
  comicById(comicId: $comicId) {
    id title status year imageUrl
    authors { id name __typename }
    categories { id name __typename }
    dateUpdated views favoriteCount recommendationCount
    lastBookUpdate lastChapterUpdate contentType warnings
    __typename
  }
}""",
    "comicDetailedInfo": """
query comicDetailedInfo($comicId: ID!) {
  comicById(comicId: $comicId) {
    description reasons sexyLevel sexyLevelReason sexualContent ntr warnings otherTitles
    __typename
  }
}""",
    "chaptersByComicId": """
query chapterByComicId($comicId: ID!) {
  chaptersByComicId(comicId: $comicId) {
    id serial type dateCreated dateUpdated size
    __typename
  }
}""",
    "imagesByChapterId": """
query imagesByChapterId($chapterId: ID!) {
  imagesByChapterId(chapterId: $chapterId) {
    id kid height width
    __typename
  }
}""",
    "getImageTickets": """
query getImageTickets($kids: [String!]!) {
  getImageTickets(kids: $kids) {
    url ticket kid width height expiresAt
    __typename
  }
}""",
}

TICKET_BATCH_SIZE: int = 20


class KomiicSpider(BaseSpider):
    """komiic.com 漫画源爬虫"""

    BASE_URL: str = "https://komiic.com"

    def __init__(self, timeout: int = 15, retry: int = 3, user_agent: str = "",
                 cookie_manager: Optional[CookieManager] = None) -> None:
        self._timeout: int = timeout
        self._retry: int = retry
        self._parser: KomiicParser = KomiicParser()
        self._ua: str = user_agent or (
            "Mozilla/5.0 (Windows NT 10.0; Win64; x64) "
            "AppleWebKit/537.36 (KHTML, like Gecko) "
            "Chrome/136.0.0.0 Safari/537.36"
        )
        self._cookie_manager: Optional[CookieManager] = cookie_manager
        self._cookie: str = ""
        self._session: requests.Session = requests.Session()
        self._session.headers.update({
            "User-Agent": self._ua,
            "Accept": "application/json",
            "Accept-Language": "zh-CN,zh;q=0.9",
            "Content-Type": "application/json",
        })
        self._image_tickets: Dict[str, str] = {}
        self._load_cookie()

    @property
    def source_name(self) -> str:
        return "komiic"

    def get_http_session(self):
        return self._session

    def _load_cookie(self) -> None:
        if self._cookie_manager is None:
            return
        cookie = self._cookie_manager.get_cookie("komiic")
        if cookie:
            self._cookie = cookie
            self._attach_cookie()
            logger.info("已加载 komiic cookie")

    def _attach_cookie(self) -> None:
        self._session.headers["Cookie"] = self._cookie

    def _clear_cookie(self) -> None:
        self._cookie = ""
        self._session.headers.pop("Cookie", None)
        if self._cookie_manager:
            self._cookie_manager.clear_cookie("komiic")
            logger.info("komiic cookie 已过期，已清空")

    def _handle_cookie_expired(self) -> bool:
        """cookie 过期时清除并返回 True"""
        if self._cookie:
            self._clear_cookie()
            return True
        return False

    def get_image_headers(self, url: str) -> Dict[str, str]:
        ticket: str | None = self._image_tickets.get(url)
        if ticket:
            return {"x-image-ticket": ticket}
        return {}

    def search(self, keyword: str) -> List[ComicItem]:
        data: dict = self._query("searchComicAndAuthorQuery", {
            "keyword": keyword,
        }, GRAPHQL_QUERIES["search"])
        return self._parser.parse_search(data, keyword)

    def get_detail(self, comic_id: str) -> ComicDetail:
        comic_data: dict = self._query("comicById", {
            "comicId": comic_id,
        }, GRAPHQL_QUERIES["comicById"])

        detail_data: dict | None = None
        try:
            detail_data = self._query("comicDetailedInfo", {
                "comicId": comic_id,
            }, GRAPHQL_QUERIES["comicDetailedInfo"])
        except requests.RequestException:
            logger.warning(f"获取漫画[{comic_id}]详细描述失败")

        chapters_resp: dict = self._query("chapterByComicId", {
            "comicId": comic_id,
        }, GRAPHQL_QUERIES["chaptersByComicId"])
        chapters_raw: List[dict] = chapters_resp.get("chaptersByComicId", []) or []

        return self._parser.parse_detail(comic_data, detail_data, chapters_raw)

    def get_chapter_images(self, chapter_id: str, comic_title: str = "", chapter_title: str = "") -> List[str]:
        images_resp: dict = self._query("imagesByChapterId", {
            "chapterId": chapter_id,
        }, GRAPHQL_QUERIES["imagesByChapterId"])
        images: List[dict] = images_resp.get("imagesByChapterId", []) or []
        if not images:
            return []

        kids: List[str] = [str(img.get("kid", "")) for img in images if img.get("kid")]
        if not kids:
            return []

        all_tickets: List[dict] = []
        for i in range(0, len(kids), TICKET_BATCH_SIZE):
            batch: List[str] = kids[i:i + TICKET_BATCH_SIZE]
            ticket_resp: dict = self._query("getImageTickets", {
                "kids": batch,
            }, GRAPHQL_QUERIES["getImageTickets"])
            tickets: list = ticket_resp.get("getImageTickets", []) or []
            if isinstance(tickets, list):
                all_tickets.extend(tickets)

        urls, ticket_map = self._parser.parse_chapter_images(images, all_tickets, comic_title, chapter_title)
        self._image_tickets.update(ticket_map)
        return urls

    def _query(self, operation_name: str, variables: dict, query: str) -> dict:
        body: Dict[str, Any] = {
            "operationName": operation_name,
            "variables": variables,
            "query": query,
        }
        for attempt in range(self._retry):
            try:
                resp = self._session.post(
                    f"{self.BASE_URL}/api/query",
                    json=body,
                    timeout=self._timeout,
                    headers={
                        "Origin": self.BASE_URL,
                        "Referer": self.BASE_URL,
                    },
                )
                resp.raise_for_status()
                result: dict = resp.json()
                if "errors" in result:
                    for err in result["errors"]:
                        ext = (err.get("extensions") or {})
                        if ext.get("code") == "QUOTA_EXCEEDED":
                            raise QuotaExceededError(
                                current=int(ext.get("current", 0)),
                                limit=int(ext.get("limit", 0)),
                            )
                    if self._handle_cookie_expired():
                        continue
                    error_msg: str = str(result["errors"])
                    raise requests.RequestException(f"GraphQL error: {error_msg}")
                return result.get("data", {}) or {}
            except QuotaExceededError:
                raise
            except requests.RequestException as e:
                if self._handle_cookie_expired():
                    continue
                logger.warning(f"GraphQL请求失败(第{attempt+1}次): {operation_name} - {e}")
                if attempt == self._retry - 1:
                    raise e
        raise RuntimeError("unreachable")
