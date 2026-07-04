"""数据保存模块"""

import json
import logging
import os
from datetime import datetime
from typing import Dict, List

logger: logging.Logger = logging.getLogger(__name__)


class DataSaver:
    """保存漫画数据到本地"""

    def __init__(self, resource_dir: str, data_dir: str) -> None:
        self._resource_dir: str = resource_dir
        self._data_dir: str = data_dir

    def save_comic_data(self, source: str, data: Dict) -> str:
        """保存漫画元数据到 resource/{source}/{comic_id}.json

        Args:
            source: 数据源名称
            data: 漫画数据字典（含 comic_id, comic_url）

        Returns:
            保存的文件路径
        """
        source_dir: str = os.path.join(self._resource_dir, source)
        os.makedirs(source_dir, exist_ok=True)
        comic_id: str = str(data.get("comic_id", "unknown"))
        data["saved_at"] = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
        filepath: str = os.path.join(source_dir, f"{comic_id}.json")
        with open(filepath, "w", encoding="utf-8") as f:
            json.dump(data, f, ensure_ascii=False, indent=2)
        logger.info(f"保存漫画数据: {filepath}")
        return filepath

    def save_chapter_images(self, source: str, title: str, chapter_title: str,
                            images: List[bytes]) -> str:
        """保存章节图片到 data/{source}/{title}/{chapter_title}/01.jpg

        Args:
            source: 数据源名称（如 mycomic）
            title: 漫画标题
            chapter_title: 章节标题（用于文件夹名）
            images: 图片 bytes 列表

        Returns:
            保存的目录路径
        """
        if not images:
            logger.warning(f"章节无图片可保存: {title} - {chapter_title}")
            return ""
        clean_source: str = self._sanitize(source)
        clean_title: str = self._sanitize(title)
        clean_chapter: str = self._sanitize(chapter_title)
        chapter_dir: str = os.path.join(self._data_dir, clean_source, clean_title, clean_chapter)
        os.makedirs(chapter_dir, exist_ok=True)
        page_width: int = max(2, len(str(len(images))))
        for idx, img_bytes in enumerate(images, 1):
            filepath: str = os.path.join(chapter_dir, f"{idx:0{page_width}d}.jpg")
            with open(filepath, "wb") as f:
                f.write(img_bytes)
        logger.info(f"保存章节图片: {chapter_dir} ({len(images)}张)")
        return chapter_dir

    def chapter_dir(self, source: str, title: str, chapter_title: str) -> str:
        """返回章节图片应存放的目录路径"""
        return os.path.join(
            self._data_dir,
            self._sanitize(source),
            self._sanitize(title),
            self._sanitize(chapter_title))

    def chapter_exists(self, source: str, title: str, chapter_title: str) -> bool:
        """检查章节图片是否已下载（目录存在且有图片文件）"""
        chapter_dir = self.chapter_dir(source, title, chapter_title)
        if not os.path.isdir(chapter_dir):
            return False
        for f in os.listdir(chapter_dir):
            if f.lower().endswith((".jpg", ".png", ".webp")):
                return True
        return False

    def chapter_meta_saved(self, source: str, title: str, chapter_title: str) -> bool:
        """检查章节元数据（名称+URL）是否已保存在 info.json 中"""
        info_path = os.path.join(self._info_dir(source, title), "info.json")
        if not os.path.isfile(info_path):
            return False
        try:
            with open(info_path, "r", encoding="utf-8") as f:
                data = json.load(f)
            chapters = data.get("chapters", [])
            return any(ch.get("title") == chapter_title for ch in chapters)
        except Exception:
            return False

    def get_saved_chapters(self, source: str, title: str) -> list:
        """从 info.json 读取已保存的章节列表"""
        info_path = os.path.join(self._info_dir(source, title), "info.json")
        if not os.path.isfile(info_path):
            return []
        try:
            with open(info_path, "r", encoding="utf-8") as f:
                data = json.load(f)
            return data.get("chapters", [])
        except Exception:
            return []

    def save_cover_image(self, source: str, title: str, img_bytes: bytes) -> str:
        """保存封面图片到 data/{source}/{title}/info/cover.jpg

        Args:
            source: 数据源名称
            title: 漫画标题
            img_bytes: 封面图片 bytes

        Returns:
            保存的文件路径
        """
        info_dir: str = self._info_dir(source, title)
        os.makedirs(info_dir, exist_ok=True)
        filepath: str = os.path.join(info_dir, "cover.jpg")
        with open(filepath, "wb") as f:
            f.write(img_bytes)
        logger.info(f"保存封面: {filepath}")
        return filepath

    def save_comic_info(self, source: str, title: str, info: Dict) -> str:
        """保存漫画描述数据到 data/{source}/{title}/info/info.json

        Args:
            source: 数据源名称
            title: 漫画标题
            info: 漫画信息字典

        Returns:
            保存的文件路径
        """
        info_dir: str = self._info_dir(source, title)
        os.makedirs(info_dir, exist_ok=True)
        info["saved_at"] = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
        filepath: str = os.path.join(info_dir, "info.json")
        with open(filepath, "w", encoding="utf-8") as f:
            json.dump(info, f, ensure_ascii=False, indent=2)
        logger.info(f"保存漫画信息: {filepath}")
        return filepath

    def _info_dir(self, source: str, title: str) -> str:
        """返回漫画信息目录路径"""
        return os.path.join(
            self._data_dir,
            self._sanitize(source),
            self._sanitize(title),
            "info")

    @staticmethod
    def _sanitize(name: str) -> str:
        """去除文件名中的非法字符"""
        for ch in r'<>:"/\|?*':
            name = name.replace(ch, "_")
        return name.strip()
