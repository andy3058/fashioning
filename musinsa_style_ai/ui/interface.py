# musinsa_style_ai/ui/interface.py
"""
Gradio Interface
무신사 브랜드 아이덴티티 기반 UI
"""

from typing import Optional, List, Dict, Any, Tuple

import gradio as gr

from ..core.logger import get_logger
from ..core.config import settings
from ..data.repository import ProductRepository, UsageTracker
from ..engine.planner import StylePlanner
from ..engine.visualizer import LookbookVisualizer
from .components import LookbookDisplay, ErrorDisplay

logger = get_logger(__name__)


def create_musinsa_css() -> str:
    """무신사 스타일 CSS"""
    return """
    /* 무신사 브랜드 컬러 */
    :root {
        --musinsa-black: #000000;
        --musinsa-white: #ffffff;
        --musinsa-gray-50: #f9fafb;
        --musinsa-gray-100: #f3f4f6;
        --musinsa-gray-200: #e5e7eb;
        --musinsa-gray-500: #6b7280;
        --musinsa-gray-700: #374151;
        --musinsa-gray-900: #111827;
    }

    /* 기본 스타일 */
    .gradio-container {
        max-width: 1400px !important;
        font-family: 'Pretendard', -apple-system, BlinkMacSystemFont, system-ui, sans-serif !important;
    }

    /* 헤더 */
    .main-header {
        background: linear-gradient(135deg, #000000 0%, #1f2937 100%);
        color: white;
        padding: 24px 32px;
        border-radius: 16px;
        margin-bottom: 20px;
        text-align: center;
    }

    .main-header h1 {
        font-size: 2rem;
        font-weight: 800;
        margin: 0;
        letter-spacing: -0.02em;
    }

    .main-header p {
        color: #9ca3af;
        margin-top: 8px;
        font-size: 0.95rem;
    }

    /* 버튼 스타일 */
    .primary-btn {
        background: #000000 !important;
        color: #ffffff !important;
        border: none !important;
        border-radius: 8px !important;
        font-weight: 600 !important;
        padding: 12px 24px !important;
        transition: all 0.2s ease !important;
    }

    .primary-btn:hover {
        background: #1f2937 !important;
        transform: translateY(-1px) !important;
        box-shadow: 0 4px 12px rgba(0, 0, 0, 0.15) !important;
    }

    /* 입력 필드 */
    .input-field textarea {
        border: 2px solid #e5e7eb !important;
        border-radius: 12px !important;
        padding: 14px !important;
        font-size: 0.95rem !important;
        transition: border-color 0.2s ease !important;
    }

    .input-field textarea:focus {
        border-color: #000000 !important;
        outline: none !important;
    }

    /* 라디오 버튼 */
    .gender-radio label {
        padding: 10px 20px !important;
        border-radius: 8px !important;
        border: 2px solid #e5e7eb !important;
        transition: all 0.2s ease !important;
    }

    .gender-radio label.selected {
        background: #000000 !important;
        color: #ffffff !important;
        border-color: #000000 !important;
    }

    /* 채팅 영역 */
    .chatbot {
        border: 1px solid #e5e7eb !important;
        border-radius: 12px !important;
        background: #ffffff !important;
    }

    /* 결과 영역 */
    .result-panel {
        background: #f9fafb;
        border-radius: 16px;
        padding: 20px;
        border: 1px solid #e5e7eb;
    }

    /* 스크롤바 */
    ::-webkit-scrollbar {
        width: 6px;
    }

    ::-webkit-scrollbar-track {
        background: #f1f1f1;
        border-radius: 3px;
    }

    ::-webkit-scrollbar-thumb {
        background: #c1c1c1;
        border-radius: 3px;
    }

    ::-webkit-scrollbar-thumb:hover {
        background: #a1a1a1;
    }
    """


