"""爬虫抽象基类"""

from abc import ABC, abstractmethod
from typing import Dict, List

from models.comic_item import ComicItem
from models.comic_detail import ComicDetail


class BaseSpider(ABC):
    """漫画源爬虫抽象基类，所有新漫画源需继承并实现此类"""

    @abstractmethod
    def search(self, keyword: str) -> List[ComicItem]:
        """搜索漫画，传入关键词，返回漫画条目列表"""

    @abstractmethod
    def get_detail(self, comic_id: str) -> ComicDetail:
        """获取漫画详情（含章节列表）"""

    @abstractmethod
    def get_chapter_images(self, chapter_id: str, comic_title: str = "", chapter_title: str = "") -> List[str]:
        """获取章节的所有漫画图片URL列表"""

    def get_image_headers(self, url: str) -> Dict[str, str]:
        """获取图片URL对应的自定义请求头（如ticket认证），默认无"""
        return {}

    @property
    @abstractmethod
    def source_name(self) -> str:
        """数据源名称"""
