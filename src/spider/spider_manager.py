"""爬虫管理器"""

import logging
from typing import Dict, Optional, List

from src.spider.base_spider import BaseSpider
from models.comic_item import ComicItem
from models.comic_detail import ComicDetail

logger: logging.Logger = logging.getLogger(__name__)


class SpiderManager:
    """管理所有漫画源爬虫，提供统一的调用接口"""

    def __init__(self) -> None:
        self._spiders: Dict[str, BaseSpider] = {}

    def register(self, spider: BaseSpider) -> None:
        """注册爬虫

        Args:
            spider: 爬虫实例
        """
        name: str = spider.source_name
        self._spiders[name] = spider
        logger.info(f"注册爬虫: {name}")

    def get(self, source: str) -> Optional[BaseSpider]:
        """获取指定源的爬虫

        Args:
            source: 数据源名称

        Returns:
            爬虫实例，不存在返回None
        """
        return self._spiders.get(source)

    def search(self, source: str, keyword: str) -> List[ComicItem]:
        """通过指定源搜索漫画

        Args:
            source: 数据源名称
            keyword: 搜索关键词

        Returns:
            漫画条目列表
        """
        spider: Optional[BaseSpider] = self.get(source)
        if not spider:
            logger.error(f"未找到数据源: {source}")
            return []
        return spider.search(keyword)

    def get_detail(self, source: str, comic_id: str) -> Optional[ComicDetail]:
        """通过指定源获取漫画详情

        Args:
            source: 数据源名称
            comic_id: 漫画ID

        Returns:
            漫画详情
        """
        spider: Optional[BaseSpider] = self.get(source)
        if not spider:
            logger.error(f"未找到数据源: {source}")
            return None
        return spider.get_detail(comic_id)

    def get_chapter_images(self, source: str, chapter_id: str,
                           comic_title: str = "", chapter_title: str = "") -> List[str]:
        """通过指定源获取章节图片URL列表

        Args:
            source: 数据源名称
            chapter_id: 章节ID
            comic_title: 漫画名（用于日志）
            chapter_title: 章节名（用于日志）

        Returns:
            图片URL列表
        """
        spider: Optional[BaseSpider] = self.get(source)
        if not spider:
            logger.error(f"未找到数据源: {source}")
            return []
        return spider.get_chapter_images(chapter_id, comic_title, chapter_title)

    @property
    def sources(self) -> List[str]:
        """已注册的数据源名称列表"""
        return list(self._spiders.keys())
