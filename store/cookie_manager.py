"""Cookie 管理模块 — 持久化存储与读取各网站的 Cookie"""

import json
import logging
import os
from datetime import datetime
from typing import Dict

import start

logger: logging.Logger = logging.getLogger(__name__)


class CookieManager:
    """管理 cookie 的读写与验证，启动时按 SOURCES 补齐空配置项。"""

    def __init__(self, cookie_dir: str) -> None:
        self._dir: str = cookie_dir
        self._file: str = os.path.join(cookie_dir, "cookies.json")
        self._data: dict = {}
        self._load()

    def _make_empty_entry(self, source_id: str, source_cfg: dict) -> dict:
        """为指定数据源生成默认空 cookie 配置。"""
        return {
            "website": source_cfg.get("url", ""),
            "name": source_cfg.get("name", source_id),
            "cookie": "",
            "checked_at": "",
        }

    def _ensure_defaults(self) -> bool:
        """补齐 SOURCES 中缺失的数据源 cookie 配置，返回是否有变更。"""
        changed: bool = False
        for source_id, source_cfg in start.SOURCES.items():
            if source_id not in self._data:
                self._data[source_id] = self._make_empty_entry(source_id, source_cfg)
                changed = True
                continue
            entry: dict = self._data[source_id]
            if not entry.get("name"):
                entry["name"] = source_cfg.get("name", source_id)
                changed = True
            if not entry.get("website"):
                entry["website"] = source_cfg.get("url", "")
                changed = True
            if "cookie" not in entry:
                entry["cookie"] = ""
                changed = True
            if "checked_at" not in entry:
                entry["checked_at"] = ""
                changed = True
        return changed

    def _load(self) -> None:
        """从 cookies.json 加载配置，并确保所有数据源均有默认项。"""
        file_existed: bool = os.path.isfile(self._file)
        if file_existed:
            try:
                with open(self._file, "r", encoding="utf-8") as f:
                    self._data = json.load(f)
            except Exception as e:
                logger.warning(f"加载 cookie 文件失败: {e}")
                self._data = {}
        else:
            self._data = {}
        if self._ensure_defaults() or not file_existed:
            self._save()

    def _save(self) -> None:
        """将 cookie 配置写入 cookies.json。"""
        os.makedirs(self._dir, exist_ok=True)
        try:
            with open(self._file, "w", encoding="utf-8") as f:
                json.dump(self._data, f, ensure_ascii=False, indent=2)
        except Exception as e:
            logger.warning(f"保存 cookie 文件失败: {e}")

    def get_cookie(self, source: str) -> str:
        """获取指定源的 cookie 字符串，无则返回空字符串。"""
        entry = self._data.get(source, {})
        return entry.get("cookie", "")

    def set_cookie(self, source: str, cookie: str) -> None:
        """保存指定源的 cookie。"""
        entry: dict = dict(self._data.get(source, self._make_empty_entry(source, start.SOURCES.get(source, {}))))
        entry["cookie"] = cookie
        entry["checked_at"] = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
        self._data[source] = entry
        self._save()

    def clear_cookie(self, source: str) -> None:
        """清空指定源的 cookie。"""
        entry: dict = dict(self._data.get(source, self._make_empty_entry(source, start.SOURCES.get(source, {}))))
        entry["cookie"] = ""
        entry["checked_at"] = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
        self._data[source] = entry
        self._save()

    def has_cookie(self, source: str) -> bool:
        """检查是否有有效的 cookie。"""
        return bool(self.get_cookie(source))

    def get_checked_at(self, source: str) -> str:
        """获取上次验证时间。"""
        entry = self._data.get(source, {})
        return entry.get("checked_at", "")

    def all_cookies(self) -> Dict[str, dict]:
        """返回所有 cookie 数据（按 SOURCES 顺序），供 UI 使用。"""
        self._ensure_defaults()
        return {source_id: dict(self._data[source_id]) for source_id in start.SOURCES if source_id in self._data}
