# 学术引擎 · ScholarEngine (v2.3)

> **制作**：[Eunofield · 晴旷之野](https://eunofield.com) · **官网**：[scholar.eunofield.com](https://scholar.eunofield.com) · **许可协议**：[PolyForm Noncommercial 1.0.0](LICENSE)（源码公开 · 个人非商业免费 · 严禁有偿倒卖，商业使用需授权）

源码公开（个人非商业免费）、跨学科的通用学者原典研读与考据引擎（GitHub 模板仓库）。

采用 **「核心 CLI + 轻量 SKILL.md」** 交互范式，统一将开源权威典籍（Perseus TEI-XML、汉籍リポジトリ KRP 等）与本地私有 PDF / Zotero 书库归一化到同一套 SQLite 中间表示层（Canonical Corpus IR），内置纯 Python 中文繁简互检（`opencc-python-reimplemented`）、跨版本平行对照、四层注释严格隔离、确定性引文核验，以及 Obsidian 兼容的复利笔记沉淀。

## 快速开始

需要 Python 3.11+ 与 `uv`（优先适配 macOS Apple Silicon，兼容 Linux）：

```bash
# 1. 安装核心依赖与开发测试工具
uv sync --extra dev

# 2. 运行全部单元测试
uv run --extra dev pytest -v

# 3. 查看 CLI 帮助
uv run scholar --help
```

### 可选依赖组

- **本地 PDF 解析（MinerU）**：`uv sync --extra pdf`
- **本地跨语种语义检索（sqlite-vec + fastembed）**：`uv sync --extra vec`

## 一键体验公版预设语料（冷启动）

```bash
# 查看内置公版预设（无需联网即可安装入库）
uv run scholar preset list

# 安装五位因果论公版思想家（亚里士多德、墨子、休谟、康德、罗素）并立即验证示例台账
uv run scholar preset install causality-starter
uv run scholar topic-verify vault/topics/what-is-causality/ledger.md
```

## 配置新学者示例

```bash
# 1. 初始化工作区并自动探测 Tier 1 开源语料与本地 Zotero 7
uv run scholar init plato

# 2. 参考 scholars/_template/plato_sample.yaml 完善 scholars/plato/manifest.yaml
#    如有版权中译本或批判版 PDF，放入 scholars/plato/raw_drop/

# 3. 执行入库（可选 --with-vec 构建本地向量索引）与 QA 质量门禁
uv run scholar ingest plato
uv run scholar qa plato
```

## 日常研读与引文核验 CLI

| 命令 | 作用 | 示例 |
| --- | --- | --- |
| `scholar doctor` | 检测核心环境与可选配套工具状态（Obsidian / Zotero / PDF / 语义检索） | `uv run scholar doctor --json` |
| `scholar preset list` / `install` | 列出并一键安装内置公版经典预设语料 | `uv run scholar preset install causality-starter` |
| `scholar discover` | 检索二阶学术文献（SEP 目录索引 / PhilArchive OAI-PMH） | `uv run scholar discover "causation" --source all` |
| `scholar init` | 初始化工作区与源探测 | `uv run scholar init plato --json` |
| `scholar ingest` | 多适配器入库（支持多卷 glob）+ 零成本 ToC JSON | `uv run scholar ingest plato --work-key plato:euthyphro` |
| `scholar qa` | 入库质检门禁与 `qa_report.md` | `uv run scholar qa plato` |
| `scholar toc` | 查看著作层级目录树 | `uv run scholar toc plato --depth 2` |
| `scholar search` | FTS5 / Hybrid RRF 检索（支持 `--expand-terms` 术语扩展与 `--category`） | `uv run scholar search plato "虔敬" --expand-terms --category core_treatise` |
| `scholar fetch` | 跨版本平行原文 + 分级注释 + 5 种标准引文 + 深链（支持康德 A/B 复合页码、AA 与区间锚点） | `uv run scholar fetch kant --work-key kant:krv --anchor A192 --all-editions` |
| `scholar verify` | 确定性引文与锚点核验（区分 `PASS` / `ANCHOR_ONLY` / `WARN` / `FAIL`） | `uv run scholar verify plato draft.md` |
| `scholar compile` | 先过 `verify` 再沉淀入 `vault/` | `uv run scholar compile plato --topic euthyphro-dilemma --from draft.md` |
| `scholar topic-init` | 创建问题驱动研究账本 (`vault/topics/`) | `uv run scholar topic-init what-is-causality -q "什么是因果关系？"` |
| `scholar cross-search` | 跨学者联合检索（跨库 RRF 排名，支持 `--expand-terms` 与 `--category`） | `uv run scholar cross-search "原因" --expand-terms --category core_treatise` |
| `scholar topic-verify` | 跨学者双轨核验（引证 + `ANCHOR_ONLY` + `[待核验]` 线索，自动忽略代码块） | `uv run scholar topic-verify vault/topics/what-is-causality/ledger.md` |
| `scholar render` | 渲染含四层原文抽屉、5 种引文切换与待核验浮窗的离线 HTML | `uv run scholar render vault/topics/what-is-causality/ledger.md` |

## 配套工具自动检测与 AI 弹窗推荐（Obsidian / Zotero 7 等）

无论你之前是否了解 **Obsidian**、**Zotero** 或 **MinerU**，都不影响直接使用 ScholarEngine：
1. 首次初始化后，AI 助手会自动运行 `uv run scholar doctor --json` 检查本机环境与配套工具状态。
2. AI 助手会用通俗的弹窗多选（或编号清单）告知你当前电脑已装好什么、还可选配什么，并始终保留**「先都不装，直接开始研究」**选项：
   - **Obsidian（可选）**：免费本地双链知识图谱软件；若你选择启用，AI 会指导你在软件里选中项目的 `vault/` 文件夹直接打开长程知识网络（不装也完全不影响用浏览器打开 `scholar render` 生成的离线阅读网页）。
   - **Zotero 7（可选）**：免费开源文献管理软件；支持从抽屉一键跳回本地 PDF 原文页码。
   - **MinerU PDF 解析（`uv sync --extra pdf`）** / **跨语种语义检索（`uv sync --extra vec`）**：按需勾选，由 AI 代为执行安装。

## Zotero 7 本地联动配置指南（可选 · AI 助手可代配）

> 即使你从未用过 Zotero，也不影响使用 ScholarEngine：直接把 PDF 放进 `scholars/{scholar_id}/raw_drop/` 即可入库。如果你希望在阅读页里一键跳回电脑上的 PDF 原页，可以按下面方式让 AI 助手帮你一起配好 Zotero：

1. **什么是 Zotero（面向零基础用户）**：Zotero 是一款免费开源的个人文献管理软件。与 ScholarEngine 联动后，你在离线 HTML 抽屉里点击定位链接，就能用 `zotero://open-pdf/...?page={page}` 直接打开本地 PDF 并跳到精确页码。
2. **完全交由 AI 助手代为识别与写入**：
   - 如果你电脑里还没有安装 Zotero 且愿意尝试，可以直接告诉 AI 助手“帮我安装并配置 Zotero 7 联动”，它会引导你安装（macOS 可自动安装）并完成连接。
   - 如果已经安装了 Zotero 7，只需要在 Zotero 里打开开关一次：`Settings（设置）→ Advanced（高级）→ 勾选 Allow other applications on this computer to communicate with Zotero`（默认监听本机端口 `23119`）。
3. **无需手动查 `zotero_item_key`**：开启上述开关后，AI 助手会自动查询本地 Zotero API，把对应的 8 位 `zotero_item_key` 或二阶文献分组名 `zotero_collection_name` 写入 `manifest.yaml`（二阶文献与原典锚点仍保持严格隔离）。

## MinerU 国内镜像（ModelScope）配置说明

在 `manifest.yaml` 的 `mineru_postproc.model_source` 中默认配置了 `modelscope`；也可在终端显式设置环境变量以加速模型权重拉取：

```bash
export MINERU_MODEL_SOURCE=modelscope
uv run scholar ingest plato
```

所有 MinerU 解析产物（`*_content_list.json`）会自动缓存在 `scholars/{scholar_id}/parsed/` 下，后续调整边码正则或脚注规则时无需重复跑 OCR。

## Agent 集成

终端代码 Agent 请从根目录 `AGENTS.md` 入口启动，按需加载 `skills/scholar-research/SKILL.md` 及 `references/` 下的三份 SOP。

## 许可协议与商业授权

本项目源码公开，采用 [PolyForm Noncommercial License 1.0.0](LICENSE)（`PolyForm-Noncommercial-1.0.0`）：

- **允许（免费）**：个人日常非商业使用、学术研究、教育与公益等非商业用途免费使用、复制与修改（须保留版权声明与协议链接）。
- **禁止（未经书面商业授权）**：任何商业用途，包括有偿倒卖、改壳后挂赞赏码或付费引流分发、集成进商业产品或付费服务，以及企业商业部署。
- **商业授权联系**：`hello@eunofield.com`

## 支持项目

本项目免费提供，不设付费门槛（限个人及非商业使用），不希望费用成为思考、学习与创作的阻碍。如果对你有所帮助，欢迎分享给有需要的人，也感谢你的支持与赞赏，助力作者持续开发与维护更多优质作品，让更多人受益。

欢迎前往 [Eunofield · 晴旷之野](https://eunofield.com/support) 了解自愿赞赏与支持方式，也可以点击仓库顶部的 **Sponsor** 按钮。
