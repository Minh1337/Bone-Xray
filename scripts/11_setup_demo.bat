@echo off
setlocal
cd /d "%~dp0.."
set PYTHONUTF8=1
set HF_HUB_DISABLE_TELEMETRY=1
set HF_HUB_DISABLE_IMPLICIT_TOKEN=1
if not exist logs mkdir logs
py -3.11 -c "import sys,struct; assert sys.version_info[:2] == (3,11) and struct.calcsize('P') == 8" > logs\demo_setup.log 2>&1
if errorlevel 1 goto python_missing
if not exist .venv\Scripts\python.exe py -3.11 -m venv .venv >> logs\demo_setup.log 2>&1
if errorlevel 1 goto fail
if not exist .env copy .env.example .env >nul
echo Preparing BoneScope demo. Installing Python packages; see logs\demo_setup.log.
.venv\Scripts\python.exe -m pip install --disable-pip-version-check -r requirements_api.txt -r requirements_rag.txt >> logs\demo_setup.log 2>&1
if errorlevel 1 goto fail
.venv\Scripts\python.exe -m pip check >> logs\demo_setup.log 2>&1
if errorlevel 1 goto fail
if not exist rag\index\manifest.json .venv\Scripts\python.exe -m rag.build_index --download-model >> logs\demo_setup.log 2>&1
if errorlevel 1 goto fail
.venv\Scripts\python.exe -m tools.chatbot_doctor
if errorlevel 1 goto readiness_fail
echo.
echo Setup complete. Start the demo with scripts\08_start_chatbot.bat.
echo Local retrieval works without an API key. For Gemini, set GEMINI_API_KEY in .env.
pause
exit /b 0
:python_missing
echo Python 3.11 64-bit and the Python Launcher are required. See README_DEMO_VI.md.
pause
exit /b 1
:readiness_fail
echo Setup finished with an error. Review the readiness checks above and logs\demo_setup.log.
pause
exit /b 1
:fail
type logs\demo_setup.log
echo Setup failed. Review logs\demo_setup.log.
pause
exit /b 1