def create_gradio_app(
    repository: ProductRepository,
    planner: StylePlanner,
    visualizer: LookbookVisualizer,
) -> gr.Blocks:
    """Gradio 앱 생성"""

    # 세션별 사용 추적
    usage_trackers: Dict[str, UsageTracker] = {}

    def get_tracker(gender: str) -> UsageTracker:
        if gender not in usage_trackers:
            usage_trackers[gender] = UsageTracker()
        return usage_trackers[gender]

    def chat_fn(
        gender: str,
        message: str,
        history: List,
        progress=gr.Progress(track_tqdm=True),
    ) -> Tuple[List, str]:
        """채팅 함수"""
        history = history or []

        if not gender:
            history.append({"role": "assistant", "content": "성별을 먼저 선택해주세요!"})
            return history, ""

        if not message or not message.strip():
            return history, ""

        progress(0.0, desc="요청 접수됨...")

        # 사용자 메시지 추가
        history.append({"role": "user", "content": message})

        try:
            # 1단계: 기획
            progress(0.1, desc="1단계: 스타일 분석 및 검색 전략 수립 중...")
            plan = planner.plan(message, gender, history)

            if not plan.search_plan:
                error_html = ErrorDisplay.render("요청을 이해하지 못했어요. 조금만 다르게 다시 말해줄래요?")
                history.append({"role": "assistant", "content": "요청 처리에 실패했습니다."})
                return history, error_html

            # 2단계: 검색
            progress(0.35, desc="2단계: 카테고리별 상품 검색 중...")
            tracker = get_tracker(gender)
            products = planner.search_products(plan, gender, tracker)

            if not products:
                error_html = ErrorDisplay.render("조건에 맞는 상품을 찾지 못했어요.")
                history.append({"role": "assistant", "content": "상품 검색에 실패했습니다."})
                return history, error_html

            # 3단계: 룩북 생성
            progress(0.7, desc="3단계: 룩북 이미지 생성 중...")
            lookbook_url = visualizer.generate(
                products=products,
                vibe_text=plan.dalle_vibe,
                gender=gender,
            )

            progress(0.95, desc="마무리 중...")

            # 결과 HTML 생성
            html_output = LookbookDisplay.render(
                lookbook_url=lookbook_url,
                description=plan.look_description,
                products=products,
                gender=gender,
            )

            history.append({"role": "assistant", "content": "코디 결과를 오른쪽 패널에서 확인해 주세요."})

            progress(1.0, desc="완료!")
            return history, html_output

        except Exception as e:
            logger.error(f"Chat error: {e}")
            error_html = ErrorDisplay.render(f"처리 중 오류가 발생했습니다: {str(e)}")
            history.append({"role": "assistant", "content": f"오류: {str(e)}"})
            return history, error_html

    def reset_session(gender: str) -> str:
        """세션 초기화"""
        if gender in usage_trackers:
            usage_trackers[gender].reset()
        return "세션이 초기화되었습니다."

    # 테마 설정
    theme = gr.themes.Soft(
        primary_hue="neutral",
        neutral_hue="slate",
        font=["Pretendard", "system-ui", "sans-serif"],
    )

    with gr.Blocks(
        theme=theme,
        css=create_musinsa_css(),
        title="AI Fashion Director | MUSINSA"
    ) as demo:

        # 헤더
        gr.HTML("""
        <div class="main-header">
            <h1>👔 AI Fashion Director</h1>
            <p>무신사 상품 기반 AI 코디 추천 시스템 • 실시간 룩북 생성</p>
        </div>
        """)

        with gr.Row():
            # 좌측: 입력 패널
            with gr.Column(scale=1):
                gender_radio = gr.Radio(
                    choices=["남성", "여성"],
                    label="성별 선택 (필수)",
                    interactive=True,
                    elem_classes=["gender-radio"],
                )

                chatbot = gr.Chatbot(
                    label="대화창",
                    height=450,
                    type="messages",
                    elem_classes=["chatbot"],
                )

                msg = gr.Textbox(
                    placeholder="예: 여름용 시원한 데일리 코디, 20만원 안쪽으로 추천해줘",
                    label="요청사항",
                    lines=2,
                    elem_classes=["input-field"],
                )

                with gr.Row():
                    btn = gr.Button(
                        "✨ 스타일링 시작",
                        variant="primary",
                        elem_classes=["primary-btn"],
                    )
                    reset_btn = gr.Button(
                        "🔄 세션 초기화",
                        variant="secondary",
                    )

                # 예시 질문
                gr.Examples(
                    examples=[
                        ["남성", "깔끔한 오피스룩 추천해줘, 면접용으로"],
                        ["남성", "스트릿 감성 코디, 후드티랑 와이드 팬츠로"],
                        ["여성", "데이트룩 추천해줘, 여성스러우면서 캐주얼하게"],
                        ["여성", "겨울 데일리 코디, 따뜻하면서 예쁘게"],
                    ],
                    inputs=[gender_radio, msg],
                    label="예시 요청",
                )

            # 우측: 결과 패널
            with gr.Column(scale=2):
                out = gr.HTML(
                    label="결과 화면",
                    elem_classes=["result-panel"],
                )

        # 이벤트 바인딩
        btn.click(
            chat_fn,
            inputs=[gender_radio, msg, chatbot],
            outputs=[chatbot, out],
        )

        msg.submit(
            chat_fn,
            inputs=[gender_radio, msg, chatbot],
            outputs=[chatbot, out],
        )

        reset_btn.click(
            reset_session,
            inputs=[gender_radio],
            outputs=[gr.Textbox(visible=False)],
        )

        # 푸터
        gr.HTML("""
        <div style="text-align: center; padding: 20px; color: #9ca3af; font-size: 0.85rem;">
            <p>© 2024 AI Fashion Director • Built for MUSINSA</p>
            <p>GPT-4 Turbo + Gemini 2.5 Flash + CLIP Vision</p>
        </div>
        """)

    return demo
