"""EnjoyRead 主窗口 GUI — 虚拟滚动阅读器 + 圆角主题"""

import asyncio
import json
import logging
import math
import os
import queue
import re
import threading
import time
import webbrowser
from io import BytesIO
from tkinter import Tk, Frame, Entry, Label, Canvas, messagebox, StringVar, Button
from tkinter import ttk
from typing import List, Optional, Dict, Set, Tuple
from PIL import Image, ImageTk, ImageDraw
from curl_cffi import requests as cf_requests
import requests as std_requests
from concurrent.futures import ThreadPoolExecutor

import start
from src.spider.spider_manager import SpiderManager
from core.mycomic.mycomic_spider import MycomicSpider
from core.komiic.komiic_spider import KomiicSpider, QuotaExceededError
from core.mangabz.mangabz_spider import MangabzSpider
from core.gmh.gmh_spider import GmhSpider
from core.baozimh.baozimh_spider import BaozimhSpider
from core.dongmanhi.dongmanhi_spider import DongmanhiSpider
from core.copymanga.copymanga_spider import CopymangaSpider
from core.webtoons.webtoons_spider import WebtoonsSpider
from core.patternrecognition.patternrecognition_spider import PatternRecognitionSpider
from models.comic_item import ComicItem
from models.comic_detail import ComicDetail, ChapterItem
from store.data_saver import DataSaver
from store.cookie_manager import CookieManager
from store.user_cache import UserCacheManager

logger: logging.Logger = logging.getLogger(__name__)

# ========== 常量 ==========
MAX_CONCURRENT_IMAGE: int = 4
BUFFER_PAGES: int = 3
PLACEHOLDER_HEIGHT: int = 600
IMAGE_GAP: int = 0
CHAPTER_TITLE_HEIGHT: int = 40
READER_IMAGE_WIDTH: int = 800
CARD_WIDTH: int = 160
CARD_HEIGHT: int = 260
CARD_GAP: int = 12
NARROW_CARD_COLUMNS: int = 3
MIN_CARD_WIDTH: int = 68
HOME_CARD_ASPECT: float = 200 / 160
SEARCH_CARD_ASPECT: float = 260 / 160
COVER_FILL_RATIO: float = 0.9
COVER_DISPLAY_ASPECT: float = 4 / 3
CARD_TITLE_AREA: int = 42
DETAIL_COVER_MAX_WIDTH: int = 160
DETAIL_COVER_MIN_WIDTH: int = 48
DETAIL_MIN_WIDTH: int = 760
COLLAPSE_ROWS: int = 2  # 搜索结果每源默认显示行数
NAV_WIDTH: int = 140
NAV_COLLAPSED_WIDTH: int = 48
NAV_COLLAPSE_THRESHOLD: int = 768
CHAPTER_BTN_WIDTH: int = 140
CHAPTER_MIN_COLS: int = 2
CHAPTER_BTN_MIN_WIDTH: int = 48
CHAPTER_CELL_GAP: int = 8
CHAPTER_MAX_COLS: int = 6

# ========== 主题色彩 ==========
LIGHT_COLORS = {
    "bg": "#FAFBFC",
    "card_bg": "#FFFFFF",
    "topbar_bg": "#FFFFFF",
    "border": "#E8ECF0",
    "text": "#1F2937",
    "text_secondary": "#6B7280",
    "accent": "#4F8CFF",
    "accent_hover": "#3B7AE8",
    "accent_light": "#EBF2FF",
    "tag_bg": "#F0F4F8",
    "success": "#10B981",
    "success_light": "#ECFDF5",
    "success_light_hover": "#D1FAE5",
    "danger": "#EF4444",
    "danger_light": "#FEE2E2",
    "chapter_btn": "#F5F7FA",
    "chapter_btn_hover": "#E8ECF0",
    "nav_bg": "#FFFFFF",
    "nav_active_bg": "#4F8CFF",
    "nav_active_fg": "#FFFFFF",
    "nav_hover_bg": "#F0F4F8",
    "shadow": "#D0D5DD",
    "card_hover_fill": "#F3F4F6",
}

EYE_COLORS = {
    "bg": "#181A1D",
    "card_bg": "#23262A",
    "topbar_bg": "#202327",
    "border": "#343941",
    "text": "#E5E7EB",
    "text_secondary": "#A8B0BB",
    "accent": "#7AA2F7",
    "accent_hover": "#5F86D8",
    "accent_light": "#1F314F",
    "tag_bg": "#2C3036",
    "success": "#34D399",
    "success_light": "#18382D",
    "success_light_hover": "#1F4A3A",
    "danger": "#F87171",
    "danger_light": "#3A2024",
    "chapter_btn": "#2A2E34",
    "chapter_btn_hover": "#363C45",
    "nav_bg": "#1E2125",
    "nav_active_bg": "#3E5F9E",
    "nav_active_fg": "#FFFFFF",
    "nav_hover_bg": "#2A2F36",
    "shadow": "#111317",
    "card_hover_fill": "#2B3037",
}

COLORS = LIGHT_COLORS.copy()


