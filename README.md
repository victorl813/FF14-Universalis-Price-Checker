# FF14 Universalis 物价查询

> 查 FF14 各服市场挂单价格：选服务器 → 输物品 → 出 NQ/HQ 最低价、挂单数、在售量与更新时间。
> 数据来自 [Universalis](https://universalis.app)，支持国服 / 韩服 / 繁中服 / 日服 / 美服 / 欧服 / 澳服。

[![License](https://img.shields.io/badge/license-MIT-green.svg)](LICENSE)
[![Platform](https://img.shields.io/badge/platform-Windows%2010%20%2F%2011-0078D4.svg)](#运行环境)
[![Python](https://img.shields.io/badge/python-3.11%2B-3776AB.svg)](#从源码运行)
[![Version](https://img.shields.io/badge/version-v1.4-brightgreen.svg)](#版本)
[![Data](https://img.shields.io/badge/data-Universalis-orange.svg)](https://universalis.app)

![界面预览](preview.png)

---

## 目录

- [这是什么](#这是什么)
- [功能特性](#功能特性)
- [下载与安装](#下载与安装)
- [快速开始](#快速开始)
- [界面与快捷键](#界面与快捷键)
- [运行环境](#运行环境)
- [从源码运行](#从源码运行)
- [构建单文件 exe](#构建单文件-exe)
- [项目结构](#项目结构)
- [数据与隐私](#数据与隐私)
- [已知限制](#已知限制)
- [版本](#版本)
- [许可与声明](#许可与声明)

---

## 这是什么

FF14 的跨服市场查询工具。Universalis 聚合了各服玩家上传的挂单数据，本项目是一个轻量桌面客户端：

- 只做查询与展示，不采集、不上传、不需要账号登录。
- 单文件 exe，免安装、免 Python 环境、不请求管理员权限、不弹 UAC。
- 全部请求直接发往 `universalis.app`，中间没有自建服务器。

## 功能特性

- **服务器 → 大区 两级选择**：选服务器后大区列表自动刷新，默认「全部」，一次查该服所有大区。
- **名称或 ID 都能搜**：输入 `暮光宝石` 或 `5333`、`#5333` 均可；检索按当前语言的名称表进行。
- **跨语言提示**：输入其他语言的物品名时，会提示那是哪种语言、对应 ID 是多少，并可一键切换语言重查。
- **主表一屏看完**：每个大区一行 —— 物品名、`#ID`、NQ/HQ 最低价、挂单数、在售量、更新时间。
- **挂单明细**：选中大区行后，下方左右两表分别列出该大区 NQ / HQ 挂单（单价、数量、总价、小区、更新时间、雇员）。
- **新鲜度着色**：更新时间按 1 小时 / 6 小时 / 24 小时分档着色，冷门物品一眼看出数据多旧。
- **多标签**：最多 8 个，每页独立服务器 / 大区 / 输入 / 结果，`Ctrl+W`、中键或表头 `×` 关闭。
- **收藏**：按「物品 ID + 服务器 + 大区」去重，上限 200 条；支持即时搜索过滤与自定义分类（6 个内置分类 + 自建）。
- **随时取消**：查询中按钮变「取消」，点一下立刻返回，可马上换物品重查。
- **深色主题 + DPI 自适应**：200% 缩放下字号与控件自动放大，分割条可拖动，窗口随分辨率重新适配。

## 下载与安装

1. 到 [Releases](../../releases/latest) 下载最新的 `FF14universalis-price-checker-v1.4.exe`（单文件，约 14 MB）。
2. 校验完整性（可选）：`SHA256 = AE51E8BDDD0364921BE1DAF818C6D9AF0F7AB29D2F96D512F82596ECA07E16A3`。
3. 双击运行即可，无需安装。
4. 首次启动会把运行库解到系统临时目录，退出时自动删除；若提示 `Could not create temporary directory`，把 exe 移到普通文件夹（如桌面）再运行。

重复双击不会开第二个窗口，只会把已有窗口叫到前台。

## 快速开始

1. 顶部先选**服务器**，再选**大区**（默认「全部」＝该服所有大区一起查）。
2. 在物品框输入名称或 ID（`5333` / `#5333` 都认），回车或点「查询」。
3. 主表看完大区行后，点某一行，下方会列出该大区全部 NQ / HQ 挂单。
4. 想留档就点「收藏」或「收藏全部标签」；双击收藏条目可在当前标签重新查询。
5. 右上角可切换物品名语言（英 / 法 / 德 / 日 / 韩 / 简中 / 繁中）。

## 界面与快捷键

| 快捷键 / 操作 | 说明 |
| --- | --- |
| `Ctrl+W` | 关闭当前标签 |
| 中键单击标签 | 关闭该标签 |
| 双击收藏条目 | 在该标签重新查询 |
| 双击分类行 | 把选中收藏设为该分类 |
| `Esc` | 清空收藏搜索框 |
| `Shift` + 滚轮 | 表格横向滚动 |
| 右键物品名 | 复制物品 ID 或名称 |

## 运行环境

| 项目 | 要求 |
| --- | --- |
| 系统 | Windows 10 / 11（64 位） |
| 权限 | 普通用户即可（asInvoker，不弹 UAC） |
| 网络 | 需能访问 `universalis.app` |
| 运行时 | exe 版无需 Python；源码运行需 Python 3.11+（含 tkinter） |

## 从源码运行

```bash
git clone https://github.com/victorl813/FF14-Universalis-Price-Checker.git
cd FF14-Universalis-Price-Checker
python run.pyw
```

> 需要 `src/` 与 `data/` 保持同级（`run.pyw` 已在同目录）。

## 构建单文件 exe

```bash
python build/build_exe.py
```

内部调用 PyInstaller 执行 `build/pyi.spec`：onefile / 无控制台 / asInvoker，把 `data/` 与 tcl/tk 运行库一起打进包内。
产物在 `dist/`，中间目录 `build/work/`。

## 项目结构

```text
FF14-Universalis-Price-Checker/
├── run.pyw                  源码运行入口
├── preview.png              界面预览图
├── data/                    随包静态数据
│   ├── items*.json          各语言物品名表（chs/en/ja/de/fr）
│   ├── dc_worlds.json       大区 → 服务器表
│   ├── langs.json           语言列表快照（实时抓取失败时的回落）
│   ├── i18n.json            界面文案
│   └── app.ico              应用图标
├── src/ff14price/
│   ├── app.py               启动与异常处理
│   ├── api_universalis.py   Universalis v2 端点封装
│   ├── http_client.py       限速 HTTP 客户端（令牌桶）
│   ├── query_service.py     查询编排：取价、聚合、取消
│   ├── item_index.py        本地物品名检索（按语言）
│   ├── lang_sync.py         站点语言列表实时抓取 + 回落
│   ├── favorites.py         收藏与分类持久化
│   ├── config.py            配置持久化
│   ├── cache.py             响应缓存
│   ├── scope_resolver.py    服务器 / 大区解析
│   ├── paths.py             路径推导（不在源码里写绝对路径）
│   └── ui/                  窗口、标签页、主题
└── build/                   打包脚本与 PyInstaller 规格
```

## 数据与隐私

- **只查询，不上传**：本地不收集任何使用数据，无遥测、无自动更新、无账号体系。
- **请求直连**：只访问 `universalis.app`，用于取价、大区表、可交易物品表与语言列表。
- **本地文件**：`config.json`（上次的选择）、`favorites.json`（收藏与分类）写在程序目录；`tmp/` 放日志与缓存，关闭时清空，删掉不影响收藏。
- **源码不含任何密钥**：无 API Key、无 Token、无账号信息，路径全部运行时推导。

## 已知限制

- 韩语、繁体中文没有公开的物品名数据源，这两语言下物品名回退英文并标注 `·EN`。
- 界面框架文案固定中文，语言切换只作用于物品名与检索名称表。
- 价格新鲜度取决于其他玩家上传工具的频率，冷门物品可能多日未更新 —— 更新时间列如实反映。
- 单文件版依赖系统临时目录可写，受限目录下请换位置运行。

## 版本

当前 **v1.4**。

## 许可与声明

- 本项目以 [MIT License](LICENSE) 开源。
- 价格数据由 [Universalis](https://universalis.app) 提供，请遵守其使用条款；本项目仅做客户端封装。
- 物品名等游戏数据来源于 XIVAPI / 公开数据站，遵循其各自许可，详见 [THIRD_PARTY_NOTICES.md](THIRD_PARTY_NOTICES.md)。
- FINAL FANTASY XIV 及相关名称、素材的版权归 SQUARE ENIX CO., LTD. 所有；本项目与 SQUARE ENIX 无关联。