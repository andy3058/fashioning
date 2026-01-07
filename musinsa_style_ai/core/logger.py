# musinsa_style_ai/core/logger.py
"""
Centralized Logging System
시스템 전체 로그 관리 및 추적
"""

import logging
import sys
from datetime import datetime
from pathlib import Path
from typing import Optional
from functools import lru_cache


class ColoredFormatter(logging.Formatter):
    """컬러 로그 포맷터 (터미널용)"""

    COLORS = {
        "DEBUG": "\033[36m",     # Cyan
        "INFO": "\033[32m",      # Green
        "WARNING": "\033[33m",   # Yellow
        "ERROR": "\033[31m",     # Red
        "CRITICAL": "\033[35m",  # Magenta
    }
    RESET = "\033[0m"
    BOLD = "\033[1m"

    def format(self, record):
        # 레벨 컬러
        color = self.COLORS.get(record.levelname, "")

        # 타임스탬프
        timestamp = datetime.fromtimestamp(record.created).strftime("%H:%M:%S")

        # 모듈 이름 축약
        module = record.name
        if len(module) > 20:
            module = "..." + module[-17:]

        # 메시지 포맷
        if record.levelname == "INFO":
            prefix = f"{self.BOLD}[{timestamp}]{self.RESET} {color}✓{self.RESET}"
        elif record.levelname == "WARNING":
            prefix = f"{self.BOLD}[{timestamp}]{self.RESET} {color}⚠{self.RESET}"
        elif record.levelname == "ERROR":
            prefix = f"{self.BOLD}[{timestamp}]{self.RESET} {color}✗{self.RESET}"
        elif record.levelname == "DEBUG":
            prefix = f"{self.BOLD}[{timestamp}]{self.RESET} {color}●{self.RESET}"
        else:
            prefix = f"{self.BOLD}[{timestamp}]{self.RESET} {color}!{self.RESET}"

        message = f"{prefix} {color}{record.getMessage()}{self.RESET}"

        # 예외 정보 추가
        if record.exc_info:
            message += f"\n{self.formatException(record.exc_info)}"

        return message


class JSONFormatter(logging.Formatter):
    """JSON 포맷터 (파일/분석용)"""

    def format(self, record):
        import json

        log_data = {
            "timestamp": datetime.fromtimestamp(record.created).isoformat(),
            "level": record.levelname,
            "module": record.name,
            "message": record.getMessage(),
            "function": record.funcName,
            "line": record.lineno,
        }

        # 추가 필드
        if hasattr(record, "extra_data"):
            log_data["data"] = record.extra_data

        # 예외 정보
        if record.exc_info:
            log_data["exception"] = self.formatException(record.exc_info)

        return json.dumps(log_data, ensure_ascii=False)


class ContextAdapter(logging.LoggerAdapter):
    """컨텍스트 정보를 포함하는 로거 어댑터"""

    def process(self, msg, kwargs):
        # 컨텍스트 정보 추가
        context = self.extra.get("context", {})
        if context:
            context_str = " | ".join(f"{k}={v}" for k, v in context.items())
            msg = f"[{context_str}] {msg}"
        return msg, kwargs


def setup_logging(
    level: str = "INFO",
    log_file: Optional[str] = None,
    json_format: bool = False,
) -> None:
    """로깅 시스템 초기화"""

    # 루트 로거 설정
    root_logger = logging.getLogger()
    root_logger.setLevel(getattr(logging, level.upper()))

    # 기존 핸들러 제거
    for handler in root_logger.handlers[:]:
        root_logger.removeHandler(handler)

    # 콘솔 핸들러
    console_handler = logging.StreamHandler(sys.stdout)
    console_handler.setLevel(logging.DEBUG)

    if json_format:
        console_handler.setFormatter(JSONFormatter())
    else:
        console_handler.setFormatter(ColoredFormatter())

    root_logger.addHandler(console_handler)

    # 파일 핸들러 (선택적)
    if log_file:
        log_path = Path(log_file)
        log_path.parent.mkdir(parents=True, exist_ok=True)

        file_handler = logging.FileHandler(log_path, encoding="utf-8")
        file_handler.setLevel(logging.DEBUG)
        file_handler.setFormatter(JSONFormatter())
        root_logger.addHandler(file_handler)

    # 외부 라이브러리 로그 레벨 조정
    logging.getLogger("httpx").setLevel(logging.WARNING)
    logging.getLogger("httpcore").setLevel(logging.WARNING)
    logging.getLogger("urllib3").setLevel(logging.WARNING)
    logging.getLogger("PIL").setLevel(logging.WARNING)


@lru_cache(maxsize=100)
def get_logger(name: str, context: Optional[dict] = None) -> logging.Logger:
    """모듈별 로거 반환"""
    logger = logging.getLogger(name)

    if context:
        return ContextAdapter(logger, {"context": context})

    return logger


class PerformanceLogger:
    """성능 측정 로거"""

    def __init__(self, name: str):
        self.logger = get_logger(f"perf.{name}")
        self.timers = {}

    def start(self, operation: str):
        """타이머 시작"""
        import time
        self.timers[operation] = time.perf_counter()
        self.logger.debug(f"Started: {operation}")

    def end(self, operation: str):
        """타이머 종료 및 로그"""
        import time
        if operation in self.timers:
            elapsed = time.perf_counter() - self.timers[operation]
            self.logger.info(f"Completed: {operation} ({elapsed:.3f}s)")
            del self.timers[operation]
            return elapsed
        return 0.0

    def __enter__(self):
        self.start("context")
        return self

    def __exit__(self, *args):
        self.end("context")


class EventLogger:
    """이벤트 기반 로거 (분석용)"""

    def __init__(self, name: str):
        self.logger = get_logger(f"event.{name}")
        self.events = []

    def log_event(
        self,
        event_type: str,
        data: dict = None,
        user_id: str = None,
    ):
        """이벤트 로깅"""
        event = {
            "type": event_type,
            "timestamp": datetime.now().isoformat(),
            "data": data or {},
            "user_id": user_id,
        }
        self.events.append(event)
        self.logger.info(f"Event: {event_type}", extra={"extra_data": data})

    def get_events(self, event_type: str = None):
        """이벤트 조회"""
        if event_type:
            return [e for e in self.events if e["type"] == event_type]
        return self.events


# 기본 로거 초기화
_initialized = False

def ensure_logging():
    """로깅이 초기화되었는지 확인"""
    global _initialized
    if not _initialized:
        setup_logging()
        _initialized = True


# 모듈 로드 시 기본 설정
ensure_logging()
