import cv2
import numpy as np
import mss
import time
import os
import uuid

# 你的 2K 分辨率配置
SHOP_REGION = {"top": 1220, "left": 640, "width": 1330, "height": 220}
SAVE_PATH = "tft_dataset"

# 创建文件夹
if not os.path.exists(SAVE_PATH):
    os.makedirs(SAVE_PATH)

def capture_shop():
    with mss.mss() as sct:
        screenshot = sct.grab(SHOP_REGION)
        img = np.array(screenshot)
        img = cv2.cvtColor(img, cv2.COLOR_BGRA2BGR)
        return img

print(f"----- 数据采集器启动 -----")
print(f"按 's' 键 -> 保存当前截图")
print(f"按 'q' 键 -> 退出")
print(f"图片将保存在: {SAVE_PATH} 文件夹下")

while True:
    frame = capture_shop()
    
    # 显示实时画面
    cv2.imshow("Data Collector (Press 's' to save)", frame)
    
    key = cv2.waitKey(1) & 0xFF
    
    if key == ord('s'):
        # 生成唯一文件名，防止覆盖
        filename = f"{SAVE_PATH}/{uuid.uuid4()}.jpg"
        cv2.imwrite(filename, frame)
        print(f"已保存: {filename}")
        time.sleep(0.2) # 防止按一下存了好几张
        
    if key == ord('q'):
        break

cv2.destroyAllWindows()