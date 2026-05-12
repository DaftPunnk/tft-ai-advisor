"""
TFT 实时建议 MVP (Pro 订阅版):
F9 截屏获取建议 | F7 开始录屏 | F8 停止录屏 | F10 退出

前置要求:
    1. 已安装 Claude Code CLI 并登录 Pro 账号 (你现在正在用,已就绪)
    2. pip install claude-agent-sdk mss pillow PyQt5 keyboard opencv-python numpy

运行:
    python tft_advisor.py

============ 整体架构 / Overall Architecture ============
本程序由四条并发执行线 (concurrency lanes) 组成:
This program runs four concurrent lanes:

  1. Qt 主线程 (main thread) — 跑 PyQt5 事件循环, 负责画 Overlay 浮窗。
     Qt main thread runs the event loop and paints overlay widgets.

  2. 全局 hotkey 线程 — 后台监听 F7/F8/F9/F10 键盘事件。
     A daemon thread that listens to global keyboard hotkeys.

  3. F9 触发的"问 Claude"工作线程 — 截图 + 调用 SDK, 异步拿回建议。
     On F9, a one-shot worker thread captures screen and calls Claude.

  4. F7~F8 控制的录屏工作线程 — 持续抓帧并写入 mp4 文件。
     A long-running recorder thread driven by F7/F8.

所有子线程通过 pyqtSignal 把文本"安全地"丢回 Qt 主线程刷新 UI。
All threads pipe text back to the Qt thread via pyqtSignal for safe UI update.
=========================================================
"""
import asyncio
import os
import sys
import tempfile
import threading
import time
from datetime import datetime
from pathlib import Path

# Windows 上必须先 import torch (经由 sentence_transformers), 再 import PyQt5。
# 反过来的话 PyQt5 会先加载一个冲突的 DLL, 导致 torch 的 c10.dll
# 初始化失败 (OSError WinError 1114)。
# On Windows, torch (via sentence_transformers) MUST be imported before PyQt5.
# Otherwise PyQt5 loads a conflicting DLL first and torch's c10.dll fails to
# initialize (OSError WinError 1114).
from sentence_transformers import SentenceTransformer

import chromadb
import cv2
import keyboard
import mss
import numpy as np
from PIL import Image
from PyQt5.QtCore import Qt, pyqtSignal
from PyQt5.QtGui import QFont
from PyQt5.QtWidgets import QApplication, QLabel, QVBoxLayout, QWidget

from claude_agent_sdk import (
    AssistantMessage,
    ClaudeAgentOptions,
    TextBlock,
    query,
)

# ================= 配置 =================
HOTKEY = "f9"
RECORD_START_KEY = "f7"
RECORD_STOP_KEY = "f8"
QUIT_KEY = "f10"                   # 按 F10 退出脚本
MAX_SIDE = 1920                    # 截图长边上限,越小越快
MODEL = "claude-haiku-4-5-20251001"  # 最快。也可 claude-sonnet-4-6 / claude-opus-4-7

RECORD_FPS = 15                    # 录屏帧率 (15 平衡流畅度和文件大小)
RECORD_SCALE = 0.5                 # 录屏分辨率缩放 (0.5 = 1280x720 from 2560x1440)
RECORD_DIR = r"D:\TFT_AI\recordings"

SYSTEM_PROMPT = "你是 TFT (云顶之弈) 大师级玩家,始终用简洁中文回答,不讲废话。"

# v3 RAG: 单次 Claude 调用。
# v2 是两步 (Claude 提关键词 → 查 RAG → Claude 给建议),要走两次 Claude 往返,
# 实测延迟 ~10s,体感"按 F9 → 看到建议"明显慢。
# v3 改为启动时一次性预查 RAG (固定宽泛 query, 拿两个集合各 top-K),整段 context
# 缓存到 CACHED_RAG_CONTEXT,F9 直接复用 → 只剩 1 次 Claude 调用,目标 ≤5s。
# 代价: KB context 与当前局势无关 (是固定的 top-K),但 Claude 能从截图本身识别
# 商店英雄 + 羁绊,然后从 context 里挑相关条目使用。
# v3: single Claude call. v2 needed two roundtrips (~10s). v3 precomputes RAG
# once at startup with a fixed broad query and caches the context for every F9
# press, leaving only one Claude call (~5s target). Trade-off: context is no
# longer screenshot-specific, but Claude reads the shop straight from the
# screenshot and picks relevant KB entries from the cached top-K.
USER_TEMPLATE_ADVISE = """用 Read 工具读取这张 TFT 游戏截图: {path}

下面是从我自建知识库 (TFT Set 17) 检索到的相关羁绊/英雄信息,作为权威参考:

---KB CONTEXT START---
{context}
---KB CONTEXT END---

回答:
1. 商店 5 格从左到右分别是哪些英雄?
2. 用一句话给出购买建议(结合当前羁绊 / 等级 / 血量 / 经济,并以上面 KB 信息为准)。

严格限制: 整个回复不超过 5 行,不要解释推理过程,直接给结论。"""

