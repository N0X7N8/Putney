@echo off
chcp 65001 >nul
echo ============================================
echo  Сборка Putney: putney.py -^> putney.exe
echo ============================================
echo.

where python >nul 2>nul
if errorlevel 1 (
    echo [ОШИБКА] Python не найден. Установи его с python.org
    echo и поставь галочку "Add Python to PATH" при установке.
    pause
    exit /b 1
)

echo [1/3] Проверяю PyInstaller...
python -m pip show pyinstaller >nul 2>nul
if errorlevel 1 (
    echo       PyInstaller нет, ставлю...
    python -m pip install --upgrade pip >nul
    python -m pip install pyinstaller
    if errorlevel 1 (
        echo [ОШИБКА] Не удалось установить PyInstaller. Проверь интернет.
        pause
        exit /b 1
    )
)

echo [2/3] Собираю putney.exe (один файл, консоль)...
python -m PyInstaller --onefile --clean --noconfirm --name putney putney.py
if errorlevel 1 (
    echo [ОШИБКА] Сборка не удалась — смотри сообщения выше.
    pause
    exit /b 1
)

echo [3/3] Готово!
echo.
echo   Результат: dist\putney.exe
echo   Проверь его: открой cmd в папке dist и набери  putney
echo.
echo   Дальше: открой PutneySetup.iss в Inno Setup и нажми Compile —
echo   получишь установщик PutneySetup.exe в папке Output.
echo.
pause
