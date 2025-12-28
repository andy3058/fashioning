#!/bin/bash

# 패션 API 서버 중지 스크립트

echo "🔍 포트 8000 확인 중..."

# 포트 8000 사용 중인 프로세스 확인
PID=$(lsof -ti:8000)

if [ -z "$PID" ]; then
    echo "ℹ️  실행 중인 서버가 없습니다."
    exit 0
fi

echo "🛑 서버를 종료합니다... (PID: $PID)"
kill -9 $PID

sleep 1

# 종료 확인
PID_CHECK=$(lsof -ti:8000)
if [ -z "$PID_CHECK" ]; then
    echo "✅ 서버가 성공적으로 종료되었습니다."
else
    echo "❌ 서버 종료 실패. 수동으로 종료해주세요: kill -9 $PID_CHECK"
fi
