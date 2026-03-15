import cv2
import threading
import time
import sys
import serial  
from ultralytics import YOLO

SERIAL_PORT = '/dev/ttyUSB0'  
BAUDRATE = 115200

# 硬件压缩与多线程读取，榨干树莓派性能
class ThreadedCamera:
    def __init__(self, src=0):
        self.cap = cv2.VideoCapture(src)
        if not self.cap.isOpened():
            print(f"\n❌ 致命错误：无法打开摄像头 video{src}！")
            sys.exit()

        self.cap.set(cv2.CAP_PROP_FOURCC, cv2.VideoWriter_fourcc(*'MJPG'))
        self.cap.set(cv2.CAP_PROP_FRAME_WIDTH, 1280)
        self.cap.set(cv2.CAP_PROP_FRAME_HEIGHT, 720)
        self.cap.set(cv2.CAP_PROP_BUFFERSIZE, 1)
        self.cap.set(cv2.CAP_PROP_FPS, 30)

        self.ret, self.frame = self.cap.read()
        self.running = True
        self.thread = threading.Thread(target=self.update, args=())
        self.thread.daemon = True
        self.thread.start()

    def update(self):
        while self.running:
            self.cap.grab()
            self.ret, self.frame = self.cap.retrieve()

    def read(self):
        return self.ret, self.frame

    def release(self):
        self.running = False
        self.thread.join()
        self.cap.release()

# 初始化串口
ser = None
try:
    ser = serial.Serial(SERIAL_PORT, BAUDRATE, timeout=1)
    print(f"✅ 成功连接 STM32 串口: {SERIAL_PORT}")
except Exception as e:
    print(f"❌ 串口连接异常，检查连线或权限: {e}")

print("加载 NCNN 模型中...")
model = YOLO("/home/raspberrypi/vision/Abest_ncnn_model320", task='detect')
cam = ThreadedCamera(src=0) 
print("摄像头开启成功！正在 XFCE 桌面弹出画面... (按 'q' 退出)")

try:
    while True:
        t0 = time.time()
        ret, frame = cam.read()
        if not ret or frame is None:
            continue
            
        frame = cv2.resize(frame, (640, 360))
        results = model(frame, stream=True, verbose=False, imgsz=320)
        
        for r in results:
            annotated_frame = frame.copy()
            cx, cy = -1, -1 
            best_box = None
            max_conf = 0.0
            
            # 严苛过滤逻辑
            for box in r.boxes:
                conf = float(box.conf[0])
                if conf < 0.08:
                    continue
                if conf > max_conf:
                    max_conf = conf
                    best_box = box

            h, w = annotated_frame.shape[:2]
            frame_center_x = w // 2
            frame_center_y = h // 2
            
            # 画准星
            cv2.line(annotated_frame, (frame_center_x - 20, frame_center_y), (frame_center_x + 20, frame_center_y), (0, 255, 0), 2)
            cv2.line(annotated_frame, (frame_center_x, frame_center_y - 20), (frame_center_x, frame_center_y + 20), (0, 255, 0), 2)
            
            if best_box is not None:
                x1, y1, x2, y2 = map(int, best_box.xyxy[0])
                cx = (x1 + x2) // 2
                cy = (y1 + y2) // 2
                
                cv2.rectangle(annotated_frame, (x1, y1), (x2, y2), (0, 0, 255), 2)
                cv2.circle(annotated_frame, (cx, cy), 5, (0, 0, 255), -1)
                
                error_x = cx - frame_center_x
                error_y = cy - frame_center_y
                print(f"🎯 锁定目标! Error X: {error_x} | Error Y: {error_y}", flush=True)
                
                if ser and ser.is_open:
                    try:
                        # 发送自瞄偏航数据
                        msg = f"X:{error_x},Y:{error_y}\n"
                        ser.write(msg.encode('utf-8'))
                    except Exception as e:
                        pass 
                        
                cv2.line(annotated_frame, (frame_center_x, frame_center_y), (cx, cy), (0, 255, 255), 2)
                ui_text = f"Lock: Cls[{int(best_box.cls[0])}] Conf:{max_conf:.2f} ErrX:{error_x} ErrY:{error_y}"
                cv2.putText(annotated_frame, ui_text, (x1, y1 - 10), cv2.FONT_HERSHEY_SIMPLEX, 0.6, (0, 255, 255), 2)

            else:
                cv2.putText(annotated_frame, "NO TARGET", (w//2 - 50, h//2 - 30), cv2.FONT_HERSHEY_SIMPLEX, 0.7, (0, 0, 255), 2)
            
            t1 = time.time()
            process_time = t1 - t0
            fps = 1.0 / process_time if process_time > 0 else 0.0
            cv2.putText(annotated_frame, f"FPS: {fps:.1f}", (10, 30), cv2.FONT_HERSHEY_SIMPLEX, 0.7, (0, 255, 0), 2)
            
            cv2.imshow("Fast NCNN Tracking", annotated_frame)

        if cv2.waitKey(1) & 0xFF == ord('q'):
            break

except KeyboardInterrupt:
    pass
finally:
    print("\n关闭摄像头与串口...")
    cam.release()
    cv2.destroyAllWindows()
    if ser and ser.is_open:
        ser.close()
