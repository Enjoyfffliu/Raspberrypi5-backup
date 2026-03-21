import cv2
import threading
import time
import sys
import serial  
from ultralytics import YOLO

SERIAL_PORT = '/dev/ttyUSB1'  
BAUDRATE = 115200

# 1. 升级版：加入断线检测、防止输出幽灵旧帧的相机类
class ThreadedCamera:
    def __init__(self, src=0):
        self.cap = cv2.VideoCapture(src)
        self.running = True
        self.fresh_frame = False
        self.lock = threading.Lock()
        self.ret = False
        self.frame = None

        if not self.cap.isOpened():
            print(f"⚠️ 警告：无法打开摄像头 video{src}！")
            self.running = False # 标记为未运行，不启动线程
            return

        self.cap.set(cv2.CAP_PROP_FOURCC, cv2.VideoWriter_fourcc(*'MJPG'))
        # 降分辨率，保 USB 带宽和供电，防止掉线
        self.cap.set(cv2.CAP_PROP_FRAME_WIDTH, 640)
        self.cap.set(cv2.CAP_PROP_FRAME_HEIGHT, 480)
        self.cap.set(cv2.CAP_PROP_BUFFERSIZE, 1)
        self.cap.set(cv2.CAP_PROP_FPS, 30)

        self.ret, self.frame = self.cap.read()
        
        self.thread = threading.Thread(target=self.update, args=())
        self.thread.daemon = True
        self.thread.start()

    def update(self):
        while self.running:
            grabbed = self.cap.grab()
            if not grabbed:
                # 抓取失败，大概率掉线了
                with self.lock:
                    self.ret = False
                time.sleep(0.1)
                continue

            ret, frame = self.cap.retrieve()
            with self.lock:
                self.ret = ret
                self.frame = frame
                self.fresh_frame = True

    def read(self):
        with self.lock:
            if not self.fresh_frame or not self.running:
                return False, None
            
            self.fresh_frame = False
            return self.ret, self.frame

    def release(self):
        self.running = False
        if hasattr(self, 'thread') and self.thread.is_alive():
            self.thread.join()
        self.cap.release()

# 2. 新增：自动寻找活着的摄像头的函数
def find_active_camera():
    """遍历常见的 video 节点，寻找能正常出图的摄像头"""
    for i in [0, 2, 4, 1, 3, 5, 6]: 
        cap = cv2.VideoCapture(i)
        if cap.isOpened():
            ret, _ = cap.read()
            cap.release()
            if ret:
                return i
    return -1

# =======================================================
# 主程序开始
# =======================================================

# 初始化串口
ser = None
try:
    ser = serial.Serial(SERIAL_PORT, BAUDRATE, timeout=1)
    print(f"✅ 成功连接 STM32 串口: {SERIAL_PORT}")
except Exception as e:
    print(f"❌ 串口连接异常，检查连线或权限: {e}")

print("加载 NCNN 模型中...")
model = YOLO("/home/raspberrypi/vision/Abest_ncnn_model320", task='detect')

# 第一次启动摄像头
cam_src = find_active_camera()
if cam_src != -1:
    cam = ThreadedCamera(src=cam_src)
    print(f"✅ 摄像头开启成功！当前节点: video{cam_src}")
else:
    print("⚠️ 警告：启动时未找到摄像头，将进入自动重连模式...")
    cam = ThreadedCamera(src=-1) # 创建一个空壳

print("正在 XFCE 桌面弹出画面... (按 'q' 退出)")

try:
    while True:
        t0 = time.time()
        ret, frame = cam.read()
        
        # 3. 核心：断线重连机制
        if not ret or frame is None:
            print("⚠️ 摄像头画面丢失或未找到！尝试重新连接...")
            cam.release()       # 释放旧的连接
            time.sleep(1.0)     # 等待树莓派底层 USB 重新枚举
            
            new_src = find_active_camera() 
            if new_src != -1:
                print(f"✅ 在 /dev/video{new_src} 重新找到摄像头，恢复自瞄！")
                cam = ThreadedCamera(src=new_src) 
            else:
                print("❌ 暂未找到可用摄像头，0.5秒后继续尝试...")
                time.sleep(0.5)
            continue # 跳过下面的 YOLO 推理，重新开始读取画面
            
        # 画面正常，缩小尺寸送入 YOLO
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