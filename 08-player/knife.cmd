@echo off
setlocal
pushd "%~dp0" || exit /b 1
if exist "..\runtime\python.exe" (
  set "PY=..\runtime\python.exe"
) else (
  where python >nul 2>nul
  if errorlevel 1 (
    echo Python was not found. Use the portable release, or install Python 3.12.
    pause
    exit /b 1
  )
  set "PY=python"
)
"%PY%" -I -B -X utf8 -u "%~dp0preview.py" --preview allknife
set "rc=%errorlevel%"
popd
pause
exit /b %rc%
