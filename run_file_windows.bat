@echo on
REM This is what Windows Task Scheduler runs every morning.
REM Set PROJECT_PATH to wherever you cloned the repo.
set PROJECT_PATH=C:\Users\me\CourtBooker
set VENV_PATH=%PROJECT_PATH%\.venv
set SCRIPT_PATH=%PROJECT_PATH%\Getavailablecourts.py

cd /d %PROJECT_PATH%

call %VENV_PATH%\Scripts\activate.bat

python "%SCRIPT_PATH%" >> %PROJECT_PATH%\logfile.log 2>&1

deactivate
