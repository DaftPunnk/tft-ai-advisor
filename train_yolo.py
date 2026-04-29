from ultralytics import YOLO

# =========================================================
# ⬇️ 第一步：粘贴你刚才从 Roboflow 复制的代码在下面 ⬇️
# =========================================================

# (在这里粘贴！代码应该长得像这样：)
# from roboflow import Roboflow
# rf = Roboflow(api_key="你的私钥")
# project = rf.workspace("...").project("...")
# version = project.version(2)
# dataset = version.download("yolov8")

# =========================================================
# ⬆️ 粘贴结束 ⬆️
# =========================================================





import os
from dotenv import load_dotenv
from roboflow import Roboflow

load_dotenv()
rf = Roboflow(api_key=os.environ.get("ROBOFLOW_API_KEY"))
project = rf.workspace("football-u7pcm").project("tft-shop-s16")
version = project.version(4)
dataset = version.download("yolov8")
                
                
                

# 第二步：加载模型
print("----- 🚀 正在加载 YOLOv8 Nano 模型... -----")
model = YOLO('yolov8n.pt')  # 会自动下载这个 6MB 的小模型

# 第三步：开始训练
print("----- ⚔️ 开始训练约德尔人识别器... -----")
# 这里的 dataset.location 会自动指向刚才下载好的数据文件夹
results = model.train(
    data=f"{dataset.location}/data.yaml", 
    epochs=50,      # 训练 50 轮
    imgsz=640,      # 图片大小
    plots=True      # 画出训练结果图
)

print(f"----- ✅ 训练完成！ -----")
print(f"你的模型保存在: {results.save_dir}/weights/best.pt")