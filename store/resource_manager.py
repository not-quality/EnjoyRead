"""资源管理器（预留扩展）"""

import logging

logger: logging.Logger = logging.getLogger(__name__)


class ResourceManager:
    """管理资源文件"""

    def __init__(self, resource_dir: str = "resource") -> None:
        self._resource_dir: str = resource_dir