# ============ RAG 知识库初始化 / RAG knowledge base init ============
# 启动时一次性加载,后续 F9 复用,避免每次都付 ~5s 模型加载时间。
# Loaded once at import; reused on every F9 press to avoid the ~5s model load cost.
# 路径和模型名与 scripts/query_knowledge.py 保持一致。
# Path and model name mirror scripts/query_knowledge.py.
REPO_ROOT = Path(__file__).resolve().parent
CHROMA_DB_PATH = REPO_ROOT / "data" / "chroma_db"
EMBED_MODEL_NAME = "all-MiniLM-L6-v2"
RAG_TOP_K = 10
RAG_COLLECTIONS = ("tft_champions", "tft_traits")
# 用一个语义"中性"的宽泛 query 喂给 SentenceTransformer,只为了拿到 top-K 条目,
# 不指望它精确命中具体英雄。
# Broad, semantically-neutral query — we just want top-K representative entries
# from each collection, not a specific-champion hit.
RAG_BROAD_QUERY = "TFT Set 17 champion trait overview"

print(f"[TFT Advisor] Loading embedding model {EMBED_MODEL_NAME}...")
EMBED_MODEL = SentenceTransformer(EMBED_MODEL_NAME)
print(f"[TFT Advisor] Opening ChromaDB at {CHROMA_DB_PATH}")
CHROMA_CLIENT = chromadb.PersistentClient(path=str(CHROMA_DB_PATH))


def _build_cached_rag_context() -> str:
    """
    启动时一次性查 RAG, 把两个集合各 top-K 拼成一段 context 字符串。
    Build the RAG context once at startup: top-K from each collection,
    concatenated into a single string the prompt can embed verbatim.
    """
    query_embedding = EMBED_MODEL.encode(
        [RAG_BROAD_QUERY], convert_to_numpy=True
    ).tolist()
    sections: list[str] = []
    for col_name in RAG_COLLECTIONS:
        collection = CHROMA_CLIENT.get_collection(name=col_name)
        results = collection.query(
            query_embeddings=query_embedding, n_results=RAG_TOP_K
        )
        docs = results["documents"][0]
        sections.append(
            f"[{col_name} top-{RAG_TOP_K}]\n" + "\n---\n".join(docs)
        )
    return "\n\n".join(sections)


print("[TFT Advisor] Building cached RAG context...")
CACHED_RAG_CONTEXT = _build_cached_rag_context()
print(
    f"[TFT Advisor] RAG context cached ({len(CACHED_RAG_CONTEXT)} chars)"
)
# =========================================


def capture_to_tempfile() -> str:
    """
    全屏截图 → 缩放 → 存临时 JPEG, 返回路径。
    Grab full screen, downscale, save as tmp JPEG, return its path.
    """
    # mss 是 Windows 上最快的截屏库, 直接读显存。
    # mss is the fastest screen grabber on Windows; it reads VRAM directly.
    with mss.mss() as sct:
        # monitors[0] 是所有屏幕拼接, monitors[1] 才是主屏。
        # monitors[0] = virtual all-screens; monitors[1] = primary monitor.
        shot = sct.grab(sct.monitors[1])
        # mss 抓到的原始数据是 BGRA 4 通道 (Windows 显存格式),
        # 需要按 "BGRX" 顺序读、丢掉 alpha, 才能转成 PIL 的 RGB 图。
        # Raw bytes from mss are BGRA (Windows VRAM layout). We tell PIL
        # to read them as "BGRX" (drop alpha) and reinterpret as RGB.
        img = Image.frombytes("RGB", shot.size, shot.bgra, "raw", "BGRX")
        img.thumbnail((MAX_SIDE, MAX_SIDE))
        f = tempfile.NamedTemporaryFile(suffix=".jpg", delete=False)
        img.save(f.name, format="JPEG", quality=82)
        f.close()
        return f.name


