# TFT AI Advisor

[English](README.md) | [中文](README.zh.md)

一个云顶之弈的实时 AI 教练。按一个快捷键，Claude 的视觉模型读取当前局面，从本地向量数据库中检索相关的英雄和羁绊数据，然后在悬浮窗里给出战术建议。

## 动机 (Motivation)

云顶之弈的上手曲线很陡：经济管理、羁绊搭配、装备优先级，再加上每个版本都会变的强势阵容。现有工具（lolchess、MetaTFT）都要切出游戏去查。我想要一个不打断游戏的方案——瞄一眼悬浮窗、拿到判断、继续打。

这也是个人实验：用一个通用视觉模型加一份 Python 脚本，到底能把游戏助手做到哪一步。

## 演示 (Demo)

![Demo](demo.gif)

## 工作原理 (How It Works)

```
ONLINE (per F9 press):

  ┌─────────┐   F9    ┌──────────────┐   screenshot   ┌──────────────┐
  │  Player │────────▶│ keyboard hook│───────────────▶│ mss capture  │
  └─────────┘         └──────────────┘                └──────┬───────┘
                                                             │
                                       top-K chunks          ▼
                          ┌──────────────┐         ┌──────────────────┐
                          │  ChromaDB    │────────▶│ Claude Haiku 4.5 │
                          │  retrieval   │         │ (vision + RAG)   │
                          └──────────────┘         └────────┬─────────┘
                                                            │ advice text
                                                            ▼
                                                   ┌──────────────┐
                                                   │ PyQt5 overlay│
                                                   └──────────────┘

OFFLINE (built once, persisted to disk):

  ┌─────────────────────┐  fetch   ┌──────────────┐    embed    ┌──────────────┐
  │ Riot API +          │─────────▶│ JSON chunks  │────────────▶│ all-MiniLM-  │
  │ CommunityDragon CDN │          │ (champs +    │             │ L6-v2        │
  └─────────────────────┘          │  traits)     │             └──────┬───────┘
                                   └──────────────┘                    │
                                                                       ▼
                                                              ┌────────────────┐
                                                              │  ChromaDB      │
                                                              │  (data/chroma) │
                                                              └────────────────┘
```

一次截图、一次向量检索、一次视觉调用、一次悬浮窗更新。整条流水线就这么长。

## 为什么要上 RAG？(Why RAG?)

v1 是纯视觉的：把截图丢给 Claude，问"我现在该做什么？"。这种方式拿来要通用 TFT 建议没问题，但 Claude 不知道 S17 的具体细节——每个羁绊在 2/4/6 激活档位的数值加成、八个 Stargazer 星座变种的规则差异、哪些羁绊组合是版本常见搭配。

v2 加了一层检索：从 Riot API 加 CommunityDragon 拉英雄和羁绊数据，切成短文本 chunk，用 `sentence-transformers` 生成 embedding，落到本地 ChromaDB collection 里。每次视觉调用之前，把 top-K 相关 chunk 注入 prompt 当参考。

**工程取舍：** 当前实现是启动时用一个 broad query 查一次 ChromaDB 然后缓存结果，而不是每次按键都根据截图内容动态查。缓存方案让延迟可预测；per-press dynamic query 会更精准，但会在视觉调用之前再加一次往返。那是 v3 要解决的问题。

## 技术栈 (Tech Stack)

- **Python 3.10+**
- **claude-agent-sdk** —— agent 运行时
- **Claude Haiku 4.5** —— 视觉 + 推理
- **sentence-transformers** (`all-MiniLM-L6-v2`) —— 知识库文本 embedding
- **ChromaDB** —— 本地持久化 vector database
- **mss** —— 快速截屏
- **PyQt5** —— 无边框置顶悬浮窗
- **keyboard** —— 全局快捷键

## 安装 (Installation)

本项目使用 `claude-agent-sdk`，通过 **Claude Code CLI** 完成认证。**不需要 API key，也不需要 Anthropic Console 计费账户**——任何 Claude Pro 或 Max 订阅都可以。

### 1. 安装 Claude Code CLI

需要 Node.js 18+。

```bash
npm install -g @anthropic-ai/claude-code
```

然后登录一次：

```bash
claude
```

首次运行会打开浏览器登录 Anthropic 账户。选 subscription 选项（不是 API key 选项）。

### 2. 安装 Python 依赖

需要 Python 3.10+。

```bash
pip install claude-agent-sdk mss PyQt5 keyboard
pip install sentence-transformers chromadb
```

### 3. 构建知识库

从 Riot 和 CommunityDragon 拉 S17 英雄/羁绊数据，再 embed 到 ChromaDB。这一步只跑一次（版本更新后再重跑）：

```bash
python scripts/fetch_riot_data.py    # 写入 data/champions_s17.json, traits_s17.json
python scripts/build_knowledge.py    # 生成 embedding 并持久化到 data/chroma_db/
```

ChromaDB 会持久化到 `data/chroma_db/`。这一步跑完之后，advisor 启动时直接从磁盘读——数据没变就不用重建。

### 4. Clone 并运行

```bash
git clone <repo>
cd TFT_AI
python tft_advisor.py
```

SDK 会自动读取 Claude Code 的认证信息——不需要配置任何环境变量。

> **分辨率说明：** 截屏区域是为 **2560×1440** 写死的。其他分辨率会读到屏幕错误的位置，需要先改 `tft_advisor.py` 里的坐标。

## 使用 (Usage)

启动脚本之后，在游戏里：

| 快捷键 | 动作 (Action)    |
| ------ | ---------------- |
| F9     | 请求建议 (Request advice) |
| F7     | 开始录制 (Start recording) |
| F8     | 停止录制 (Stop recording) |
| F10    | 退出 (Quit) |

悬浮窗出现在屏幕右上角，没请求建议时不会挡视野。

## 已知限制 (Known Limitations)

这是 MVP。会真实遇到的问题：

- **延迟 10–15 秒。** RAG 检索 + 对一张 2560×1440 截图做视觉调用，本身就不快。有时候建议还没出来，这轮就已经结束了。
- **RAG context 是缓存的 broad query**，不是基于当前截图查的。prompt 里的内容在启动时就确定了，不会随着这一轮的场上情况变化。
- **Chunk 只有 metadata。** 每条记录目前只有 name / cost / traits——没有详细的羁绊效果、没有装备数值、没有星座变种。所以即使检索挑到了正确的 chunk，模型从里面拿到的信息也很有限。
- **英雄识别会出错。** Claude 偶尔会把外观相似的英雄认错，或者把金币数读错。已售出的格子和空格子有时会被误判。详细案例见 `BUG_LOG.md`。
- **硬编码 2560x1440。** 其他分辨率会截到错误的区域。
- **单文件脚本。** 没有测试、没有配置文件、没有打包。

## 路线图 (Roadmap，未来 2 周)

- 复盘 `BUG_LOG.md` 里的识别错误模式，在 prompt 里加针对性的护栏（比如显式处理已售出格子、金币数字消歧）。
- **丰富 chunk 内容**：补全每个激活档位的详细羁绊效果、Stargazer 星座变种、装备数值。检索层的价值取决于它能返回多少有用的信息。
- **Dynamic per-press RAG query**：截图解析完成之后，基于识别出的英雄/羁绊重新查 ChromaDB，再做视觉调用，取代当前启动时缓存的 context。

就这些。除此之外没什么宏大计划。

## 致谢 (Acknowledgments)

架构设计、产品决策和 prompt 设计是我做的。代码实现是和 Claude Code 结对完成的——这种单人工具型项目特别适合它。
