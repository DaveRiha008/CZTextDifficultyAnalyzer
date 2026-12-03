@echo off
setlocal
cd /d "%~dp0"

echo ===================================================
echo   CZTextAnalyzer - First-Time Setup (Windows)
echo ===================================================
echo.

:: 1. Check if Python 3.12 is already installed
call :find_python
if defined PYTHON_EXE goto :python_ready

echo [0/3] Python 3.12 was not found. Installing automatically...
echo.

:: Attempt 1: Install via Windows Package Manager (winget)
where winget >nul 2>&1
if not errorlevel 1 (
    echo Attempting installation via winget...
    winget install --id Python.Python.3.12 -e --silent --accept-package-agreements --accept-source-agreements
    call :find_python
    if defined PYTHON_EXE goto :python_ready
)

:: Attempt 2: Fallback to direct download from python.org
echo Downloading official Python 3.12.8 installer from python.org...
set "INSTALLER=%TEMP%\python-3.12.8-amd64.exe"
curl -fSL -o "%INSTALLER%" "https://www.python.org/ftp/python/3.12.8/python-3.12.8-amd64.exe"
if errorlevel 1 (
    echo [ERROR] Failed to download Python 3.12. Please check your internet connection
    echo or install Python 3.12 manually from https://www.python.org/downloads/
    pause
    exit /b 1
)

echo Installing Python 3.12.8 silently (this may take a minute)...
"%INSTALLER%" /quiet InstallAllUsers=0 PrependPath=1 Include_test=0
set "INSTALL_ERR=%errorlevel%"
del "%INSTALLER%" >nul 2>&1

if not "%INSTALL_ERR%"=="0" (
    echo [ERROR] Python installer exited with code %INSTALL_ERR%.
    pause
    exit /b 1
)

call :find_python
if not defined PYTHON_EXE (
    echo [ERROR] Python 3.12 was installed, but could not be located automatically.
    echo Please close this window and run setup.bat one more time.
    pause
    exit /b 1
)

:python_ready
echo Found Python 3.12: "%PYTHON_EXE%" %PYTHON_ARGS%
echo.

:: 2. Create virtual environment if it does not exist
if not exist ".venv\Scripts\python.exe" (
    echo [1/3] Creating Python 3.12 virtual environment...
    "%PYTHON_EXE%" %PYTHON_ARGS% -m venv .venv
    if errorlevel 1 (
        echo [ERROR] Failed to create virtual environment.
        pause
        exit /b 1
    )
) else (
    echo [1/3] Virtual environment already exists.
)

:: 3. Install NLP dependencies
echo [2/3] Installing NLP packages (ufal.udpipe, ufal.nametag)...
".venv\Scripts\python.exe" -m pip install --upgrade pip
".venv\Scripts\python.exe" -m pip install ufal.udpipe ufal.nametag
if errorlevel 1 (
    echo [ERROR] Package installation failed. Check your internet connection.
    pause
    exit /b 1
)

:: 4. Verify directories and model files
echo [3/3] Verifying project directories and model files...
if not exist "data\game_texts" mkdir "data\game_texts"
if not exist "output" mkdir "output"

set "MISSING=0"
if not exist "data\models\czech-pdt-ud-2.5-191206.udpipe" (
    echo [WARNING] Missing model: data\models\czech-pdt-ud-2.5-191206.udpipe
    set "MISSING=1"
)
if not exist "data\models\czech-cnec2.0-140304.ner" (
    echo [WARNING] Missing model: data\models\czech-cnec2.0-140304.ner
    set "MISSING=1"
)
if not exist "data\cnk_freq_list.tsv" (
    echo [WARNING] Missing lexicon: data\cnk_freq_list.tsv
    set "MISSING=1"
)

echo.
if "%MISSING%"=="1" (
    echo Setup finished, but one or more model files in data\ are missing.
    echo Place the missing files in data\ before running run.bat.
) else (
    echo [SUCCESS] Setup complete! Double-click run.bat anytime to analyze texts.
)
echo.
pause
exit /b 0

:: ---------------------------------------------------
:: Helper subroutine to locate Python 3.12 even before
:: a newly updated PATH takes effect in cmd.exe
:: ---------------------------------------------------
:find_python
set "PYTHON_EXE="
set "PYTHON_ARGS="

py -3.12 --version >nul 2>&1
if not errorlevel 1 (
    set "PYTHON_EXE=py"
    set "PYTHON_ARGS=-3.12"
    goto :eof
)

if exist "%LocalAppData%\Programs\Python\Python312\python.exe" (
    set "PYTHON_EXE=%LocalAppData%\Programs\Python\Python312\python.exe"
    goto :eof
)

if exist "%ProgramFiles%\Python312\python.exe" (
    set "PYTHON_EXE=%ProgramFiles%\Python312\python.exe"
    goto :eof
)
goto :eof
