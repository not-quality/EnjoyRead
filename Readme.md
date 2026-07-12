# EnjoyRead - 多源漫画阅读器

## 项目概述

EnjoyRead 是一个多源免费漫画爬虫阅读器，支持从多个漫画网站获取数据并在线浏览，支持多选下载章节漫画图片到本地。

已接入数据源：

| 源 | 架构 | 数据获取方式 | 首页 |
|----|------|-------------|------|
| **MYCOMIC** | SSR 服务端渲染 | HTML 解析 (BeautifulSoup)，Cloudflare 绕过 (curl_cffi) | <https://mycomic.com> |
| **KOMIIC** | SPA 前后端分离 | GraphQL API + Ticket 图片鉴权 + Cookie 登录 | <https://komiic.com> |
| **178漫画** | SSR 服务端渲染 | HTML 解析 (BeautifulSoup)，章节图来自 `content.mkzcdn.com` | <https://www.patternrecognition.cn/> |
| **MANGABZ** | SSR 服务端渲染 + 动态图片接口 | HTML 解析，`chapterimage.ashx` packed JS 图片接口 | <https://www.mangabz.com/> |
| **G社漫画** | Astro 静态页 + 动态章节 API | 搜索页 HTML 解析，章节/图片来自 `v2.apikk.top` API，图片密文解码 | <https://m.g-mh.org/> |
| **包子漫画** | Astro 静态页 + 动态章节 API | 搜索页 HTML 解析，章节/图片来自 `v2.apikk.top` API，图片密文解码 | <https://baozimh.org/> |
| **动漫嗨** | SSR 服务端渲染 | HTML 解析 (BeautifulSoup)，章节图来自 `img.dongmanhi.com` | <https://www.dongmanhi.com> |
| **拷贝漫画** | SSR + REST API | 搜索 API + 详情 HTML，章节/图片 AES-CBC 密文解密 | <https://www.2026copy.com> |
| **WEBTOON** | SSR + 即时搜索 API | 繁体中文站 `zh-hant`，搜索 API + 分页章节列表 + 阅读页 HTML | <https://www.webtoons.com> |

---

## 项目架构

### 目录结构

