# 第三方数据与组件声明

本项目以 MIT 协议开源，但下列数据源与依赖遵循各自条款。

| 来源 | 用途 | 说明 |
| --- | --- | --- |
| [Universalis](https://universalis.app) | 全部价格数据、大区表、可交易物品表、语言列表 | 玩家上传的聚合市场数据；请遵守其 API 使用条款，本项目已内置令牌桶限速 |
| [XIVAPI](https://xivapi.com) 等公开数据源 | `data/items*.json` 各语言物品名表 | 名称表为离线快照，仅用于本地检索 |
| [Python](https://www.python.org/) / [tkinter](https://docs.python.org/3/library/tkinter.html) | 运行时与界面 | PSF License |
| [PyInstaller](https://pyinstaller.org/) | 打包为单文件 exe | GPL-2.0-or-later（含打包例外条款） |

## 使用约定

- 请勿高频抓取 `universalis.app`；本项目默认限制并发与速率，二次开发时请保留该限制。
- 价格数据归 Universalis 及其上传者所有，转载时请注明来源。
- FINAL FANTASY XIV 及相关名称、素材的版权归 SQUARE ENIX CO., LTD. 所有；本项目与 SQUARE ENIX 无关联，不含任何游戏素材文件。
