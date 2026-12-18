"""Environment & optional companion-tool readiness probe for ScholarEngine."""

from __future__ import annotations

import importlib.util
import os
import platform
import shutil
import sys
from pathlib import Path
from typing import Any

from scholar_engine.pipeline.onboard import _check_zotero_local_api


def _safe_exists(path: Path) -> bool:
    try:
        return path.exists()
    except OSError:
        return False


def _probe_obsidian(root: Path) -> tuple[bool, str | None, bool]:
    system = platform.system()
    candidates: list[Path] = []
    if system == "Darwin":
        candidates.extend(
            [
                Path("/Applications/Obsidian.app"),
                Path.home() / "Applications" / "Obsidian.app",
            ]
        )
    elif system == "Windows":
        local_app = os.environ.get("LOCALAPPDATA")
        if local_app:
            candidates.append(Path(local_app) / "Obsidian" / "Obsidian.exe")

    found_path: str | None = None
    for cand in candidates:
        if _safe_exists(cand):
            found_path = str(cand)
            break
    if found_path is None:
        which_obs = shutil.which("obsidian")
        if which_obs:
            found_path = which_obs

    vault_initialized = (root / "vault" / ".obsidian").is_dir()
    return (found_path is not None, found_path, vault_initialized)


def _probe_zotero() -> tuple[bool, str | None, bool]:
    system = platform.system()
    candidates: list[Path] = []
    if system == "Darwin":
        candidates.extend(
            [
                Path("/Applications/Zotero.app"),
                Path.home() / "Applications" / "Zotero.app",
            ]
        )
    elif system == "Windows":
        for env_key in ("PROGRAMFILES", "PROGRAMFILES(X86)"):
            base = os.environ.get(env_key)
            if base:
                candidates.append(Path(base) / "Zotero" / "zotero.exe")

    found_path: str | None = None
    for cand in candidates:
        if _safe_exists(cand):
            found_path = str(cand)
            break
    if found_path is None:
        which_zot = shutil.which("zotero")
        if which_zot:
            found_path = which_zot

    api_ready = _check_zotero_local_api()
    return (found_path is not None or api_ready, found_path, api_ready)


def _probe_mineru() -> bool:
    return shutil.which("mineru") is not None or importlib.util.find_spec("mineru") is not None


def _probe_semantic_vec() -> bool:
    return (
        importlib.util.find_spec("sqlite_vec") is not None
        and importlib.util.find_spec("fastembed") is not None
    )


