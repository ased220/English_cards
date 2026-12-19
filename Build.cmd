@echo off
setlocal
chcp 65001 >nul
pushd "%~dp0" || exit /b 1
echo Поиск Python с поддержкой Tkinter...
py -3 -c "import tkinter, venv, sys; sys.exit(sys.version_info[:2] < (3, 10))" >nul 2>&1
if not errorlevel 1 goto launcher
python -c "import tkinter, venv, sys; sys.exit(sys.version_info[:2] < (3, 10))" >nul 2>&1
if errorlevel 1 goto missing
python build_windows.py
goto result
:launcher
py -3 build_windows.py
:result
if errorlevel 1 goto failed
echo Готово. Приложение находится рядом с Build.cmd.
goto finish
:missing
echo Не найден Python 3.10 или новее с Tkinter.
echo Установите Python с https://www.python.org/downloads/windows/
echo Включите pip и Tcl/Tk. Затем снова откройте Build.cmd.
goto finish
:failed
echo Сборка не завершена. Проверьте подключение к интернету и сообщение выше.
:finish
popd
pause
