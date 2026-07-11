"""dongmanhi.com 爬虫实现"""

import logging
from typing import Dict, List

from curl_cffi import requests

from models.comic_detail import ComicDetail
from models.comic_item import ComicItem
from src.spider.base_spider import BaseSpider
from .dongmanhi_parser import DongmanhiParser

logger: logging.Logger = logging.getLogger(__name__)


class DongmanhiSpider(BaseSpider):
    """动漫嗨纯 HTML 漫画源爬虫"""

    BASE_URL: str = "https://www.dongmanhi.com"

    def __init__(self, timeout: int = 15, retry: int = 3, user_agent: str = "") -> None:
        """初始化请求配置和 HTML 解析器"""
        self._timeout: int = timeout
        self._retry: int = retry
        self._parser: DongmanhiParser = DongmanhiParser()
        self._ua: str = user_agent or (
            "Mozilla/5.0 (Windows NT 10.0; Win64; x64) "
            "AppleWebKit/537.36 (KHTML, like Gecko) "
            "Chrome/136.0.0.0 Safari/537.36"
        )

    @property
    def source_name(self) -> str:
        """返回数据源唯一名称"""
        return "dongmanhi"

    def search(self, keyword: str) -> List[ComicItem]:
        """通过 title 查询参数搜索漫画"""
        clean_keyword: str = keyword.strip()
        if not clean_keyword:
            return []
        html: str = self._fetch(f"{self.BASE_URL}/search", params={"title": clean_keyword})
        return self._parser.parse_search(html, clean_keyword)

    def get_detail(self, comic_id: str) -> ComicDetail:
        """获取漫画详情页及完整章节列表"""
        normalized_id: str = self._normalize_numeric_id(comic_id, "漫画")
        url: str = f"{self.BASE_URL}/manhua/{normalized_id}/"
        html: str = self._fetch(url, referer=self.BASE_URL + "/")
        return self._parser.parse_detail(html, normalized_id)

    def get_chapter_images(self, chapter_id: str, comic_title: str = "", chapter_title: str = "") -> List[str]:
        """获取章节阅读页中的全部原图地址"""
        parts: List[str] = chapter_id.strip("/").split("/")
        if len(parts) != 2:
            raise ValueError("dongmanhi 章节 ID 需要使用 comic_id/chapter_id 格式")
        comic_id: str = self._normalize_numeric_id(parts[0], "漫画")
        chapter_number: str = self._normalize_numeric_id(parts[1], "章节")
        url: str = f"{self.BASE_URL}/manhua/{comic_id}/{chapter_number}.html"
        html: str = self._fetch(url, referer=f"{self.BASE_URL}/manhua/{comic_id}/")
        return self._parser.parse_chapter_images(html, comic_title, chapter_title)

    def get_image_headers(self, url: str) -> Dict[str, str]:
        """为动漫嗨 CDN 图片提供来源页请求头"""
        if "img.dongmanhi.com" in url:
            return {"Referer": self.BASE_URL + "/", "User-Agent": self._ua}
        return {}

    def _fetch(self, url: str, params: Dict[str, str] | None = None, referer: str | None = None) -> str:
        """发送可重试的 Chrome 指纹 GET 请求并返回 UTF-8 HTML"""
        headers: Dict[str, str] = {
            "User-Agent": self._ua,
            "Accept": "text/html,application/xhtml+xml,application/xml;q=0.9,*/*;q=0.8",
            "Accept-Language": "zh-CN,zh;q=0.9,en;q=0.8",
            "Referer": referer or self.BASE_URL + "/",
        }
        for attempt in range(self._retry):
            try:
                # curl_cffi 的 Chrome 指纹与浏览器验证请求保持一致。
                response = requests.get(
                    url,
                    params=params,
                    headers=headers,
                    impersonate="chrome136",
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

    def _normalize_numeric_id(self, value: str, label: str) -> str:
        """验证并规范化站点使用的纯数字标识"""
        normalized: str = str(value).strip().strip("/")
        if not normalized.isdigit():
            raise ValueError(f"dongmanhi {label} ID 必须为纯数字")
        return normalized
