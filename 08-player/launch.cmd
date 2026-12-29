@echo off
setlocal
pushd "%~dp0.." || exit /b 1
if exist "runtime\pythonw.exe" (
  start "" ".\runtime\pythonw.exe" -I -B -X utf8 -u "start.py" open
  goto :done
)
pythonw -c "import sys" >nul 2>nul
if not errorlevel 1 (
  start "" pythonw -I -B -X utf8 -u "start.py" open
  goto :done
)
pyw -3 -c "import sys" >nul 2>nul
if not errorlevel 1 (
  start "" pyw -3 -I -B -X utf8 -u "start.py" open
  goto :done
)
python -c "import sys" >nul 2>nul
if not errorlevel 1 (
  start "" python -I -B -X utf8 -u "start.py" open
  goto :done
)
python3 -c "import sys" >nul 2>nul
if not errorlevel 1 (
  start "" python3 -I -B -X utf8 -u "start.py" open
  goto :done
)
py -3 -c "import sys" >nul 2>nul
if not errorlevel 1 (
  start "" py -3 -I -B -X utf8 -u "start.py" open
  goto :done
)
echo Python was not found or could not run. Use the portable release, or install Python 3.12.
echo If Windows opens the Microsoft Store, install Python 3.12 and retry.
pause
exit /b 1
:done
popd
