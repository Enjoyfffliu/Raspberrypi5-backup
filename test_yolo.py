from ultralytics import YOLO
import cv2  # 引入 OpenCV 库

yolo = YOLO("yolov8n.pt")
# 跑模型，但先不急着弹窗
results = yolo("https://ultralytics.com/images/bus.jpg")

# 提取画好框的图片数据
annotated_frame = results[0].plot()

# 手动用 OpenCV 弹窗显示
cv2.imshow("YOLOv8 Result", annotated_frame)

# 核心代码：让程序卡在这里无限等待，直到你按下键盘上的任意键才退出
cv2.waitKey(0) 
cv2.destroyAllWindows()