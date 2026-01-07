#!/usr/bin/env python3
# musinsa_style_ai/main.py
"""
MUSINSA Style AI - Main Entry Point
메인 실행 파일
"""

import os
import sys
import argparse
from pathlib import Path

# 프로젝트 루트를 Python 경로에 추가
PROJECT_ROOT = Path(__file__).parent.parent
sys.path.insert(0, str(PROJECT_ROOT))

from musinsa_style_ai.core.config import settings
from musinsa_style_ai.core.logger import setup_logging, get_logger
from musinsa_style_ai.data.repository import ProductRepository
from musinsa_style_ai.engine.planner import StylePlanner
from musinsa_style_ai.engine.visualizer import LookbookVisualizer
from musinsa_style_ai.ui.interface import create_gradio_app


def main():
    """메인 함수"""
    parser = argparse.ArgumentParser(
        description="MUSINSA Style AI - AI Fashion Director",
        formatter_class=argparse.RawDescriptionHelpFormatter,
        epilog="""
Examples:
  python main.py --mode gradio              # Gradio UI 실행
  python main.py --mode api                 # FastAPI 서버 실행
  python main.py --mode gradio --share      # 공유 링크 생성
  python main.py --data-path ./source       # 데이터 경로 지정
        """
    )

    parser.add_argument(
        "--mode",
        choices=["gradio", "api", "cli"],
        default="gradio",
        help="실행 모드 (기본: gradio)"
    )

    parser.add_argument(
        "--data-path",
        type=str,
        default=None,
        help="상품 데이터 디렉토리 경로"
    )

    parser.add_argument(
        "--host",
        type=str,
        default="0.0.0.0",
        help="서버 호스트 (기본: 0.0.0.0)"
    )

    parser.add_argument(
        "--port",
        type=int,
        default=8000,
        help="서버 포트 (기본: 8000)"
    )

    parser.add_argument(
        "--share",
        action="store_true",
        help="Gradio 공유 링크 생성"
    )

    parser.add_argument(
        "--debug",
        action="store_true",
        help="디버그 모드 활성화"
    )

    parser.add_argument(
        "--log-level",
        choices=["DEBUG", "INFO", "WARNING", "ERROR"],
        default="INFO",
        help="로그 레벨 (기본: INFO)"
    )

    args = parser.parse_args()

    # 로깅 설정
    setup_logging(level=args.log_level)
    logger = get_logger(__name__)

    # 데이터 경로 설정
    if args.data_path:
        os.environ["DATA_PATH"] = args.data_path

    data_path = Path(os.environ.get("DATA_PATH", "./source"))

    logger.info("=" * 60)
    logger.info("MUSINSA Style AI - AI Fashion Director")
    logger.info("=" * 60)
    logger.info(f"Mode: {args.mode}")
    logger.info(f"Data Path: {data_path}")
    logger.info(f"Debug: {args.debug}")

    # 데이터 경로 확인
    if not data_path.exists():
        logger.error(f"Data path not found: {data_path}")
        logger.info("Please set DATA_PATH environment variable or use --data-path option")
        sys.exit(1)

    # 컴포넌트 초기화
    logger.info("Initializing components...")

    try:
        # 상품 저장소
        repository = ProductRepository(str(data_path))

        # 스타일 플래너
        planner = StylePlanner(repository)

        # 룩북 생성기
        visualizer = LookbookVisualizer()

        logger.info("Components initialized successfully")

    except Exception as e:
        logger.error(f"Failed to initialize components: {e}")
        sys.exit(1)

    # 통계 출력
    categories = repository.get_categories()
    logger.info("Product Statistics:")
    for cat, files in categories.items():
        logger.info(f"  - {cat}: {len(files)} files")

    # 모드별 실행
    if args.mode == "gradio":
        run_gradio(repository, planner, visualizer, args)

    elif args.mode == "api":
        run_api(repository, planner, visualizer, args)

    elif args.mode == "cli":
        run_cli(repository, planner, visualizer, args)


def run_gradio(repository, planner, visualizer, args):
    """Gradio UI 실행"""
    logger = get_logger(__name__)

    logger.info("Starting Gradio UI...")
    logger.info(f"Share: {args.share}")

    demo = create_gradio_app(repository, planner, visualizer)

    demo.queue().launch(
        server_name=args.host,
        server_port=args.port,
        share=args.share,
        debug=args.debug,
    )


