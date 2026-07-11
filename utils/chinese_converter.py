"""中文简繁转换工具"""

import logging

logger: logging.Logger = logging.getLogger(__name__)


def to_traditional(text: str) -> str:
    """将简体中文转换为繁体中文（台湾用字）

    Args:
        text: 待转换文本

    Returns:
        繁体文本；未安装依赖或转换失败时返回原文
    """
    if not text:
        return text
    try:
        import zhconv
        return zhconv.convert(text, "zh-tw")
    except ImportError:
        logger.warning("zhconv 未安装，跳过简繁转换，请执行: pip install zhconv")
        return text
    except Exception as exc:
        logger.warning(f"简繁转换失败: {exc}")
        return text
