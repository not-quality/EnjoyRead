"""漫画详情 + 章节列表数据模型"""

from dataclasses import dataclass, field

from utils.text_cleaner import normalize_whitespace


@dataclass
class ChapterItem:
    """章节条目"""

    chapter_id: str
    title: str
    url: str


@dataclass
class ComicDetail:
    """漫画完整详情"""

    comic_id: str
    title: str
    author: str = ""
    cover_url: str = ""
    description: str = ""
    tags: list[str] = field(default_factory=list)
    country: str = ""
    year: str = ""
    status: str = ""
    chapters: list[ChapterItem] = field(default_factory=list)
    source: str = ""

    def __post_init__(self) -> None:
        """清洗详情页标签字段，避免换行符导致 UI 换行"""
        self.author = normalize_whitespace(self.author)
        self.status = normalize_whitespace(self.status)