```
EnjoyRead/
├── start.py                    # 项目配置与程序入口
├── Readme.md                   # 项目文档
├── requirements.txt            # 第三方依赖清单 (pip 一键安装)
│
├── data/                       # 下载数据目录 (.gitignore)
│   └── {source_name}/          # 按来源分目录
│       └── {comic_title}/      # 漫画名目录
│           ├── info/
│           │   ├── cover.jpg   # 封面图片
│           │   └── info.json   # 漫画元数据 + 章节列表
│           └── {chapter}/      # 章节目录 (含 JPG/PNG/WebP 图片)
│
├── resource/                   # 资源目录 (.gitignore)
│   └── cookie/                 # Cookie 持久化存储
│       └── cookies.json        # 各网站 Cookie 数据
│
├── store/                      # 存储层
│   ├── __init__.py
│   ├── data_saver.py           # 数据/图片保存到 data/ 目录
│   ├── cookie_manager.py       # Cookie 读写管理
│   └── resource_manager.py     # 资源管理器 (预留)
│
├── core/                       # 漫画源核心模块
│   ├── komiic/
│   │   ├── __init__.py
│   │   ├── komiic_spider.py    # komiic GraphQL 爬虫 (支持 Cookie)
│   │   └── komiic_parser.py    # komiic JSON 解析器
│   ├── mangabz/
│   │   ├── __init__.py
│   │   ├── mangabz_spider.py   # mangabz HTML 爬虫
│   │   └── mangabz_parser.py   # mangabz HTML/API 解析器
│   ├── gmh/
│   │   ├── __init__.py
│   │   ├── gmh_spider.py       # G社漫画 HTML/API 爬虫
│   │   └── gmh_parser.py       # G社漫画 HTML/API 解析器
│   ├── baozimh/
│   │   ├── __init__.py
│   │   ├── baozimh_spider.py   # 包子漫画 HTML/API 爬虫
│   │   └── baozimh_parser.py   # 包子漫画 HTML/API 解析器
│   ├── patternrecognition/
│   │   ├── __init__.py
│   │   ├── patternrecognition_spider.py   # 178漫画 HTML 爬虫
│   │   └── patternrecognition_parser.py   # 178漫画 HTML 解析器
│   ├── mycomic/
│   │   ├── __init__.py
│   │   ├── mycomic_spider.py   # mycomic SSR 爬虫
│   │   └── mycomic_parser.py   # mycomic HTML 解析器
│   ├── dongmanhi/
│   │   ├── __init__.py
│   │   ├── dongmanhi_spider.py # 动漫嗨 HTML 爬虫
│   │   └── dongmanhi_parser.py # 动漫嗨 HTML 解析器
│   ├── copymanga/
│   │   ├── __init__.py
│   │   ├── copymanga_spider.py # 拷贝漫画 API/HTML 爬虫
│   │   └── copymanga_parser.py # 拷贝漫画 JSON/HTML 解析器
│   └── webtoons/
│       ├── __init__.py
│       ├── webtoons_spider.py  # WEBTOON 搜索/章节爬虫
│       └── webtoons_parser.py  # WEBTOON HTML/JSON 解析器
│
├── libs/                       # 逆向/解密辅助模块，按网站分目录
│   ├── __init__.py
│   ├── gmh/
│   │   ├── __init__.py
│   │   └── chapter_decoder.py  # G社漫画 chapter-decoder.js 图片密文解码
│   ├── baozimh/
│   │   ├── __init__.py
│   │   └── chapter_decoder.py  # 包子漫画 chapter-decoder.js 图片密文解码
│   └── copymanga/
│       ├── __init__.py
│       └── aes_decoder.py      # 拷贝漫画 AES-CBC 密文解密 (ccz/cct)
│
├── utils/                      # 通用工具
│   ├── __init__.py
│   ├── text_cleaner.py         # 文本空白字符清洗
│   └── chinese_converter.py    # 简体→繁体转换 (WEBTOON 搜索)
│
├── models/                     # 数据模型
│   ├── __init__.py
│   ├── comic_item.py           # 搜索结果漫画条目
│   └── comic_detail.py         # 漫画详情 + 章节列表
│
├── src/                        # 框架代码
│   ├── spider/
│   │   ├── __init__.py
│   │   ├── base_spider.py      # 爬虫抽象基类
│   │   └── spider_manager.py   # 爬虫管理器 (注册、调度)
│   └── parser/
│       └── __init__.py
│
└── ui/                         # GUI 界面 (tkinter)
    ├── __init__.py
    └── main_window.py          # 主窗口 (首页、搜索、详情、阅读器、下载、Cookie管理)
```

### 核心接口设计

#### BaseSpider (爬虫基类)

```python
class BaseSpider(ABC):
    @abstractmethod
    def search(self, keyword: str) -> List[ComicItem]: ...
        """搜索漫画"""

    @abstractmethod
    def get_detail(self, comic_id: str) -> ComicDetail: ...
        """获取漫画详情（含章节列表）"""

    @abstractmethod
    def get_chapter_images(self, chapter_id: str, comic_title: str = "",
                           chapter_title: str = "") -> List[str]: ...
        """获取章节图片URL列表"""

    def get_image_headers(self, url: str) -> Dict[str, str]: ...
        """图片请求附加头（如 komiic 的 x-image-ticket），默认 {}"""

    def get_http_session(self) -> Optional[Any]: ...
        """返回带 Cookie 的 HTTP Session（KomiicSpider 覆写），默认 None"""

    @property
    @abstractmethod
    def source_name(self) -> str: ...
        """数据源名称"""
```

#### 数据模型

