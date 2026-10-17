@echo off
setlocal
cd /d "%~dp0"
call "D:\ProgramData\Anaconda3\Scripts\activate.bat" fitcoach
if errorlevel 1 (
  echo Failed to activate fitcoach. Please check the Conda environment.
  pause
  exit /b 1
)
python -m streamlit run app.py
if errorlevel 1 pause
endlocal
