#!/bin/bash

# AI Fashion Director - 서버 시작 스크립트

# 스크립트 위치로 이동
cd "$(dirname "$0")"

echo "🔍 포트 8000 확인 중..."

# 포트 8000 사용 중인 프로세스 확인
PID=$(lsof -ti:8000)

if [ ! -z "$PID" ]; then
    echo "⚠️  포트 8000이 이미 사용 중입니다 (PID: $PID)"
    echo "🛑 기존 서버를 종료합니다..."
    kill -9 $PID
    sleep 1
    echo "✅ 기존 서버 종료 완료"
fi

# .env 파일이 있으면 로드
if [ -f .env ]; then
    export $(cat .env | grep -v '^#' | xargs)
    echo "✅ .env 파일 로드 완료"
fi

echo ""
echo "🚀 AI Fashion Director 서버를 시작합니다..."
echo "============================================================"
echo "서버 URL: http://localhost:8000"
echo "API 문서: http://localhost:8000/docs"
echo "종료하려면: Ctrl+C 또는 ./stop_server.sh 실행"
echo "============================================================"
echo ""

# 서버 실행
python3 fashion_api_2.py
