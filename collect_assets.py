import mss
import cv2
import numpy as np
import time
import os

# ================= ⚙️ 配置 =================
# 商店区域（2560x1440）
SHOP_REGION = {"top": 1220, "left": 640, "width": 1330, "height": 220}

# S17 原始图片存放目录（未标注，用于训练第一版识别器）
SAVE_DIR = "TFT-Shop-S17-1/images/train"
os.makedirs(SAVE_DIR, exist_ok=True)

# 触发截图的快捷键
TRIGGER_KEY = ord(' ')   # Space
QUIT_KEY    = ord('q')
# ===========================================

print("=" * 50)
print("  TFT S17 手动采集模式")
print(f"  保存目录: {SAVE_DIR}")
print(f"  [Space] 截图当前商店")
print(f"  [Q]     退出")
print("=" * 50)

# 建一个最小化的预览窗口来接收键盘事件
cv2.namedWindow("TFT S17 采集 (Space=截图  Q=退出)", cv2.WINDOW_NORMAL)
cv2.resizeWindow("TFT S17 采集 (Space=截图  Q=退出)", 665, 110)

saved_count = 0

with mss.mss() as sct:
    while True:
        # 持续抓取商店画面用于预览
        raw = sct.grab(SHOP_REGION)
        frame = cv2.cvtColor(np.array(raw), cv2.COLOR_BGRA2BGR)

        # 在预览窗口叠加提示
        preview = frame.copy()
        cv2.putText(preview, f"已保存: {saved_count} 张   [Space] 截图  [Q] 退出",
                    (10, 25), cv2.FONT_HERSHEY_SIMPLEX, 0.7, (0, 255, 0), 2)
        cv2.imshow("TFT S17 采集 (Space=截图  Q=退出)", preview)

        key = cv2.waitKey(50) & 0xFF   # 50ms 轮询，不卡主线程

        if key == TRIGGER_KEY:
            ts = time.time_ns()
            fname = f"shop_{ts}.jpg"
            filepath = f"{SAVE_DIR}/{fname}"
            cv2.imwrite(filepath, frame)
            saved_count += 1
            print(f"Saved: {fname}  (Total: {saved_count})")

        elif key == QUIT_KEY:
            break

cv2.destroyAllWindows()
print(f"\n采集完成，共保存 {saved_count} 张商店截图。")
print(f"下一步：用 Roboflow 或 LabelImg 对 {SAVE_DIR} 里的图片进行标注。")
