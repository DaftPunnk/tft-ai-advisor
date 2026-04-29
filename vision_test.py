import cv2
import numpy as np
import mss
import time

# 这是一个针对 2560x1440 分辨率的估算区域
# 如果你的屏幕分辨率不同，这两个数字需要调整
# 商店通常在屏幕下方
SHOP_REGION = {"top": 1220, "left": 640, "width": 1330, "height": 220}

def capture_shop():
    with mss.mss() as sct:
        # 1. 截取屏幕特定区域
        screenshot = sct.grab(SHOP_REGION)
        
        # 2. 转换成 OpenCV 格式 (numpy 数组)
        img = np.array(screenshot)
        
        # 3. 转成 RGB (mss 默认是 BGRA)
        img = cv2.cvtColor(img, cv2.COLOR_BGRA2BGR)
        
        return img

print("3秒后开始截图，请切换到游戏画面...")
time.sleep(3)

while True:
    # 获取图像
    frame = capture_shop()
    
    # 在屏幕上显示出来给我们看看
    cv2.imshow("AI Vision - Shop Area", frame)
    
    # 按 'q' 键退出
    if cv2.waitKey(1) & 0xFF == ord('q'):
        break

cv2.destroyAllWindows()