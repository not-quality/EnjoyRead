"""用户偏好缓存 — 护眼模式、数据源启用状态"""

import json
import logging
import os
from typing import Set

logger: logging.Logger = logging.getLogger(__name__)


class UserCacheManager:
    """管理用户偏好设置的读写与持久化"""

    def __init__(self, cache_dir: str) -> None:
        """初始化用户缓存管理器

        Args:
            cache_dir: 缓存文件目录
        """
        self._dir: str = cache_dir
        self._file: str = os.path.join(cache_dir, "user_cache.json")
        self._data: dict = {}
        self._load()

    def _load(self) -> None:
        """从磁盘加载缓存数据"""
        if not os.path.isfile(self._file):
            self._data = {}
            return
        try:
            with open(self._file, "r", encoding="utf-8") as f:
                self._data = json.load(f)
        except Exception as e:
            logger.warning(f"加载用户缓存失败: {e}")
            self._data = {}

    def _save(self) -> None:
        """将缓存数据写入磁盘"""
        os.makedirs(self._dir, exist_ok=True)
        try:
            with open(self._file, "w", encoding="utf-8") as f:
                json.dump(self._data, f, ensure_ascii=False, indent=2)
        except Exception as e:
            logger.warning(f"保存用户缓存失败: {e}")

    def get_eye_mode(self) -> bool:
        """获取上次保存的护眼模式状态"""
        return bool(self._data.get("eye_mode", False))

    def set_eye_mode(self, enabled: bool) -> None:
        """保存护眼模式状态"""
        self._data["eye_mode"] = bool(enabled)
        self._save()

    def load_enabled_sources(self, valid_sources: Set[str], default_enabled: Set[str]) -> Set[str]:
        """加载上次保存的数据源启用状态

        Args:
            valid_sources: 当前有效的数据源标识集合
            default_enabled: 无缓存时使用的默认启用集合
        """
        saved = self._data.get("enabled_sources")
        if not isinstance(saved, list):
            return set(default_enabled)
        return {s for s in saved if s in valid_sources}

    def set_enabled_sources(self, enabled_sources: Set[str]) -> None:
        """保存当前启用的数据源列表"""
        self._data["enabled_sources"] = sorted(enabled_sources)
        self._save()

    def save_all(self, eye_mode: bool, enabled_sources: Set[str]) -> None:
        """一次性保存护眼模式与数据源启用状态"""
        self._data.pop("search_keywords", None)
        self._data["eye_mode"] = bool(eye_mode)
        self._data["enabled_sources"] = sorted(enabled_sources)
        self._save()
