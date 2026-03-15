import pygame
import time

pygame.init()
pygame.joystick.init()
if pygame.joystick.get_count() == 0:
    print("找不到手柄")
    exit()

joy = pygame.joystick.Joystick(0)
joy.init()

print(f"检测到轴数量: {joy.get_numaxes()}")

try:
    while True:
        pygame.event.pump()
        # 打印所有轴的当前数值
        axes_vals = [round(joy.get_axis(i), 2) for i in range(joy.get_numaxes())]
        print(f"\r轴数值列表: {axes_vals}", end="")
        time.sleep(0.1)
except KeyboardInterrupt:
    pygame.quit()