# EnjoyRead - 多源漫画阅读器

## 项目概述

EnjoyRead 是一个多源漫画爬虫阅读器，支持从多个漫画网站获取数据并在线浏览，支持多选下载章节漫画图片到本地。

已接入数据源：
| 源 | 架构 | 数据获取方式 |
|----|------|-------------|
| **MYCOMIC** | SSR 服务端渲染 | HTML 解析 (BeautifulSoup)，Cloudflare 绕过 (curl_cffi) |
| **KOMIIC** | SPA 前后端分离 | GraphQL API + Ticket 图片鉴权 |

---

## 项目架构

### 目录结构

```
EnjoyRead/
├── start.py                    # 项目配置与程序入口
├── Readme.md                   # 项目文档
│
├── data/                       # 下载数据目录
│   └── {source_name}/          # 按来源分目录
│       └── {comic_title}/      # 漫画名目录
│           ├── info/
│           │   ├── cover.jpg   # 封面图片
│           │   └── info.json   # 漫画元数据
│           └── {chapter}/      # 章节目录 (含 JPG 图片)
│
├── resource/                   # 资源目录 (URL映射等，预留)
│
├── store/                      # 存储层
│   ├── __init__.py
│   ├── data_saver.py           # 数据/图片保存到 data/ 目录
│   └── resource_manager.py     # 资源管理器 (预留)
│
├── core/                       # 漫画源核心模块
│   ├── komiic/
│   │   ├── __init__.py
│   │   ├── komiic_spider.py    # komiic GraphQL 爬虫
│   │   └── komiic_parser.py    # komiic JSON 解析器
│   └── mycomic/
│       ├── __init__.py
│       ├── mycomic_spider.py   # mycomic SSR 爬虫
│       └── mycomic_parser.py   # mycomic HTML 解析器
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
    └── main_window.py          # 主窗口 (首页、搜索、详情、阅读器、下载)
```

### 核心接口设计

#### BaseSpider (爬虫基类)

```python
class BaseSpider(ABC):
    @abstractmethod
    def search(self, keyword: str) -> List[ComicItem]: ...

    @abstractmethod
    def get_detail(self, comic_id: str) -> Optional[ComicDetail]: ...

    @abstractmethod
    def get_chapter_images(self, chapter_id: str) -> List[str]: ...

    @property
    @abstractmethod
    def source_name(self) -> str: ...

    def get_search_headers(self) -> Dict[str, str]: ...

    def get_image_headers(self, url: str) -> Dict[str, str]: ...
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
    tags: list[str]
    country: str
    year: str
    status: str
    chapters: list[ChapterItem]   # 从新到旧排序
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
    ├── GUI 展示详情 + 章节按钮 (已下载章节淡绿标记)
    └── 支持批量选择下载模式
          │
    [点击章节按钮]
          ▼
SpiderManager.get_chapter_images(source, chapter_id)
    │
    ├── → List[str] (图片URL)
    └── 虚拟滚动阅读器展示 (Canvas + 懒加载 + 预加载)
          │
    [下载模式: 多选章节 → 确认]
          ▼
异步并发下载 (asyncio + Semaphore, 并发数可配)
    │
    ├── 逐章下载图片，输出进度日志
    └── 保存到 data/{source}/{comic_title}/{chapter}/
```

### start.py 配置

```python
# --- 数据源 ---
SOURCES = {"mycomic": {...}, "komiic": {...}}

# --- 运行模式 ---
MODE = "gui"
DEFAULT_SOURCE = "mycomic"

# --- 存储路径 ---
DATA_DIR = os.path.join(PROJECT_DIR, "data")
RESOURCE_DIR = os.path.join(PROJECT_DIR, "resource")

# --- 请求配置 ---
REQUEST_TIMEOUT = 15
REQUEST_RETRY = 3

# --- GUI 配置 ---
WINDOW_TITLE = "EnjoyRead - 漫画阅读器"
WINDOW_WIDTH = 1200
WINDOW_HEIGHT = 800
ITEMS_PER_ROW = 5

# --- 阅读器 ---
PRELOAD_PAGES = 30

# --- 下载 ---
DOWNLOAD_CONCURRENCY = 4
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
| 存储 | 文件系统 (JPG + JSON) |
| 并发 | `threading` + `asyncio` (下载并发) |
| 图片处理 | `Pillow` (PIL) |

---

## 使用方式

1. 安装依赖: `pip install -r requirements.txt`
2. 运行: `python start.py`
3. 选择数据源，输入关键词搜索漫画
4. 点击漫画卡片查看详情和章节列表
5. 点击章节进入阅读器 (支持虚拟滚动、上一章/下一章)
6. 在详情页点击「下载选择」进入批量下载模式，使用 全选/反选 选择章节，点击「下载漫画」异步下载图片

## 扩展新漫画源

1. 在 `core/` 下新建目录，创建 Spider 类 (继承 `BaseSpider`) 和 Parser 类
2. 在 `spider_manager.py` 中注册新爬虫
3. 在 `start.py` 的 `SOURCES` 中添加新源配置
