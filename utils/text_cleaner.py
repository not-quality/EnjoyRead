"""文本清洗工具"""

import re


def normalize_whitespace(text: str) -> str:
    """将换行符等空白字符统一替换为单个空格

    Args:
        text: 待清洗文本

    Returns:
        清洗后的单行文本
    """
    if not text:
        return ""
    return re.sub(r"\s+", " ", str(text)).strip()
