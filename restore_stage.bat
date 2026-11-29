@echo off
rem Restore the original BBCF training-stage textures (undo the green chroma mod).
cd /d "%~dp0"
set "SRC=%~dp0bg_backup"
set "DST=D:\Steam\steamapps\common\BlazBlue Centralfiction\data\BG\main_cf"
if not exist "%SRC%\bg_training_2_img.pac" (
  echo backup not found in %SRC%
  pause
  exit /b 1
)
copy /y "%SRC%\bg_training_2.pac" "%DST%\"
copy /y "%SRC%\bg_training_2_img.pac" "%DST%\"
copy /y "%SRC%\bg_training_2_vtx.pac" "%DST%\"
echo Restored. Restart BBCF if it is running.
pause
