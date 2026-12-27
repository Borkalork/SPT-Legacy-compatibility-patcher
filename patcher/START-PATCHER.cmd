@echo off
setlocal EnableExtensions
cd /d "%~dp0"
title SPT 5.0 Compatibility Patcher V25
echo SPT 5.0 Compatibility Patcher V25
echo Checking local Python environment...
set "ENV_DIR=%LOCALAPPDATA%\SPT-WTT-Patcher\venv-312"
if exist ".venv\Scripts\python.exe" set "ENV_DIR=%CD%\.venv"
if exist "%ENV_DIR%\Scripts\python.exe" goto check_deps
:find_python
py -3.12 -c "import struct; assert struct.calcsize('P')==8" >nul 2>&1
if not errorlevel 1 (
  py -3.12 -m venv "%ENV_DIR%"
  if errorlevel 1 goto fail
  goto install
)
python -c "import sys,struct; assert sys.version_info[:2]==(3,12) and struct.calcsize('P')==8" >nul 2>&1
if not errorlevel 1 (
  python -m venv "%ENV_DIR%"
  if errorlevel 1 goto fail
  goto install
)
if exist "%LOCALAPPDATA%\Programs\Python\Python312\python.exe" (
  "%LOCALAPPDATA%\Programs\Python\Python312\python.exe" -m venv "%ENV_DIR%"
  if errorlevel 1 goto fail
  goto install
)
echo Python 3.12 (64-bit) is required for Unity asset editing.
where winget >nul 2>&1
if errorlevel 1 goto manual
if defined PY_INSTALL_TRIED goto manual
choice /C YN /M "Install Python 3.12 using Windows Package Manager now"
if errorlevel 2 goto manual
set "PY_INSTALL_TRIED=1"
winget install -e --id Python.Python.3.12 --source winget
if errorlevel 1 goto manual
goto find_python
:manual
echo Install 64-bit Python 3.12 from https://www.python.org/downloads/windows/
echo Then reopen START-PATCHER.cmd.
pause
exit /b 1
:check_deps
"%ENV_DIR%\Scripts\python.exe" -c "import sys,struct; assert sys.version_info[:2]==(3,12) and struct.calcsize('P')==8; import UnityPy, dnfile, dncil, lz4.block, pyvgmstream, numpy, PIL, tkinter" >nul 2>&1
if not errorlevel 1 goto ready
:install
echo First-time setup: installing Python dependencies into a dedicated local environment.
echo Internet access is needed for this setup. Mod files are not uploaded.
"%ENV_DIR%\Scripts\python.exe" -m pip install --disable-pip-version-check -r requirements.txt
if errorlevel 1 goto fail
"%ENV_DIR%\Scripts\python.exe" -c "import UnityPy, dnfile, dncil, lz4.block, pyvgmstream, numpy, PIL, tkinter"
if errorlevel 1 goto fail
:ready
echo Checking the .NET 10 SDK for the runtime preview fix...
set "DOTNET_EXE=dotnet.exe"
if exist "%ProgramFiles%\dotnet\dotnet.exe" set "DOTNET_EXE=%ProgramFiles%\dotnet\dotnet.exe"
"%DOTNET_EXE%" --list-sdks 2>nul | findstr /R /B "10\." >nul
if not errorlevel 1 goto launch
echo The actual SPT 5.0 runtime preview fix is compiled locally against your game's DLLs.
echo It needs the .NET 10 SDK. The ordinary .NET runtime is not sufficient.
where winget >nul 2>&1
if errorlevel 1 goto no_sdk
choice /C YN /M "Install the Microsoft .NET 10 SDK now (one-time)"
if errorlevel 2 goto no_sdk
winget install -e --id Microsoft.DotNet.SDK.10 --source winget
if errorlevel 1 goto no_sdk
goto launch
:no_sdk
echo The ordinary repair stages remain available, but the preview plugin will report SDK required.
echo Install the .NET 10 SDK from Microsoft's official .NET download page and rerun if needed.
:launch
echo Opening the patcher...
if exist "%ENV_DIR%\Scripts\pythonw.exe" (
  start "" "%ENV_DIR%\Scripts\pythonw.exe" "%CD%\launcher_entry.py"
  exit /b 0
)
"%ENV_DIR%\Scripts\python.exe" "%CD%\launcher_entry.py"
if errorlevel 1 goto fail
exit /b 0
:fail
echo Setup or launch failed. Keep this window open and copy the error above.
pause
exit /b 1