# ========== 圆角按钮组件 ==========
class RoundedButton(Canvas):
    def __init__(self, parent, text: str = "", command=None,
                 bg: str = COLORS["accent"], fg: str = "#FFFFFF",
                 hover_bg: str = COLORS["accent_hover"],
                 width: int = 80, height: int = 32, radius: int = 8,
                 font: tuple = ("Microsoft YaHei UI", 9), **kwargs):
        parent_bg = COLORS["bg"]
        try:
            parent_bg = parent.cget("bg")
        except Exception:
            pass
        super().__init__(parent, width=width, height=height, highlightthickness=0, bg=parent_bg, **kwargs)
        self._text = text
        self._command = command
        self._bg = bg
        self._bg_active = bg
        self._fg = fg
        self._hover_bg = hover_bg
        self._active = False
        self._width = width
        self._height = height
        self._radius = radius
        self._font = font
        self._draw_button(self._bg)
        self.bind("<Enter>", self._on_enter)
        self.bind("<Leave>", self._on_leave)
        self.bind("<Button-1>", self._on_click)

    def _on_enter(self, _e) -> None:
        if not self._active:
            self._draw_button(self._hover_bg)

    def _on_leave(self, _e) -> None:
        if not self._active:
            self._draw_button(self._bg)

    def _draw_button(self, bg_color: str) -> None:
        self.delete("all")
        r, w, h = self._radius, self._width, self._height
        self.create_arc(0, 0, 2*r, 2*r, start=90, extent=90, fill=bg_color, outline=bg_color)
        self.create_arc(w-2*r, 0, w, 2*r, start=0, extent=90, fill=bg_color, outline=bg_color)
        self.create_arc(0, h-2*r, 2*r, h, start=180, extent=90, fill=bg_color, outline=bg_color)
        self.create_arc(w-2*r, h-2*r, w, h, start=270, extent=90, fill=bg_color, outline=bg_color)
        self.create_rectangle(r, 0, w-r, h, fill=bg_color, outline=bg_color)
        self.create_rectangle(0, r, w, h-r, fill=bg_color, outline=bg_color)
        self.create_text(w//2, h//2, text=self._text, fill=self._fg, font=self._font)

    def _on_click(self, event) -> None:
        if self._command:
            self._command()

    def set_active(self, active: bool) -> None:
        """设置按钮选中态并重绘（选中态使用当前 _bg，禁用 hover 覆盖）"""
        self._active = active
        self._draw_button(self._bg)


# ========== 主题切换图标按钮 ==========
class ThemeIconButton(Canvas):
    """导航栏主题切换图标按钮，浅色模式显示月亮、深色模式显示太阳"""

    def __init__(self, parent, is_dark_mode: bool, command=None, width: int = 36, height: int = 36, radius: int = 8, **kwargs) -> None:
        """初始化主题图标按钮

        Args:
            parent: 父容器
            is_dark_mode: 当前是否为深色/护眼模式
            command: 点击回调
            width: 按钮宽度
            height: 按钮高度
            radius: 圆角半径
        """
        parent_bg: str = COLORS["nav_bg"]
        try:
            parent_bg = parent.cget("bg")
        except Exception:
            pass
        super().__init__(parent, width=width, height=height, highlightthickness=0, bg=parent_bg, cursor="hand2", **kwargs)
        self._is_dark_mode: bool = is_dark_mode
        self._command = command
        self._bg: str = COLORS["tag_bg"]
        self._hover_bg: str = COLORS["chapter_btn_hover"]
        self._width: int = width
        self._height: int = height
        self._radius: int = radius
        self._icon_color: str = "#F59E0B" if is_dark_mode else COLORS["text"]
        self._draw(self._bg)
        self.bind("<Enter>", self._on_enter)
        self.bind("<Leave>", self._on_leave)
        self.bind("<Button-1>", self._on_click)

    def _on_enter(self, _e) -> None:
        """鼠标移入时高亮背景"""
        self._draw(self._hover_bg)

    def _on_leave(self, _e) -> None:
        """鼠标移出时恢复背景"""
        self._draw(self._bg)

    def _on_click(self, _e) -> None:
        """点击触发主题切换"""
        if self._command:
            self._command()

    def _draw_round_rect(self, bg_color: str) -> None:
        """绘制圆角矩形背景"""
        r, w, h = self._radius, self._width, self._height
        self.create_arc(0, 0, 2 * r, 2 * r, start=90, extent=90, fill=bg_color, outline=bg_color)
        self.create_arc(w - 2 * r, 0, w, 2 * r, start=0, extent=90, fill=bg_color, outline=bg_color)
        self.create_arc(0, h - 2 * r, 2 * r, h, start=180, extent=90, fill=bg_color, outline=bg_color)
        self.create_arc(w - 2 * r, h - 2 * r, w, h, start=270, extent=90, fill=bg_color, outline=bg_color)
        self.create_rectangle(r, 0, w - r, h, fill=bg_color, outline=bg_color)
        self.create_rectangle(0, r, w, h - r, fill=bg_color, outline=bg_color)

    def _draw_sun(self, cx: int, cy: int) -> None:
        """绘制太阳图标"""
        color: str = self._icon_color
        self.create_oval(cx - 6, cy - 6, cx + 6, cy + 6, fill=color, outline=color)
        for angle in range(0, 360, 45):
            rad: float = angle * math.pi / 180
            x1: int = cx + int(9 * math.cos(rad))
            y1: int = cy + int(9 * math.sin(rad))
            x2: int = cx + int(13 * math.cos(rad))
            y2: int = cy + int(13 * math.sin(rad))
            self.create_line(x1, y1, x2, y2, fill=color, width=2)

    def _draw_moon(self, cx: int, cy: int, bg_color: str) -> None:
        """绘制月亮图标"""
        color: str = self._icon_color
        self.create_oval(cx - 8, cy - 8, cx + 8, cy + 8, fill=color, outline=color)
        self.create_oval(cx - 1, cy - 9, cx + 11, cy + 9, fill=bg_color, outline=bg_color)

    def _draw(self, bg_color: str) -> None:
        """重绘按钮背景与图标"""
        self.delete("all")
        self._bg = bg_color
        self._draw_round_rect(bg_color)
        cx, cy = self._width // 2, self._height // 2
        if self._is_dark_mode:
            self._draw_sun(cx, cy)
        else:
            self._draw_moon(cx, cy, bg_color)

    def set_dark_mode(self, is_dark_mode: bool) -> None:
        """更新深色模式状态并重绘图标"""
        self._is_dark_mode = is_dark_mode
        self._icon_color = "#F59E0B" if is_dark_mode else COLORS["text"]
        self._draw(self._bg)


# ========== 侧边导航图标按钮（窄屏） ==========
class NavIconButton(Canvas):
    """窄屏左侧导航图标按钮"""

    def __init__(self, parent, icon: str, command=None, width: int = 36, height: int = 36, radius: int = 8, **kwargs) -> None:
        """初始化导航图标按钮

        Args:
            parent: 父容器
            icon: 图标类型 home / sources / config
            command: 点击回调
            width: 按钮宽度
            height: 按钮高度
            radius: 圆角半径
        """
        parent_bg: str = COLORS["nav_bg"]
        try:
            parent_bg = parent.cget("bg")
        except Exception:
            pass
        super().__init__(parent, width=width, height=height, highlightthickness=0, bg=parent_bg, cursor="hand2", **kwargs)
        self._icon: str = icon
        self._command = command
        self._active: bool = False
        self._bg: str = COLORS["tag_bg"]
        self._hover_bg: str = COLORS["chapter_btn_hover"]
        self._active_bg: str = COLORS["nav_active_bg"]
        self._icon_color: str = COLORS["text"]
        self._active_icon_color: str = COLORS["nav_active_fg"]
        self._width: int = width
        self._height: int = height
        self._radius: int = radius
        self._draw(self._bg)
        self.bind("<Enter>", self._on_enter)
        self.bind("<Leave>", self._on_leave)
        self.bind("<Button-1>", self._on_click)

    def _on_enter(self, _e) -> None:
        """鼠标移入高亮"""
        if not self._active:
            self._draw(self._hover_bg)

    def _on_leave(self, _e) -> None:
        """鼠标移出恢复"""
        self._draw(self._active_bg if self._active else self._bg)

    def _on_click(self, _e) -> None:
        """点击触发导航"""
        if self._command:
            self._command()

    def set_active(self, active: bool) -> None:
        """设置选中态"""
        self._active = active
        self._draw(self._active_bg if active else self._bg)

    def _draw_round_rect(self, bg_color: str) -> None:
        """绘制圆角矩形背景"""
        r, w, h = self._radius, self._width, self._height
        self.create_arc(0, 0, 2 * r, 2 * r, start=90, extent=90, fill=bg_color, outline=bg_color)
        self.create_arc(w - 2 * r, 0, w, 2 * r, start=0, extent=90, fill=bg_color, outline=bg_color)
        self.create_arc(0, h - 2 * r, 2 * r, h, start=180, extent=90, fill=bg_color, outline=bg_color)
        self.create_arc(w - 2 * r, h - 2 * r, w, h, start=270, extent=90, fill=bg_color, outline=bg_color)
        self.create_rectangle(r, 0, w - r, h, fill=bg_color, outline=bg_color)
        self.create_rectangle(0, r, w, h - r, fill=bg_color, outline=bg_color)

    def _draw(self, bg_color: str) -> None:
        """重绘按钮背景与图标"""
        self.delete("all")
        self._draw_round_rect(bg_color)
        color = self._active_icon_color if self._active else self._icon_color
        cx, cy = self._width // 2, self._height // 2
        if self._icon == "home":
            self._draw_home(cx, cy, color, bg_color)
        elif self._icon == "sources":
            self._draw_sources(cx, cy, color)
        elif self._icon == "config":
            self._draw_config(cx, cy, color)

    def _draw_home(self, cx: int, cy: int, color: str, bg_color: str) -> None:
        """绘制首页图标（房子）"""
        self.create_polygon(cx, cy - 9, cx - 10, cy - 1, cx + 10, cy - 1, fill=color, outline=color)
        self.create_rectangle(cx - 8, cy - 1, cx + 8, cy + 9, fill=color, outline=color)
        self.create_rectangle(cx - 3, cy + 1, cx + 3, cy + 9, fill=bg_color, outline=bg_color)

    def _draw_sources(self, cx: int, cy: int, color: str) -> None:
        """绘制数据来源图标（地球/网络源）"""
        r = 9
        self.create_oval(cx - r, cy - r, cx + r, cy + r, outline=color, width=2)
        self.create_oval(cx - 4, cy - r, cx + 4, cy + r, outline=color, width=1)
        self.create_arc(cx - r, cy - 3, cx + r, cy + 3, start=0, extent=180, style="arc", outline=color, width=1)
        self.create_arc(cx - r, cy - 3, cx + r, cy + 3, start=180, extent=180, style="arc", outline=color, width=1)
        self.create_line(cx - r + 1, cy, cx + r - 1, cy, fill=color, width=1)

    def _draw_config(self, cx: int, cy: int, color: str) -> None:
        """绘制配置图标（齿轮）"""
        self.create_oval(cx - 7, cy - 7, cx + 7, cy + 7, outline=color, width=2)
        for angle in range(0, 360, 45):
            rad = angle * math.pi / 180
            x1 = cx + int(8 * math.cos(rad))
            y1 = cy + int(8 * math.sin(rad))
            x2 = cx + int(11 * math.cos(rad))
            y2 = cy + int(11 * math.sin(rad))
            self.create_line(x1, y1, x2, y2, fill=color, width=2)


# ========== 侧边导航按钮 ==========
class NavItem(Frame):
    def __init__(self, parent: Frame, text: str, command, **kw) -> None:
        super().__init__(parent, bg=COLORS["nav_bg"], cursor="hand2", padx=2, pady=2, **kw)
        self._active: bool = False
        self._label: Label = Label(
            self, text=text, bg=COLORS["nav_bg"], fg=COLORS["text"],
            font=("Microsoft YaHei UI", 10, "bold"), anchor="center", padx=12, pady=6)
        self._label.pack(fill="x")
        self.bind("<Enter>", self._on_enter)
        self.bind("<Leave>", self._on_leave)
        self._label.bind("<Button-1>", lambda e: command())
        self.bind("<Button-1>", lambda e: command())

    def _on_enter(self, _e) -> None:
        if not self._active:
            self.configure(bg=COLORS["nav_hover_bg"])
            self._label.configure(bg=COLORS["nav_hover_bg"])

    def _on_leave(self, _e) -> None:
        if not self._active:
            self.configure(bg=COLORS["nav_bg"])
            self._label.configure(bg=COLORS["nav_bg"])

    def set_active(self, active: bool) -> None:
        self._active = active
        if active:
            self.configure(bg=COLORS["nav_active_bg"])
            self._label.configure(bg=COLORS["nav_active_bg"], fg=COLORS["nav_active_fg"])
        else:
            self.configure(bg=COLORS["nav_bg"])
            self._label.configure(bg=COLORS["nav_bg"], fg=COLORS["text"])


# ========== 主窗口 ==========
class MainWindow:

    def __init__(self) -> None:
        self._root: Tk = Tk()
        self._root.title(start.WINDOW_TITLE)
        self._root.geometry(f"{start.WINDOW_WIDTH}x{start.WINDOW_HEIGHT}")
        self._root.minsize(start.WINDOW_MIN_WIDTH, start.WINDOW_MIN_HEIGHT)
        self._user_cache: UserCacheManager = UserCacheManager(cache_dir=start.CACHE_DIR)
        self._eye_mode: bool = self._user_cache.get_eye_mode()
        if self._eye_mode:
            COLORS.clear()
            COLORS.update(EYE_COLORS)
        self._root.configure(bg=COLORS["bg"])
        self._current_card_layout: Tuple[int, int, int] = (start.ITEMS_PER_ROW, CARD_WIDTH, CARD_HEIGHT)
        self._current_items_per_row: int = start.ITEMS_PER_ROW
        self._layout_after_id: Optional[str] = None
        self._last_layout_width: int = 0
        self._home_source_entries: List[tuple] = []

        self._manager: SpiderManager = SpiderManager()
        self._data_saver: DataSaver = DataSaver(resource_dir=start.RESOURCE_DIR, data_dir=start.DATA_DIR)
        self._cookie_manager: CookieManager = CookieManager(cookie_dir=start.COOKIE_DIR)

        self._cover_cache: Dict[str, ImageTk.PhotoImage] = {}
        self._cover_placeholder: ImageTk.PhotoImage = self._make_cover_placeholder()
        self._local_cover_cache: Dict[str, ImageTk.PhotoImage] = {}
        self._image_executor: ThreadPoolExecutor = ThreadPoolExecutor(max_workers=start.DOWNLOAD_CONCURRENCY)
        self._cover_executor: ThreadPoolExecutor = ThreadPoolExecutor(max_workers=8)
        self._cover_queue: queue.Queue = queue.Queue()
        self._image_queue: queue.Queue = queue.Queue()

        self._current_view: str = "search"
        self._current_page: str = "home"
        self._current_source: str = start.DEFAULT_SOURCE or "mycomic"
        default_enabled: Set[str] = set(s for s, c in start.SOURCES.items() if c.get("enabled", False))
        self._selected_sources: Set[str] = self._user_cache.load_enabled_sources(
            set(start.SOURCES.keys()), default_enabled)
        self._source_toggle_buttons: Dict[str, RoundedButton] = {}
        self._current_detail: Optional[ComicDetail] = None
        self._search_results: Dict[str, List[ComicItem]] = {}
        self._search_statuses: Dict[str, str] = {}
        self._search_token: int = 0
        self._expanded_sources: Set[str] = set()
        self._list_canvas: Optional[Canvas] = None
        self._chapter_list: List[ChapterItem] = []
        self._current_chapter_idx: int = 0
        self._is_local_detail: bool = False
        self._local_comic_source: str = ""
        self._local_comic_title: str = ""
        self._downloading_chapters: bool = False
        self._download_select_mode: bool = False
        self._selected_chapters: set = set()
        self._chapter_card_refs: dict = {}
        self._shadow_items: dict = {}
        self._hovered_card: Optional[Canvas] = None
        self._detail_cover_photo: Optional[ImageTk.PhotoImage] = None

        # 虚拟滚动阅读器状态
        self._reader_chapters: List[ChapterItem] = []
        self._reader_chapter_idx: int = 0
        self._vs_image_urls: List[str] = []
        self._vs_image_cache: Dict[str, ImageTk.PhotoImage] = {}
        self._vs_loaded: Set[int] = set()
        self._vs_loading: Set[int] = set()
        self._vs_slot_heights: List[int] = []
        self._vs_slot_y: List[int] = []
        self._vs_slot_canvas_ids: Dict[int, int] = {}
        self._vs_slot_text_ids: Dict[int, int] = {}
        self._vs_visible: Set[int] = set()
        self._vs_title_items: List[Tuple[int, str]] = []
        self._vs_title_ids: Dict[int, int] = {}
        self._vs_next_loading: bool = False
        self._reader_canvas: Optional[Canvas] = None

        self._setup_spiders()
        self._build_layout()
        self._start_pollers()

    def _make_cover_placeholder(self, width: int = CARD_WIDTH - 10, height: int = 180) -> ImageTk.PhotoImage:
        """生成指定尺寸的封面占位图"""
        color = (48, 52, 60) if self._eye_mode else (220, 224, 230)
        placeholder_img = Image.new("RGB", (max(width, 1), max(height, 1)), color)
        return ImageTk.PhotoImage(placeholder_img)

    def _calc_cover_width(self, card_w: int) -> int:
        """计算封面展示宽度（卡片宽度的90%）"""
        return max(int(card_w * COVER_FILL_RATIO), 24)

    def _calc_cover_display_height(self, card_w: int) -> int:
        """根据封面宽度计算展示高度（保持比例，不裁剪）"""
        return max(int(self._calc_cover_width(card_w) * COVER_DISPLAY_ASPECT), 24)

    def _calc_cover_size(self, card_w: int, card_h: int = 0) -> Tuple[int, int, int]:
        """计算封面展示尺寸，返回 (封面宽, 封面高, 封面中心Y)"""
        cover_w = self._calc_cover_width(card_w)
        cover_h = self._calc_cover_display_height(card_w)
        cover_y = 4 + cover_h // 2
        return cover_w, cover_h, cover_y

    def _calc_search_card_height(self, card_w: int) -> int:
        """根据卡片宽度计算搜索卡片总高度（封面完整展示 + 标题区）"""
        return self._calc_cover_display_height(card_w) + CARD_TITLE_AREA + 12

    def _resize_cover_image(self, img: Image.Image, card_w: int, card_h: int = 0) -> Image.Image:
        """将封面图缩放至卡片宽度的90%，高度按比例完整展示"""
        cover_w = self._calc_cover_width(card_w)
        src = img.copy()
        scaled_h = max(int(src.height * cover_w / max(src.width, 1)), 1)
        return src.resize((cover_w, scaled_h), Image.Resampling.LANCZOS)

    def _calc_detail_cover_width(self, content_width: int) -> int:
        """计算详情页封面展示宽度（窄屏时随页面宽度缩小）"""
        if content_width >= 560:
            return max(DETAIL_COVER_MIN_WIDTH, min(DETAIL_COVER_MAX_WIDTH, int(content_width * COVER_FILL_RATIO)))
        if content_width >= 400:
            return max(DETAIL_COVER_MIN_WIDTH, min(120, int(content_width * 0.72)))
        return max(DETAIL_COVER_MIN_WIDTH, min(96, int(content_width * 0.58)))

    def _prepare_detail_cover_photo(self, img: Image.Image, content_width: int) -> ImageTk.PhotoImage:
        """缩放详情页封面图，保持比例且不裁剪"""
        max_w = self._calc_detail_cover_width(content_width)
        src = img.copy()
        scaled_h = max(int(src.height * max_w / max(src.width, 1)), 1)
        return ImageTk.PhotoImage(src.resize((max_w, scaled_h), Image.Resampling.LANCZOS))

    def _setup_spiders(self) -> None:
        """注册全部爬虫，搜索时由 _selected_sources 决定启用哪些源"""
        self._manager.register(MycomicSpider(
            timeout=start.REQUEST_TIMEOUT, retry=start.REQUEST_RETRY, user_agent=start.USER_AGENT))
        self._manager.register(KomiicSpider(
            timeout=start.REQUEST_TIMEOUT, retry=start.REQUEST_RETRY, user_agent=start.USER_AGENT,
            cookie_manager=self._cookie_manager))
        self._manager.register(PatternRecognitionSpider(
            timeout=start.REQUEST_TIMEOUT, retry=start.REQUEST_RETRY, user_agent=start.USER_AGENT))
        self._manager.register(MangabzSpider(
            timeout=start.REQUEST_TIMEOUT, retry=start.REQUEST_RETRY, user_agent=start.USER_AGENT))
        self._manager.register(GmhSpider(
            timeout=start.REQUEST_TIMEOUT, retry=start.REQUEST_RETRY, user_agent=start.USER_AGENT))
        self._manager.register(BaozimhSpider(
            timeout=start.REQUEST_TIMEOUT, retry=start.REQUEST_RETRY, user_agent=start.USER_AGENT))
        self._manager.register(DongmanhiSpider(
            timeout=start.REQUEST_TIMEOUT, retry=start.REQUEST_RETRY, user_agent=start.USER_AGENT))
        self._manager.register(CopymangaSpider(
            timeout=start.REQUEST_TIMEOUT, retry=start.REQUEST_RETRY, user_agent=start.USER_AGENT))
        self._manager.register(WebtoonsSpider(
            timeout=start.REQUEST_TIMEOUT, retry=start.REQUEST_RETRY, user_agent=start.USER_AGENT,
            s2t_search=start.SOURCES.get("webtoons", {}).get("s2t_search", True)))

    # ==================== 顶部栏 ====================

    def _build_topbar(self, parent: Frame) -> None:
        """在右侧内容区顶部构建搜索栏"""
        self._topbar_wrapper: Frame = Frame(parent, bg=COLORS["topbar_bg"])
        self._topbar_wrapper.pack(fill="x", side="top")
        topbar: Frame = Frame(self._topbar_wrapper, bg=COLORS["topbar_bg"], padx=16, pady=10)
        topbar.pack(fill="x")
        Frame(self._topbar_wrapper, bg=COLORS["border"], height=1).pack(fill="x")

        # 右：返回、搜索按钮、搜索框（先 pack 右侧，保证左对齐控件在左边）
        RoundedButton(topbar, text="返回", command=self._on_back, width=64, height=30, radius=6,
                      bg=COLORS["tag_bg"], fg=COLORS["text"], hover_bg=COLORS["chapter_btn_hover"],
                      font=("Microsoft YaHei UI", 9)).pack(side="right", padx=(8, 0))
        RoundedButton(topbar, text="搜索", command=self._on_search, width=64, height=30, radius=6,
                      bg=COLORS["accent"], fg="#FFFFFF", hover_bg=COLORS["accent_hover"],
                      font=("Microsoft YaHei UI", 9)).pack(side="right", padx=(10, 0))

        search_frame: Frame = Frame(topbar, bg=COLORS["border"], padx=1, pady=1)
        search_frame.pack(side="right")
        search_inner: Frame = Frame(search_frame, bg=COLORS["card_bg"])
        search_inner.pack(fill="both", expand=True)
        self._search_entry: Entry = Entry(search_inner, width=28, font=("Microsoft YaHei UI", 10),
                                          relief="flat", bg=COLORS["card_bg"], fg=COLORS["text"],
                                          insertbackground=COLORS["text"])
        self._search_entry.pack(padx=8, pady=4)
        self._search_entry.bind("<Return>", lambda e: self._on_search())
        if start.DEFAULT_KEYWORD:
            self._search_entry.insert(0, start.DEFAULT_KEYWORD)

    def _persist_user_cache(self) -> None:
        """持久化护眼模式与数据源启用状态"""
        self._user_cache.save_all(self._eye_mode, self._selected_sources)

    def _theme_btn_text(self) -> str:
        """护眼模式按钮文字（宽屏导航栏显示）"""
        return "浅色模式" if self._eye_mode else "护眼模式"

    def _build_nav_theme_controls(self) -> None:
        """在「我的配置」下方构建护眼模式切换控件"""
        self._nav_theme_text_item: NavItem = NavItem(
            self._nav_frame, text=self._theme_btn_text(), command=self._on_toggle_eye_mode)
        self._nav_theme_text_item.pack(fill="x", padx=8, pady=2)
        self._nav_theme_icon_btn: ThemeIconButton = ThemeIconButton(
            self._nav_collapsed_bar, is_dark_mode=self._eye_mode, command=self._on_toggle_eye_mode)
        self._nav_theme_icon_btn.pack(padx=6, pady=4)

    def _apply_theme_toggle_layout(self) -> None:
        """更新护眼模式按钮文字与图标状态"""
        if not hasattr(self, "_nav_theme_text_item"):
            return
        text = self._theme_btn_text()
        self._nav_theme_text_item._label.configure(text=text)
        self._nav_theme_icon_btn.set_dark_mode(self._eye_mode)

    # ==================== 主布局（侧边导航 + 右侧顶栏与内容区） ====================

    def _build_layout(self, render_home: bool = True) -> None:
        """构建左侧全高导航 + 右侧顶栏与内容区"""
        self._main_area: Frame = Frame(self._root, bg=COLORS["bg"])
        self._main_area.pack(fill="both", expand=True)
        self._build_nav()
        self._right_area: Frame = Frame(self._main_area, bg=COLORS["bg"])
        self._right_area.pack(side="left", fill="both", expand=True)
        self._build_topbar(self._right_area)
        self._content: Frame = Frame(self._right_area, bg=COLORS["bg"])
        self._content.pack(fill="both", expand=True)
        self._root.bind("<Configure>", self._on_root_configure)
        self._right_area.bind("<Configure>", self._on_content_configure)
        if render_home:
            self._show_home_view()

    def _is_narrow_layout(self) -> bool:
        """当前窗口宽度是否低于导航自动折叠阈值"""
        try:
            return self._root.winfo_width() < NAV_COLLAPSE_THRESHOLD
        except Exception:
            return False

    def _effective_nav_width(self) -> int:
        """当前布局下左侧导航占用的水平宽度"""
        return NAV_COLLAPSED_WIDTH if self._is_narrow_layout() else NAV_WIDTH

    def _content_area_width(self) -> int:
        """计算内容区可用于排列卡片的宽度"""
        try:
            width = self._right_area.winfo_width()
            if width <= 1:
                width = max(self._root.winfo_width() - self._effective_nav_width() - 4, MIN_CARD_WIDTH)
            pad = 16 if self._is_narrow_layout() else 32
            min_width = MIN_CARD_WIDTH * NARROW_CARD_COLUMNS + CARD_GAP * (NARROW_CARD_COLUMNS - 1)
            return max(width - pad, min_width)
        except Exception:
            return max(start.WINDOW_WIDTH - NAV_WIDTH - 32, MIN_CARD_WIDTH * NARROW_CARD_COLUMNS)

    def _calc_card_layout(self, available_width: Optional[int] = None) -> Tuple[int, int, int]:
        """计算卡片网格布局，返回 (列数, 卡片宽度, 搜索卡片高度)"""
        width = available_width if available_width is not None else self._content_area_width()
        if not self._is_narrow_layout():
            card_w = CARD_WIDTH
            cols = max(1, width // (card_w + CARD_GAP))
            return cols, card_w, self._calc_search_card_height(card_w)
        cols = NARROW_CARD_COLUMNS
        gaps = CARD_GAP * (cols - 1)
        card_w = max(MIN_CARD_WIDTH, (width - gaps) // cols)
        card_w = min(card_w, CARD_WIDTH)
        return cols, card_w, self._calc_search_card_height(card_w)

    def _calc_home_card_height(self, card_w: int) -> int:
        """根据卡片宽度计算首页卡片高度（封面完整展示 + 标题）"""
        return self._calc_cover_display_height(card_w) + 28

    def _calc_items_per_row(self, available_width: Optional[int] = None, card_width: int = CARD_WIDTH, gap: int = CARD_GAP) -> int:
        """根据可用宽度计算每行可放置的卡片数量"""
        return self._calc_card_layout(available_width)[0]

    def _update_card_layout_state(self) -> Tuple[int, int, int]:
        """刷新并缓存当前卡片布局参数"""
        layout = self._calc_card_layout()
        self._current_card_layout = layout
        self._current_items_per_row = layout[0]
        card_w, card_h = layout[1], layout[2]
        ph_w = self._calc_cover_width(card_w)
        ph_h = self._calc_cover_display_height(card_w)
        self._cover_placeholder = self._make_cover_placeholder(ph_w, ph_h)
        return layout

    def _card_title_font(self, card_w: int) -> tuple:
        """根据卡片宽度选择标题字号"""
        if card_w < 80:
            return ("Microsoft YaHei UI", 7, "bold")
        if card_w < 110:
            return ("Microsoft YaHei UI", 8, "bold")
        return ("Microsoft YaHei UI", 9, "bold")

    def _detail_typography(self, content_width: int) -> dict:
        """详情页字体与间距随内容区宽度缩放"""
        if content_width >= 560:
            return {
                "title": ("Microsoft YaHei UI", 16, "bold"),
                "meta": ("Microsoft YaHei UI", 9),
                "tag": ("Microsoft YaHei UI", 9),
                "desc": ("Microsoft YaHei UI", 9),
                "chapter": ("Microsoft YaHei UI", 12, "bold"),
                "meta_padx": 8, "meta_pady": 2, "tag_padx": 8, "tag_pady": 2,
                "header_padx": 20, "header_pady": 16, "frame_padx": 16, "section_padx": 20,
            }
        if content_width >= 400:
            return {
                "title": ("Microsoft YaHei UI", 14, "bold"),
                "meta": ("Microsoft YaHei UI", 8),
                "tag": ("Microsoft YaHei UI", 8),
                "desc": ("Microsoft YaHei UI", 8),
                "chapter": ("Microsoft YaHei UI", 11, "bold"),
                "meta_padx": 6, "meta_pady": 2, "tag_padx": 6, "tag_pady": 2,
                "header_padx": 14, "header_pady": 12, "frame_padx": 10, "section_padx": 14,
            }
        return {
            "title": ("Microsoft YaHei UI", 12, "bold"),
            "meta": ("Microsoft YaHei UI", 7),
            "tag": ("Microsoft YaHei UI", 7),
            "desc": ("Microsoft YaHei UI", 7),
            "chapter": ("Microsoft YaHei UI", 10, "bold"),
            "meta_padx": 5, "meta_pady": 1, "tag_padx": 5, "tag_pady": 1,
            "header_padx": 10, "header_pady": 10, "frame_padx": 8, "section_padx": 10,
        }

    def _calc_chapter_layout(self, available_width: Optional[int] = None) -> Tuple[int, int]:
        """计算章节网格列数与按钮宽度，至少两列，页面窄时缩短按钮"""
        width = available_width if available_width is not None else self._content_area_width()
        usable = max(width - 32, CHAPTER_BTN_MIN_WIDTH * CHAPTER_MIN_COLS + CHAPTER_CELL_GAP)
        ch_cols = min(CHAPTER_MAX_COLS, max(CHAPTER_MIN_COLS, usable // (CHAPTER_BTN_MIN_WIDTH + CHAPTER_CELL_GAP)))
        btn_width = (usable - CHAPTER_CELL_GAP * (ch_cols - 1)) // ch_cols
        btn_width = max(CHAPTER_BTN_MIN_WIDTH, min(CHAPTER_BTN_WIDTH, btn_width))
        return ch_cols, btn_width

    def _format_chapter_btn_text(self, title: str, btn_width: int) -> str:
        """根据按钮宽度截短章节标签文字"""
        max_chars = max(3, btn_width // 9)
        if len(title) <= max_chars:
            return title
        return title[: max(2, max_chars - 1)] + "…"

    def _chapter_btn_font(self, btn_width: int) -> tuple:
        """根据按钮宽度选择章节标签字号"""
        if btn_width < 60:
            return ("Microsoft YaHei UI", 7)
        if btn_width < 90:
            return ("Microsoft YaHei UI", 8)
        return ("Microsoft YaHei UI", 9)

    def _calc_chapter_cols(self, available_width: Optional[int] = None) -> int:
        """根据可用宽度计算章节按钮每行列数"""
        return self._calc_chapter_layout(available_width)[0]

    def _build_nav(self) -> None:
        """构建左侧导航栏，窄屏时切换为图标按钮"""
        self._nav_slot: Frame = Frame(self._main_area, bg=COLORS["nav_bg"], width=NAV_WIDTH)
        self._nav_slot.pack(side="left", fill="y")
        self._nav_slot.pack_propagate(False)
        self._nav_border: Frame = Frame(self._main_area, bg=COLORS["border"], width=1)
        self._nav_border.pack(side="left", fill="y")
        self._nav_collapsed_bar: Frame = Frame(self._nav_slot, bg=COLORS["nav_bg"])
        self._nav_frame: Frame = Frame(self._nav_slot, bg=COLORS["nav_bg"])
        Label(self._nav_frame, text="EnjoyRead", bg=COLORS["nav_bg"], fg=COLORS["text"],
              font=("Microsoft YaHei UI", 13, "bold"), pady=16).pack(fill="x")
        self._nav_buttons: Dict[str, NavItem] = {}
        self._nav_icon_buttons: Dict[str, NavIconButton] = {}
        nav_defs = [
            ("home", "首页", self._on_nav_home),
            ("sources", "数据来源", self._on_nav_sources),
            ("config", "我的配置", self._on_nav_config),
        ]
        for idx, (key, text, handler) in enumerate(nav_defs):
            cmd = lambda h=handler: self._on_nav_with_collapse(h)
            text_btn = NavItem(self._nav_frame, text=text, command=cmd)
            text_btn.pack(fill="x", padx=8, pady=(8, 2) if idx == 0 else 2)
            self._nav_buttons[key] = text_btn
            icon_btn = NavIconButton(self._nav_collapsed_bar, icon=key, command=cmd)
            icon_btn.pack(padx=6, pady=4)
            self._nav_icon_buttons[key] = icon_btn
        self._build_nav_theme_controls()
        self._set_nav_active("home")
        self._apply_nav_layout()

    def _on_nav_with_collapse(self, callback) -> None:
        """导航项点击后执行回调"""
        callback()

    def _apply_nav_layout(self) -> None:
        """根据窗口宽度应用导航栏布局（文字 / 图标）"""
        narrow = self._is_narrow_layout()
        if narrow:
            self._nav_slot.configure(width=NAV_COLLAPSED_WIDTH)
            self._nav_collapsed_bar.pack(fill="both", expand=True)
            self._nav_frame.pack_forget()
        else:
            self._nav_slot.configure(width=NAV_WIDTH)
            self._nav_collapsed_bar.pack_forget()
            self._nav_frame.pack(fill="both", expand=True)
        self._apply_theme_toggle_layout()
        self._schedule_responsive_refresh()

    def _on_root_configure(self, event) -> None:
        """窗口尺寸变化时更新导航与卡片布局"""
        if event.widget is not self._root:
            return
        self._apply_nav_layout()

    def _on_content_configure(self, event) -> None:
        """内容区宽度变化时触发卡片换行重排"""
        if event.widget is not self._right_area or event.width <= 1:
            return
        if event.width == self._last_layout_width:
            return
        self._last_layout_width = event.width
        self._schedule_responsive_refresh()

    def _schedule_responsive_refresh(self) -> None:
        """防抖调度响应式布局刷新"""
        if self._layout_after_id is not None:
            try:
                self._root.after_cancel(self._layout_after_id)
            except Exception:
                pass
        self._layout_after_id = self._root.after(120, self._refresh_responsive_layout)

    def _refresh_responsive_layout(self) -> None:
        """窗口宽度变化后刷新卡片网格列数与尺寸"""
        self._layout_after_id = None
        new_layout = self._calc_card_layout()
        if new_layout == self._current_card_layout:
            return
        self._update_card_layout_state()
        if self._current_view == "list" and self._current_page == "home" and self._search_results:
            offset = self._current_list_scroll_offset()
            total = sum(len(v) for v in self._search_results.values())
            self._show_multi_comic_list(self._search_results, total, scroll_to=offset)
            return
        if self._current_view == "search" and self._current_page == "home":
            self._show_home_view()
            return
        if self._current_view == "detail" and self._current_detail:
            self._show_detail_view(self._current_detail)

    def _set_nav_active(self, name: str) -> None:
        for key, btn in self._nav_buttons.items():
            btn.set_active(key == name)
        for key, btn in getattr(self, "_nav_icon_buttons", {}).items():
            btn.set_active(key == name)

    def _on_toggle_eye_mode(self) -> None:
        keyword = self._search_entry.get() if hasattr(self, "_search_entry") else ""
        reader_urls = list(self._vs_image_urls) if self._current_view == "reader" else []
        reader_title = self._vs_title_items[0][1] if self._vs_title_items else ""
        reader_idx = self._reader_chapter_idx

        self._eye_mode = not self._eye_mode
        COLORS.clear()
        COLORS.update(EYE_COLORS if self._eye_mode else LIGHT_COLORS)
        self._user_cache.set_eye_mode(self._eye_mode)
        self._root.configure(bg=COLORS["bg"])
        self._cover_placeholder = self._make_cover_placeholder()

        for widget in self._root.winfo_children():
            widget.destroy()

        self._build_layout(render_home=False)
        self._search_entry.delete(0, "end")
        if keyword:
            self._search_entry.insert(0, keyword)
        self._refresh_current_view_after_theme(reader_urls, reader_title, reader_idx)

    def _refresh_current_view_after_theme(self, reader_urls: List[str], reader_title: str, reader_idx: int) -> None:
        if self._current_view == "reader" and reader_urls:
            self._set_nav_active("home")
            self._init_reader(reader_urls, reader_title, reader_idx)
            return
        if self._current_page == "config":
            self._current_page = ""
            self._on_nav_config()
            return
        if self._current_page == "sources":
            self._current_page = ""
            self._on_nav_sources()
            return
        if self._current_view == "detail" and self._current_detail:
            self._set_nav_active("home")
            self._show_detail_view(self._current_detail)
            return
        if self._current_view == "list":
            self._set_nav_active("home")
            total = sum(len(v) for v in self._search_results.values())
            self._show_multi_comic_list(self._search_results, total)
            return

        self._current_page = "home"
        self._current_view = "search"
        self._set_nav_active("home")
        self._show_home_view()

    def _clear_content(self) -> None:
        for w in self._content.winfo_children():
            w.destroy()

    # ==================== 导航 ====================

    def _on_nav_home(self) -> None:
        if self._current_page == "home" and self._current_view == "search":
            return
        self._current_page = "home"
        self._current_view = "search"
        self._download_select_mode = False
        self._selected_chapters.clear()
        self._set_nav_active("home")
        self._show_home_view()

    def _on_nav_sources(self) -> None:
        """跳转到数据源管理页面"""
        if self._current_page == "sources":
            return
        self._current_page = "sources"
        self._current_view = "search"
        self._set_nav_active("sources")
        self._show_sources_view()

    def _show_sources_view(self) -> None:
        """渲染数据源管理页面"""
        self._clear_content()
        self._source_toggle_buttons.clear()

        header: Frame = Frame(self._content, bg=COLORS["bg"])
        header.pack(fill="x", padx=40, pady=(32, 8))
        Label(header, text="数据源管理", font=("Microsoft YaHei UI", 16, "bold"),
              bg=COLORS["bg"], fg=COLORS["text"]).pack(anchor="w")
        self._sources_status_label: Label = Label(
            header, text=self._format_sources_status_text(),
            font=("Microsoft YaHei UI", 10), bg=COLORS["bg"], fg=COLORS["text_secondary"])
        self._sources_status_label.pack(anchor="w", pady=(4, 0))

        canvas, inner, _inner_id = self._make_scrollable_canvas(self._content)
        for source_id, config in start.SOURCES.items():
            self._build_source_card(inner, source_id, config)

    def _build_source_card(self, parent: Frame, source_id: str, config: dict) -> None:
        """构建单个数据源信息卡片"""
        card: Frame = Frame(parent, bg=COLORS["card_bg"], padx=20, pady=16)
        card.pack(fill="x", padx=40, pady=(0, 12))

        top_row: Frame = Frame(card, bg=COLORS["card_bg"])
        top_row.pack(fill="x")
        display_name: str = config.get("name", source_id.upper())
        Label(top_row, text=display_name, font=("Microsoft YaHei UI", 13, "bold"),
              bg=COLORS["card_bg"], fg=COLORS["text"]).pack(side="left")
        selected: bool = source_id in self._selected_sources
        toggle_btn = RoundedButton(
            top_row, text="已启用" if selected else "未启用", width=72, height=28, radius=6,
            bg=COLORS["success"] if selected else COLORS["tag_bg"],
            fg="#FFFFFF" if selected else COLORS["text"],
            hover_bg=COLORS["success_light_hover"] if selected else COLORS["chapter_btn_hover"],
            font=("Microsoft YaHei UI", 9),
            command=lambda s=source_id: self._on_toggle_source(s))
        toggle_btn.set_active(selected)
        toggle_btn.pack(side="right")
        self._source_toggle_buttons[source_id] = toggle_btn

        info_frame: Frame = Frame(card, bg=COLORS["card_bg"])
        info_frame.pack(fill="x", pady=(12, 0))
        self._build_source_info_row(info_frame, "源标识", source_id)
        site_url: str = config.get("url", "")
        url_row: Frame = Frame(info_frame, bg=COLORS["card_bg"])
        url_row.pack(fill="x", pady=(0, 6))
        Label(url_row, text="网站链接", font=("Microsoft YaHei UI", 9),
              bg=COLORS["card_bg"], fg=COLORS["text_secondary"], width=10, anchor="w").pack(side="left")
        url_label: Label = Label(url_row, text=site_url or "—", font=("Microsoft YaHei UI", 9),
                                 bg=COLORS["card_bg"], fg=COLORS["accent"], anchor="w", cursor="hand2" if site_url else "")
        url_label.pack(side="left", fill="x", expand=True)
        if site_url:
            url_label.bind("<Button-1>", lambda _e, u=site_url: webbrowser.open(u))
        description: str = config.get("description", "")
        if description:
            self._build_source_info_row(info_frame, "简介", description)

    def _build_source_info_row(self, parent: Frame, label: str, value: str) -> None:
        """构建数据源信息行"""
        row: Frame = Frame(parent, bg=COLORS["card_bg"])
        row.pack(fill="x", pady=(0, 6))
        Label(row, text=label, font=("Microsoft YaHei UI", 9),
              bg=COLORS["card_bg"], fg=COLORS["text_secondary"], width=10, anchor="w").pack(side="left")
        Label(row, text=value, font=("Microsoft YaHei UI", 9),
              bg=COLORS["card_bg"], fg=COLORS["text"], anchor="w", wraplength=680,
              justify="left").pack(side="left", fill="x", expand=True)

    def _on_nav_config(self) -> None:
        """跳转到 Cookie 配置页面"""
        if self._current_page == "config":
            return
        self._current_page = "config"
        self._set_nav_active("config")
        self._show_config_view()

    def _show_config_view(self) -> None:
        """渲染 Cookie 配置页面（可滚轮滚动）"""
        self._clear_content()

        header: Frame = Frame(self._content, bg=COLORS["bg"])
        header.pack(fill="x", padx=40, pady=(32, 8))
        Label(header, text="Cookie 管理", font=("Microsoft YaHei UI", 16, "bold"),
              bg=COLORS["bg"], fg=COLORS["text"]).pack(anchor="w")
        Label(header, text="粘贴浏览器中的完整 Cookie 字符串", font=("Microsoft YaHei UI", 11),
              bg=COLORS["bg"], fg=COLORS["text_secondary"]).pack(anchor="w", pady=(4, 0))

        canvas, inner, _inner_id = self._make_scrollable_canvas(self._content)
        self._config_cookie_entries: Dict[str, Entry] = {}
        cookies_data = self._cookie_manager.all_cookies()
        for source, info in cookies_data.items():
            self._build_cookie_row(inner, source, info)

    def _build_cookie_row(self, parent: Frame, source: str, info: dict) -> None:
        row = Frame(parent, bg=COLORS["card_bg"], padx=16, pady=12)
        row.pack(fill="x", padx=40, pady=(0, 12))

        name = info.get("name", source)
        cookie_val = info.get("cookie", "")
        checked_at = info.get("checked_at", "")

        left = Frame(row, bg=COLORS["card_bg"])
        left.pack(side="left", fill="both", expand=True)

        Label(left, text=name, font=("Microsoft YaHei UI", 12, "bold"),
              bg=COLORS["card_bg"], fg=COLORS["text"]).pack(anchor="w")
        Label(left, text=info.get("website", ""), font=("Microsoft YaHei UI", 9),
              bg=COLORS["card_bg"], fg=COLORS["text_secondary"]).pack(anchor="w")

        status_text = "已设置" if cookie_val else "未设置"
        status_color = COLORS["success"] if cookie_val else COLORS["text_secondary"]
        if checked_at:
            status_text += f" · 验证于 {checked_at}"
        Label(left, text=status_text, font=("Microsoft YaHei UI", 9),
              bg=COLORS["card_bg"], fg=status_color).pack(anchor="w", pady=(4, 0))

        right = Frame(row, bg=COLORS["card_bg"])
        right.pack(side="right")

        entry_frame = Frame(right, bg=COLORS["border"], padx=1, pady=1)
        entry_frame.pack(side="left", padx=(0, 8))
        entry_inner = Frame(entry_frame, bg=COLORS["card_bg"])
        entry_inner.pack(fill="both", expand=True)

        cookie_entry = Entry(entry_inner, width=50, relief="flat",
                             font=("Microsoft YaHei UI", 9),
                             bg=COLORS["card_bg"], fg=COLORS["text"],
                             insertbackground=COLORS["text"])
        cookie_entry.pack(padx=8, pady=4)
        if cookie_val:
            cookie_entry.insert(0, cookie_val)
        self._config_cookie_entries[source] = cookie_entry

        RoundedButton(right, text="保存", command=lambda s=source: self._on_save_cookie(s),
                      width=56, height=28, radius=6, bg=COLORS["accent"], fg="#FFFFFF",
                      hover_bg=COLORS["accent_hover"], font=("Microsoft YaHei UI", 9)).pack(side="left")

    def _on_save_cookie(self, source: str) -> None:
        entry = self._config_cookie_entries.get(source)
        cookie = entry.get().strip() if entry else ""
        if cookie:
            self._cookie_manager.set_cookie(source, cookie)
            messagebox.showinfo("成功", f"{source} cookie 已保存")
        else:
            self._cookie_manager.clear_cookie(source)
            messagebox.showinfo("成功", f"{source} cookie 已清空")
        self._show_config_view()

    def _on_back(self) -> None:
        if self._current_view == "reader":
            self._current_view = "detail"
            self._cleanup_reader()
            if self._current_detail:
                self._show_detail_view(self._current_detail)
            else:
                self._show_home_view()
        elif self._current_view == "detail":
            if not self._is_local_detail and self._search_results:
                self._current_view = "list"
                total = sum(len(v) for v in self._search_results.values())
                self._show_multi_comic_list(self._search_results, total)
            else:
                self._current_view = "search"
                self._show_home_view()
        elif self._current_view == "list":
            self._current_view = "search"
            self._show_home_view()

    # ==================== 圆角绘制 ====================

    @staticmethod
    def _draw_rounded_box(canvas: Canvas, w: int, h: int, r: int,
                          fill: str, border: str, border_width: int = 1) -> None:
        bw = border_width
        MainWindow._draw_rr(canvas, 0, 0, w, h, r, border, border)
        MainWindow._draw_rr(canvas, bw, bw, w - bw, h - bw, max(0, r - bw), fill, fill)

    @staticmethod
    def _draw_rr(canvas: Canvas, x1: int, y1: int, x2: int, y2: int,
                 r: int, fill: str, outline: str) -> None:
        d = r * 2
        canvas.create_arc(x1, y1, x1 + d, y1 + d, start=90, extent=90, fill=fill, outline=outline)
        canvas.create_arc(x2 - d, y1, x2, y1 + d, start=0, extent=90, fill=fill, outline=outline)
        canvas.create_arc(x1, y2 - d, x1 + d, y2, start=180, extent=90, fill=fill, outline=outline)
        canvas.create_arc(x2 - d, y2 - d, x2, y2, start=270, extent=90, fill=fill, outline=outline)
        canvas.create_rectangle(x1 + r, y1, x2 - r, y2, fill=fill, outline=outline)
        canvas.create_rectangle(x1, y1 + r, x2, y2 - r, fill=fill, outline=outline)

    # ==================== 首页（本地漫画） ====================

    def _show_home_view(self) -> None:
        self._clear_content()
        source_dirs: set[str] = set()
        if os.path.isdir(start.DATA_DIR):
            for entry in os.listdir(start.DATA_DIR):
                if os.path.isdir(os.path.join(start.DATA_DIR, entry)):
                    source_dirs.add(entry)

        ordered_sources: list[str] = [
            source for source in start.SOURCES.keys() if source in source_dirs
        ]
        ordered_sources.extend(sorted(source_dirs - set(start.SOURCES.keys())))

        source_entries: list[tuple[str, str, list[str]]] = []
        for source in ordered_sources:
            source_path = os.path.join(start.DATA_DIR, source)
            titles = sorted([
                t for t in os.listdir(source_path)
                if os.path.isdir(os.path.join(source_path, t))
            ])
            if not titles:
                continue
            display_name = start.SOURCES.get(source, {}).get("name", source.upper())
            source_entries.append((source, display_name, titles))

        if not source_entries:
            Label(self._content, text="暂无本地漫画，请搜索并下载", bg=COLORS["bg"],
                  fg=COLORS["text_secondary"], font=("Microsoft YaHei UI", 14)).pack(expand=True)
            self._home_source_entries = []
            return

        self._home_source_entries = source_entries
        items_per_row, card_w, _card_h = self._update_card_layout_state()
        home_h = self._calc_home_card_height(card_w)
        canvas, inner, inner_id = self._make_scrollable_canvas(self._content)
        for source, display_name, titles in source_entries:
            Label(inner, text=f"[{display_name}]", bg=COLORS["bg"], fg=COLORS["accent"],
                  font=("Microsoft YaHei UI", 11, "bold"), anchor="w").pack(padx=16, pady=(10, 4))
            box_width = min(self._content_area_width(), items_per_row * (card_w + CARD_GAP))
            num_rows = (len(titles) + items_per_row - 1) // items_per_row
            box_height = num_rows * (home_h + CARD_GAP) + 16
            big_box = Canvas(inner, bg=COLORS["bg"], highlightthickness=0,
                            width=box_width, height=box_height)
            self._draw_rounded_box(big_box, box_width, box_height, 10,
                                  COLORS["card_bg"], COLORS["border"])
            big_box.pack(pady=4, anchor="center")
            for i, title in enumerate(titles):
                row, col = i // items_per_row, i % items_per_row
                card_cv = self._create_home_card(big_box, title, source, card_w, home_h)
                x = 6 + col * (card_w + CARD_GAP)
                y = 8 + row * (home_h + CARD_GAP)
                win_id = big_box.create_window(x, y, window=card_cv, anchor="nw")
                card_cv._hc_win_id = win_id

    def _load_home_cover_photo(self, source: str, title: str, card_w: int, card_h: int) -> Optional[ImageTk.PhotoImage]:
        """按当前卡片尺寸加载首页封面图"""
        cover_path = os.path.join(start.DATA_DIR, source, title, "info", "cover.jpg")
        if not os.path.isfile(cover_path):
            return None
        cache_key = f"{source}_{title}_{card_w}x{card_h}"
        if cache_key in self._local_cover_cache:
            return self._local_cover_cache[cache_key]
        try:
            img = Image.open(cover_path)
            img = self._resize_cover_image(img, card_w, card_h)
            photo = ImageTk.PhotoImage(img)
            self._local_cover_cache[cache_key] = photo
            return photo
        except Exception:
            return None

    def _create_home_card(self, parent: Canvas, title: str, source: str, card_w: int, card_h: int) -> Canvas:
        """创建首页本地漫画卡片"""
        radius = max(2, min(4, card_w // 40))
        card = Canvas(parent, width=card_w, height=card_h, bg=COLORS["bg"], highlightthickness=0)
        cover_w, cover_h, cover_y = self._calc_cover_size(card_w, card_h)
        label_y = card_h - max(10, int(card_h * 0.08))
        text_width = max(card_w - 10, 24)
        card._hc_source = source
        card._hc_title = title
        card._hc_cover_text = title[:8]
        card._hc_label_text = title[:12]
        card._hc_card_w = card_w
        card._hc_card_h = card_h
        card._hc_cover_w = cover_w
        card._hc_cover_h = cover_h
        card._hc_cover_y = cover_y
        card._hc_label_y = label_y
        card._hc_text_width = text_width
        card._hc_radius = radius
        card._hc_parent = parent
        self._draw_rounded_box(card, card_w, card_h, radius, COLORS["card_bg"], COLORS["border"])
        cover_id = card.create_text(card_w // 2, cover_y, text=title[:8], fill=COLORS["text_secondary"],
                                    font=("Microsoft YaHei UI", max(6, min(8, card_w // 20))))
        cover_photo = self._load_home_cover_photo(source, title, card_w, card_h)
        card._hc_has_cover = cover_photo is not None
        card._hc_cover_key = f"{source}_{title}_{card_w}x{card_h}"
        if cover_photo is not None:
            card.delete(cover_id)
            card.create_image(card_w // 2, cover_y, image=cover_photo)
        card.create_text(card_w // 2, label_y, text=title[:12], fill=COLORS["text"],
                         font=self._card_title_font(card_w), width=text_width, justify="center")
        card.bind("<Button-1>", lambda e, s=source, t=title: self._on_open_local_comic(s, t))
        card.bind("<Enter>", lambda e, c=card: self._on_home_card_enter(c))
        card.bind("<Leave>", lambda e, c=card: self._on_home_card_leave(c))
        return card

    def _on_home_card_enter(self, card: Canvas) -> None:
        if self._hovered_card is card:
            return
        self._hovered_card = card
        big_box: Canvas = card._hc_parent
        coords = big_box.coords(card._hc_win_id)
        x, y = coords[0], coords[1]
        self._draw_shadow(big_box, card._hc_win_id, x, y, card._hc_card_w, card._hc_card_h)
        self._redraw_home_card(card, COLORS["card_hover_fill"], COLORS["shadow"])

    def _on_home_card_leave(self, card: Canvas) -> None:
        if self._hovered_card is not card:
            return
        self._hovered_card = None
        big_box: Canvas = card._hc_parent
        self._clear_shadow(big_box, card._hc_win_id)
        self._redraw_home_card(card, COLORS["card_bg"], COLORS["border"])

    def _redraw_home_card(self, card: Canvas, fill: str, border: str) -> None:
        """重绘首页卡片（悬停态）"""
        card_w, card_h = card._hc_card_w, card._hc_card_h
        card.delete("all")
        self._draw_rounded_box(card, card_w, card_h, card._hc_radius, fill, border)
        if card._hc_has_cover and card._hc_cover_key in self._local_cover_cache:
            card.create_image(card_w // 2, card._hc_cover_y, image=self._local_cover_cache[card._hc_cover_key])
        else:
            card.create_text(card_w // 2, card._hc_cover_y, text=card._hc_cover_text,
                            fill=COLORS["text_secondary"],
                            font=("Microsoft YaHei UI", max(6, min(8, card_w // 20))))
        card.create_text(card_w // 2, card._hc_label_y, text=card._hc_label_text,
                         fill=COLORS["text"], font=self._card_title_font(card_w),
                         width=card._hc_text_width, justify="center")

    def _draw_shadow(self, big_box: Canvas, win_id: int, x: float, y: float, card_w: int, card_h: int) -> None:
        """绘制首页卡片悬停阴影"""
        shadow_r = max(2, min(6, card_w // 26))
        sx, sy = x + 3, y + 3
        r, d = shadow_r, shadow_r * 2
        items = [
            big_box.create_arc(sx, sy, sx + d, sy + d, start=90, extent=90,
                              fill=COLORS["shadow"], outline=COLORS["shadow"]),
            big_box.create_arc(sx + card_w - d, sy, sx + card_w, sy + d, start=0, extent=90,
                              fill=COLORS["shadow"], outline=COLORS["shadow"]),
            big_box.create_arc(sx, sy + card_h - d, sx + d, sy + card_h, start=180, extent=90,
                              fill=COLORS["shadow"], outline=COLORS["shadow"]),
            big_box.create_arc(sx + card_w - d, sy + card_h - d, sx + card_w, sy + card_h,
                              start=270, extent=90, fill=COLORS["shadow"], outline=COLORS["shadow"]),
            big_box.create_rectangle(sx + r, sy, sx + card_w - r, sy + card_h,
                                    fill=COLORS["shadow"], outline=COLORS["shadow"]),
            big_box.create_rectangle(sx, sy + r, sx + card_w, sy + card_h - r,
                                    fill=COLORS["shadow"], outline=COLORS["shadow"]),
        ]
        self._shadow_items[win_id] = items

    def _clear_shadow(self, big_box: Canvas, win_id: int) -> None:
        items = self._shadow_items.pop(win_id, None)
        if items:
            for item_id in items:
                big_box.delete(item_id)

    def _on_open_local_comic(self, source: str, title: str) -> None:
        title_path = os.path.join(start.DATA_DIR, source, title)
        info_path = os.path.join(title_path, "info", "info.json")
        comic_info: dict = {}
        if os.path.isfile(info_path):
            try:
                with open(info_path, "r", encoding="utf-8") as f:
                    comic_info = json.load(f)
            except Exception:
                pass
        chapters_data = comic_info.get("chapters", [])
        if chapters_data:
            chapters = []
            seen: set = set()
            for sc in chapters_data:
                ch_title = sc.get("title", "")
                if ch_title and ch_title not in seen:
                    seen.add(ch_title)
                    chapters.append(ChapterItem(
                        chapter_id=sc.get("chapter_id", ch_title),
                        title=ch_title,
                        url=sc.get("url", "")))
        else:
            chapters = [ChapterItem(chapter_id=e, title=e, url="")
                        for e in sorted(os.listdir(title_path), reverse=True)
                        if os.path.isdir(os.path.join(title_path, e)) and e != "info"]
        detail = ComicDetail(
            comic_id=comic_info.get("comic_id", title), title=title,
            author=comic_info.get("author", ""), cover_url=comic_info.get("cover_url", ""),
            description=comic_info.get("description", ""), tags=comic_info.get("tags", []),
            country=comic_info.get("country", ""), year=comic_info.get("year", ""),
            status=comic_info.get("status", ""), chapters=chapters, source=source)
        self._is_local_detail = True
        self._local_comic_source = source
        self._local_comic_title = title
        self._current_view = "detail"
        self._show_detail_view(detail)

    # ==================== 搜索 ====================

    def _format_sources_status_text(self) -> str:
        """生成数据源页面顶部的启用状态说明"""
        return "选择搜索时启用的漫画网站，已启用 {}/{} 个".format(
            len(self._selected_sources), len(start.SOURCES))

    def _on_toggle_source(self, source: str) -> None:
        """切换数据源的搜索启用状态"""
        if source in self._selected_sources:
            self._selected_sources.discard(source)
        else:
            self._selected_sources.add(source)
        btn = self._source_toggle_buttons.get(source)
        if btn:
            selected = source in self._selected_sources
            btn._text = "已启用" if selected else "未启用"
            btn._bg = COLORS["success"] if selected else COLORS["tag_bg"]
            btn._bg_active = btn._bg
            btn._fg = "#FFFFFF" if selected else COLORS["text"]
            btn._hover_bg = COLORS["success_light_hover"] if selected else COLORS["chapter_btn_hover"]
            btn.set_active(selected)
        if self._current_page == "sources" and hasattr(self, "_sources_status_label"):
            try:
                self._sources_status_label.configure(text=self._format_sources_status_text())
            except Exception:
                pass
        self._user_cache.set_enabled_sources(self._selected_sources)

    def _on_search(self) -> None:
        keyword = self._search_entry.get().strip()
        if not keyword:
            return
        sources = [s for s in self._manager.sources if s in self._selected_sources]
        if not sources:
            messagebox.showwarning("提示", "请先在左侧「数据来源」页面至少启用一个数据源")
            return

        self._search_token += 1
        token = self._search_token
        self._search_results = {source: [] for source in sources}
        self._search_statuses = {source: "loading" for source in sources}
        self._is_local_detail = False
        self._expanded_sources.clear()
        self._current_view = "list"
        self._current_page = "home"
        self._set_nav_active("home")
        self._show_multi_comic_list(self._search_results, 0)
        threading.Thread(target=self._search_multi_thread, args=(token, sources, keyword), daemon=True).start()

    def _search_multi_thread(self, token: int, sources: List[str], keyword: str) -> None:
        asyncio.run(self._search_multi_async(token, sources, keyword))

    async def _search_multi_async(self, token: int, sources: List[str], keyword: str) -> None:
        tasks = [
            asyncio.create_task(asyncio.to_thread(self._search_one_source, source, keyword))
            for source in sources
        ]
        for task in asyncio.as_completed(tasks):
            source, results, error = await task
            self._root.after(
                0,
                lambda s=source, r=results, e=error: self._on_search_source_done(token, s, r, e),
            )

    def _search_one_source(self, source: str, keyword: str) -> Tuple[str, List[ComicItem], str]:
        try:
            return source, self._manager.search(source, keyword), ""
        except Exception as e:
            logger.error(f"{source} 搜索失败: {e}")
            return source, [], str(e)

    def _on_search_source_done(self, token: int, source: str, results: List[ComicItem], error: str) -> None:
        if token != self._search_token:
            return
        self._search_results[source] = results
        self._search_statuses[source] = "error" if error else "done"

        if self._current_view != "list" or self._current_page != "home":
            return

        pixel_offset = self._current_list_scroll_offset()
        total = sum(len(v) for v in self._search_results.values())
        self._show_multi_comic_list(self._search_results, total, scroll_to=pixel_offset)

    def _show_multi_comic_list(self, results_dict: Dict[str, List[ComicItem]], total: int,
                               scroll_to: Optional[float] = None) -> None:
        self._clear_content()
        source_order = [
            source for source in self._manager.sources
            if source in results_dict or source in self._search_statuses
        ]
        pending_count = sum(1 for source in source_order if self._search_statuses.get(source) == "loading")
        if total == 0 and not pending_count and not source_order:
            Label(self._content, text="无搜索结果", bg=COLORS["bg"], fg=COLORS["text_secondary"],
                  font=("Microsoft YaHei UI", 14)).pack(expand=True)
            return
        canvas, inner, inner_id = self._make_scrollable_canvas(self._content)
        self._list_canvas = canvas
        if source_order:
            loaded_count = len(source_order) - pending_count
            title_text = f"搜索结果 (已加载 {loaded_count}/{len(source_order)}，共 {total} 条)"
        else:
            title_text = f"搜索结果 (共 {total} 条)"
        Label(inner, text=title_text, bg=COLORS["bg"], fg=COLORS["text"],
              font=("Microsoft YaHei UI", 13, "bold")).pack(pady=(16, 12))

        limit = COLLAPSE_ROWS * self._calc_items_per_row()
        items_per_row, card_w, card_h = self._update_card_layout_state()
        inner_pad = max(4, min(12, card_w // 16))
        for source in source_order:
            results = results_dict.get(source, [])
            count = len(results)
            status = self._search_statuses.get(source, "done")
            name = start.SOURCES.get(source, {}).get("name", source.upper())
            if status == "loading":
                section_text = f"[{name}]  搜索中..."
            elif status == "error":
                section_text = f"[{name}]  请求失败，已跳过"
            else:
                section_text = f"[{name}]  ({count}条)"
            Label(inner, text=section_text, bg=COLORS["bg"], fg=COLORS["accent"],
                  font=("Microsoft YaHei UI", 11, "bold"), anchor="w").pack(padx=16, pady=(10, 4))
            if count == 0:
                if status == "done":
                    Label(inner, text="暂无结果", bg=COLORS["bg"], fg=COLORS["text_secondary"],
                          font=("Microsoft YaHei UI", 9)).pack(padx=16, pady=(0, 8), anchor="w")
                continue

            show_count = count if source in self._expanded_sources else min(count, limit)
            grid_width = items_per_row * (card_w + CARD_GAP)
            grid_frame = Frame(inner, bg=COLORS["bg"], width=grid_width)
            grid_frame.pack(pady=(0, 4), anchor="center")
            grid_frame.grid_propagate(False)
            grid_frame.configure(width=grid_width)
            for i in range(show_count):
                item = results[i]
                row, col = i // items_per_row, i % items_per_row
                self._create_search_card(grid_frame, item, row, col, card_w, card_h, inner_pad)
            num_rows = (show_count + items_per_row - 1) // items_per_row
            grid_frame.configure(height=num_rows * (card_h + CARD_GAP))

            if count > limit:
                if source in self._expanded_sources:
                    btn_text = "收起 ▲"
                else:
                    btn_text = f"展开全部 {count} 条 ▼"
                RoundedButton(inner, text=btn_text,
                              command=lambda s=source: self._on_toggle_expand(s),
                              width=140, height=28, radius=6,
                              bg=COLORS["tag_bg"], fg=COLORS["text"],
                              hover_bg=COLORS["chapter_btn_hover"],
                              font=("Microsoft YaHei UI", 9)).pack(pady=(4, 12))

        if scroll_to is not None and scroll_to > 0:
            def _restore(c=canvas, px=scroll_to):
                try:
                    sr = c.cget("scrollregion") or "0 0 0 0"
                    th = float(sr.split()[-1])
                    if th > 0:
                        c.yview_moveto(min(px / th, 1.0))
                except Exception:
                    pass
            self._root.after(80, _restore)

    def _on_toggle_expand(self, source: str) -> None:
        pixel_offset: float = self._current_list_scroll_offset()
        if source in self._expanded_sources:
            self._expanded_sources.discard(source)
        else:
            self._expanded_sources.add(source)
        total = sum(len(v) for v in self._search_results.values())
        self._show_multi_comic_list(self._search_results, total, scroll_to=pixel_offset)

    def _current_list_scroll_offset(self) -> float:
        if not self._list_canvas:
            return 0.0
        try:
            sr = self._list_canvas.cget("scrollregion") or "0 0 0 0"
            total_h = float(sr.split()[-1])
            if total_h > 0:
                return self._list_canvas.yview()[0] * total_h
        except Exception:
            pass
        return 0.0

    def _create_search_card(self, parent: Frame, item: ComicItem, row: int, col: int, card_w: int, card_h: int, inner_pad: int) -> None:
        """创建搜索结果漫画卡片"""
        sc_radius = max(3, min(6, card_w // 26))
        card_cv = Canvas(parent, bg=COLORS["bg"], highlightthickness=0, width=card_w, height=card_h)
        card_cv._card_w = card_w
        card_cv._card_h = card_h
        card_cv._card_radius = sc_radius
        card_cv._card_inner_pad = inner_pad
        cover_w, cover_h, _ = self._calc_cover_size(card_w, card_h)
        card_cv._cover_w = cover_w
        card_cv._cover_h = cover_h
        self._draw_rounded_box(card_cv, card_w, card_h, sc_radius, COLORS["card_bg"], COLORS["border"])
        card_cv.grid(row=row, column=col, padx=CARD_GAP // 2, pady=CARD_GAP // 2, sticky="nw")
        inner = Frame(card_cv, bg=COLORS["card_bg"])
        card_cv.create_window(card_w // 2, 4, window=inner, anchor="n", width=card_w - inner_pad)
        cover_label = Label(inner, bg=COLORS["card_bg"], image=self._cover_placeholder)
        cover_label.image = self._cover_placeholder
        cover_label.pack(pady=(2, 2))
        if item.cover_url:
            cache_key = f"{item.comic_id}_{card_w}x{card_h}"
            if cache_key in self._cover_cache:
                cover_label.config(image=self._cover_cache[cache_key], text="")
            elif item.comic_id in self._cover_cache and card_w >= CARD_WIDTH - 10:
                cover_label.config(image=self._cover_cache[item.comic_id], text="")
            else:
                self._cover_executor.submit(self._download_cover, item.comic_id, item.cover_url, cover_label, card_w, card_h)
        title_font = self._card_title_font(card_w)
        chapter_font = ("Microsoft YaHei UI", max(6, min(7, card_w // 24)))
        Label(inner, text=item.title, wraplength=max(card_w - inner_pad - 6, 24), justify="center",
              bg=COLORS["card_bg"], fg=COLORS["text"], font=title_font).pack(padx=2, pady=(1, 0))
        if item.latest_chapter:
            Label(inner, text=item.latest_chapter, bg=COLORS["card_bg"],
                  fg=COLORS["accent"], font=chapter_font).pack(padx=2)
        for w in inner.winfo_children():
            w.bind("<Button-1>", lambda e, i=item: self._on_select_comic(i))
        inner.bind("<Button-1>", lambda e, i=item: self._on_select_comic(i))
        card_cv.bind("<Button-1>", lambda e, i=item: self._on_select_comic(i))
        card_cv.bind("<Enter>", lambda e, c=card_cv, f=inner: self._on_search_card_enter(c, f))
        card_cv.bind("<Leave>", lambda e, c=card_cv, f=inner: self._on_search_card_leave(c, f))

    def _on_search_card_enter(self, card_cv: Canvas, inner: Frame) -> None:
        """搜索结果卡片悬停进入"""
        card_w, card_h, radius, inner_pad = card_cv._card_w, card_cv._card_h, card_cv._card_radius, card_cv._card_inner_pad
        card_cv.delete("all")
        self._draw_rounded_box(card_cv, card_w, card_h, radius, COLORS["card_bg"], COLORS["shadow"])
        card_cv.create_window(card_w // 2, 4, window=inner, anchor="n", width=card_w - inner_pad)

    def _on_search_card_leave(self, card_cv: Canvas, inner: Frame) -> None:
        """搜索结果卡片悬停离开"""
        card_w, card_h, radius, inner_pad = card_cv._card_w, card_cv._card_h, card_cv._card_radius, card_cv._card_inner_pad
        card_cv.delete("all")
        self._draw_rounded_box(card_cv, card_w, card_h, radius, COLORS["card_bg"], COLORS["border"])
        card_cv.create_window(card_w // 2, 4, window=inner, anchor="n", width=card_w - inner_pad)

    def _download_cover(self, comic_id: str, cover_url: str, label: Label, card_w: int = CARD_WIDTH, card_h: int = CARD_HEIGHT) -> None:
        """下载搜索卡片封面"""
        try:
            resp = self._fetch_image(cover_url)
            self._cover_queue.put((comic_id, resp.content, label, card_w, card_h))
        except Exception:
            pass

    def _download_detail_cover(self, cover_url: str, label: Label) -> None:
        """下载详情页封面（保持比例完整展示）"""
        try:
            resp = self._fetch_image(cover_url)
            img = Image.open(BytesIO(resp.content))
            content_width = getattr(self, "_detail_content_width", start.WINDOW_WIDTH - NAV_WIDTH)
            photo = self._prepare_detail_cover_photo(img, content_width)
            self._detail_cover_photo = photo
            self._root.after(0, lambda: label.config(image=photo, text="") if label.winfo_exists() else None)
        except Exception:
            pass

    # ==================== 漫画详情 ====================

    def _on_select_comic(self, item: ComicItem) -> None:
        self._clear_content()
        Label(self._content, text="加载中...", bg=COLORS["bg"], fg=COLORS["text_secondary"],
              font=("Microsoft YaHei UI", 14)).pack(expand=True)
        threading.Thread(target=self._detail_thread, args=(item,), daemon=True).start()

    def _detail_thread(self, item: ComicItem) -> None:
        try:
            detail = self._manager.get_detail(item.source, item.comic_id)
            self._root.after(0, lambda: self._on_detail_loaded(detail))
        except Exception as e:
            msg = f"获取详情失败: {e}"
            logger.error(msg)
            self._root.after(0, lambda m=msg: messagebox.showerror("错误", m))

    def _on_detail_loaded(self, detail: Optional[ComicDetail]) -> None:
        if not detail:
            messagebox.showwarning("提示", "未获取到漫画详情")
            return
        self._is_local_detail = False
        self._current_view = "detail"
        self._show_detail_view(detail)

    def _show_detail_view(self, detail: ComicDetail) -> None:
        self._clear_content()
        self._current_detail = detail
        self._current_source = detail.source
        self._chapter_list = detail.chapters
        self._download_select_mode = False
        self._selected_chapters.clear()
        self._chapter_card_refs.clear()

        canvas, inner, inner_id = self._make_scrollable_canvas(self._content)
        content_width = self._content_area_width()
        self._detail_content_width = content_width
        typo = self._detail_typography(content_width)
        cover_w = self._calc_detail_cover_width(content_width)
        title_wrap = max(80, content_width - typo["frame_padx"] * 2 - typo["header_padx"] * 2 - cover_w - 20)
        desc_wrap = max(120, content_width - typo["frame_padx"] * 2 - typo["header_padx"] * 2)

        # 信息区：上行左文右封面，下行通栏描述
        header_frame = Frame(inner, bg=COLORS["card_bg"], padx=typo["header_padx"], pady=typo["header_pady"])
        header_frame.pack(padx=typo["frame_padx"], pady=(typo["frame_padx"], 0), fill="x")

        header_top = Frame(header_frame, bg=COLORS["card_bg"])
        header_top.pack(fill="x")

        header_left = Frame(header_top, bg=COLORS["card_bg"])
        header_right = Frame(header_top, bg=COLORS["card_bg"])
        self._detail_cover_photo = None
        cover_label = Label(header_right, bg=COLORS["tag_bg"], text="封面",
                            fg=COLORS["text_secondary"],
                            font=("Microsoft YaHei UI", 8))
        cover_label.pack()
        if detail.cover_url:
            threading.Thread(target=self._download_detail_cover,
                           args=(detail.cover_url, cover_label), daemon=True).start()
        elif self._is_local_detail:
            cover_path = os.path.join(start.DATA_DIR, self._local_comic_source,
                                     self._local_comic_title, "info", "cover.jpg")
            if os.path.isfile(cover_path):
                try:
                    img = Image.open(cover_path)
                    self._detail_cover_photo = self._prepare_detail_cover_photo(img, content_width)
                    cover_label.config(image=self._detail_cover_photo, text="")
                except Exception:
                    pass

        Label(header_left, text=detail.title, font=typo["title"], wraplength=title_wrap, justify="left",
              bg=COLORS["card_bg"], fg=COLORS["text"]).pack(anchor="w", pady=(0, 6))

        # 元信息标签（作者/年份/地区/状态）
        meta_frame = Frame(header_left, bg=COLORS["card_bg"])
        meta_frame.pack(anchor="w", fill="x", pady=(0, 6))
        for meta in filter(None, [
            f"作者: {detail.author}" if detail.author else "",
            f"年份: {detail.year}" if detail.year else "",
            f"地区: {detail.country}" if detail.country else "",
            f"状态: {detail.status}" if detail.status else "",
        ]):
            Label(meta_frame, text=meta, bg=COLORS["tag_bg"], fg=COLORS["text_secondary"],
                  padx=typo["meta_padx"], pady=typo["meta_pady"], font=typo["meta"]).pack(side="left", padx=(0, 4))

        # 题材标签
        if detail.tags:
            tag_frame = Frame(header_left, bg=COLORS["card_bg"])
            tag_frame.pack(anchor="w", fill="x")
            for t in detail.tags[:8]:
                Label(tag_frame, text=t, bg=COLORS["accent_light"], fg=COLORS["accent"],
                      padx=typo["tag_padx"], pady=typo["tag_pady"], font=typo["tag"]).pack(side="left", padx=(0, 3))

        header_right.pack(side="right", padx=(8, 0), anchor="n")
        header_left.pack(side="left", fill="both", expand=True)

        # 漫画描述（通栏，单独一行）
        if detail.description:
            desc = detail.description[:300] + "..." if len(detail.description) > 300 else detail.description
            desc_frame = Frame(header_frame, bg=COLORS["card_bg"])
            desc_frame.pack(fill="x", pady=(typo["header_pady"], 0))
            Label(desc_frame, text=desc, wraplength=desc_wrap, justify="left", bg=COLORS["card_bg"],
                  fg=COLORS["text_secondary"], font=typo["desc"]).pack(anchor="w", fill="x")

        # 章节列表区域（随内容区宽度自适应）
        chapter_section = Frame(inner, bg=COLORS["card_bg"], padx=typo["section_padx"], pady=typo["header_pady"])
        chapter_section.pack(padx=typo["frame_padx"], pady=(10, typo["frame_padx"]), fill="x")

        # 标题 + 下载操作栏
        ch_header = Frame(chapter_section, bg=COLORS["card_bg"])
        ch_header.pack(fill="x", pady=(0, 10))
        Label(ch_header, text=f"章节列表 (共{len(detail.chapters)}话)",
              font=typo["chapter"], bg=COLORS["card_bg"], fg=COLORS["text"]).pack(side="left")

        # 下载操作按钮容器
        self._dm_container = Frame(ch_header, bg=COLORS["card_bg"])
        self._dm_container.pack(side="right")
        self._dm_enter_btn = RoundedButton(
            self._dm_container, text="下载选择", command=self._on_enter_download_mode,
            width=80, height=28, radius=6, bg=COLORS["accent"], fg="#FFFFFF",
            hover_bg=COLORS["accent_hover"], font=("Microsoft YaHei UI", 9))
        self._dm_enter_btn.pack(side="right")
        # 选择模式下的按钮（初始隐藏）
        self._dm_cancel_btn = RoundedButton(
            self._dm_container, text="取消下载", command=self._on_exit_download_mode,
            width=80, height=28, radius=6, bg=COLORS["danger_light"], fg=COLORS["danger"],
            hover_bg="#FECACA", font=("Microsoft YaHei UI", 9))
        self._dm_download_btn = RoundedButton(
            self._dm_container, text="下载漫画", command=self._on_download_selected,
            width=80, height=28, radius=6, bg=COLORS["success"], fg="#FFFFFF",
            hover_bg="#0EA572", font=("Microsoft YaHei UI", 9))
        self._dm_invert_btn = RoundedButton(
            self._dm_container, text="反选", command=self._on_invert_selection,
            width=52, height=28, radius=6, bg=COLORS["tag_bg"], fg=COLORS["text"],
            hover_bg=COLORS["chapter_btn_hover"], font=("Microsoft YaHei UI", 9))
        self._dm_select_all_btn = RoundedButton(
            self._dm_container, text="全选", command=self._on_select_all,
            width=52, height=28, radius=6, bg=COLORS["tag_bg"], fg=COLORS["text"],
            hover_bg=COLORS["chapter_btn_hover"], font=("Microsoft YaHei UI", 9))

        # 章节按钮网格（直接使用 detail.chapters 顺序，各 spider 已保证从新到旧）
        ch_grid = Frame(chapter_section, bg=COLORS["card_bg"])
        ch_grid.pack(fill="x")
        ch_cols, btn_width = self._calc_chapter_layout(content_width)
        ch_font = self._chapter_btn_font(btn_width)
        for idx, ch in enumerate(detail.chapters):
            r, c = idx // ch_cols, idx % ch_cols
            is_downloaded = self._data_saver.chapter_exists(detail.source, detail.title, ch.title)
            is_meta_saved = (not is_downloaded and
                             self._data_saver.chapter_meta_saved(detail.source, detail.title, ch.title))
            if is_downloaded:
                btn_bg, btn_fg, btn_hover = COLORS["success_light"], COLORS["success"], COLORS["success_light_hover"]
            elif is_meta_saved:
                btn_bg, btn_fg, btn_hover = COLORS["tag_bg"], COLORS["text_secondary"], COLORS["chapter_btn_hover"]
            else:
                btn_bg, btn_fg, btn_hover = COLORS["chapter_btn"], COLORS["text"], COLORS["chapter_btn_hover"]
            btn = RoundedButton(
                ch_grid, text=self._format_chapter_btn_text(ch.title, btn_width),
                command=lambda i=idx: self._on_chapter_click(i, detail),
                width=btn_width, height=32, radius=6, bg=btn_bg, fg=btn_fg,
                hover_bg=btn_hover, font=ch_font)
            btn._full_title = ch.title
            btn.grid(row=r, column=c, padx=CHAPTER_CELL_GAP // 2, pady=4, sticky="ew")
            self._chapter_card_refs[idx] = btn
        for c in range(ch_cols):
            ch_grid.grid_columnconfigure(c, weight=1)

    def _on_chapter_click(self, idx: int, detail: ComicDetail) -> None:
        ch = detail.chapters[idx]
        if self._download_select_mode:
            self._on_toggle_chapter_selected(idx)
        else:
            self._on_read_chapter(ch, detail)

    # -- 下载模式 --

    def _on_enter_download_mode(self) -> None:
        self._download_select_mode = True
        self._selected_chapters.clear()
        # 隐藏入口按钮，显示操作按钮
        self._dm_enter_btn.pack_forget()
        self._dm_cancel_btn.pack(side="right", padx=(4, 0))
        self._dm_download_btn.pack(side="right", padx=(4, 0))
        self._dm_invert_btn.pack(side="right", padx=(4, 0))
        self._dm_select_all_btn.pack(side="right", padx=(4, 0))

    def _on_exit_download_mode(self) -> None:
        self._download_select_mode = False
        # 恢复所有选中按钮为原始颜色
        for idx in list(self._selected_chapters):
            if idx in self._chapter_card_refs:
                btn = self._chapter_card_refs[idx]
                btn._bg = COLORS["chapter_btn"]
                btn._fg = COLORS["text"]
                btn._draw_button(btn._bg)
        self._selected_chapters.clear()
        # 隐藏操作按钮，恢复入口按钮
        self._dm_select_all_btn.pack_forget()
        self._dm_invert_btn.pack_forget()
        self._dm_download_btn.pack_forget()
        self._dm_cancel_btn.pack_forget()
        self._dm_enter_btn.pack(side="right")

    def _on_toggle_chapter_selected(self, idx: int) -> None:
        if idx not in self._chapter_card_refs:
            return
        btn = self._chapter_card_refs[idx]
        # 已下载的不可选
        detail = self._current_detail
        if detail:
            ch = detail.chapters[idx]
            if self._data_saver.chapter_exists(detail.source, detail.title, ch.title):
                return
        if idx in self._selected_chapters:
            self._selected_chapters.discard(idx)
            btn._bg = COLORS["chapter_btn"]
            btn._fg = COLORS["text"]
            btn._draw_button(btn._bg)
        else:
            self._selected_chapters.add(idx)
            btn._bg = "#1E3A5F"  # 深蓝色
            btn._fg = "#FFFFFF"
            btn._draw_button(btn._bg)

    def _on_select_all(self) -> None:
        detail = self._current_detail
        if not detail:
            return
        for idx, ch in enumerate(detail.chapters):
            if self._data_saver.chapter_exists(detail.source, detail.title, ch.title):
                continue
            if idx not in self._selected_chapters:
                self._selected_chapters.add(idx)
                if idx in self._chapter_card_refs:
                    btn = self._chapter_card_refs[idx]
                    btn._bg = "#1E3A5F"
                    btn._fg = "#FFFFFF"
                    btn._draw_button(btn._bg)

    def _on_invert_selection(self) -> None:
        detail = self._current_detail
        if not detail:
            return
        for idx, ch in enumerate(detail.chapters):
            if self._data_saver.chapter_exists(detail.source, detail.title, ch.title):
                continue
            if idx in self._selected_chapters:
                self._selected_chapters.discard(idx)
                if idx in self._chapter_card_refs:
                    btn = self._chapter_card_refs[idx]
                    btn._bg = COLORS["chapter_btn"]
                    btn._fg = COLORS["text"]
                    btn._draw_button(btn._bg)
            else:
                self._selected_chapters.add(idx)
                if idx in self._chapter_card_refs:
                    btn = self._chapter_card_refs[idx]
                    btn._bg = "#1E3A5F"
                    btn._fg = "#FFFFFF"
                    btn._draw_button(btn._bg)

    # ==================== 虚拟滚动阅读器 ====================

    def _on_read_chapter(self, chapter: ChapterItem, detail: ComicDetail) -> None:
        self._current_source = detail.source
        self._current_detail = detail
        self._reader_chapters = detail.chapters
        idx = next((i for i, ch in enumerate(detail.chapters) if ch.chapter_id == chapter.chapter_id), 0)
        self._reader_chapter_idx = idx
        self._clear_content()
        Label(self._content, text=f"加载中: {chapter.title}", bg=COLORS["bg"],
              fg=COLORS["text_secondary"], font=("Microsoft YaHei UI", 14)).pack(expand=True)
        threading.Thread(target=self._reader_load_thread, args=(chapter, idx), daemon=True).start()

    def _reader_load_thread(self, chapter: ChapterItem, idx: int) -> None:
        try:
            comic_title = self._current_detail.title if self._current_detail else ""
            urls = self._load_chapter_images_local(self._current_source, comic_title, chapter.title)
            if not urls:
                urls = self._manager.get_chapter_images(self._current_source, chapter.chapter_id,
                                                        comic_title, chapter.title)
            self._root.after(0, lambda: self._init_reader(urls, chapter.title, idx))
        except QuotaExceededError as e:
            msg = f"日图片配额已用完（{e.current}/{e.limit}页），请明天再试。"
            self._root.after(0, lambda m=msg: messagebox.showwarning("配额超限", m))
        except Exception as e:
            msg = f"获取章节图片失败: {e}"
            logger.error(msg)
            self._root.after(0, lambda m=msg: messagebox.showerror("错误", m))

    def _load_chapter_images_local(self, source: str, comic_title: str, chapter_title: str) -> List[str]:
        chapter_dir = os.path.join(start.DATA_DIR, source, comic_title, chapter_title)
        if not os.path.isdir(chapter_dir):
            return []
        names = [f for f in os.listdir(chapter_dir) if f.lower().endswith((".jpg", ".png", ".webp"))]
        files = [os.path.join(chapter_dir, f) for f in sorted(names, key=self._natural_filename_key)]
        if files:
            logger.info(f"[{comic_title}] [{chapter_title}] 从本地提取到{len(files)}张漫画图片")
        return files

    @staticmethod
    def _natural_filename_key(filename: str) -> list:
        return [int(part) if part.isdigit() else part.lower() for part in re.split(r"(\d+)", filename)]

    def _init_reader(self, urls: List[str], title: str, chapter_idx: int) -> None:
        if not urls:
            self._clear_content()
            Label(self._content, text="该章节无图片", bg=COLORS["bg"],
                  fg=COLORS["text_secondary"], font=("Microsoft YaHei UI", 14)).pack(expand=True)
            return
        self._current_view = "reader"
        # 重置虚拟滚动状态
        self._vs_image_urls = list(urls)
        self._vs_image_cache.clear()
        self._vs_loaded.clear()
        self._vs_loading.clear()
        self._vs_visible.clear()
        self._vs_slot_canvas_ids.clear()
        self._vs_slot_text_ids.clear()
        self._vs_title_items = [(0, title)]
        self._vs_title_ids.clear()
        self._vs_next_loading = False
        self._reader_chapter_idx = chapter_idx

        total = len(urls)
        self._vs_slot_heights = [PLACEHOLDER_HEIGHT + IMAGE_GAP] * total
        self._vs_slot_heights[0] += CHAPTER_TITLE_HEIGHT
        self._recalc_positions()

        self._clear_content()

        # 底部导航栏
        nav_bar = Frame(self._content, bg=COLORS["topbar_bg"], pady=6)
        nav_bar.pack(side="bottom", fill="x")
        Frame(self._content, bg=COLORS["border"], height=1).pack(side="bottom", fill="x")
        nav_inner = Frame(nav_bar, bg=COLORS["topbar_bg"])
        nav_inner.pack()
        RoundedButton(nav_inner, text="上一章", command=self._on_reader_prev, width=80, height=30, radius=6,
                      bg=COLORS["tag_bg"], fg=COLORS["text"], hover_bg=COLORS["chapter_btn_hover"],
                      font=("Microsoft YaHei UI", 9)).pack(side="left", padx=(0, 12))
        RoundedButton(nav_inner, text="目录", command=self._on_back, width=64, height=30, radius=6,
                      bg=COLORS["accent"], fg="#FFFFFF", hover_bg=COLORS["accent_hover"],
                      font=("Microsoft YaHei UI", 9)).pack(side="left", padx=(0, 12))
        RoundedButton(nav_inner, text="下一章", command=self._on_reader_next, width=80, height=30, radius=6,
                      bg=COLORS["tag_bg"], fg=COLORS["text"], hover_bg=COLORS["chapter_btn_hover"],
                      font=("Microsoft YaHei UI", 9)).pack(side="left")

        # Canvas（隐藏滚动条，使用鼠标滚轮滚动）
        self._reader_canvas = Canvas(self._content, highlightthickness=0, bg=COLORS["bg"])
        self._reader_canvas.pack(fill="both", expand=True)
        self._reader_canvas.bind("<Configure>", self._on_vs_configure)
        self._reader_canvas.bind_all("<MouseWheel>", self._on_vs_scroll)

        self._update_vs_scrollregion()
        self._render_vs()
        self._trigger_vs_preload()

    # -- 虚拟滚动核心 --

    def _recalc_positions(self) -> None:
        self._vs_slot_y = []
        y = 0
        for h in self._vs_slot_heights:
            self._vs_slot_y.append(y)
            y += h

    def _get_vs_total_height(self) -> int:
        if not self._vs_slot_y:
            return 0
        return self._vs_slot_y[-1] + self._vs_slot_heights[-1]

    def _update_vs_scrollregion(self) -> None:
        if not self._reader_canvas:
            return
        total_h = self._get_vs_total_height()
        w = self._reader_canvas.winfo_width() or start.WINDOW_WIDTH
        self._reader_canvas.configure(scrollregion=(0, 0, w, total_h))

    def _get_vs_visible_range(self) -> Tuple[int, int]:
        if not self._reader_canvas:
            return (0, 0)
        total_h = self._get_vs_total_height()
        if total_h == 0:
            return (0, 0)
        yv = self._reader_canvas.yview()
        return (int(yv[0] * total_h), int(yv[1] * total_h))

    def _get_vs_visible_indices(self) -> Tuple[int, int]:
        if not self._vs_slot_y:
            return (0, 0)
        y_top, y_bot = self._get_vs_visible_range()
        total = len(self._vs_slot_y)
        lo, hi = 0, total
        while lo < hi:
            mid = (lo + hi) // 2
            if self._vs_slot_y[mid] + self._vs_slot_heights[mid] <= y_top:
                lo = mid + 1
            else:
                hi = mid
        first = lo
        lo, hi = first, total
        while lo < hi:
            mid = (lo + hi) // 2
            if self._vs_slot_y[mid] >= y_bot:
                hi = mid
            else:
                lo = mid + 1
        last = lo
        return (max(0, first - BUFFER_PAGES), min(total, last + BUFFER_PAGES))

    def _render_vs(self) -> None:
        if not self._reader_canvas or not self._vs_slot_y:
            return
        first, last = self._get_vs_visible_indices()
        needed = set(range(first, last))
        # 移除
        for idx in (self._vs_visible - needed):
            if idx in self._vs_slot_canvas_ids:
                self._reader_canvas.delete(self._vs_slot_canvas_ids.pop(idx))
            if idx in self._vs_slot_text_ids:
                self._reader_canvas.delete(self._vs_slot_text_ids.pop(idx))
        self._vs_visible -= (self._vs_visible - needed)
        # 添加
        cw = self._reader_canvas.winfo_width()
        cx = (cw // 2) if cw > 100 else start.WINDOW_WIDTH // 2
        for idx in (needed - self._vs_visible):
            if idx >= len(self._vs_slot_y):
                continue
            y = self._vs_slot_y[idx]
            url = self._vs_image_urls[idx]
            if url in self._vs_image_cache:
                photo = self._vs_image_cache[url]
                item_id = self._reader_canvas.create_image(cx, y + self._vs_slot_heights[idx] // 2,
                                                           image=photo, anchor="center")
                self._vs_slot_canvas_ids[idx] = item_id
            else:
                text_y = y + self._vs_slot_heights[idx] // 2
                t = f"第{idx+1}页 加载中..." if idx in self._vs_loading else f"第{idx+1}页"
                tid = self._reader_canvas.create_text(cx, text_y, text=t, fill=COLORS["text_secondary"],
                                                      font=("Microsoft YaHei UI", 10))
                self._vs_slot_text_ids[idx] = tid
        self._vs_visible |= (needed - self._vs_visible)
        # 渲染章节标题
        y_top, y_bot = self._get_vs_visible_range()
        cw = self._reader_canvas.winfo_width()
        cx = (cw // 2) if cw > 100 else start.WINDOW_WIDTH // 2
        for title_y, title_text in self._vs_title_items:
            if y_top - 100 <= title_y <= y_bot + 100:
                if title_y not in self._vs_title_ids:
                    tid = self._reader_canvas.create_text(cx, title_y + CHAPTER_TITLE_HEIGHT // 2,
                                                          text=f"——— {title_text} ———",
                                                          fill=COLORS["accent"], font=("Microsoft YaHei UI", 11, "bold"))
                    self._vs_title_ids[title_y] = tid
            else:
                if title_y in self._vs_title_ids:
                    self._reader_canvas.delete(self._vs_title_ids.pop(title_y))

    def _force_redraw_vs(self) -> None:
        if not self._reader_canvas:
            return
        for idx in list(self._vs_visible):
            if idx in self._vs_slot_canvas_ids:
                self._reader_canvas.delete(self._vs_slot_canvas_ids.pop(idx))
            if idx in self._vs_slot_text_ids:
                self._reader_canvas.delete(self._vs_slot_text_ids.pop(idx))
        for ty in list(self._vs_title_ids):
            self._reader_canvas.delete(self._vs_title_ids.pop(ty))
        self._vs_visible.clear()
        self._render_vs()

    def _on_vs_configure(self, event) -> None:
        if self._reader_canvas:
            self._update_vs_scrollregion()
            self._force_redraw_vs()

    def _on_vs_scroll(self, event) -> None:
        if self._current_view != "reader" or not self._reader_canvas:
            return
        self._reader_canvas.yview_scroll(int(-1 * (event.delta / 120)), "units")
        self._render_vs()
        self._trigger_vs_preload()

    def _trigger_vs_preload(self) -> None:
        if not self._reader_canvas or not self._vs_slot_y:
            return
        total = len(self._vs_image_urls)
        first, last = self._get_vs_visible_indices()
        pf = max(0, first - start.PRELOAD_PAGES // 4)
        pl = min(total, last + start.PRELOAD_PAGES // 2)
        for i in range(pf, pl):
            self._enqueue_reader_image(i)
        # 检查是否到底加载下一章
        y_top, y_bot = self._get_vs_visible_range()
        total_h = self._get_vs_total_height()
        if total_h > 0 and y_bot >= total_h * 0.90 and not self._vs_next_loading:
            if len(self._vs_loaded) >= total * 0.85:
                self._load_next_chapter_vs()

    def _enqueue_reader_image(self, index: int) -> None:
        if index in self._vs_loaded or index in self._vs_loading:
            return
        if index >= len(self._vs_image_urls):
            return
        self._vs_loading.add(index)
        self._image_executor.submit(self._download_reader_image, index)

    def _download_reader_image(self, index: int) -> None:
        try:
            url = self._vs_image_urls[index]
            if os.path.isfile(url):
                with open(url, "rb") as f:
                    data = f.read()
            else:
                resp = self._fetch_image(url)
                data = resp.content
            self._image_queue.put((index, data, None))
        except Exception:
            self._image_queue.put((index, None, True))

    def _process_reader_images(self) -> None:
        processed = 0
        try:
            while processed < 5:
                index, data, error = self._image_queue.get_nowait()
                if error or data is None:
                    self._vs_loading.discard(index)
                    if self._reader_canvas and index in self._vs_slot_text_ids:
                        self._reader_canvas.itemconfig(
                            self._vs_slot_text_ids[index],
                            text=f"第{index+1}页 加载失败",
                        )
                else:
                    self._on_reader_image_loaded(index, data)
                processed += 1
        except queue.Empty:
            pass
        self._root.after(100, self._process_reader_images)

    def _on_reader_image_loaded(self, index: int, img_data: bytes) -> None:
        try:
            img = Image.open(BytesIO(img_data))
            cw = READER_IMAGE_WIDTH
            if self._reader_canvas:
                w = self._reader_canvas.winfo_width()
                if w > 100:
                    cw = min(READER_IMAGE_WIDTH, w - 40)
            ratio = cw / img.width
            new_h = int(img.height * ratio)
            img = img.resize((cw, new_h), Image.Resampling.LANCZOS)
            photo = ImageTk.PhotoImage(img)
            url = self._vs_image_urls[index]
            self._vs_image_cache[url] = photo
            self._vs_loaded.add(index)
            self._vs_loading.discard(index)
            # 更新高度
            old_h = self._vs_slot_heights[index]
            new_slot_h = new_h + IMAGE_GAP
            changed = (new_slot_h != old_h)
            if changed:
                self._vs_slot_heights[index] = new_slot_h
                self._recalc_positions()
                self._update_vs_scrollregion()
            if index in self._vs_visible:
                if index in self._vs_slot_canvas_ids:
                    self._reader_canvas.delete(self._vs_slot_canvas_ids.pop(index))
                if index in self._vs_slot_text_ids:
                    self._reader_canvas.delete(self._vs_slot_text_ids.pop(index))
                self._vs_visible.discard(index)
            if changed:
                self._force_redraw_vs()
            else:
                self._render_vs()
        except Exception as e:
            logger.debug(f"渲染阅读器图片失败[{index}]: {e}")
            self._vs_loading.discard(index)

    def _load_next_chapter_vs(self) -> None:
        if self._reader_chapter_idx - 1 < 0:
            return
        self._vs_next_loading = True
        next_idx = self._reader_chapter_idx - 1
        next_ch = self._reader_chapters[next_idx]
        threading.Thread(target=self._reader_next_thread, args=(next_ch, next_idx), daemon=True).start()

    def _reader_next_thread(self, chapter: ChapterItem, idx: int) -> None:
        try:
            comic_title = self._current_detail.title if self._current_detail else ""
            urls = self._load_chapter_images_local(self._current_source, comic_title, chapter.title)
            if not urls:
                urls = self._manager.get_chapter_images(self._current_source, chapter.chapter_id,
                                                        comic_title, chapter.title)
            self._root.after(0, lambda: self._append_chapter_vs(urls, chapter.title, idx))
        except QuotaExceededError as e:
            msg = f"日图片配额已用完（{e.current}/{e.limit}页），请明天再试。"
            self._root.after(0, lambda m=msg: messagebox.showwarning("配额超限", m))
            self._vs_next_loading = False
        except Exception as e:
            logger.debug(f"预加载下一章失败: {e}")
            self._vs_next_loading = False

    def _append_chapter_vs(self, urls: List[str], title: str, chapter_idx: int) -> None:
        if not urls:
            self._vs_next_loading = False
            return
        current_h = self._get_vs_total_height()
        self._vs_title_items.append((current_h, title))
        offset = len(self._vs_image_urls)
        self._vs_image_urls.extend(urls)
        for i in range(len(urls)):
            h = PLACEHOLDER_HEIGHT + IMAGE_GAP
            if i == 0:
                h += CHAPTER_TITLE_HEIGHT
            self._vs_slot_heights.append(h)
        self._recalc_positions()
        self._update_vs_scrollregion()
        self._reader_chapter_idx = chapter_idx
        self._vs_next_loading = False
        self._trigger_vs_preload()

    def _on_reader_prev(self) -> None:
        if self._reader_chapter_idx + 1 >= len(self._reader_chapters):
            messagebox.showinfo("提示", "已是第一章")
            return
        prev_idx = self._reader_chapter_idx + 1
        ch = self._reader_chapters[prev_idx]
        self._cleanup_reader()
        self._clear_content()
        Label(self._content, text=f"加载中: {ch.title}", bg=COLORS["bg"],
              fg=COLORS["text_secondary"], font=("Microsoft YaHei UI", 14)).pack(expand=True)
        threading.Thread(target=self._reader_load_thread, args=(ch, prev_idx), daemon=True).start()

    def _on_reader_next(self) -> None:
        if self._reader_chapter_idx - 1 < 0:
            messagebox.showinfo("提示", "已是最后一章")
            return
        next_idx = self._reader_chapter_idx - 1
        ch = self._reader_chapters[next_idx]
        self._cleanup_reader()
        self._clear_content()
        Label(self._content, text=f"加载中: {ch.title}", bg=COLORS["bg"],
              fg=COLORS["text_secondary"], font=("Microsoft YaHei UI", 14)).pack(expand=True)
        threading.Thread(target=self._reader_load_thread, args=(ch, next_idx), daemon=True).start()

    def _cleanup_reader(self) -> None:
        self._vs_image_urls.clear()
        self._vs_image_cache.clear()
        self._vs_loaded.clear()
        self._vs_loading.clear()
        self._vs_visible.clear()
        self._vs_slot_canvas_ids.clear()
        self._vs_slot_text_ids.clear()
        self._vs_title_items.clear()
        self._vs_title_ids.clear()
        self._vs_slot_heights.clear()
        self._vs_slot_y.clear()
        self._vs_next_loading = False
        self._reader_canvas = None

    # ==================== 下载 ====================

    def _on_download_selected(self) -> None:
        if not self._selected_chapters:
            messagebox.showwarning("未选择", "请先选择要下载的章节")
            return
        detail = self._current_detail
        selected = [detail.chapters[i] for i in sorted(self._selected_chapters)]
        if not messagebox.askyesno("确认", f"将下载 {len(selected)} 个章节，继续?"):
            return
        self._download_select_mode = False
        self._selected_chapters.clear()
        threading.Thread(target=self._download_chapters_thread,
                         args=(selected, detail.title, detail.source), daemon=True).start()

    def _download_chapters_thread(self, chapters: List[ChapterItem], title: str, source: str) -> None:
        success, failed, skipped = 0, 0, 0
        total = len(chapters)
        logger.info(f"开始下载《{title}》，共 {total} 章")
        self._save_comic_cover_and_info(title)
        for i, ch in enumerate(chapters):
            if self._data_saver.chapter_exists(source, title, ch.title):
                skipped += 1
                logger.info(f"《{title}》-{ch.title} 已存在，跳过")
                continue
            try:
                urls = self._manager.get_chapter_images(source, ch.chapter_id, title, ch.title)
                if not urls:
                    logger.warning(f"《{title}》-{ch.title} 无图片，跳过")
                    failed += 1
                    continue
                logger.info(f"《{title}》-{ch.title} 开始下载 (共{len(urls)}页) [进度: {i + 1 - skipped}/{total - skipped}]")
                image_bytes = asyncio.run(
                    self._download_images_async(urls, title, ch.title))
                if not image_bytes:
                    logger.error(f"《{title}》-{ch.title} 所有图片下载失败")
                    failed += 1
                    continue
                self._data_saver.save_chapter_images(source, title, ch.title, image_bytes)
                success += 1
                logger.info(f"《{title}》-{ch.title} 下载完成 ({len(image_bytes)}/{len(urls)}页)")
            except QuotaExceededError as e:
                msg = f"配额超限（{e.current}/{e.limit}页），请明天再试。"
                self._root.after(0, lambda m=msg: messagebox.showwarning("配额超限", m))
                logger.warning(f"《{title}》-{ch.title} 下载中断: {msg}")
                failed += 1
                break
            except Exception as e:
                logger.error(f"《{title}》-{ch.title} 下载失败: {e}")
                failed += 1
        logger.info(f"下载完成: 成功 {success} / 失败 {failed} / 跳过 {skipped}")
        self._root.after(0, lambda: messagebox.showinfo(
            "下载完成", f"成功: {success}\n失败: {failed}\n跳过: {skipped}"))

    async def _download_images_async(self, urls: List[str], title: str, ch_title: str) -> List[bytes]:
        import asyncio as _asyncio
        sem = _asyncio.Semaphore(start.DOWNLOAD_CONCURRENCY)
        results: List[Tuple[int, bytes]] = []
        errors: List[int] = []

        async def _download_one(idx: int, url: str) -> None:
            for retry in range(start.REQUEST_RETRY):
                try:
                    async with sem:
                        loop = _asyncio.get_running_loop()
                        resp = await loop.run_in_executor(None, self._fetch_image, url)
                    logger.info(f"{title}-{ch_title}-p{idx + 1}")
                    results.append((idx, resp.content))
                    return
                except Exception as e:
                    status = getattr(getattr(e, 'response', None), 'status_code', None)
                    if status in (429, 401) and retry < start.REQUEST_RETRY - 1:
                        delay = (retry + 1) * 3
                        logger.warning(f"{title}-{ch_title}-p{idx + 1} {status}错误, {delay}秒后重试(第{retry+1}次)")
                        await _asyncio.sleep(delay)
                    else:
                        logger.warning(f"{title}-{ch_title}-p{idx + 1} 下载失败: {e}")
                        errors.append(idx)
                        break

        tasks = [_download_one(i, url) for i, url in enumerate(urls)]
        await _asyncio.gather(*tasks)
        if errors:
            logger.warning(f"{title}-{ch_title} 共{len(errors)}张图片下载失败: 页码{errors}")
        results.sort(key=lambda x: x[0])
        return [r[1] for r in results]

    def _save_comic_cover_and_info(self, title: str) -> None:
        d = self._current_detail
        if not d:
            return
        try:
            if d.cover_url:
                resp = self._fetch_image(d.cover_url)
                self._data_saver.save_cover_image(self._current_source, title, resp.content)
        except Exception:
            pass
        try:
            self._data_saver.save_comic_info(self._current_source, title, {
                "title": d.title, "comic_id": d.comic_id, "author": d.author,
                "cover_url": d.cover_url, "description": d.description,
                "tags": d.tags, "country": d.country, "year": d.year,
                "status": d.status, "source": d.source, "chapters_count": len(d.chapters),
                "chapters": [{"title": ch.title, "chapter_id": ch.chapter_id, "url": ch.url}
                            for ch in d.chapters]})
        except Exception:
            pass

    # ==================== 网络请求 ====================

    def _fetch_image(self, url: str):
        if "komiic.com" in url:
            referer = "https://komiic.com"
        elif "patternrecognition.cn" in url:
            referer = "https://www.patternrecognition.cn/"
        elif "content.mkzcdn.com" in url:
            referer = ""
        elif "mangabz.com" in url:
            referer = "https://www.mangabz.com/"
        elif "baozimh.org" in url:
            referer = "https://baozimh.org/"
        elif "g-mh.online" in url or "1.6wm.top" in url or "g-mh.org" in url:
            referer = "https://m.g-mh.org/"
        else:
            referer = "https://mycomic.com"
        headers = {"User-Agent": start.USER_AGENT}
        if referer:
            headers["Referer"] = referer
        spider = self._manager.get(self._current_source)
        if spider:
            for key, value in spider.get_image_headers(url).items():
                if value:
                    headers[key] = value
                else:
                    headers.pop(key, None)
        session = spider.get_http_session() if spider else None
        for attempt in range(start.REQUEST_RETRY):
            try:
                if "komiic.com" in url and session is not None:
                    resp = session.get(url, headers=headers, timeout=start.REQUEST_TIMEOUT)
                elif "komiic.com" in url:
                    resp = std_requests.get(url, headers=headers, timeout=start.REQUEST_TIMEOUT)
                elif "mangabz.com" in url:
                    resp = std_requests.get(url, headers=headers, timeout=start.REQUEST_TIMEOUT)
                else:
                    resp = cf_requests.get(url, headers=headers, timeout=start.REQUEST_TIMEOUT, impersonate="chrome120")
                resp.raise_for_status()
                return resp
            except Exception as e:
                status = getattr(getattr(e, 'response', None), 'status_code', None)
                if status in (429, 401) and attempt < start.REQUEST_RETRY - 1:
                    delay = (attempt + 1) * 2
                    logger.warning(f"{status}错误, {delay}秒后重试: {url[-40:]}")
                    time.sleep(delay)
                else:
                    raise

    # ==================== 后台队列 ====================

    def _start_pollers(self) -> None:
        self._process_reader_images()
        self._process_cover_results()

    def _process_cover_results(self) -> None:
        try:
            while True:
                comic_id, data, label, card_w, card_h = self._cover_queue.get_nowait()
                try:
                    img = Image.open(BytesIO(data))
                    img = self._resize_cover_image(img, card_w, card_h)
                    photo = ImageTk.PhotoImage(img)
                    cache_key = f"{comic_id}_{card_w}x{card_h}"
                    self._cover_cache[cache_key] = photo
                    if card_w >= CARD_WIDTH - 10:
                        self._cover_cache[comic_id] = photo
                    if label.winfo_exists():
                        self._root.after_idle(lambda l=label, p=photo: (
                            l.config(image=p, text=""),
                            setattr(l, 'image', p)
                        ) if l.winfo_exists() else None)
                except Exception:
                    pass
        except queue.Empty:
            pass
        self._root.after(200, self._process_cover_results)

    # ==================== 通用工具 ====================

    def _make_scrollable_canvas(self, parent: Frame) -> Tuple[Canvas, Frame, int]:
        """创建可滚动的 Canvas 容器（隐藏滚动条，使用鼠标滚轮）"""
        canvas = Canvas(parent, bg=COLORS["bg"], highlightthickness=0)
        canvas.pack(fill="both", expand=True)
        inner = Frame(canvas, bg=COLORS["bg"])
        inner_id = canvas.create_window((0, 0), window=inner, anchor="n")
        inner.bind("<Configure>", lambda e: canvas.configure(scrollregion=canvas.bbox("all")))

        def _on_resize(event, c=canvas, iid=inner_id):
            c.coords(iid, event.width // 2, 0)
            c.itemconfig(iid, width=event.width)
        canvas.bind("<Configure>", _on_resize)

        def _on_wheel(e, c=canvas):
            try:
                if e.delta > 0 and c.yview()[0] <= 0:
                    return
                if e.delta < 0 and c.yview()[1] >= 1.0:
                    return
                c.yview_scroll(int(-1 * (e.delta / 120)), "units")
            except Exception:
                pass
        canvas.bind_all("<MouseWheel>", _on_wheel)
        return canvas, inner, inner_id

    def run(self) -> None:
        """启动主事件循环并在关闭时保存用户偏好"""
        self._root.protocol("WM_DELETE_WINDOW", self._on_close)
        self._root.mainloop()

    def _on_close(self) -> None:
        """窗口关闭前持久化用户缓存并销毁窗口"""
        self._persist_user_cache()
        try:
            self._image_executor.shutdown(wait=False, cancel_futures=True)
            self._cover_executor.shutdown(wait=False, cancel_futures=True)
        except Exception:
            pass
        self._root.destroy()
