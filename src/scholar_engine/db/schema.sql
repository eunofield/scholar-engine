PRAGMA foreign_keys = ON;
PRAGMA journal_mode = WAL;

-- 1. 著作与版本元信息表（work_key 用于跨版本对齐，如 "aristotle:metaphysics"）
CREATE TABLE IF NOT EXISTS works (
    work_id TEXT PRIMARY KEY,          -- 唯一实例ID，如 "aristotle:metaphysics:bekker-grc"
    scholar_id TEXT NOT NULL,          -- 如 "aristotle"
    work_key TEXT NOT NULL,            -- 跨版本逻辑著作键，如 "aristotle:metaphysics"
    title_orig TEXT NOT NULL,
    title_zh TEXT,
    edition_id TEXT NOT NULL,          -- 如 "bekker-grc", "ross-en", "wushoupeng-zh"
    edition_tier TEXT NOT NULL CHECK (edition_tier IN (
        'critical_open',               -- Tier A: 开源权威批判版（含标准边码）
        'private_authoritative',       -- Tier B: 本地私有权威版/权威中译本
        'public_domain_fallback',      -- Tier C: 公版文本（缺标准边码或旧译）
        'secondary_literature'         -- 二阶研究论文/专著
    )),
    language TEXT NOT NULL,            -- ISO 639-1/3，如 "grc", "de", "en", "zh", "la"
    citation_scheme TEXT NOT NULL,     -- 如 "bekker", "stephanus", "aa", "sz", "author-year-page"
    source_type TEXT NOT NULL,         -- "tei_xml", "kanripo", "mineru_pdf", "zotero", "markdown"
    source_uri TEXT,                   -- Git URL / 本地相对路径
    zotero_item_key TEXT,              -- 若关联 Zotero，存 8 位 itemKey 用于生成 zotero:// 深链
    work_category TEXT NOT NULL DEFAULT 'core_treatise',
    work_priority INTEGER NOT NULL DEFAULT 100,
    biblio_json TEXT,
    created_at TEXT DEFAULT CURRENT_TIMESTAMP
);

-- 2. 确定性层级目录树（替代高成本 PageIndex，供 Agent 按章节点翻书）
CREATE TABLE IF NOT EXISTS toc_nodes (
    node_id TEXT PRIMARY KEY,
    work_id TEXT NOT NULL REFERENCES works(work_id) ON DELETE CASCADE,
    parent_id TEXT REFERENCES toc_nodes(node_id) ON DELETE CASCADE,
    level INTEGER NOT NULL,            -- 1=卷/编, 2=章, 3=节
    seq_num INTEGER NOT NULL,
    title TEXT NOT NULL,
    start_anchor TEXT,
    end_anchor TEXT,
    page_start INTEGER,
    page_end INTEGER
);

-- 3. 原典正文段落表（严格剥离脚注与校勘记）
CREATE TABLE IF NOT EXISTS passages (
    passage_id TEXT PRIMARY KEY,
    work_id TEXT NOT NULL REFERENCES works(work_id) ON DELETE CASCADE,
    toc_node_id TEXT REFERENCES toc_nodes(node_id),
    seq_num INTEGER NOT NULL,
    canonical_anchor TEXT,             -- 标准学术锚点，如 "1028a10", "B75", "SZ 42", "p.114"
    local_locator TEXT NOT NULL,       -- 物理定位符，如 "page:42/block:7" 或 XPath
    page_num INTEGER,
    text_raw TEXT NOT NULL,            -- 绝对不可篡改的原文切片
    text_norm TEXT NOT NULL,           -- 去变音符/词形还原后的检索专用列
    char_count INTEGER NOT NULL
);

-- 4. 独立注释表（强制区分四类学术注释层级，杜绝把译者注当原话）
CREATE TABLE IF NOT EXISTS notes (
    note_id TEXT PRIMARY KEY,
    work_id TEXT NOT NULL REFERENCES works(work_id) ON DELETE CASCADE,
    passage_id TEXT REFERENCES passages(passage_id) ON DELETE SET NULL,
    note_marker TEXT,                  -- 原文角标，如 "1", "*", "a"
    note_layer TEXT NOT NULL CHECK (note_layer IN (
        'authorial',                   -- 作者原注
        'apparatus',                   -- 校勘异文/手稿变体
        'editorial',                   -- 编者注
        'translator'                   -- 译者注
    )),
    canonical_anchor TEXT,
    page_num INTEGER,
    text_raw TEXT NOT NULL,
    text_norm TEXT NOT NULL
);

-- 5. 跨版本锚点映射表（按同一 work_key + canonical_anchor 秒级拉取多语种平行段落）
CREATE TABLE IF NOT EXISTS anchor_map (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    scholar_id TEXT NOT NULL,
    work_key TEXT NOT NULL,
    canonical_anchor TEXT NOT NULL,
    anchor_norm TEXT NOT NULL,         -- 规范化锚点（小写去空格，如 "b75", "1028a10"）
    edition_id TEXT NOT NULL,
    passage_id TEXT NOT NULL REFERENCES passages(passage_id) ON DELETE CASCADE,
    locator_uri TEXT                   -- 如 "zotero://open-pdf/library/items/ABCD1234?page=42" 或本地路径
);

-- 6. 入库与质检审计记录表
CREATE TABLE IF NOT EXISTS ingest_runs (
    run_id TEXT PRIMARY KEY,
    scholar_id TEXT NOT NULL,
    work_id TEXT NOT NULL REFERENCES works(work_id) ON DELETE CASCADE,
    status TEXT NOT NULL,              -- "passed", "warned", "failed"
    passage_count INTEGER NOT NULL,
    note_count INTEGER NOT NULL,
    anchor_coverage REAL NOT NULL,     -- 拥有合法 canonical_anchor 的段落占比 (0.0-1.0)
    warnings_json TEXT,
    ran_at TEXT DEFAULT CURRENT_TIMESTAMP
);

-- 7. FTS5 全文检索虚表（双列索引：原文精确列 + 归一化词根列）
CREATE VIRTUAL TABLE IF NOT EXISTS passages_fts USING fts5(
    passage_id UNINDEXED,
    work_id UNINDEXED,
    canonical_anchor UNINDEXED,
    text_raw,
    text_norm,
    tokenize = 'unicode61 remove_diacritics 0'
);

CREATE VIRTUAL TABLE IF NOT EXISTS notes_fts USING fts5(
    note_id UNINDEXED,
    work_id UNINDEXED,
    note_layer UNINDEXED,
    text_raw,
    text_norm,
    tokenize = 'unicode61 remove_diacritics 0'
);

CREATE INDEX IF NOT EXISTS idx_works_scholar_key ON works(scholar_id, work_key);
CREATE INDEX IF NOT EXISTS idx_passages_work_seq ON passages(work_id, seq_num);
CREATE INDEX IF NOT EXISTS idx_anchor_lookup ON anchor_map(scholar_id, work_key, anchor_norm);
CREATE INDEX IF NOT EXISTS idx_notes_passage ON notes(passage_id);
