# -*- mode: python ; coding: utf-8 -*-
"""EnjoyRead PyInstaller 打包配置 — one-folder 目录版"""

from PyInstaller.utils.hooks import collect_all

block_cipher = None

# 收集 curl_cffi 及其 native 依赖（绕过 Cloudflare 的关键组件）
curl_datas, curl_binaries, curl_hidden = collect_all("curl_cffi")

a = Analysis(
    ["start.py"],
    pathex=[],
    binaries=curl_binaries,
    datas=curl_datas,
    hiddenimports=curl_hidden + [
        "PIL._tkinter_finder",
        "Crypto",
        "Crypto.Cipher",
        "Crypto.Cipher.AES",
        "Crypto.Util",
        "Crypto.Util.Padding",
        "bs4",
        "zhconv",
        "certifi",
        "charset_normalizer",
        "idna",
        "urllib3",
    ],
    hookspath=[],
    hooksconfig={},
    runtime_tmpdir=None,
    excludes=["matplotlib", "numpy", "pandas", "scipy", "pytest", "IPython"],
    noarchive=False,
    optimize=0,
)

pyz = PYZ(a.pure, a.zipped_data, cipher=block_cipher)

exe = EXE(
    pyz,
    a.scripts,
    [],
    exclude_binaries=True,
    name="EnjoyRead",
    debug=False,
    bootloader_ignore_signals=False,
    strip=False,
    upx=False,
    console=False,
    disable_windowed_traceback=False,
    argv_emulation=False,
    target_arch=None,
    codesign_identity=None,
    entitlements_file=None,
)

coll = COLLECT(
    exe,
    a.binaries,
    a.datas,
    strip=False,
    upx=False,
    upx_exclude=[],
    name="EnjoyRead",
)
