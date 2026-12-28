@echo off
setlocal
pushd "%~dp0.." || exit /b 1
if exist "runtime\pythonw.exe" (
  start "" ".\runtime\pythonw.exe" -I -B -X utf8 -u "start.py" open
  goto :done
)
where pythonw >nul 2>nul
if not errorlevel 1 (
  start "" pythonw -I -B -X utf8 -u "start.py" open
  goto :done
)
where python >nul 2>nul
if errorlevel 1 (
  echo Python was not found. Use the portable release, or install Python 3.12.
  pause
  exit /b 1
)
start "" python -I -B -X utf8 -u "start.py" open
:done
popd
