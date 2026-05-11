# TFT_AI v2 - RAG Path Decisions
# TFT_AI v2 - RAG 路线决策

Date: 2026-05-07
Stage: Decision phase, no code yet
日期：2026-05-07
阶段：决策阶段，未开始编码

---

## Why v2 / 为什么做 v2

v1 的 Claude vision 不知道 S17 当前 patch 的具体英雄数据、当前 meta 阵容,会编造英雄技能(如 BUG_LOG 中的 "Timeskeeper / Scrapbeast" hallucination 案例)。
v2 加 RAG 让 Claude 在回答前先检索真实的 S17 数据,基于真实信息回答。

v1's Claude vision doesn't know S17 patch specifics or current meta comps, leading to hallucinations (e.g., "Timeskeeper / Scrapbeast" in BUG_LOG).
v2 adds RAG so Claude retrieves real S17 data before responding, grounding answers in actual information.

---

## Decision 1: Knowledge Base Content / 知识库内容

**Both structured data and strategy text.**
**结构化数据 + 攻略文本,两者都要。**

- Structured: champions, traits, items
  结构化:英雄、羁绊、装备数据
- Strategy text: meta tier list, comp recommendations, decision frameworks
  攻略文本:当前 meta tier list、阵容推荐、决策框架

### Data Sources / 数据来源

| Type / 类型 | Source / 来源 | Method / 方法 |
|------------|--------------|--------------|
| Champions / 英雄 | Data Dragon API | Python requests.get() |
| Traits / 羁绊 | Community Dragon | Python requests.get() |
| Items / 装备 | Data Dragon API | Python requests.get() |
| Meta comps / Meta 阵容 | Reddit r/CompetitiveTFT weekly threads | Manual curation into markdown |
| Decision frameworks / 决策框架 | Self-written | Manual markdown |

**No web scraping.** All data sources are official APIs or manually curated public content.
**不使用爬虫。** 所有数据源都是官方 API 或手工整理的公开内容。

Reason: RAG quality bottleneck is in chunking strategy, embedding choice, and prompt engineering — NOT in data quantity. 100 well-curated meta comps > 10000 scraped statistical entries.
理由:RAG 质量瓶颈在切片策略、embedding 选型、prompt 工程——不在数据数量。100 条精选 meta 阵容 > 10000 条爬来的统计数据。

---

## Decision 2: Update Frequency / 更新频率

**Manual script trigger.**
**手动跑脚本更新。**

- Each patch: I run `python update_all.py` once
  每个 patch:手动跑一次更新脚本
- No background scheduler, no auto-detection
  不做后台调度、不做自动检测

Reason: automation belongs to DevOps domain, low value for AI engineer interviews. Time saved goes to actually shipping v2.
理由:自动化属于运维领域,对 AI 工程师面试价值低。省下的时间用于真正交付 v2。

---

## Decision 3: Vector Database / 向量数据库

**ChromaDB (local).**
**ChromaDB 本地数据库。**

- Standard textbook RAG choice
  RAG 教科书标准选择
- Single command install, no cloud account needed
  一行命令安装,不需要云账号
- Data stays on local machine
  数据留在本地

---

## Decision 4: Repo Structure / 仓库结构

**Same repo, overwrite v1.**
**同一仓库,覆盖 v1。**

- v1 history preserved in git log
  v1 历史保留在 git log 里
- README updated to describe both v1 and v2 stages
  README 更新,描述 v1 和 v2 两个阶段
- Resume narrative: "v1 (visual + LLM) → v2 (added RAG over current patch data)"
  简历叙事:"v1(视觉 + LLM)→ v2(加 RAG over 当前 patch 数据)"

---

## Architecture / 架构

### File Layout / 文件结构
TFT_AI/
├── data/                       ← raw data
│   ├── champions_s17.json      ← from Data Dragon
│   ├── traits_s17.json         ← from Community Dragon
│   ├── items_s17.json          ← from Data Dragon
│   └── meta_comps_s17.md       ← manually curated from Reddit
├── chroma_db/                  ← gitignored, auto-generated
├── scripts/
│   ├── fetch_riot_data.py      ← pulls champion/trait/item data
│   ├── build_knowledge.py      ← chunks + embeds + stores in ChromaDB
│   └── update_all.py           ← one-click trigger for both above
├── tft_advisor.py              ← main, will be refactored to use RAG
└── V2_RAG_DECISIONS.md         ← this file

### Runtime Pipeline / 运行流程
F9 → screenshot → Claude vision identifies state
("level 4, N.O.V.A. 1/2, 20 gold")
↓
state description → query ChromaDB for relevant knowledge
↓
retrieved chunks (e.g., "S17 N.O.V.A. core: Akali, level 4 standard tempo: 30g D2")
↓
state + retrieved chunks + screenshot → Claude
↓
Claude returns advice grounded in real S17 data
↓
display in PyQt5 overlay

---

## Open Questions (Decide Later) / 未决项(动手时再决定)

These are implementation-level decisions, deferred to coding phase:
这些是实施层面的决策,推迟到编码阶段:

- **Q5**: Development order (data fetch first? pipeline first? integration first?)
  开发顺序(先拉数据?先跑 pipeline?先改主程序?)
- **Q6**: Embedding model (sentence-transformers local vs OpenAI ada-002)
  Embedding 模型(本地 sentence-transformers vs 云端 OpenAI ada-002)

---

## Next Step / 下一步

Wait until menu project A1 makes meaningful progress (e.g., 2-3 dishes complete with click-to-expand interaction), then start v2 implementation.
等菜单项目 A1 有实质性进展(例如 2-3 道菜完成,带点击展开交互)后,再开始 v2 的实施。

Estimated start: mid-May 2026
预计开始时间:2026 年 5 月中旬

---

## Anti-Goals / 绝对不做的事

- ❌ No web scraping (use APIs and manual curation)
  不使用爬虫(用 API 和手工整理)
- ❌ No automation/scheduling in v2 (manual script is fine)
  v2 不做自动化调度(手动脚本就够)
- ❌ No new repo (overwrite v1, preserve history in git)
  不新建仓库(覆盖 v1,git 保留历史)
- ❌ No premature optimization (ship v2 first, then iterate)
  不过早优化(先发布 v2,再迭代)