**ComicItem** — 搜索结果条目：
```python
@dataclass
class ComicItem:
    comic_id: str          # 漫画ID
    title: str             # 标题
    cover_url: str         # 封面图URL
    latest_chapter: str    # 最新章节名称
    source: str            # 来源标识
```

**ComicDetail** — 漫画完整详情：
```python
@dataclass
class ComicDetail:
    comic_id: str
    title: str
    author: str
    cover_url: str
    description: str
    tags: List[str]
    country: str
    year: str
    status: str
    chapters: List[ChapterItem]   # 从新到旧排序
    source: str
```

**ChapterItem** — 章节条目：
```python
@dataclass
class ChapterItem:
    chapter_id: str
    title: str
    url: str
```

说明：章节列表统一按“从新到旧”排序，阅读器的上一章/下一章逻辑依赖该顺序。部分源的 `chapter_id` 采用复合格式：

| 源 | chapter_id 格式 | 示例 |
|----|----------------|------|
| `patternrecognition` | `{book_id}/{chapter_id}` | `7/366917` |
| `dongmanhi` | `{comic_id}/{chapter_number}` | `12345/678` |
| `copymanga` | `{path_word}/{chapter_uuid}` | `one-piece/abc123` |
| `webtoons` | 章节阅读页完整 URL | `https://www.webtoons.com/zh-hant/...` |

`ComicDetail` 在初始化时会通过 `utils/text_cleaner.py` 清洗 `author`、`status` 字段中的换行符，避免 UI 异常换行。

### Cookie 管理

`resource/cookie/cookies.json` 持久化存储各网站的 Cookie，结构如下：

```json
{
  "komiic": {
    "website": "https://komiic.com",
    "name": "KOMIIC",
    "cookie": "komiic-access-token=eyJ...",
    "checked_at": "2026-07-01 12:00:00"
  }
}
```

运行逻辑：
```
启动 → 读 cookies.json
  ├─ komiic cookie 有值 → 附到 requests.Session（GraphQL + 图片请求均带 Cookie）
  └─ komiic cookie 为空 → 无 Cookie 请求（受限配额模式）

GraphQL 返回 errors 或图片返回 401
  └─ 自动清空 cookie，回退无 Cookie 模式重试
```

Komiic 的 `access-token` (JWT) 有效期 **24 小时**，过期后需在「我的配置」页面重新填入。

### 数据源实现要点

| 源标识 | 显示名 | 搜索入口 | 详情入口 | 章节图片 |
|--------|--------|----------|----------|----------|
| `mycomic` | MYCOMIC | `/comics?q={keyword}` | `/comics/{comic_id}` | 章节页 HTML 中的 `biccam.com` 图片 |
| `komiic` | KOMIIC | GraphQL `searchComicAndAuthorQuery` | GraphQL `comicById` + `chaptersByComicId` | GraphQL `imagesByChapterId` + `getImageTickets` |
| `patternrecognition` | 178漫画 | `/search/{keyword}/` | `/book/{comic_id}/` | `/chapter/{book_id}/{chapter_id}.html` 中 `.comicpage img[data-original]` |
| `mangabz` | MANGABZ | `/search?title={keyword}` | `/{comic_id}bz/` | `/m{chapter_id}/chapterimage.ashx` 返回的 packed JS 图片 URL |
| `gmh` | G社漫画 | `/s/{keyword}` | `/manga/{slug}` + `api/v2/manga/get?mid={mid}&mode=all` | `api/v2/chapter/getinfo?m={mid}&c={chapter_id}` 返回图片密文，解码后拼接 `g-mh.online` 图片域 |
| `baozimh` | 包子漫画 | `/s/{keyword}` | `/manga/{slug}` + `api/manga/get?mid={mid}` | `api/v2/chapter/getinfo?m={mid}&c={chapter_id}` 返回图片密文，解码后拼接 `g-mh.online` 图片域 |
| `dongmanhi` | 动漫嗨 | `/search?title={keyword}` | `/manhua/{comic_id}/` | `/manhua/{comic_id}/{chapter_number}.html` 中 `.readForm img.lazyload` |
| `copymanga` | 拷贝漫画 | `/api/kb/web/searchci/comics` | `/comic/{path_word}` + `/comicdetail/{path_word}/chapters` | `/comic/{path_word}/chapter/{uuid}` 页面 `contentKey` AES 解密 |
| `webtoons` | WEBTOON | `/zh-hant/search/immediate` | `/episodeList?titleNo={titleNo}` 重定向 | 阅读页 `#_imageList img._images` 的 `data-url` |

