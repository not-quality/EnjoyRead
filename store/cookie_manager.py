"""Cookie 管理模块 — 持久化存储与读取各网站的 Cookie"""

import json
import logging
import os
from datetime import datetime
from typing import Optional

logger: logging.Logger = logging.getLogger(__name__)


class CookieManager:
    """管理 cookie 的读写与验证"""

    def __init__(self, cookie_dir: str) -> None:
        self._dir: str = cookie_dir
        self._file: str = os.path.join(cookie_dir, "cookies.json")
        self._data: dict = {}
        self._load()

    def _load(self) -> None:
        if not os.path.isfile(self._file):
            self._data = {}
            return
        try:
            with open(self._file, "r", encoding="utf-8") as f:
                self._data = json.load(f)
        except Exception as e:
            logger.warning(f"加载 cookie 文件失败: {e}")
            self._data = {}

    def _save(self) -> None:
        os.makedirs(self._dir, exist_ok=True)
        try:
            with open(self._file, "w", encoding="utf-8") as f:
                json.dump(self._data, f, ensure_ascii=False, indent=2)
        except Exception as e:
            logger.warning(f"保存 cookie 文件失败: {e}")

    def get_cookie(self, source: str) -> str:
        """获取指定源的 cookie 字符串，无则返回空字符串"""
        entry = self._data.get(source, {})
        return entry.get("cookie", "")

    def set_cookie(self, source: str, cookie: str) -> None:
        """保存指定源的 cookie"""
        entry = self._data.get(source, {})
        entry["cookie"] = cookie
        entry["checked_at"] = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
        self._data[source] = entry
        self._save()

    def clear_cookie(self, source: str) -> None:
        """清空指定源的 cookie"""
        entry = self._data.get(source, {})
        entry["cookie"] = ""
        entry["checked_at"] = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
        self._data[source] = entry
        self._save()

    def has_cookie(self, source: str) -> bool:
        """检查是否有有效的 cookie"""
        return bool(self.get_cookie(source))

    def get_checked_at(self, source: str) -> str:
        """获取上次验证时间"""
        entry = self._data.get(source, {})
        return entry.get("checked_at", "")

    def all_cookies(self) -> dict:
        """返回所有 cookie 数据，供 UI 使用"""
        return dict(self._data)
