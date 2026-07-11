"""拷贝漫画 AES 解密工具"""

from binascii import unhexlify

from Crypto.Cipher import AES
from Crypto.Util.Padding import unpad


def decrypt_copy_payload(encrypted: str, key_text: str) -> str:
    """按前端 CryptoJS AES-CBC 逻辑解密拷贝漫画加密字符串

    Args:
        encrypted: 前 16 位为 IV、后续为十六进制密文的加密串
        key_text: 页面中的 ccz/cct 密钥

    Returns:
        解密后的 UTF-8 明文
    """
    if len(encrypted) <= 16:
        raise ValueError("加密内容长度不足")
    # 站点将 IV 直接拼在密文头部，剩余部分按 hex 解码。
    iv_text: str = encrypted[:16]
    cipher_hex: str = encrypted[16:]
    key: bytes = key_text.encode("utf-8")
    iv: bytes = iv_text.encode("utf-8")
    cipher_bytes: bytes = unhexlify(cipher_hex)
    plain: bytes = unpad(AES.new(key, AES.MODE_CBC, iv).decrypt(cipher_bytes), AES.block_size)
    return plain.decode("utf-8")
