@echo off
setlocal
pushd "%~dp0" || exit /b 1
set "PY="
set "USE_PY=0"
if exist "..\runtime\python.exe" (
  set "PY=..\runtime\python.exe"
) else (
  call :pick_python
)
if not defined PY (
  if "%USE_PY%"=="0" (
    echo Python was not found or could not run. Use the portable release, or install Python 3.12.
    echo If Windows opens the Microsoft Store, install Python 3.12 and retry.
    pause
    exit /b 1
  )
)
if "%USE_PY%"=="1" (
  py -3 -I -B -X utf8 -u "%~dp0preview.py" --preview allknife
) else (
  "%PY%" -I -B -X utf8 -u "%~dp0preview.py" --preview allknife
)
set "rc=%errorlevel%"
popd
pause
exit /b %rc%

:pick_python
python -c "import sys" >nul 2>nul
if not errorlevel 1 (
  set "PY=python"
  goto :eof
)
python3 -c "import sys" >nul 2>nul
if not errorlevel 1 (
  set "PY=python3"
  goto :eof
)
py -3 -c "import sys" >nul 2>nul
if not errorlevel 1 set "USE_PY=1"
goto :eof
