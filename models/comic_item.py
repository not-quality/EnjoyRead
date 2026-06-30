"""漫画搜索结果条目数据模型"""

from dataclasses import dataclass, field


@dataclass
class ComicItem:
    """搜索结果中的漫画条目"""

    comic_id: str
    title: str
    cover_url: str
    latest_chapter: str = ""
    source: str = ""
