"""包子漫画章节图片密文解码。

该模块用于隔离从包子漫画前端 ``/assets/runtime/chapter-decoder.js``
复现出来的逆向逻辑，避免与常规 HTML/API 解析代码混在一起。

加密/混淆概况：
章节接口 ``/api/v2/chapter/getinfo`` 返回的 ``images.images`` 有时不是
图片数组，而是一段密文字符串。它本质上是“JSON 图片数组 -> base64url ->
自定义字符表替换 -> 7 字符分块反转 -> 三段乱序 + 固定标记包裹”的混淆，
不是标准密码算法。

密文结构大致为：
``J7r + first + kD + second + W4s + third + nQ``

解密流程：
1. 校验并去掉固定前缀 ``J7r`` 和后缀 ``nQ``。
2. 去掉中间固定标记 ``kD`` / ``W4s``，按长度拆出 ``first``、``second``、
   ``third`` 三段。
3. 将三段按前端真实顺序还原为 ``third + first + second``。
4. 每 7 个字符一组，奇数组反转，撤销前端的分块反转。
5. 使用自定义字符表映射回标准 base64url 字符表。
6. 补齐 ``=`` padding，执行 base64url 解码。
7. JSON 反序列化，得到 ``[{order, url, ...}]`` 图片信息数组。
"""

import base64
import json

ENC_SOURCE: str = "_-9876543210abcdefghijklmnopqrstuvwxyzABCDEFGHIJKLMNOPQRSTUVWXYZ"
ENC_TARGET: str = "ABCDEFGHIJKLMNOPQRSTUVWXYZabcdefghijklmnopqrstuvwxyz0123456789-_"
ENC_PREFIX: str = "J7r"
ENC_SUFFIX: str = "nQ"
ENC_MARKER: str = "kD"
ENC_SENTINEL: str = "W4s"
ENC_CHUNK: int = 7


def decode_chapter_images(value: str) -> list[dict]:
    """解码 API 返回的 images 密文为图片信息数组。"""
    if not value.startswith(ENC_PREFIX) or not value.endswith(ENC_SUFFIX):
        return []

    body: str = value[len(ENC_PREFIX):-len(ENC_SUFFIX)]
    total_len: int = len(body) - len(ENC_MARKER) - len(ENC_SENTINEL)
    if total_len <= 0:
        return []

    third_len: int = total_len // 3
    first_len: int = (total_len - third_len) // 2
    second_len: int = total_len - third_len - first_len

    first: str = body[:first_len]
    marker_start: int = first_len
    marker_end: int = marker_start + len(ENC_MARKER)
    second_end: int = marker_end + second_len
    sentinel_end: int = second_end + len(ENC_SENTINEL)

    marker: str = body[marker_start:marker_end]
    second: str = body[marker_end:second_end]
    sentinel: str = body[second_end:sentinel_end]
    third: str = body[sentinel_end:]

    if marker != ENC_MARKER or sentinel != ENC_SENTINEL or len(third) != third_len:
        return []

    mixed: str = third + first + second
    restored: list[str] = []
    for i in range(0, len(mixed), ENC_CHUNK):
        chunk: str = mixed[i:i + ENC_CHUNK]
        if (i // ENC_CHUNK) % 2:
            chunk = chunk[::-1]
        restored.append(chunk)

    translated: list[str] = []
    for char in "".join(restored):
        idx: int = ENC_SOURCE.find(char)
        if idx < 0:
            return []
        translated.append(ENC_TARGET[idx])

    encoded: str = "".join(translated)
    encoded += "=" * ((4 - len(encoded) % 4) % 4)
    try:
        decoded: str = base64.urlsafe_b64decode(encoded.encode("ascii")).decode("utf-8")
        images = json.loads(decoded)
    except (ValueError, json.JSONDecodeError):
        return []
    return images if isinstance(images, list) else []

