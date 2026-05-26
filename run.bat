@echo off
echo 패키지 설치 중...
pip install -r requirements.txt
echo.
echo 대시보드 실행 중...
streamlit run app.py
pause
