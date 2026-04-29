import sys
import cv2
import numpy as np
import mss
from PyQt5.QtWidgets import QApplication, QMainWindow
from PyQt5.QtGui import QPainter, QPen, QColor, QFont
from PyQt5.QtCore import Qt, QTimer
from ultralytics import YOLO
import tft_data

# ================= 配置区域 =================
MODEL_PATH = r"C:\Users\chenz\runs\detect\train4\weights\best.pt" #
SHOP_REGION = {"top": 1220, "left": 640, "width": 1330, "height": 220}
WANTED_HEROES = ["Fizz", "Kennen", "Kobuko", "Lulu", "Poppy", "Rumble", "Teemo", "Tristana", "Veigar", "Ziggs"] #
# ===========================================

class TFTOverlay(QMainWindow):
    def __init__(self):
        super().__init__()
        # 设置窗口属性：置顶、无边框、背景透明
        self.setWindowFlags(Qt.FramelessWindowHint | Qt.WindowStaysOnTopHint | Qt.WindowTransparentForInput)
        self.setAttribute(Qt.WA_TranslucentBackground)
        self.setGeometry(0, 0, 2560, 1440) # 设置为你的屏幕分辨率

        self.model = YOLO(MODEL_PATH)
        self.sct = mss.mss()
        self.detections = []
        self.unlocked_heroes = set()

        # 定时器：每 100ms 刷新一次识别 (10 FPS)
        self.timer = QTimer()
        self.timer.timeout.connect(self.update_logic)
        self.timer.start(100)

    def update_logic(self):
        # 1. 截图与识别
        screenshot = self.sct.grab(SHOP_REGION)
        img = np.array(screenshot)
        img = cv2.cvtColor(img, cv2.COLOR_BGRA2BGR)
        results = self.model(img, conf=0.5, verbose=False)

        self.detections = []
        for box in results[0].boxes:
            cls_id = int(box.cls[0])
            name = self.model.names[cls_id]
            if name in WANTED_HEROES:
                x1, y1, x2, y2 = box.xyxy[0].cpu().numpy()
                self.detections.append({
                    "name": name,
                    "rect": (int(x1) + SHOP_REGION["left"], int(y1) + SHOP_REGION["top"], 
                             int(x2-x1), int(y2-y1))
                })
                # 自动记录已解锁英雄
                if name in ["Poppy", "Kennen", "Fizz", "Kobuko", "Veigar", "Ziggs"]:
                    self.unlocked_heroes.add(name)
        
        self.update() # 触发重绘

    def paintEvent(self, event):
        painter = QPainter(self)
        painter.setRenderHint(QPainter.Antialiasing)

        # 1. 画左上角任务面板
        painter.setBrush(QColor(0, 0, 0, 150))
        painter.setPen(Qt.NoPen)
        
        # 筛选未解锁任务
        all_missions = {
            "Poppy": "Poppy: 2 Items",
            "Kennen": "Kennen: 8 Stars",
            "Fizz": "Fizz: Lv7 + 5 Unique",
            "Kobuko": "Kobuko: Lv7 + 6 Stars",
            "Veigar": "Veigar: Lv7 + 2 Deathcaps",
            "Ziggs": "Ziggs: Lv9 + 3 Items"
        }
        remaining = [v for k, v in all_missions.items() if k not in self.unlocked_heroes]
        
        if remaining:
            painter.drawRect(10, 10, 350, 30 + len(remaining)*25)
            painter.setPen(QColor(0, 255, 255))
            painter.setFont(QFont('Arial', 10, QFont.Bold))
            painter.drawText(20, 35, "--- S16 MISSIONS ---")
            
            painter.setPen(Qt.white)
            painter.setFont(QFont('Arial', 9))
            for i, text in enumerate(remaining):
                painter.drawText(20, 65 + i*25, text)

        # 2. 在游戏卡牌上画绿框
        for det in self.detections:
            x, y, w, h = det["rect"]
            painter.setPen(QPen(QColor(0, 255, 0), 3))
            painter.setBrush(Qt.NoBrush)
            painter.drawRect(x, y, w, h)
            
            painter.setPen(QColor(0, 255, 0))
            painter.setFont(QFont('Arial', 12, QFont.Bold))
            painter.drawText(x, y - 10, det["name"])

if __name__ == '__main__':
    app = QApplication(sys.argv)
    overlay = TFTOverlay()
    overlay.show()
    sys.exit(app.exec_())