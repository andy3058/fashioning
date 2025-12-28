"""
FastAPI 서버 테스트 스크립트

사용법:
1. 먼저 서버를 실행하세요: python fashion_api.py
2. 다른 터미널에서 이 스크립트 실행: python test_api.py
"""

import requests
import json

BASE_URL = "http://localhost:8000"

def test_health():
    """헬스 체크 테스트"""
    print("\n" + "="*60)
    print("📡 헬스 체크 테스트")
    print("="*60)

    response = requests.get(f"{BASE_URL}/health")
    print(f"Status Code: {response.status_code}")
    print(f"Response: {json.dumps(response.json(), indent=2, ensure_ascii=False)}")

    return response.status_code == 200

def test_stats():
    """시스템 통계 테스트"""
    print("\n" + "="*60)
    print("📊 시스템 통계 테스트")
    print("="*60)

    response = requests.get(f"{BASE_URL}/stats")
    print(f"Status Code: {response.status_code}")
    data = response.json()
    print(f"총 상품 수: {data['total_products']}")
    print(f"카테고리별:")
    print(f"  - 상의: {data['categories']['tops']}개")
    print(f"  - 하의: {data['categories']['pants']}개")
    print(f"  - 신발: {data['categories']['shoes']}개")

    return response.status_code == 200

def test_coordinate(user_query, gender):
    """코디 추천 테스트"""
    print("\n" + "="*60)
    print(f"👔 코디 추천 테스트")
    print("="*60)
    print(f"요청: {user_query}")
    print(f"성별: {gender}")
    print("-" * 60)

    payload = {
        "user_query": user_query,
        "gender": gender,
        "chat_history": []
    }

    response = requests.post(f"{BASE_URL}/coordinate", json=payload)
    print(f"Status Code: {response.status_code}")

    if response.status_code == 200:
        data = response.json()

        if data["success"]:
            print("\n✅ 코디 생성 성공!")
            print(f"\n📝 설명:\n{data['description']}")
            print(f"\n🖼️ 룩북 이미지 URL:\n{data['lookbook_url'][:80]}...")

            print("\n🛍️ 선택된 상품:")
            for cat, product in data["products"].items():
                if product:
                    print(f"\n  [{cat.upper()}]")
                    print(f"  브랜드: {product.get('brand', 'N/A')}")
                    print(f"  상품명: {product.get('name', 'N/A')[:50]}...")
                    print(f"  가격: {product.get('price', 'N/A')}")
                    print(f"  URL: {product.get('url', 'N/A')[:60]}...")

            return True
        else:
            print(f"\n❌ 코디 생성 실패")
            print(f"오류: {data.get('error', 'Unknown error')}")
            return False
    else:
        print(f"\n❌ API 호출 실패")
        print(f"Error: {response.text}")
        return False

def test_reset_session(gender):
    """세션 초기화 테스트"""
    print("\n" + "="*60)
    print(f"🔄 세션 초기화 테스트 ({gender})")
    print("="*60)

    response = requests.post(f"{BASE_URL}/reset-session?gender={gender}")
    print(f"Status Code: {response.status_code}")
    print(f"Response: {json.dumps(response.json(), indent=2, ensure_ascii=False)}")

    return response.status_code == 200

def main():
    print("\n" + "🚀 " * 20)
    print("AI Fashion Director API 테스트 시작")
    print("🚀 " * 20)

    # 1. 헬스 체크
    if not test_health():
        print("\n❌ 서버가 실행되지 않았습니다!")
        print("먼저 'python fashion_api.py'로 서버를 실행하세요.")
        return

    # 2. 시스템 통계
    test_stats()

    # 3. 코디 추천 테스트 (여러 시나리오)
    test_scenarios = [
        ("여름용 시원한 코디, 20만원 안쪽으로 추천해줘", "남성"),
        ("겨울 데이트룩 추천해줘", "여성"),
        ("캐주얼한 봄 코디", "남성"),
    ]

    for query, gender in test_scenarios:
        test_coordinate(query, gender)
        print("\n" + "-" * 60)
        input("다음 테스트를 진행하려면 Enter를 누르세요... (Ctrl+C로 종료)")

    # 4. 세션 초기화
    test_reset_session("남성")

    print("\n" + "="*60)
    print("✅ 모든 테스트 완료!")
    print("="*60)

if __name__ == "__main__":
    try:
        main()
    except KeyboardInterrupt:
        print("\n\n👋 테스트를 종료합니다.")
    except requests.exceptions.ConnectionError:
        print("\n❌ 서버에 연결할 수 없습니다!")
        print("먼저 'python fashion_api.py'로 서버를 실행하세요.")
    except Exception as e:
        print(f"\n❌ 오류 발생: {e}")
