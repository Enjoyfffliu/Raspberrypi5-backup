import pygame
import serial
import time
import sys

# === 配置区 ===
SERIAL_PORT = '/dev/ttyUSB0'  
BAUDRATE = 115200

# 1. 初始化串口
try:
    ser = serial.Serial(SERIAL_PORT, BAUDRATE, timeout=1)
    print("✅ 串口已成功打开！")
except Exception as e:
    print(f"❌ 串口打开失败: {e}")
    sys.exit()

# 2. 初始化手柄
pygame.init()
pygame.joystick.init()

if pygame.joystick.get_count() == 0:
    print("❌ 找不到手柄！")
    sys.exit()

joy = pygame.joystick.Joystick(0)
joy.init()
print(f"🎮 识别到手柄: {joy.get_name()}")

def apply_deadzone(val, deadzone=0.1):
    if abs(val) < deadzone:
        return 0.0
    return val

try:
    while True:
        pygame.event.pump()
        
        # --- 摇杆数据 (根据扫描结果: 0,1,3,4) ---
        lx = int(apply_deadzone(joy.get_axis(0)) * 1000)
        ly = int(apply_deadzone(joy.get_axis(1)) * -1000) # 推前为正
        
        # 轴 3 是右摇杆 X，轴 4 是右摇杆 Y
        rx = int(apply_deadzone(joy.get_axis(3)) * 1000)
        ry = int(apply_deadzone(joy.get_axis(4)) * -1000)
        
        # --- 按键数据 (保持不变) ---
        l1 = joy.get_button(4) 
        r1 = joy.get_button(5) 
        
        # --- R2数据 (根据你确认的“最后一个”，索引为 5) ---
        # 初始 -1.0 代表没按，1.0 代表按到底
        r2_raw = joy.get_axis(5)
        r2 = int(((r2_raw + 1.0) / 2.0) * 1000)
        
        # --- 组装协议并发送 ---
        msg = f"<LX:{lx},LY:{ly},RX:{rx},RY:{ry},L1:{l1},R1:{r1},R2:{r2}>\n"
        ser.write(msg.encode('utf-8'))
        
        sys.stdout.write(f"\r发送 -> {msg.strip()}      ")
        sys.stdout.flush()
        
        time.sleep(0.05) 

except KeyboardInterrupt:
    print("\n🛑 已停止")
finally:
    ser.close()
    pygame.quit()