各源补充说明：

- `patternrecognition` 对应站点为 `https://www.patternrecognition.cn/`。章节图片 URL 来自 `content.mkzcdn.com`，请求时不要附带 `Referer`，否则会返回 403。
- `mangabz` 搜索参数为 `title`；阅读页先解析 `MANGABZ_IMAGE_COUNT` / `MANGABZ_CID`，再逐页请求 `chapterimage.ashx` 并解包 packed JS 中的 `d` 图片数组。图片域 `image.mangabz.com` 需要带章节页 Referer。
- `gmh` 搜索入口为 `/s/{keyword}`；详情页通过 `chapterDrawerConfig` 提取 `mid`，章节列表来自 `https://v2.apikk.top/api/v2/manga/get?mid={mid}&mode=all`。`libs/gmh/chapter_decoder.py` 复现前端 `/assets/runtime/chapter-decoder.js` 解码逻辑，解析器按 `line` 拼接 `https://t40-1-4.g-mh.online` 或 `https://f40-1-4.g-mh.online`。
- `baozimh` 搜索入口为 `/s/{keyword}`；详情页通过 `#mangachapters[data-mid]` 等节点提取 `mid`，章节列表来自 `https://v2.apikk.top/api/manga/get?mid={mid}`。解码逻辑与 G社类似，使用 `libs/baozimh/chapter_decoder.py`。
- `dongmanhi` 对应站点为 `https://www.dongmanhi.com`。纯 HTML 解析，使用 `curl_cffi` Chrome 指纹绕过防护。章节图 CDN 为 `img.dongmanhi.com`，需带站内 Referer。
- `copymanga` 对应站点为 `https://www.2026copy.com`。搜索走 REST API（分页 offset/limit，最多合并 60 条）；详情页 HTML 提取 `ccz` 密钥，章节列表接口返回 AES 密文，由 `libs/copymanga/aes_decoder.py` 按 CryptoJS AES-CBC 逻辑解密；阅读页 HTML 提取 `cct` 密钥和 `contentKey` 密文解密图片 URL。图片域 `mangafunb.fun` 需带站点 Referer。
- `webtoons` 使用繁体中文站 `https://www.webtoons.com/zh-hant/`。搜索走即时搜索 API；详情通过 `episodeList?titleNo=` 获取重定向 URL，再分页抓取章节列表（最多 80 页，按 `episode_no` 去重终止）；阅读页解析 `#_imageList` 图片。默认启用简体→繁体搜索转换（`s2t_search`），依赖 `zhconv`。图片 CDN `pstatic.net` 需带 `webtoons.com` Referer。

### 数据流

```
用户输入关键词 → 选择数据源 → 搜索
    │
    ▼
SpiderManager.search(source, keyword)
    │
    ├── 根据 source 路由到对应 Spider
    ├── Spider.search() → List[ComicItem]
    └── GUI 以卡片网格展示结果
          │
    [点击漫画卡片]
          ▼
SpiderManager.get_detail(source, comic_id)
    │
    ├── Spider.get_detail() → ComicDetail (含章节列表)
    ├── GUI 展示详情 + 章节按钮 (已下载章节绿色标记)
    └── 支持批量选择下载模式（全选/反选/多选）
          │
    [点击章节按钮]
          ▼
优先从本地加载 → data/{source}/{title}/{chapter}/
    ├── 本地有 → 虚拟滚动阅读器展示
    └── 本地无 → Spider.get_chapter_images() 网络获取
          │
    [下载模式: 多选章节 → 确认]
          ▼
异步并发下载 (asyncio + Semaphore, 4并发)
    ├── 429/401 自动重试 (退避等待 2/4 秒 × 3次)
    ├── 逐章下载图片，输出进度日志
    └── 保存到 data/{source}/{title}/{chapter}/
```

