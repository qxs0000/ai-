# logger_config.py
import sys
from loguru import logger

# 기본 로거 설정 제거하여 중복 출력을 방지합니다.
logger.remove()

# 콘솔(stderr)용 로거를 설정합니다.
# 이 설정은 UI가 없는 환경이나, UI 로깅 설정 전의 기본 로깅을 담당합니다.
# 색상 태그를 사용하여 가독성을 높입니다.
logger.add(
    sys.stderr,
    level="INFO",
    format="<green>{time:YYYY-MM-DD HH:mm:ss.SSS}</green> | "
           "<level>{level: <8}</level> | "
           "<cyan>{name}</cyan>:<cyan>{function}</cyan>:<cyan>{line}</cyan> - <level>{message}</level>",
    colorize=True,
    enqueue=True, # 스레드 안전성을 위해 큐 사용
    backtrace=True, # 예외 발생 시 스택 트레이스 추적
    diagnose=True   # 예외 발생 시 변수 값 등 상세 정보 표시
)

# UI나 파일 등 다른 출력을 위한 설정은 이 logger 객체를 가져가서 추가할 수 있습니다.
# 예: logger.add("file.log"), logger.add(gui_sink)