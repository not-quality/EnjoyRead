# EnjoyRead - 多源漫画阅读器

## 项目概述

EnjoyRead 是一个多源漫画爬虫阅读器，支持从多个漫画网站获取数据并在线浏览，支持多选下载章节漫画图片到本地。

已接入数据源：

| 源 | 架构 | 数据获取方式 | 首页 |
|----|------|-------------|------|
| **MYCOMIC** | SSR 服务端渲染 | HTML 解析 (BeautifulSoup)，Cloudflare 绕过 (curl_cffi) | <https://mycomic.com> |
| **KOMIIC** | SPA 前后端分离 | GraphQL API + Ticket 图片鉴权 + Cookie 登录 | <https://komiic.com> |
| **178漫画** | SSR 服务端渲染 | HTML 解析 (BeautifulSoup)，章节图来自 `content.mkzcdn.com` | <https://www.patternrecognition.cn/> |
| **MANGABZ** | SSR 服务端渲染 + 动态图片接口 | HTML 解析，`chapterimage.ashx` packed JS 图片接口 | <https://www.mangabz.com/> |
| **G社漫画** | Astro 静态页 + 动态章节 API | 搜索页 HTML 解析，章节/图片来自 `v2.apikk.top` API，图片密文解码 | <https://m.g-mh.org/> |
| **包子漫画** | Astro 静态页 + 动态章节 API | 搜索页 HTML 解析，章节/图片来自 `v2.apikk.top` API，图片密文解码 | <https://baozimh.org/> |

---

## 项目架构

### 目录结构

```
EnjoyRead/
├── start.py                    # 项目配置与程序入口
├── Readme.md                   # 项目文档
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
│   └── mycomic/
│       ├── __init__.py
│       ├── mycomic_spider.py   # mycomic SSR 爬虫
│       └── mycomic_parser.py   # mycomic HTML 解析器
│
├── libs/                       # 逆向/解密辅助模块，按网站分目录
│   ├── __init__.py
│   ├── gmh/
│   │   ├── __init__.py
│   │   └── chapter_decoder.py  # G社漫画 chapter-decoder.js 图片密文解码
│   └── baozimh/
│       ├── __init__.py
│       └── chapter_decoder.py  # 包子漫画 chapter-decoder.js 图片密文解码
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

说明：章节列表统一按“从新到旧”排序，阅读器的上一章/下一章逻辑依赖该顺序。`patternrecognition` 的阅读页 URL 需要同时包含漫画 ID 和章节 ID，因此该源的 `chapter_id` 使用 `{book_id}/{chapter_id}` 格式，例如 `7/366917`。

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

`patternrecognition` 对应站点为 `https://www.patternrecognition.cn/`。该站搜索页和详情页均为服务端渲染 HTML；章节图片 URL 来自 `content.mkzcdn.com`，请求时不要附带 `Referer`，否则会返回 403。
`mangabz` 对应站点为 `https://www.mangabz.com/`。搜索参数为 `title`；阅读页先解析 `MANGABZ_IMAGE_COUNT` / `MANGABZ_CID`，再逐页请求 `chapterimage.ashx` 并解包 packed JS 中的 `d` 图片数组。图片域 `image.mangabz.com` 需要带章节页 Referer。
`gmh` 对应站点为 `https://m.g-mh.org/`。搜索入口为 `/s/{keyword}`；详情页通过 `chapterDrawerConfig` 提取 `mid`，章节列表来自 `https://v2.apikk.top/api/v2/manga/get?mid={mid}&mode=all`。章节图片 API 返回的 `images` 可能是密文字符串，`libs/gmh/chapter_decoder.py` 会复现前端 `/assets/runtime/chapter-decoder.js` 的解码逻辑，解析器再按 `line` 拼接 `https://t40-1-4.g-mh.online` 或 `https://f40-1-4.g-mh.online`。
`baozimh` 对应站点为 `https://baozimh.org/`。搜索入口为 `/s/{keyword}`；详情页通过 `#mangachapters[data-mid]` 等节点提取 `mid`，章节列表来自 `https://v2.apikk.top/api/manga/get?mid={mid}`。章节图片 API 与 G社类似，`images.images` 可能是密文字符串，`libs/baozimh/chapter_decoder.py` 会复现前端 `/assets/runtime/chapter-decoder.js` 的解码逻辑，解析器再按 `line` 拼接 `https://t40-1-4.g-mh.online` 或 `https://f40-1-4.g-mh.online`。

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
    "mycomic": {...},
    "komiic": {...},
    "patternrecognition": {...},
    "mangabz": {...},
    "gmh": {...},
    "baozimh": {...},
}

# --- 运行模式 ---
MODE = "gui"
DEFAULT_SOURCE = "mycomic"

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

### 技术栈

| 模块 | 技术选择 |
|------|---------|
| HTTP 请求 | `requests` + `curl_cffi` (Cloudflare 绕过) |
| HTML 解析 | `BeautifulSoup4` |
| GraphQL | JSON POST 直接请求 |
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
- **请求重试退避** — 图片下载遇到 429 (限流) / 401 (未授权) 自动等待后重试
- **空目录防护** — 下载失败不会产生空目录，`chapter_exists` 检查目录内是否有图片文件
- **日志区分来源** — `从网络提取到 N 张漫画图片` vs `从本地提取到 N 张漫画图片`
- **按源定制图片请求头** — Komiic 图片带 `x-image-ticket`，178漫画封面带站内 Referer，`content.mkzcdn.com` 章节图不发送 Referer 以避免 403，MANGABZ 图片带章节页 Referer，G社漫画图片带 `m.g-mh.org` Referer，包子漫画图片带 `baozimh.org` Referer

---

## 使用方式

1. 安装依赖：
   ```bash
   pip install requests curl_cffi beautifulsoup4 pillow
   ```
2. 运行：`python start.py`
3. 选择数据源，输入关键词搜索漫画
4. 点击漫画卡片查看详情和章节列表（绿色 = 已下载）
5. 点击章节进入阅读器（支持虚拟滚动、上一章/下一章）
6. 在详情页点击「下载选择」进入批量下载模式，使用 全选/反选 选择章节，点击「下载漫画」异步下载
7. 在「我的配置」页面可粘贴 Komiic 的完整 Cookie 字符串以提升 API 配额（无 Cookie 约 300 页/天，有 Cookie 约 800 页/天）

## 扩展新漫画源

1. 在 `core/` 下新建目录，创建 Spider 类 (继承 `BaseSpider`) 和 Parser 类
2. 实现 `search`、`get_detail`、`get_chapter_images` 三个抽象方法
3. 如需 Cookie 支持，覆写 `get_http_session()` 返回带 Cookie 的 Session
4. 如需图片鉴权，覆写 `get_image_headers()` 返回附加请求头
5. 在 `ui/main_window.py` 的 `_setup_spiders` 中注册新爬虫
6. 在 `start.py` 的 `SOURCES` 中添加新源配置
