from ultralytics import YOLO
import cv2
import numpy as np
import mss
import pyautogui
import time

# ================= 配置区域 =================
model_path = r"C:\Users\chenz\runs\detect\train4\weights\best.pt"
# 商店区域 (请确保和你之前测试的一样)
SHOP_REGION = {"top": 1220, "left": 640, "width": 1330, "height": 220}

# ⚡ 购买冷却时间 (秒)
# 防止 AI 对着同一个英雄疯狂点击，每次买完休息 0.5 秒
BUY_COOLDOWN = 0.5 
last_buy_time = 0
# ===========================================

model = YOLO(model_path)
print("----- ⚡ 自动购买模式已启动 (按 'q' 退出) -----")

# 🔴 这是一个保险：把鼠标移到屏幕左上角(0,0)可以强制终止程序
pyautogui.FAILSAFE = True 

with mss.mss() as sct:
    while True:
        # 1. 抓图
        img = np.array(sct.grab(SHOP_REGION))
        img = cv2.cvtColor(img, cv2.COLOR_BGRA2BGR)

        # 2. 识别
        results = model(img, conf=0.5, verbose=False)

        # 3. 决策
        for box in results[0].boxes:
            # 获取名字 (比如 3 代表 Lulu)
            cls_id = int(box.cls[0]) 
            name = model.names[cls_id]

            # --- 🎯 可以在这里指定只买特定的英雄 ---
            # if name != "Lulu": continue  <-- 如果只想买露露，把这行注释去掉

            # 计算点击坐标
            x1, y1, x2, y2 = box.xyxy[0].cpu().numpy()
            cx = int((x1 + x2) / 2)
            cy = int((y1 + y2) / 2)
            
            # 转换为屏幕绝对坐标
            global_x = SHOP_REGION["left"] + cx
            global_y = SHOP_REGION["top"] + cy

            # --- ⚡ 核心购买动作 ---
            current_time = time.time()
            if current_time - last_buy_time > BUY_COOLDOWN:
                print(f"💰 发现 {name}! 正在购买... 坐标: {global_x},{global_y}")
                
                # 1. 移动鼠标 (0.1秒移过去，模拟人类速度，太快会被检测)
                pyautogui.moveTo(global_x, global_y, duration=0.1)
                # 2. 点击
                pyautogui.click()
                
                # 3. (可选) 买完把鼠标移开，防止遮挡
                pyautogui.moveRel(0, -200) 
                
                last_buy_time = current_time
                
                # 画个红圈标记一下(给自己看的)
                cv2.circle(img, (cx, cy), 10, (0, 0, 255), 2)

        # 显示调试窗口 (还是会弹窗，让你知道它看到了什么)
        cv2.imshow("Auto-Buy Running...", img)
        if cv2.waitKey(1) & 0xFF == ord('q'):
            break

cv2.destroyAllWindows()