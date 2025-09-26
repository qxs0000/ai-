# launcher.py

import subprocess
import sys
import time

UI_SCRIPT = "main_ui.py"
# '3'을 재시작을 위한 우리만의 약속된 코드로 사용합니다.
RESTART_EXIT_CODE = 3

if __name__ == "__main__":
    while True:
        print(f"[Launcher] 🚀 '{UI_SCRIPT}'를 시작합니다...")
        
        # main_ui.py를 실행하고, 끝날 때까지 기다립니다.
        # sys.executable을 사용하면 현재 launcher를 실행한 파이썬으로 ui를 실행하여 일관성을 보장합니다.
        process = subprocess.run([sys.executable, UI_SCRIPT])
        
        # main_ui.py가 남긴 종료 코드를 확인합니다.
        if process.returncode == RESTART_EXIT_CODE:
            print(f"[Launcher] 🔄 재시작 신호(코드: {RESTART_EXIT_CODE})를 받았습니다. 2초 후 UI를 다시 시작합니다.")
            time.sleep(2)
            continue # 루프를 계속하여 재시작
        else:
            print(f"[Launcher] 👋 UI가 일반 종료(코드: {process.returncode})되었습니다. 감독을 종료합니다.")
            break # 루프를 빠져나와 프로그램 종료