# --------- async / await 速成 / async crash course ---------
# `async def` 定义的是"协程函数", 调用它不会立刻执行, 而是返回一个协程对象。
# 真正跑起来要靠 `asyncio.run(...)` 或在另一个 async 函数里 `await`。
# `async def` makes a *coroutine function*. Calling it returns a coroutine
# object; you must drive it with `asyncio.run(...)` or `await` it.
#
# 为什么这里要用 async? 因为 claude-agent-sdk 的 `query` 是"流式响应",
# 它会持续 yield 一段段消息 (像聊天打字), 我们用 `async for` 一段段读。
# Why async here? Because SDK's `query` streams messages incrementally
# (token-by-token style); `async for` is the natural way to consume it.
async def ask_claude(prompt: str) -> str:
    """
    把任意 prompt 丢给 Claude, 流式拼接回复并返回完整字符串。
    Send an arbitrary prompt to Claude, accumulate streamed reply, return full text.
    """
    opts = ClaudeAgentOptions(
        system_prompt=SYSTEM_PROMPT,
        allowed_tools=["Read"],
        model=MODEL,
        # max_turns=3 限制 agent 工具调用最多 3 轮(避免无限思考)
        # max_turns=3 limits agent tool-use iterations (prevent endless reasoning)
        max_turns=3,
        # permission_mode="acceptEdits" 自动允许工具执行(本程序只用 Read,不实际编辑文件)
        # auto-approves tool execution (this program only uses Read, no actual edits)
        permission_mode="acceptEdits",
    )
    parts: list[str] = []
    # `async for` 在每收到一条流式消息时 yield 一次。
    # 这里只关心助手发来的 TextBlock, 把文字一段段拼起来。
    # `async for` yields once per streamed message. We only care about
    # AssistantMessage → TextBlock, concatenated into the final reply.
    async for msg in query(prompt=prompt, options=opts):
        if isinstance(msg, AssistantMessage):
            for block in msg.content:
                if isinstance(block, TextBlock):
                    parts.append(block.text)
    return "\n".join(parts).strip() or "(无回复)"


# =============== 录屏模块 / Recorder module ===============
# 用一个模块级全局字典做"线程间共享状态":
#   active   — 主线程把它置 False, 工作线程看到就退出循环 (协作式停止)
#   thread   — 保存 worker 线程引用, 方便外部检查
#   path/ts  — 录屏文件路径与开始时间, 给 UI 显示用
# Module-level dict as shared state between threads. Setting `active`
# to False from main thread is the cooperative stop signal — the worker
# thread checks the flag each loop iteration and exits cleanly.
# (比起类成员变量, 全局 dict 在小脚本里更轻量直接。)
_rec_state = {"active": False, "thread": None, "path": None, "start_ts": 0.0}


def _record_worker(rec_overlay: "RecordOverlay"):
    """
    录屏后台工作函数: 持续抓帧 → 缩放 → 写入 mp4。
    Recorder worker: capture frames, downscale, write to mp4 until stopped.
    在独立线程里跑, 通过 _rec_state['active'] 接收"停止"信号。
    Runs in its own thread; reads _rec_state['active'] for stop signal.
    """
    os.makedirs(RECORD_DIR, exist_ok=True)
    with mss.mss() as sct:
        mon = sct.monitors[1]
        out_w = int(mon["width"] * RECORD_SCALE)
        out_h = int(mon["height"] * RECORD_SCALE)
        ts = datetime.now().strftime("%Y%m%d_%H%M%S")
        path = os.path.join(RECORD_DIR, f"tft_{ts}.mp4")
        fourcc = cv2.VideoWriter_fourcc(*"mp4v")
        writer = cv2.VideoWriter(path, fourcc, RECORD_FPS, (out_w, out_h))
        if not writer.isOpened():
            # .emit() 把消息从子线程安全发送到主线程(经过 Qt 事件队列)
            # .emit() sends message from worker thread to main thread (via Qt event queue)
            rec_overlay.update_text.emit("❌ 无法创建视频")
            _rec_state["active"] = False
            return
        _rec_state["path"] = path
        frame_dt = 1.0 / RECORD_FPS
        next_t = time.time()
        frames = 0
        # 抓帧主循环: 每轮抓一帧 → 转色彩空间 (BGRA→BGR) → 写入。
        # mss 给的还是 BGRA, OpenCV 视频编码器要 BGR, 所以必须转一下。
        # Capture loop: grab → BGRA→BGR convert → write. mss yields BGRA
        # but OpenCV's writer expects BGR, so the conversion is required.
        while _rec_state["active"]:
            shot = sct.grab(mon)
            frame = cv2.cvtColor(np.array(shot), cv2.COLOR_BGRA2BGR)
            if RECORD_SCALE != 1.0:
                frame = cv2.resize(frame, (out_w, out_h), interpolation=cv2.INTER_AREA)
            writer.write(frame)
            frames += 1
            if frames % RECORD_FPS == 0:  # 每秒刷新一次状态 / refresh once per sec
                el = int(time.time() - _rec_state["start_ts"])
                rec_overlay.update_text.emit(
                    f"🔴 录制中 {el // 60:02d}:{el % 60:02d}  (F8 停止)"
                )
            # 下面是"固定帧率节拍器": 算出离下一帧应该的时刻, 睡到那一刻。
            # 落后了就直接把基准重置为现在, 不去追之前丢掉的帧。
            # Fixed-FPS pacing: sleep until the next frame deadline.
            # If we fell behind, reset baseline instead of catching up.
            next_t += frame_dt
            slp = next_t - time.time()
            if slp > 0:
                time.sleep(slp)
            else:
                next_t = time.time()
        writer.release()
        rec_overlay.update_text.emit(f"💾 已保存 {os.path.basename(path)}")


