@echo off
setlocal EnableExtensions
cd /d "%~dp0"

rem ---------------------------------------------------------------------------
rem VisualopenEMS GUI launcher
rem
rem Double-click this file to start the GUI from the source tree.  It prefers a
rem pythonw.exe that can import PySide6 (no console window).  Override the
rem interpreter with:  set VISUALOPENEMS_PYTHON=C:\path\to\pythonw.exe
rem ---------------------------------------------------------------------------

set "APP=%~dp0main.py"
if not exist "%APP%" (
    echo [VisualopenEMS] main.py was not found next to this script.
    echo Expected: "%APP%"
    pause
    exit /b 1
)

set "PYW="

rem 1) explicit override
if defined VISUALOPENEMS_PYTHON call :try_python "%VISUALOPENEMS_PYTHON%"

rem 2) a local virtual environment
call :try_python "%~dp0.venv\Scripts\pythonw.exe"

rem 3) the WinPython installation used by this repository
call :try_python "C:\Python\WPy64-31150\python-3.11.5.amd64\pythonw.exe"

rem 4) common per-user / system Python 3.11 locations
call :try_python "%LOCALAPPDATA%\Programs\Python\Python311\pythonw.exe"
call :try_python "%ProgramFiles%\Python311\pythonw.exe"
call :try_python "C:\Python311\pythonw.exe"

rem 5) pythonw.exe on PATH
for %%P in (pythonw.exe) do call :try_python "%%~$PATH:P"

if defined PYW goto run_gui

rem ---------------------------------------------------------------------------
rem No pythonw with PySide6 found: try python.exe in a console so the user can
rem see the actual error instead of a silently disappearing window.
rem ---------------------------------------------------------------------------
set "PY="
call :try_console "%~dp0.venv\Scripts\python.exe"
call :try_console "C:\Python\WPy64-31150\python-3.11.5.amd64\python.exe"
call :try_console "%LOCALAPPDATA%\Programs\Python\Python311\python.exe"
call :try_console "%ProgramFiles%\Python311\python.exe"
call :try_console "C:\Python311\python.exe"
for %%P in (python.exe) do call :try_console "%%~$PATH:P"

if defined PY goto run_console

echo.
echo [VisualopenEMS] No Python with PySide6 was found.
echo.
echo Install the GUI requirements, or point this script at the right
echo interpreter, for example:
echo.
echo     set VISUALOPENEMS_PYTHON=C:\Python\WPy64-31150\python-3.11.5.amd64\pythonw.exe
echo.
echo Then run this file again.
pause
exit /b 1

:try_python
if defined PYW exit /b 0
if "%~1"=="" exit /b 1
if not exist "%~1" exit /b 1
"%~1" -c "import PySide6" >nul 2>&1
if errorlevel 1 exit /b 1
set "PYW=%~1"
exit /b 0

:try_console
if defined PY exit /b 0
if "%~1"=="" exit /b 1
if not exist "%~1" exit /b 1
"%~1" -c "import PySide6" >nul 2>&1
if errorlevel 1 exit /b 1
set "PY=%~1"
exit /b 0

:run_gui
start "" "%PYW%" "%APP%" %*
exit /b 0

:run_console
echo [VisualopenEMS] Starting with python.exe (console fallback):
echo   "%PY%"
echo.
"%PY%" "%APP%" %*
set "RC=%ERRORLEVEL%"
echo.
echo [VisualopenEMS] Exited with code %RC%.
pause
exit /b %RC%
