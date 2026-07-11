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
from tkinter import Tk, Frame, Entry, Label, Canvas, Scrollbar, messagebox, StringVar, Button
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
DETAIL_MIN_WIDTH: int = 760
COLLAPSE_ROWS: int = 2  # 搜索结果每源默认显示行数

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
        self._active = active
        if active:
            self._draw_button(self._bg_active)
        else:
            self._draw_button(self._bg)


# ========== 主题切换图标按钮 ==========
class ThemeIconButton(Canvas):
    """顶部栏主题切换按钮，浅色模式显示月亮、深色模式显示太阳"""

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
        parent_bg: str = COLORS["topbar_bg"]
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
        self._root.minsize(900, 600)
        self._root.configure(bg=COLORS["bg"])
        self._eye_mode: bool = False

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
        self._selected_sources: Set[str] = set(
            s for s, c in start.SOURCES.items() if c.get("enabled", False))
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

    def _make_cover_placeholder(self) -> ImageTk.PhotoImage:
        color = (48, 52, 60) if self._eye_mode else (220, 224, 230)
        placeholder_img = Image.new("RGB", (CARD_WIDTH - 10, 180), color)
        return ImageTk.PhotoImage(placeholder_img)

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

        # 左：主题切换图标（浅色显示月亮，深色显示太阳）
        self._theme_toggle_btn: ThemeIconButton = ThemeIconButton(
            topbar, is_dark_mode=self._eye_mode, command=self._on_toggle_eye_mode)
        self._theme_toggle_btn.pack(side="left")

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
        if render_home:
            self._show_home_view()

    def _build_nav(self) -> None:
        nav_frame: Frame = Frame(self._main_area, bg=COLORS["nav_bg"], width=140)
        nav_frame.pack(side="left", fill="y")
        nav_frame.pack_propagate(False)
        Frame(self._main_area, bg=COLORS["border"], width=1).pack(side="left", fill="y")
        Label(nav_frame, text="EnjoyRead", bg=COLORS["nav_bg"], fg=COLORS["text"],
              font=("Microsoft YaHei UI", 13, "bold"), pady=16).pack(fill="x")
        self._nav_buttons: Dict[str, NavItem] = {}
        btn = NavItem(nav_frame, text="首页", command=self._on_nav_home)
        btn.pack(fill="x", padx=8, pady=(8, 2))
        self._nav_buttons["home"] = btn
        btn_sources = NavItem(nav_frame, text="数据来源", command=self._on_nav_sources)
        btn_sources.pack(fill="x", padx=8, pady=2)
        self._nav_buttons["sources"] = btn_sources
        btn2 = NavItem(nav_frame, text="我的配置", command=self._on_nav_config)
        btn2.pack(fill="x", padx=8, pady=2)
        self._nav_buttons["config"] = btn2
        self._set_nav_active("home")

    def _set_nav_active(self, name: str) -> None:
        for key, btn in self._nav_buttons.items():
            btn.set_active(key == name)

    def _on_toggle_eye_mode(self) -> None:
        keyword = self._search_entry.get() if hasattr(self, "_search_entry") else ""
        reader_urls = list(self._vs_image_urls) if self._current_view == "reader" else []
        reader_title = self._vs_title_items[0][1] if self._vs_title_items else ""
        reader_idx = self._reader_chapter_idx

        self._eye_mode = not self._eye_mode
        COLORS.clear()
        COLORS.update(EYE_COLORS if self._eye_mode else LIGHT_COLORS)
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
        Label(url_row, text=site_url or "—", font=("Microsoft YaHei UI", 9),
              bg=COLORS["card_bg"], fg=COLORS["accent"], anchor="w").pack(side="left", fill="x", expand=True)
        if site_url:
            RoundedButton(url_row, text="打开", width=52, height=24, radius=5,
                          bg=COLORS["accent_light"], fg=COLORS["accent"],
                          hover_bg=COLORS["chapter_btn_hover"],
                          font=("Microsoft YaHei UI", 8),
                          command=lambda u=site_url: webbrowser.open(u)).pack(side="right", padx=(8, 0))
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
        if self._current_page == "config":
            return
        self._current_page = "config"
        self._set_nav_active("config")
        self._clear_content()

        Label(self._content, text="Cookie 管理", font=("Microsoft YaHei UI", 16, "bold"),
              bg=COLORS["bg"], fg=COLORS["text"]).pack(pady=(40, 4))
        Label(self._content, text="粘贴浏览器中的完整 Cookie 字符串", font=("Microsoft YaHei UI", 11),
              bg=COLORS["bg"], fg=COLORS["text_secondary"]).pack(pady=(0, 20))

        cookies_data = self._cookie_manager.all_cookies()
        if cookies_data:
            for source, info in cookies_data.items():
                self._build_cookie_row(source, info)
        else:
            Label(self._content, text="暂无 cookie 配置", font=("Microsoft YaHei UI", 11),
                  bg=COLORS["bg"], fg=COLORS["text_secondary"]).pack(pady=20)

    def _build_cookie_row(self, source: str, info: dict) -> None:
        row = Frame(self._content, bg=COLORS["card_bg"], padx=16, pady=12)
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

        self._config_cookie_entry = Entry(entry_inner, width=50, relief="flat",
                                          font=("Microsoft YaHei UI", 9),
                                          bg=COLORS["card_bg"], fg=COLORS["text"],
                                          insertbackground=COLORS["text"])
        self._config_cookie_entry.pack(padx=8, pady=4)
        if cookie_val:
            self._config_cookie_entry.insert(0, cookie_val)

        RoundedButton(right, text="保存", command=lambda s=source: self._on_save_cookie(s),
                      width=56, height=28, radius=6, bg=COLORS["accent"], fg="#FFFFFF",
                      hover_bg=COLORS["accent_hover"], font=("Microsoft YaHei UI", 9)).pack(side="left")

    def _on_save_cookie(self, source: str) -> None:
        cookie = self._config_cookie_entry.get().strip()
        if cookie:
            self._cookie_manager.set_cookie(source, cookie)
            messagebox.showinfo("成功", f"{source} cookie 已保存")
        else:
            self._cookie_manager.clear_cookie(source)
            messagebox.showinfo("成功", f"{source} cookie 已清空")
        self._on_nav_config()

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
            return

        canvas, inner, inner_id = self._make_scrollable_canvas(self._content)
        HCARD_W, HCARD_H = 160, 200
        for source, display_name, titles in source_entries:
            Label(inner, text=f"[{display_name}]", bg=COLORS["bg"], fg=COLORS["accent"],
                  font=("Microsoft YaHei UI", 11, "bold"), anchor="w").pack(padx=16, pady=(10, 4))
            box_width = start.ITEMS_PER_ROW * (HCARD_W + 12)
            num_rows = (len(titles) + start.ITEMS_PER_ROW - 1) // start.ITEMS_PER_ROW
            box_height = num_rows * (HCARD_H + 12) + 16
            big_box = Canvas(inner, bg=COLORS["bg"], highlightthickness=0,
                            width=box_width, height=box_height)
            self._draw_rounded_box(big_box, box_width, box_height, 10,
                                  COLORS["card_bg"], COLORS["border"])
            big_box.pack(pady=4)
            for i, title in enumerate(titles):
                row, col = i // start.ITEMS_PER_ROW, i % start.ITEMS_PER_ROW
                card_cv = self._create_home_card(big_box, title, source, row, col)
                x = 6 + col * (HCARD_W + 12)
                y = 8 + row * (HCARD_H + 12)
                win_id = big_box.create_window(x, y, window=card_cv, anchor="nw")
                card_cv._hc_win_id = win_id

    def _create_home_card(self, parent: Canvas, title: str, source: str, row: int, col: int) -> Canvas:
        title_path = os.path.join(start.DATA_DIR, source, title)
        CARD_W, CARD_H, RADIUS = 160, 200, 4
        card = Canvas(parent, width=CARD_W, height=CARD_H,
                      bg=COLORS["bg"], highlightthickness=0)
        cache_key = f"{source}_{title}"
        has_cover = os.path.isfile(os.path.join(title_path, "info", "cover.jpg"))
        card._hc_source = source
        card._hc_title = title
        card._hc_cover_text = title[:8]
        card._hc_label_text = title[:12]
        card._hc_cover_key = cache_key
        card._hc_has_cover = has_cover and cache_key in self._local_cover_cache
        card._hc_parent = parent
        self._draw_rounded_box(card, CARD_W, CARD_H, RADIUS,
                               COLORS["card_bg"], COLORS["border"])
        cover_id = card.create_text(CARD_W // 2, 88, text=title[:8],
                                    fill=COLORS["text_secondary"],
                                    font=("Microsoft YaHei UI", 8))
        if has_cover:
            if cache_key in self._local_cover_cache:
                card.delete(cover_id)
                card.create_image(CARD_W // 2, 88, image=self._local_cover_cache[cache_key])
            else:
                try:
                    img = Image.open(os.path.join(title_path, "info", "cover.jpg"))
                    img.thumbnail((150, 160), Image.LANCZOS)
                    photo = ImageTk.PhotoImage(img)
                    self._local_cover_cache[cache_key] = photo
                    card._hc_has_cover = True
                    card.delete(cover_id)
                    card.create_image(CARD_W // 2, 88, image=photo)
                except Exception:
                    pass
        card.create_text(CARD_W // 2, CARD_H - 20, text=title[:12],
                         fill=COLORS["text"], font=("Microsoft YaHei UI", 9, "bold"),
                         width=150, justify="center")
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
        self._draw_shadow(big_box, card._hc_win_id, x, y)
        self._redraw_home_card(card, COLORS["card_hover_fill"], COLORS["shadow"])

    def _on_home_card_leave(self, card: Canvas) -> None:
        if self._hovered_card is not card:
            return
        self._hovered_card = None
        big_box: Canvas = card._hc_parent
        self._clear_shadow(big_box, card._hc_win_id)
        self._redraw_home_card(card, COLORS["card_bg"], COLORS["border"])

    def _redraw_home_card(self, card: Canvas, fill: str, border: str) -> None:
        CARD_W, CARD_H, RADIUS = 160, 200, 4
        card.delete("all")
        self._draw_rounded_box(card, CARD_W, CARD_H, RADIUS, fill, border)
        if card._hc_has_cover and card._hc_cover_key in self._local_cover_cache:
            card.create_image(CARD_W // 2, 88, image=self._local_cover_cache[card._hc_cover_key])
        else:
            card.create_text(CARD_W // 2, 88, text=card._hc_cover_text,
                            fill=COLORS["text_secondary"],
                            font=("Microsoft YaHei UI", 8))
        card.create_text(CARD_W // 2, CARD_H - 20, text=card._hc_label_text,
                         fill=COLORS["text"], font=("Microsoft YaHei UI", 9, "bold"),
                         width=150, justify="center")

    def _draw_shadow(self, big_box: Canvas, win_id: int, x: float, y: float) -> None:
        CARD_W, CARD_H, SHADOW_R = 160, 200, 6
        sx, sy = x + 3, y + 3
        r = SHADOW_R
        d = r * 2
        items = [
            big_box.create_arc(sx, sy, sx + d, sy + d, start=90, extent=90,
                              fill=COLORS["shadow"], outline=COLORS["shadow"]),
            big_box.create_arc(sx + CARD_W - d, sy, sx + CARD_W, sy + d, start=0, extent=90,
                              fill=COLORS["shadow"], outline=COLORS["shadow"]),
            big_box.create_arc(sx, sy + CARD_H - d, sx + d, sy + CARD_H, start=180, extent=90,
                              fill=COLORS["shadow"], outline=COLORS["shadow"]),
            big_box.create_arc(sx + CARD_W - d, sy + CARD_H - d, sx + CARD_W, sy + CARD_H,
                              start=270, extent=90, fill=COLORS["shadow"], outline=COLORS["shadow"]),
            big_box.create_rectangle(sx + r, sy, sx + CARD_W - r, sy + CARD_H,
                                    fill=COLORS["shadow"], outline=COLORS["shadow"]),
            big_box.create_rectangle(sx, sy + r, sx + CARD_W, sy + CARD_H - r,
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
            btn._fg = "#FFFFFF" if selected else COLORS["text"]
            btn._hover_bg = COLORS["success_light_hover"] if selected else COLORS["chapter_btn_hover"]
            btn.set_active(selected)
        if self._current_page == "sources" and hasattr(self, "_sources_status_label"):
            try:
                self._sources_status_label.configure(text=self._format_sources_status_text())
            except Exception:
                pass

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

        limit = COLLAPSE_ROWS * start.ITEMS_PER_ROW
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
            grid_width = start.ITEMS_PER_ROW * (CARD_WIDTH + 12)
            grid_frame = Frame(inner, bg=COLORS["bg"], width=grid_width)
            grid_frame.pack(pady=(0, 4))
            grid_frame.grid_propagate(False)
            grid_frame.configure(width=grid_width)
            for i in range(show_count):
                item = results[i]
                row, col = i // start.ITEMS_PER_ROW, i % start.ITEMS_PER_ROW
                self._create_search_card(grid_frame, item, row, col)
            num_rows = (show_count + start.ITEMS_PER_ROW - 1) // start.ITEMS_PER_ROW
            grid_frame.configure(height=num_rows * (CARD_HEIGHT + 12))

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

    def _create_search_card(self, parent: Frame, item: ComicItem, row: int, col: int) -> None:
        SC_RADIUS = 6
        card_cv = Canvas(parent, bg=COLORS["bg"], highlightthickness=0,
                        width=CARD_WIDTH, height=CARD_HEIGHT)
        self._draw_rounded_box(card_cv, CARD_WIDTH, CARD_HEIGHT, SC_RADIUS,
                              COLORS["card_bg"], COLORS["border"])
        card_cv.grid(row=row, column=col, padx=6, pady=6, sticky="nw")
        inner = Frame(card_cv, bg=COLORS["card_bg"])
        card_cv.create_window(CARD_WIDTH // 2, CARD_HEIGHT // 2, window=inner,
                             width=CARD_WIDTH - 12, height=CARD_HEIGHT - 12)
        # 封面
        cover_label = Label(inner, bg=COLORS["card_bg"], image=self._cover_placeholder)
        cover_label.image = self._cover_placeholder
        cover_label.pack(fill="both", expand=True, padx=4, pady=(4, 2))
        if item.cover_url:
            if item.comic_id in self._cover_cache:
                cover_label.config(image=self._cover_cache[item.comic_id], text="")
            else:
                self._cover_executor.submit(self._download_cover, item.comic_id, item.cover_url, cover_label)
        # 标题
        Label(inner, text=item.title, wraplength=CARD_WIDTH - 18, justify="center",
              bg=COLORS["card_bg"], fg=COLORS["text"], font=("Microsoft YaHei UI", 8, "bold")).pack(padx=4, pady=(2, 0))
        if item.latest_chapter:
            Label(inner, text=item.latest_chapter, bg=COLORS["card_bg"],
                  fg=COLORS["accent"], font=("Microsoft YaHei UI", 7)).pack(padx=4)
        # 点击
        for w in inner.winfo_children():
            w.bind("<Button-1>", lambda e, i=item: self._on_select_comic(i))
        inner.bind("<Button-1>", lambda e, i=item: self._on_select_comic(i))
        card_cv.bind("<Button-1>", lambda e, i=item: self._on_select_comic(i))
        # 悬停
        card_cv.bind("<Enter>", lambda e, c=card_cv, f=inner, r=SC_RADIUS: self._on_search_card_enter(c, f, r))
        card_cv.bind("<Leave>", lambda e, c=card_cv, f=inner, r=SC_RADIUS: self._on_search_card_leave(c, f, r))

    def _on_search_card_enter(self, card_cv: Canvas, inner: Frame, radius: int) -> None:
        card_cv.delete("all")
        self._draw_rounded_box(card_cv, CARD_WIDTH, CARD_HEIGHT, radius,
                              COLORS["card_bg"], COLORS["shadow"])
        card_cv.create_window(CARD_WIDTH // 2, CARD_HEIGHT // 2, window=inner,
                             width=CARD_WIDTH - 12, height=CARD_HEIGHT - 12)

    def _on_search_card_leave(self, card_cv: Canvas, inner: Frame, radius: int) -> None:
        card_cv.delete("all")
        self._draw_rounded_box(card_cv, CARD_WIDTH, CARD_HEIGHT, radius,
                              COLORS["card_bg"], COLORS["border"])
        card_cv.create_window(CARD_WIDTH // 2, CARD_HEIGHT // 2, window=inner,
                             width=CARD_WIDTH - 12, height=CARD_HEIGHT - 12)

    def _download_cover(self, comic_id: str, cover_url: str, label: Label) -> None:
        try:
            resp = self._fetch_image(cover_url)
            self._cover_queue.put((comic_id, resp.content, label))
        except Exception:
            pass

    def _download_detail_cover(self, cover_url: str, label: Label) -> None:
        try:
            resp = self._fetch_image(cover_url)
            img = Image.open(BytesIO(resp.content))
            img.thumbnail((140, 180), Image.LANCZOS)
            photo = ImageTk.PhotoImage(img)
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

        # 信息区（固定最小宽度）
        header_frame = Frame(inner, bg=COLORS["card_bg"], padx=20, pady=16)
        header_frame.pack(padx=20, pady=(16, 0), anchor="center")
        Frame(header_frame, bg=COLORS["card_bg"], height=0, width=DETAIL_MIN_WIDTH).pack(fill="x")

        # 左右栏
        header_content = Frame(header_frame, bg=COLORS["card_bg"])
        header_content.pack(fill="x")

        # 左栏：标题 + 元信息 + 标签 + 简介
        header_left = Frame(header_content, bg=COLORS["card_bg"])
        header_left.pack(side="left", fill="both", expand=True)

        # 右栏：封面
        header_right = Frame(header_content, bg=COLORS["card_bg"])
        header_right.pack(side="right", padx=(16, 0))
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
                    img.thumbnail((140, 180), Image.LANCZOS)
                    self._detail_cover_photo = ImageTk.PhotoImage(img)
                    cover_label.config(image=self._detail_cover_photo, text="")
                except Exception:
                    pass

        Label(header_left, text=detail.title, font=("Microsoft YaHei UI", 16, "bold"),
              bg=COLORS["card_bg"], fg=COLORS["text"]).pack(anchor="w", pady=(0, 8))

        # 元信息标签
        meta_frame = Frame(header_left, bg=COLORS["card_bg"])
        meta_frame.pack(anchor="w", fill="x", pady=(0, 8))
        for meta in filter(None, [
            f"作者: {detail.author}" if detail.author else "",
            f"年份: {detail.year}" if detail.year else "",
            f"地区: {detail.country}" if detail.country else "",
            f"状态: {detail.status}" if detail.status else "",
        ]):
            Label(meta_frame, text=meta, bg=COLORS["tag_bg"], fg=COLORS["text_secondary"],
                  padx=8, pady=2, font=("Microsoft YaHei UI", 9)).pack(side="left", padx=(0, 6))

        if detail.tags:
            tag_frame = Frame(header_left, bg=COLORS["card_bg"])
            tag_frame.pack(anchor="w", fill="x", pady=(0, 8))
            for t in detail.tags[:8]:
                Label(tag_frame, text=t, bg=COLORS["accent_light"], fg=COLORS["accent"],
                      padx=8, pady=2, font=("Microsoft YaHei UI", 9)).pack(side="left", padx=(0, 4))

        if detail.description:
            desc = detail.description[:300] + "..." if len(detail.description) > 300 else detail.description
            Label(header_left, text=desc, wraplength=560, justify="left", bg=COLORS["card_bg"],
                  fg=COLORS["text_secondary"], font=("Microsoft YaHei UI", 9)).pack(anchor="w", pady=(4, 0))

        # 章节列表区域（固定最小宽度）
        chapter_section = Frame(inner, bg=COLORS["card_bg"], padx=20, pady=16)
        chapter_section.pack(padx=20, pady=(12, 16), anchor="center")
        Frame(chapter_section, bg=COLORS["card_bg"], height=0, width=DETAIL_MIN_WIDTH).pack(fill="x")

        # 标题 + 下载操作栏
        ch_header = Frame(chapter_section, bg=COLORS["card_bg"])
        ch_header.pack(fill="x", pady=(0, 12))
        Label(ch_header, text=f"章节列表 (共{len(detail.chapters)}话)",
              font=("Microsoft YaHei UI", 12, "bold"), bg=COLORS["card_bg"], fg=COLORS["text"]).pack(side="left")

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
        ch_cols = 5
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
                ch_grid, text=ch.title,
                command=lambda i=idx: self._on_chapter_click(i, detail),
                width=140, height=32, radius=6, bg=btn_bg, fg=btn_fg,
                hover_bg=btn_hover, font=("Microsoft YaHei UI", 9))
            btn.grid(row=r, column=c, padx=4, pady=4, sticky="ew")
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

        # Canvas
        self._reader_canvas = Canvas(self._content, highlightthickness=0, bg=COLORS["bg"])
        reader_scroll = Scrollbar(self._content, command=self._reader_canvas.yview)
        self._style_scrollbar(reader_scroll)
        self._reader_canvas.configure(yscrollcommand=reader_scroll.set)
        self._reader_canvas.pack(side="left", fill="both", expand=True)
        reader_scroll.pack(side="right", fill="y")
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
                comic_id, data, label = self._cover_queue.get_nowait()
                try:
                    img = Image.open(BytesIO(data))
                    img.thumbnail((CARD_WIDTH - 10, 200), Image.LANCZOS)
                    photo = ImageTk.PhotoImage(img)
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
        canvas = Canvas(parent, bg=COLORS["bg"], highlightthickness=0)
        scrollbar = Scrollbar(parent, orient="vertical", command=canvas.yview)
        self._style_scrollbar(scrollbar)
        canvas.configure(yscrollcommand=scrollbar.set)
        canvas.pack(side="left", fill="both", expand=True)
        scrollbar.pack(side="right", fill="y")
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

    def _style_scrollbar(self, scrollbar: Scrollbar) -> None:
        try:
            scrollbar.configure(
                bg=COLORS["chapter_btn"],
                activebackground=COLORS["chapter_btn_hover"],
                troughcolor=COLORS["bg"],
                highlightbackground=COLORS["border"],
                relief="flat",
                bd=0,
            )
        except Exception:
            pass

    def run(self) -> None:
        self._root.mainloop()
