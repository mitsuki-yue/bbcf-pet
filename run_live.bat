@echo off
rem Live-capture desktop pet: runs on top of the real BBCF game window.
cd /d "%~dp0"
set "PYTHONPATH=%~dp0vendor;%PYTHONPATH%"

set "PYW="
if exist "C:\Users\miyue\.dsh\dsh-runtimes\dsh-next-primary-runtime\dependencies\python\pythonw.exe" (
  set "PYW=C:\Users\miyue\.dsh\dsh-runtimes\dsh-next-primary-runtime\dependencies\python\pythonw.exe"
)
if not defined PYW (
  for %%P in (pyw.exe) do if not "%%~$PATH:P"=="" set "PYW=%%~$PATH:P"
)
if not defined PYW (
  echo Could not find pythonw.exe.
  pause
  exit /b 1
)
start "" "%PYW%" "%~dp0pet_live.py"
exit /b 0
