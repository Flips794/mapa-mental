@echo off
where python >nul 2>&1 || where py >nul 2>&1 || (
  echo Python nao encontrado. Instale em https://www.python.org/downloads/ marcando "Add Python to PATH".
  pause
  exit /b 1
)
set "DEST=%APPDATA%\Microsoft\Windows\Start Menu\Programs\Startup\MonitorConcursos.vbs"
> "%DEST%" echo Set sh = CreateObject("WScript.Shell")
>> "%DEST%" echo sh.Run "cmd /c ""%~dp0iniciar.bat""", 0, False
echo Pronto! O monitor vai rodar sozinho toda vez que voce ligar/entrar no Windows
echo e abrir o relatorio no navegador.
pause
