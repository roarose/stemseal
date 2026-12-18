@echo off
chcp 65001 > nul
rem Find Python 3: "python" when it really runs (not the Microsoft Store shortcut), then the "py" launcher,
rem then the usual install folders. The tool always runs isolated (-I).
set "PY="
python -c "import sys; sys.exit(sys.version_info[0] != 3)" > nul 2>&1 && set "PY=python"
if not defined PY py -3 -c "import sys" > nul 2>&1 && set "PY=py -3"
if not defined PY for /d %%D in ("%LOCALAPPDATA%\Programs\Python\Python3*" "%ProgramFiles%\Python3*") do if exist "%%~D\python.exe" set PY="%%~D\python.exe"
if not defined PY (
  echo Python 3 was not found on this PC. Tell the work thread; nothing was written.
  pause
  exit /b 1
)
%PY% -I "%~dp0signer.py" make-keys
pause
