import pygame
import serial
import time
import sys

# === 配置区 ===
SERIAL_PORT = '/dev/ttyUSB0'  # 换新系统后记得确认是 USB0 还是 USB1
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
    print("❌ 找不到手柄！请动一下摇杆或者重新配对蓝牙。")
    sys.exit()

joy = pygame.joystick.Joystick(0)
joy.init()
print(f"🎮 成功识别手柄: {joy.get_name()}")
print("🚀 控制中... 按 Ctrl+C 退出")

# 死区过滤，防止摇杆不归中导致小车乱抖
def apply_deadzone(val, deadzone=0.1):
    if abs(val) < deadzone:
        return 0.0
    return val

try:
    while True:
        pygame.event.pump()
        
        # --- 获取摇杆数据 (放大 1000 倍) ---
        # 注意：Xbox手柄在Linux下，轴映射通常是 左X(0), 左Y(1), 右X(2或3), 右Y(3或4)
        # 如果新系统里右摇杆错乱，调整这几个数字即可
        lx = int(apply_deadzone(joy.get_axis(0)) * 1000)
        ly = int(apply_deadzone(joy.get_axis(1)) * -1000) # Y轴翻转，推前为正
        rx = int(apply_deadzone(joy.get_axis(2)) * 1000) 
        ry = int(apply_deadzone(joy.get_axis(3)) * -1000) 
        
        # --- 获取按键数据 ---
        l1 = joy.get_button(4) # 通常 LB/L1 是 4
        r1 = joy.get_button(5) # 通常 RB/R1 是 5
        r2 = 0 # 如果没用到先置 0，或根据实际情况读取扳机轴
        
        # --- 组装协议并发送 ---
        # 严格遵守你 STM32 端的格式！
        msg = f"<LX:{lx},LY:{ly},RX:{rx},RY:{ry},L1:{l1},R1:{r1},R2:{r2}>\n"
        ser.write(msg.encode('utf-8'))
        
        # 终端不刷屏打印法
        sys.stdout.write(f"\r发送数据 -> {msg.strip()}          ")
        sys.stdout.flush()
        
        time.sleep(0.05) # 20Hz 控制频率

except KeyboardInterrupt:
    print("\n🛑 程序已退出")
finally:
    ser.close()
    pygame.quit()