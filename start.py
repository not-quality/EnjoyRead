# start.py — 项目配置与程序入口

import logging
import sys
import os


def _resolve_project_dir() -> str:
    """解析项目根目录：开发时用源码目录，PyInstaller 打包后用 exe 所在目录。"""
    if getattr(sys, "frozen", False):
        return os.path.dirname(sys.executable)
    return os.path.dirname(os.path.abspath(__file__))


if not getattr(sys, "frozen", False):
    sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

logging.basicConfig(
    level=logging.INFO,                                             # 日志级别: DEBUG / INFO / WARNING / ERROR
    format="%(asctime)s [%(levelname)s] %(name)s: %(message)s",     # 日志格式: 时间 [级别] 模块名: 消息
    datefmt="%H:%M:%S",                                             # 时间格式: 时:分:秒
)

# --- 项目根目录 ---
PROJECT_DIR: str = _resolve_project_dir()                           # 项目根目录绝对路径

# --- 数据源配置 ---
SOURCES: dict = {
    "mycomic": {
        "name": "MYCOMIC",          # 显示名称
        "enabled": True,            # 是否默认启用（搜索时使用）
        "url": "https://mycomic.com",
        "description": "SSR 服务端渲染，HTML 解析，curl_cffi 绕过 Cloudflare",
    },
    "komiic": {
        "name": "KOMIIC",
        "enabled": True,
        "url": "https://komiic.com",
        "description": "SPA 前后端分离，GraphQL API + Ticket 图片鉴权，支持 Cookie 登录提升配额",
    },
    "patternrecognition": {
        "name": "178漫画",
        "enabled": True,
        "url": "https://www.patternrecognition.cn/",
        "description": "SSR 服务端渲染，HTML 解析，章节图来自 content.mkzcdn.com",
    },
    "mangabz": {
        "name": "MANGABZ",
        "enabled": True,
        "url": "https://www.mangabz.com/",
        "description": "SSR + 动态图片接口，chapterimage.ashx packed JS 解包获取图片",
    },
    "gmh": {
        "name": "G社漫画",
        "enabled": True,
        "url": "https://m.g-mh.org/",
        "description": "Astro 静态页 + v2.apikk.top API，章节图片密文解码",
    },
    "baozimh": {
        "name": "包子漫画",
        "enabled": True,
        "url": "https://baozimh.org/",
        "description": "Astro 静态页 + v2.apikk.top API，章节图片密文解码",
    },
    "dongmanhi": {
        "name": "动漫嗨",
        "enabled": True,
        "url": "https://www.dongmanhi.com",
        "description": "SSR 服务端渲染，HTML 解析，章节图来自 img.dongmanhi.com",
    },
    "copymanga": {
        "name": "拷贝漫画",
        "enabled": True,
        "url": "https://www.2026copy.com",
        "description": "搜索 REST API + 详情 HTML，章节/图片 AES-CBC 密文解密",
    },
    "webtoons": {
        "name": "WEBTOON",
        "enabled": True,
        "url": "https://www.webtoons.com/zh-hant/",
        "description": "LINE WEBTOON 繁体中文站，即时搜索 API + 分页章节列表",
        "s2t_search": True,         # 搜索时自动将简体关键词转为繁体
    },
}

# --- 运行模式 ---
MODE: str = "gui"                       # 运行模式: gui (图形界面)
DEFAULT_SOURCE: str = "mycomic"         # 默认选中的数据源
DEFAULT_KEYWORD: str = ""               # 启动时预填的搜索关键词, 空字符串表示不预填

# --- 存储路径 ---
DATA_DIR: str = os.path.join(PROJECT_DIR, "data")               # 下载数据存放目录 (漫画图片 + info.json)
RESOURCE_DIR: str = os.path.join(PROJECT_DIR, "resource")       # 资源目录
COOKIE_DIR: str = os.path.join(RESOURCE_DIR, "cookie")          # Cookie 持久化存储目录
CACHE_DIR: str = os.path.join(RESOURCE_DIR, "cache")            # 用户偏好缓存目录

# 首次启动自动创建可写目录（打包后 data/resource 与 exe 同级）
for _dir in (DATA_DIR, COOKIE_DIR, CACHE_DIR):
    os.makedirs(_dir, exist_ok=True)

# --- 请求配置 ---
REQUEST_TIMEOUT: int = 15               # HTTP 请求超时时间 (秒)
REQUEST_RETRY: int = 3                  # 请求失败最大重试次数
USER_AGENT: str = (                     # 全局 User-Agent 请求头
    "Mozilla/5.0 (Windows NT 10.0; Win64; x64) "
    "AppleWebKit/537.36 (KHTML, like Gecko) "
    "Chrome/136.0.0.0 Safari/537.36"
)

# --- GUI 配置 ---
WINDOW_TITLE: str = "EnjoyRead - 漫画阅读器"       # 窗口标题
WINDOW_WIDTH: int = 1200                         # 窗口默认宽度 (像素)
WINDOW_HEIGHT: int = 800                         # 窗口默认高度 (像素)
WINDOW_MIN_WIDTH: int = 320                      # 窗口最小宽度 (像素，适配手机窄屏)
WINDOW_MIN_HEIGHT: int = 480                     # 窗口最小高度 (像素)
ITEMS_PER_ROW: int = 5                           # 宽屏时每行卡片数上限参考值

# --- 阅读器配置 ---
PRELOAD_PAGES: int = 30             # 阅读器预加载页数 (前后各预加载 N 页)

# --- 下载配置 ---
DOWNLOAD_CONCURRENCY: int = 4       # 图片下载并发数 (同时下载的图片数量)


def main() -> None:
    """启动 EnjoyRead"""
    from ui.main_window import MainWindow
    window: MainWindow = MainWindow()
    window.run()


if __name__ == "__main__":
    main()
