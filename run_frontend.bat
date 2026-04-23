@echo off
cd /d "c:/Projects/VoiceBot/backend"
call venv\Scripts\activate.bat
streamlit run streamlit_app.py
pause