def run_doctor(base_dir: Path | None = None) -> dict[str, Any]:
    """Inspect core runtime and optional companion tools (Obsidian, Zotero, MinerU, vec)."""
    root = Path(base_dir).resolve() if base_dir is not None else Path.cwd().resolve()

    py_ver = f"{sys.version_info.major}.{sys.version_info.minor}.{sys.version_info.micro}"
    uv_path = shutil.which("uv")
    git_path = shutil.which("git")

    core = [
        {
            "id": "python",
            "name": "Python (>= 3.11)",
            "ready": sys.version_info >= (3, 11),
            "version_or_path": py_ver,
        },
        {
            "id": "uv",
            "name": "uv",
            "ready": uv_path is not None,
            "version_or_path": uv_path or "not found",
        },
        {
            "id": "git",
            "name": "Git",
            "ready": git_path is not None,
            "version_or_path": git_path or "not found",
        },
    ]

    obs_installed, obs_path, vault_init = _probe_obsidian(root)
    zot_installed, zot_path, zot_api_ready = _probe_zotero()
    mineru_ready = _probe_mineru()
    vec_ready = _probe_semantic_vec()

    companions = [
        {
            "id": "obsidian",
            "name": "Obsidian",
            "optional": True,
            "installed": obs_installed,
            "vault_initialized": vault_init,
            "ready": obs_installed and vault_init,
            "install_cmd": "brew install --cask obsidian" if platform.system() == "Darwin" else ("winget install Obsidian.Obsidian" if platform.system() == "Windows" else None),
            "download_url": "https://obsidian.md/download",
            "summary_zh": "免费本地双链知识图谱笔记软件，可直接把 vault/ 作为知识库打开做跨专题长期沉淀（不装也可直接阅读 scholar render 生成的离线网页）。",
            "summary_en": "Free local Markdown & wikilink knowledge base that opens vault/ directly for long-term cross-topic synthesis (optional—offline HTML from scholar render works standalone).",
            "when_needed_zh": "希望把多篇研究台账串联成长期知识网络与双向链接图谱时推荐安装。",
            "when_needed_en": "Recommended when building a long-term local graph across multiple research ledgers.",
            "setup_hint_zh": (
                "已检测到 Obsidian 且 vault/ 已关联，可直接打开查看笔记。"
                if (obs_installed and vault_init)
                else (
                    "已检测到 Obsidian，可在软件中选择「打开本地仓库 / Open folder as vault」并选中项目内的 vault 文件夹。"
                    if obs_installed
                    else "未检测到 Obsidian（可由 AI 协助安装，或直接用浏览器查看离线 HTML）。"
                )
            ),
            "setup_hint_en": (
                "Obsidian is installed and vault/ is initialized."
                if (obs_installed and vault_init)
                else (
                    "Obsidian is installed; open the project's vault/ folder as a local vault."
                    if obs_installed
                    else "Obsidian not detected (optional; AI can help install or you can read offline HTML directly)."
                )
            ),
            "detected_path": obs_path,
        },
        {
            "id": "zotero",
            "name": "Zotero 7",
            "optional": True,
            "installed": zot_installed,
            "local_api_ready": zot_api_ready,
            "ready": zot_api_ready,
            "install_cmd": "brew install --cask zotero" if platform.system() == "Darwin" else ("winget install DigitalScholar.Zotero" if platform.system() == "Windows" else None),
            "download_url": "https://www.zotero.org/download/",
            "summary_zh": "免费开源文献管理软件；开启本地接口后可由 AI 自动识别书目，并在离线抽屉中一键跳回 PDF 原文页码（不用 Zotero 也可直接把 PDF 放入 raw_drop/）。",
            "summary_en": "Free open-source reference manager; enables AI auto-discovery of item keys and 1-click PDF page jumps from the HTML drawer (optional—raw_drop/ works standalone).",
            "when_needed_zh": "需要管理大量二阶期刊文献、或希望点击引文抽屉直接跳回本地 PDF 具体页码时推荐安装。",
            "when_needed_en": "Recommended for managing secondary literature and 1-click PDF page jumps.",
            "setup_hint_zh": (
                "已检测到 Zotero 7 且本地 API（23119）已就绪，AI 可自动读取书目并代填 manifest.yaml。"
                if zot_api_ready
                else (
                    "已检测到 Zotero，请打开 Zotero → Settings → Advanced，勾选允许本机其他应用通信即可由 AI 自动配齐。"
                    if zot_installed
                    else "未检测到 Zotero（可由 AI 协助安装，或直接将 PDF 放入 scholars/{id}/raw_drop/）。"
                )
            ),
            "setup_hint_en": (
                "Zotero 7 local API (23119) is ready for automatic metadata binding."
                if zot_api_ready
                else (
                    "Zotero is installed; enable Settings -> Advanced -> Allow other applications on this computer to communicate with Zotero."
                    if zot_installed
                    else "Zotero not detected (optional; AI can help install or use scholars/{id}/raw_drop/)."
                )
            ),
            "detected_path": zot_path,
        },
        {
            "id": "mineru_pdf",
            "name": "MinerU PDF 解析（extra: pdf）",
            "optional": True,
            "installed": mineru_ready,
            "ready": mineru_ready,
            "install_cmd": "uv sync --extra pdf",
            "download_url": None,
            "summary_zh": "扫描版与复杂排版 PDF 原典清洗模块，自动去页眉页脚、接回断词并分离底部脚注（仅需导入 PDF 底本时安装）。",
            "summary_en": "PDF layout parser that strips running headers, rejoins hyphenated lines, and isolates footnotes (only needed when ingesting PDFs).",
            "when_needed_zh": "需要导入扫描版 PDF 专著、中译本或期刊论文 PDF 时需要。",
            "when_needed_en": "Needed when ingesting scanned PDF books, translations, or journal PDFs.",
            "setup_hint_zh": (
                "MinerU PDF 解析组件已安装。"
                if mineru_ready
                else "未安装 PDF 解析扩展；若需导入 PDF，可让 AI 运行 `uv sync --extra pdf`。"
            ),
            "setup_hint_en": (
                "MinerU PDF parser is installed."
                if mineru_ready
                else "Not installed; run `uv sync --extra pdf` if you plan to ingest PDF editions."
            ),
        },
        {
            "id": "semantic_vec",
            "name": "本地跨语种语义检索（extra: vec）",
            "optional": True,
            "installed": vec_ready,
            "ready": vec_ready,
            "install_cmd": "uv sync --extra vec",
            "download_url": None,
            "summary_zh": "结合 sqlite-vec 与 fastembed 的纯本地向量语义检索扩展（默认 FTS5 精确全文检索已开箱可用，无需此扩展即可工作）。",
            "summary_en": "Local vector semantic search extension via sqlite-vec + fastembed (optional—built-in FTS5 works out of the box).",
            "when_needed_zh": "希望用中文概念直接语义检索外文原典段落时可选安装。",
            "when_needed_en": "Optional for semantic cross-lingual concept matching beyond FTS5.",
            "setup_hint_zh": (
                "本地向量检索扩展已安装。"
                if vec_ready
                else "未安装语义扩展；需要时可让 AI 运行 `uv sync --extra vec`。"
            ),
            "setup_hint_en": (
                "Local vector search extension is installed."
                if vec_ready
                else "Not installed; run `uv sync --extra vec` for optional hybrid semantic search."
            ),
        },
    ]

    return {
        "platform": platform.system(),
        "workspace_name": root.name,
        "core": core,
        "companions": companions,
        "recommended_prompt_needed": any(not c["ready"] for c in companions),
    }
