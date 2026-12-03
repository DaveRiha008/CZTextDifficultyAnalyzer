@echo off
setlocal
cd /d "%~dp0"

if not exist ".venv\Scripts\python.exe" (
    echo [ERROR] Virtual environment not found. Please double-click setup.bat first.
    echo.
    pause
    exit /b 1
)

echo Running batch text difficulty analysis on data\game_texts\...
echo.
".venv\Scripts\python.exe" ./src/batch_export.py

if errorlevel 1 (
    echo.
    echo [ERROR] Analysis failed. Review the error message above.
) else (
    echo.
    echo [DONE] Results saved to:
    echo   - output\texts_metrics.csv
    echo   - output\texts_audit.json
)
echo.
pause
