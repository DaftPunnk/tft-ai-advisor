import cv2
import numpy as np
import mss
import time
from ultralytics import YOLO
import tft_data  

# ================= ⚙️ 核心配置區域 =================
MODEL_PATH = r"C:\Users\chenz\runs\detect\train4\weights\best.pt"
SHOP_REGION = {"top": 1220, "left": 640, "width": 1330, "height": 220}

# 所有的任務清單（格式：英雄名: 顯示文字）
ALL_MISSIONS = {
    "Poppy":  "Poppy: Yordle/Demacia + 2 Items",
    "Kennen": "Kennen: 8 Unique Star Levels",
    "Fizz":   "Fizz: Lv7 + 5 Unique Yordle/Bilge",
    "Kobuko": "Kobuko: Lv7 + 6 Unique Star Levels",
    "Veigar": "Veigar: Lv7 + Unit with 2 Deathcaps",
    "Ziggs":  "Ziggs: Lv9 + Yordle/Zaun with 3 Items"
}

# 建立一個集合，用來存放「已經在商店看過」的英雄
unlocked_heroes = set()

WANTED_HEROES = ["Fizz", "Kennen", "Kobuko", "Lulu", "Poppy", "Rumble", "Teemo", "Tristana", "Veigar", "Ziggs"]
# ===================================================

try:
    model = YOLO(MODEL_PATH)
    print(f"✅ 模型加載成功")
except Exception as e:
    print(f"❌ 錯誤: {e}")
    exit()

with mss.mss() as sct:
    while True:
        screenshot = sct.grab(SHOP_REGION)
        img = np.array(screenshot)
        img = cv2.cvtColor(img, cv2.COLOR_BGRA2BGR)

        results = model(img, conf=0.5, verbose=False)

        # 本輪識別到的英雄
        current_frame_heroes = []

        for box in results[0].boxes:
            cls_id = int(box.cls[0])
            name = model.names[cls_id]
            x1, y1, x2, y2 = box.xyxy[0].cpu().numpy()
            
            # 只要在商店看到該英雄，就加入已解鎖集合
            if name in ALL_MISSIONS:
                unlocked_heroes.add(name)

            if name in WANTED_HEROES:
                cv2.rectangle(img, (int(x1), int(y1)), (int(x2), int(y2)), (0, 255, 0), 3)
                cv2.putText(img, name, (int(x1), int(y1) - 10), cv2.FONT_HERSHEY_SIMPLEX, 0.7, (0, 255, 0), 2)
            else:
                cv2.rectangle(img, (int(x1), int(y1)), (int(x2), int(y2)), (100, 100, 100), 1)

        # --- 動態繪製任務面板 ---
        # 篩選出「還沒被解鎖」的任務
        remaining_missions = [text for name, text in ALL_MISSIONS.items() if name not in unlocked_heroes]

        if remaining_missions:
            # 根據剩餘任務數量動態調整背景板高度
            panel_h = 30 + (len(remaining_missions) * 22)
            overlay = img.copy()
            cv2.rectangle(overlay, (5, 5), (420, panel_h), (0, 0, 0), -1)
            cv2.addWeighted(overlay, 0.6, img, 0.4, 0, img)

            cv2.putText(img, "--- S16 UNLOCK MISSIONS ---", (15, 25), cv2.FONT_HERSHEY_SIMPLEX, 0.45, (0, 255, 255), 1)
            
            y_offset = 50
            for line in remaining_missions:
                cv2.putText(img, line, (15, y_offset), cv2.FONT_HERSHEY_SIMPLEX, 0.45, (255, 255, 255), 1)
                y_offset += 22
        else:
            # 如果全解鎖了，顯示一個厲害的提示
            cv2.putText(img, "ALL YORDLES UNLOCKED! 🚀", (15, 25), cv2.FONT_HERSHEY_SIMPLEX, 0.6, (0, 255, 0), 2)

        cv2.imshow("TFT S16 Dynamic Radar", img)

        if cv2.waitKey(1) & 0xFF == ord('q'):
            break
        
        # 額外小功能：按下 'r' 鍵可以重置解鎖狀態（下一局遊戲開始時用）
        if cv2.waitKey(1) & 0xFF == ord('r'):
            unlocked_heroes.clear()
            print("🔄 已重置解鎖清單")

cv2.destroyAllWindows()