def start_recording(rec_overlay: "RecordOverlay"):
    """
    启动录屏: 开一个 daemon 子线程跑 _record_worker。
    Start recording by spawning a daemon thread running _record_worker.

    threading.Thread 让"录屏的死循环"不会卡住主程序 (UI/hotkey 仍响应)。
    daemon=True 表示主程序退出时这个线程也会被强制结束, 不会拖住进程。
    threading.Thread runs the capture loop concurrently so UI/hotkeys
    stay responsive. daemon=True lets the process exit cleanly.
    """
    if _rec_state["active"]:
        return
    _rec_state["active"] = True
    _rec_state["start_ts"] = time.time()
    t = threading.Thread(target=_record_worker, args=(rec_overlay,), daemon=True)
    _rec_state["thread"] = t
    t.start()


def stop_recording():
    # 只是把标志位翻成 False, 工作线程下一轮检查时会自己退出。
    # Flip the flag; the worker observes it on its next loop iteration.
    _rec_state["active"] = False
# =========================================


# --------- pyqtSignal 是干嘛的 / What is pyqtSignal ---------
# Qt 规定: 只有"创建 UI 的那个线程"(主线程) 才能直接修改控件。
# 子线程 (录屏 worker、F9 worker) 直接 setText 会随机崩溃。
# 解决办法: 定义一个 Signal, 子线程 emit(...), Qt 会把它"投递"到主线程
# 队列里执行, 安全跨线程更新 UI。
# Qt rule: only the thread that *created* a widget may touch it.
# Worker threads can't call setText directly — it crashes randomly.
# pyqtSignal solves this: workers `emit(...)` and Qt marshals the call
# onto the main thread's event loop for thread-safe UI updates.
class Overlay(QWidget):
    """
    主建议浮窗: 右上角显示 Claude 的回答。
    Main suggestion overlay: shows Claude's reply at top-right of screen.
    """
    # str 表示 emit 时要带一个字符串参数 (要显示的新文本)。
    # The `str` here means emit() takes one string argument (new text).
    update_text = pyqtSignal(str)
    # 无参数 signal: F10 触发时通知 Qt 退出事件循环。
    # No-arg signal: fired on F10 to ask Qt event loop to quit.
    quit_signal = pyqtSignal()

    def __init__(self):
        super().__init__()
        self.setWindowFlags(
            Qt.FramelessWindowHint
            | Qt.WindowStaysOnTopHint
            | Qt.Tool
            | Qt.WindowDoesNotAcceptFocus
        )
        self.setAttribute(Qt.WA_TranslucentBackground)
        self.setAttribute(Qt.WA_ShowWithoutActivating)

        self.label = QLabel(
            f"按 {HOTKEY.upper()} 获取建议 · {QUIT_KEY.upper()} 退出"
        )
        self.label.setWordWrap(True)
        self.label.setFont(QFont("Microsoft YaHei", 11))
        self.label.setStyleSheet(
            "background-color: rgba(0,0,0,210);"
            "color: #f0f0f0;"
            "padding: 12px 14px;"
            "border-radius: 10px;"
            "border: 1px solid rgba(255,255,255,60);"
        )

        layout = QVBoxLayout(self)
        layout.addWidget(self.label)
        layout.setContentsMargins(0, 0, 0, 0)

        self.resize(460, 160)
        screen = QApplication.primaryScreen().geometry()
        self.move(screen.width() - self.width() - 30, 30)

        # 把 signal 接到槽函数 _set 上: emit(text) 时主线程会调 _set(text)。
        # Connect signal → slot. emit(text) makes Qt invoke _set(text) on
        # the main thread, no matter which thread triggered the emit.
        self.update_text.connect(self._set)

    def _set(self, text: str):
        self.label.setText(text)
        self.resize(460, self.label.sizeHint().height() + 8)


