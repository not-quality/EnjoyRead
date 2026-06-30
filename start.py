# start.py — 项目配置与程序入口

import logging
import sys
import os

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s [%(levelname)s] %(name)s: %(message)s",
    datefmt="%H:%M:%S",
)

# --- 项目根目录 ---
PROJECT_DIR: str = os.path.dirname(os.path.abspath(__file__))

# --- 数据源配置 ---
SOURCES: dict = {
    "mycomic": {
        "name": "MYCOMIC",
        "enabled": True,
    },
    "komiic": {
        "name": "KOMIIC",
        "enabled": True,
    },
}

# --- 运行模式 ---
MODE: str = "gui"
DEFAULT_SOURCE: str = "mycomic"
DEFAULT_KEYWORD: str = ""

# --- 存储路径 ---
DATA_DIR: str = os.path.join(PROJECT_DIR, "data")
RESOURCE_DIR: str = os.path.join(PROJECT_DIR, "resource")

# --- 请求配置 ---
REQUEST_TIMEOUT: int = 15
REQUEST_RETRY: int = 3
USER_AGENT: str = (
    "Mozilla/5.0 (Windows NT 10.0; Win64; x64) "
    "AppleWebKit/537.36 (KHTML, like Gecko) "
    "Chrome/136.0.0.0 Safari/537.36"
)

# --- GUI 配置 ---
WINDOW_TITLE: str = "EnjoyRead - 漫画阅读器"
WINDOW_WIDTH: int = 1200
WINDOW_HEIGHT: int = 800
ITEMS_PER_ROW: int = 5

# --- 阅读器配置 ---
PRELOAD_PAGES: int = 30

# --- 下载配置 ---
DOWNLOAD_CONCURRENCY: int = 4


def main() -> None:
    """启动 EnjoyRead"""
    from ui.main_window import MainWindow
    window: MainWindow = MainWindow()
    window.run()


if __name__ == "__main__":
    main()
