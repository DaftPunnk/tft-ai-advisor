"""
TFT 实时建议 MVP (Pro 订阅版):
F9 截屏获取建议 | F7 开始录屏 | F8 停止录屏 | F10 退出

前置要求:
    1. 已安装 Claude Code CLI 并登录 Pro 账号 (你现在正在用,已就绪)
    2. pip install claude-agent-sdk mss pillow PyQt5 keyboard opencv-python numpy

运行:
    python tft_advisor.py
"""
import asyncio
import os
import sys
import tempfile
import threading
import time
from datetime import datetime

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
MAX_SIDE = 1024                    # 截图长边上限,越小越快
MODEL = "claude-haiku-4-5-20251001"  # 最快。也可 claude-sonnet-4-6 / claude-opus-4-7

RECORD_FPS = 15                    # 录屏帧率 (15 平衡流畅度和文件大小)
RECORD_SCALE = 0.5                 # 录屏分辨率缩放 (0.5 = 1280x720 from 2560x1440)
RECORD_DIR = r"D:\TFT_AI\recordings"

SYSTEM_PROMPT = "你是 TFT (云顶之弈) 大师级玩家,始终用简洁中文回答,不讲废话。"

USER_TEMPLATE = """用 Read 工具读取这张 TFT 游戏截图: {path}

读完后回答:
1. 商店 5 格从左到右分别是哪些英雄?
2. 用一句话给出购买建议(结合当前羁绊 / 等级 / 血量 / 经济)。

严格限制: 整个回复不超过 5 行,不要解释推理过程,直接给结论。"""
# =========================================


def capture_to_tempfile() -> str:
    """全屏截图 → 缩放 → 存临时 JPEG,返回路径。"""
    with mss.mss() as sct:
        shot = sct.grab(sct.monitors[1])  # 主屏
        img = Image.frombytes("RGB", shot.size, shot.bgra, "raw", "BGRX")
        img.thumbnail((MAX_SIDE, MAX_SIDE))
        f = tempfile.NamedTemporaryFile(suffix=".jpg", delete=False)
        img.save(f.name, format="JPEG", quality=82)
        f.close()
        return f.name


async def ask_claude(img_path: str) -> str:
    opts = ClaudeAgentOptions(
        system_prompt=SYSTEM_PROMPT,
        allowed_tools=["Read"],
        model=MODEL,
        max_turns=3,
        permission_mode="acceptEdits",  # 自动允许 Read
    )
    parts: list[str] = []
    async for msg in query(prompt=USER_TEMPLATE.format(path=img_path), options=opts):
        if isinstance(msg, AssistantMessage):
            for block in msg.content:
                if isinstance(block, TextBlock):
                    parts.append(block.text)
    return "\n".join(parts).strip() or "(无回复)"


# =============== 录屏模块 ===============
_rec_state = {"active": False, "thread": None, "path": None, "start_ts": 0.0}


def _record_worker(rec_overlay: "RecordOverlay"):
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
            rec_overlay.update_text.emit("❌ 无法创建视频")
            _rec_state["active"] = False
            return
        _rec_state["path"] = path
        frame_dt = 1.0 / RECORD_FPS
        next_t = time.time()
        frames = 0
        while _rec_state["active"]:
            shot = sct.grab(mon)
            frame = cv2.cvtColor(np.array(shot), cv2.COLOR_BGRA2BGR)
            if RECORD_SCALE != 1.0:
                frame = cv2.resize(frame, (out_w, out_h), interpolation=cv2.INTER_AREA)
            writer.write(frame)
            frames += 1
            if frames % RECORD_FPS == 0:  # 每秒刷新一次状态
                el = int(time.time() - _rec_state["start_ts"])
                rec_overlay.update_text.emit(
                    f"🔴 录制中 {el // 60:02d}:{el % 60:02d}  (F8 停止)"
                )
            next_t += frame_dt
            slp = next_t - time.time()
            if slp > 0:
                time.sleep(slp)
            else:
                next_t = time.time()  # 掉帧时重置,避免追帧
        writer.release()
        rec_overlay.update_text.emit(f"💾 已保存 {os.path.basename(path)}")


def start_recording(rec_overlay: "RecordOverlay"):
    if _rec_state["active"]:
        return
    _rec_state["active"] = True
    _rec_state["start_ts"] = time.time()
    t = threading.Thread(target=_record_worker, args=(rec_overlay,), daemon=True)
    _rec_state["thread"] = t
    t.start()


def stop_recording():
    _rec_state["active"] = False
# =========================================


class Overlay(QWidget):
    update_text = pyqtSignal(str)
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
    overlay.update_text.emit("📸 截图中...")
    path = None
    try:
        path = capture_to_tempfile()
        overlay.update_text.emit("🤔 分析中 (走 Pro 订阅额度)...")
        reply = asyncio.run(ask_claude(path))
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
    keyboard.add_hotkey(
        HOTKEY,
        lambda: threading.Thread(target=trigger, args=(overlay,), daemon=True).start(),
    )
    keyboard.add_hotkey(RECORD_START_KEY, lambda: start_recording(rec_overlay))
    keyboard.add_hotkey(RECORD_STOP_KEY, stop_recording)
    keyboard.add_hotkey(QUIT_KEY, lambda: (stop_recording(), overlay.quit_signal.emit()))
    keyboard.wait()


def main():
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