### start.py 配置

```python
# --- 数据源 ---
SOURCES = {
    "mycomic": {"name": "MYCOMIC", "enabled": True},
    "komiic": {"name": "KOMIIC", "enabled": True},
    "patternrecognition": {"name": "178漫画", "enabled": True},
    "mangabz": {"name": "MANGABZ", "enabled": True},
    "gmh": {"name": "G社漫画", "enabled": True},
    "baozimh": {"name": "包子漫画", "enabled": True},
    "dongmanhi": {"name": "动漫嗨", "enabled": True},
    "copymanga": {"name": "拷贝漫画", "enabled": True},
    "webtoons": {"name": "WEBTOON", "enabled": True, "s2t_search": True},
}

# --- 运行模式 ---
MODE = "gui"
DEFAULT_SOURCE = "mycomic"
DEFAULT_KEYWORD = ""        # 启动时预填搜索关键词，空字符串表示不预填

# --- 存储路径 ---
DATA_DIR        # 下载数据: data/
RESOURCE_DIR    # 资源目录: resource/
COOKIE_DIR      # Cookie目录: resource/cookie/

# --- 请求配置 ---
REQUEST_TIMEOUT = 15       # 请求超时(秒)
REQUEST_RETRY = 3          # 请求重试次数
USER_AGENT = "Chrome/136"  # 全局 User-Agent

# --- GUI 配置 ---
WINDOW_TITLE = "EnjoyRead - 漫画阅读器"
WINDOW_WIDTH = 1200
WINDOW_HEIGHT = 800
ITEMS_PER_ROW = 5           # 搜索结果每行卡片数

# --- 阅读器 ---
PRELOAD_PAGES = 30          # 预加载页数

# --- 下载 ---
DOWNLOAD_CONCURRENCY = 4    # 下载并发数
```

可通过 `SOURCES` 中各源的 `enabled: False` 禁用不需要的数据源；WEBTOON 的 `s2t_search: False` 可关闭搜索时的简繁自动转换。

### 技术栈

| 模块 | 技术选择 |
|------|---------|
| HTTP 请求 | `requests` + `curl_cffi` (Cloudflare / TLS 指纹绕过) |
| HTML 解析 | `BeautifulSoup4` |
| GraphQL | JSON POST 直接请求 |
| AES 解密 | `pycryptodome` (拷贝漫画 ccz/cct) |
| 简繁转换 | `zhconv` (WEBTOON 搜索，可选) |
| GUI 界面 | `tkinter` + 自定义圆角按钮 (`RoundedButton`) |
| 数据模型 | `dataclasses` |
| 日志 | `logging` |
| 存储 | 文件系统 (JPG/PNG + JSON) |
| 并发 | `threading` + `asyncio` (下载并发) |
| 图片处理 | `Pillow` (PIL) |
| Cookie 管理 | 本地 JSON 文件持久化 |

### 关键特性

- **虚拟滚动阅读器** — Canvas + 懒加载，支持上一章/下一章无缝衔接、自动预加载
- **本地缓存优先** — 已下载的章节自动从本地读取，不消耗 API 配额
- **首页本地漫画** — 展示 `data/` 目录中已下载的漫画，可直接进入阅读
- **请求重试退避** — 图片下载遇到 429 (限流) / 401 (未授权) 自动等待后重试
- **空目录防护** — 下载失败不会产生空目录，`chapter_exists` 检查目录内是否有图片文件
- **日志区分来源** — `从网络提取到 N 张漫画图片` vs `从本地提取到 N 张漫画图片`
- **按源定制图片请求头** — Komiic 图片带 `x-image-ticket`；178漫画封面带站内 Referer，`content.mkzcdn.com` 章节图不发送 Referer；MANGABZ 图片带章节页 Referer；G社/包子漫画图片带各自站点 Referer；动漫嗨图片带 `dongmanhi.com` Referer；拷贝漫画图片带 `2026copy.com` Referer；WEBTOON 图片带 `webtoons.com` Referer
- **WEBTOON 简繁搜索** — 简体关键词自动转繁体后搜索，提升命中率