def run_api(repository, planner, visualizer, args):
    """FastAPI 서버 실행"""
    logger = get_logger(__name__)

    try:
        import uvicorn
        from fastapi import FastAPI, HTTPException
        from fastapi.middleware.cors import CORSMiddleware
        from pydantic import BaseModel
        from typing import Optional, List, Dict

    except ImportError:
        logger.error("FastAPI not installed. Run: pip install fastapi uvicorn")
        sys.exit(1)

    # FastAPI 앱 생성
    app = FastAPI(
        title="MUSINSA Style AI API",
        description="무신사 상품 기반 AI 코디 추천 시스템",
        version="1.0.0",
    )

    app.add_middleware(
        CORSMiddleware,
        allow_origins=["*"],
        allow_credentials=True,
        allow_methods=["*"],
        allow_headers=["*"],
    )

    # 요청/응답 모델
    class CoordinationRequest(BaseModel):
        user_query: str
        gender: str
        chat_history: Optional[List[Dict]] = []

    class CoordinationResponse(BaseModel):
        success: bool
        lookbook_url: str
        description: str
        products: Dict
        error: Optional[str] = None

    # 세션 저장소
    from musinsa_style_ai.data.repository import UsageTracker
    usage_trackers = {}

    @app.get("/")
    async def root():
        return {
            "service": "MUSINSA Style AI",
            "version": "1.0.0",
            "endpoints": {
                "POST /api/coordinate": "코디 추천",
                "GET /api/health": "헬스 체크",
                "GET /api/stats": "통계",
            }
        }

    @app.get("/api/health")
    async def health():
        return {"status": "healthy"}

    @app.get("/api/stats")
    async def stats():
        return {"categories": repository.get_categories()}

    @app.post("/api/coordinate", response_model=CoordinationResponse)
    async def coordinate(request: CoordinationRequest):
        if request.gender not in ["남성", "여성"]:
            raise HTTPException(400, "gender must be '남성' or '여성'")

        try:
            # 사용 추적기
            if request.gender not in usage_trackers:
                usage_trackers[request.gender] = UsageTracker()

            # 코디네이션
            result = planner.coordinate(
                user_query=request.user_query,
                gender=request.gender,
                conversation_history=request.chat_history,
                usage_tracker=usage_trackers[request.gender],
                visualizer=visualizer,
            )

            return CoordinationResponse(
                success=result.success,
                lookbook_url=result.lookbook_url,
                description=result.description,
                products={k: v.to_dict() for k, v in result.products.items()},
                error=result.error_message if not result.success else None,
            )

        except Exception as e:
            logger.error(f"Coordination error: {e}")
            raise HTTPException(500, str(e))

    logger.info(f"Starting API server on {args.host}:{args.port}")
    uvicorn.run(app, host=args.host, port=args.port, log_level="info")


def run_cli(repository, planner, visualizer, args):
    """CLI 모드 실행"""
    logger = get_logger(__name__)

    from musinsa_style_ai.data.repository import UsageTracker

    logger.info("Starting CLI mode...")
    print("\n🎨 MUSINSA Style AI - CLI Mode")
    print("=" * 50)
    print("Type 'quit' to exit, 'reset' to clear history\n")

    gender = None
    tracker = UsageTracker()
    history = []

    while True:
        try:
            # 성별 선택
            if not gender:
                gender_input = input("성별을 선택하세요 (남성/여성): ").strip()
                if gender_input in ["남성", "여성"]:
                    gender = gender_input
                    print(f"✓ {gender} 선택됨\n")
                else:
                    print("올바른 성별을 입력해주세요.\n")
                    continue

            # 요청 입력
            query = input(f"[{gender}] 요청: ").strip()

            if query.lower() == "quit":
                print("종료합니다.")
                break

            if query.lower() == "reset":
                gender = None
                tracker.reset()
                history.clear()
                print("세션이 초기화되었습니다.\n")
                continue

            if not query:
                continue

            # 코디네이션 실행
            print("\n처리 중...")
            result = planner.coordinate(
                user_query=query,
                gender=gender,
                conversation_history=history,
                usage_tracker=tracker,
                visualizer=visualizer,
            )

            # 결과 출력
            if result.success:
                print(f"\n📝 설명: {result.description}")
                print(f"\n🖼️ 룩북: {result.lookbook_url[:100]}...")
                print("\n👕 추천 상품:")
                for cat, product in result.products.items():
                    print(f"  [{cat}] {product.brand} - {product.name}")
                    print(f"         {product.format_price()} | {product.url}")
            else:
                print(f"\n❌ 오류: {result.error_message}")

            # 히스토리 추가
            history.append({"role": "user", "content": query})
            print()

        except KeyboardInterrupt:
            print("\n종료합니다.")
            break

        except Exception as e:
            logger.error(f"CLI error: {e}")
            print(f"오류 발생: {e}\n")


if __name__ == "__main__":
    main()