class RecordOverlay(QWidget):
    """录屏状态小窗 - 右下角独立显示,不跟主建议框冲突。"""
    update_text = pyqtSignal(str)

    def __init__(self):
        super().__init__()
        self.setWindowFlags(
            Qt.FramelessWindowHint
            | Qt.WindowStaysOnTopHint
            | Qt.Tool
            | Qt.WindowDoesNotAcceptFocus
        )
        self.setAttribute(Qt.WA_TranslucentBackground)
        self.setAttribute(Qt.WA_ShowWithoutActivating)

        self.label = QLabel(
            f"⚪ {RECORD_START_KEY.upper()} 开始录屏"
        )
        self.label.setFont(QFont("Microsoft YaHei", 10))
        self.label.setStyleSheet(
            "background-color: rgba(0,0,0,180);"
            "color: #cccccc;"
            "padding: 8px 14px;"
            "border-radius: 8px;"
            "border: 1px solid rgba(255,255,255,50);"
        )

        layout = QVBoxLayout(self)
        layout.addWidget(self.label)
        layout.setContentsMargins(0, 0, 0, 0)

        self.resize(300, 44)
        screen = QApplication.primaryScreen().geometry()
        self.move(
            screen.width() - self.width() - 30,
            screen.height() - self.height() - 80,
        )

        self.update_text.connect(self._set)

    def _set(self, text: str):
        self.label.setText(text)
        self.resize(300, self.label.sizeHint().height() + 4)


def trigger(overlay: Overlay):
    """
    F9 的工作流 (v3 RAG): 截图 → 单次 Claude 调用(带启动时预缓存的 context)。
    F9 workflow (v3 RAG): screenshot → single Claude call with prebuilt context.
    """
    overlay.update_text.emit("📸 截图中...")
    path = None
    try:
        path = capture_to_tempfile()
        overlay.update_text.emit("🤔 分析中 (走 Pro 订阅额度)...")
        reply = asyncio.run(
            ask_claude(
                USER_TEMPLATE_ADVISE.format(path=path, context=CACHED_RAG_CONTEXT)
            )
        )
        overlay.update_text.emit(reply)
    except Exception as e:
        overlay.update_text.emit(f"❌ 错误: {e}")
    finally:
        if path:
            try:
                os.unlink(path)
            except OSError:
                pass


def hotkey_loop(overlay: Overlay, rec_overlay: RecordOverlay):
    """
    全局快捷键注册中心, 自身在一个后台线程里阻塞等待按键。
    Registers global hotkeys; blocks on keyboard.wait() in a daemon thread.

    F9 的 lambda 每次都"再开一条新线程"去跑 trigger, 这样长任务 (问
    Claude 可能要几秒) 不会阻塞 hotkey 监听本身。
    The F9 lambda spawns a *fresh* thread each press so the long Claude
    call doesn't block subsequent hotkey events.
    """
    keyboard.add_hotkey(
        HOTKEY,
        lambda: threading.Thread(target=trigger, args=(overlay,), daemon=True).start(),
    )
    keyboard.add_hotkey(RECORD_START_KEY, lambda: start_recording(rec_overlay))
    keyboard.add_hotkey(RECORD_STOP_KEY, stop_recording)
    keyboard.add_hotkey(QUIT_KEY, lambda: (stop_recording(), overlay.quit_signal.emit()))
    keyboard.wait()


def main():
    """
    程序入口: 起 Qt App + 两个 Overlay + hotkey 后台线程, 然后阻塞在
    Qt 事件循环上 (app.exec_), 直到 quit_signal 触发 app.quit。
    Entry point: build Qt app + overlays + hotkey thread, then block on
    the Qt event loop until quit_signal fires app.quit.
    """
    app = QApplication(sys.argv)
    overlay = Overlay()
    rec_overlay = RecordOverlay()
    overlay.quit_signal.connect(app.quit)
    overlay.show()
    rec_overlay.show()
    threading.Thread(target=hotkey_loop, args=(overlay, rec_overlay), daemon=True).start()
    print(
        f"[TFT Advisor] 就绪。"
        f"{HOTKEY.upper()} 建议 | "
        f"{RECORD_START_KEY.upper()} 开录 | "
        f"{RECORD_STOP_KEY.upper()} 停录 | "
        f"{QUIT_KEY.upper()} 退出。录屏存于 {RECORD_DIR}"
    )
    sys.exit(app.exec_())


if __name__ == "__main__":
    main()