---

## 环境要求

- **Python** 3.10 或更高版本（需自带 `tkinter`，Windows 官方安装包默认包含）
- 网络可访问 PyPI（或配置国内镜像源）

## 依赖说明

项目使用的第三方库如下，完整清单见 [`requirements.txt`](requirements.txt)：

| PyPI 包 | 导入名 | 用途 | 必需 |
|---------|--------|------|------|
| `requests` | `requests` | HTTP 请求（Komiic、MANGABZ 等） | 是 |
| `curl_cffi` | `curl_cffi` | 模拟浏览器 TLS 指纹，绕过 Cloudflare（MYCOMIC、包子漫画等） | 是 |
| `beautifulsoup4` | `bs4` | SSR 站点 HTML 解析 | 是 |
| `pillow` | `PIL` | GUI 封面/章节图片加载与显示 | 是 |
| `pycryptodome` | `Crypto` | 拷贝漫画 AES-CBC 密文解密 | 是 |
| `zhconv` | `zhconv` | WEBTOON 搜索时简体→繁体转换 | 否 |

以下为 **Python 标准库**，无需额外安装：`tkinter`（GUI）、`asyncio`、`threading`、`dataclasses`、`json`、`logging` 等。

> `zhconv` 未安装时 WEBTOON 搜索会跳过简繁转换并输出警告，不影响其他功能。

### 安装依赖

```bash
cd EnjoyRead
pip install -r requirements.txt
```

国内网络较慢时可加镜像：

```bash
pip install -r requirements.txt -i https://pypi.tuna.tsinghua.edu.cn/simple
```

---

## 使用方式

1. 按上文安装依赖

2. 运行：`python start.py`

3. 选择数据源，输入关键词搜索漫画

4. 点击漫画卡片查看详情和章节列表（绿色 = 已下载）

5. 点击章节进入阅读器（支持虚拟滚动、上一章/下一章）

6. 在详情页点击「下载选择」进入批量下载模式，使用 全选/反选 选择章节，点击「下载漫画」异步下载

7. 在「我的配置」页面可粘贴 Komiic 的完整 Cookie 字符串以提升 API 配额（无 Cookie 约 300 页/天，有 Cookie 约 800 页/天）

8. 在「首页」可浏览本地已下载漫画，无需联网即可阅读

## 扩展新漫画源

1. 在 `core/` 下新建目录，创建 Spider 类 (继承 `BaseSpider`) 和 Parser 类
2. 实现 `search`、`get_detail`、`get_chapter_images` 三个抽象方法
3. 如需 Cookie 支持，覆写 `get_http_session()` 返回带 Cookie 的 Session
4. 如需图片鉴权，覆写 `get_image_headers()` 返回附加请求头
5. 如需密文/签名解密，在 `libs/{source}/` 下添加解码模块
6. 在 `ui/main_window.py` 的 `_setup_spiders` 中注册新爬虫
7. 在 `start.py` 的 `SOURCES` 中添加新源配置

## 学习声明
本仓库的所有内容仅供学习和参考之用，禁止用于商业用途。任何人或组织不得将本仓库的内容用于非法用途或侵犯他人合法权益。本仓库所涉及的爬虫技术仅用于学习和研究，不得用于对其他平台进行大规模爬虫或其他非法行为。对于因使用本仓库内容而引起的任何法律责任，本仓库不承担任何责任。使用本仓库的内容即表示您同意本免责声明的所有条款和条件。
