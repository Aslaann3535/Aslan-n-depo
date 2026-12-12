@echo off
setlocal
REM FILESCOPE - Windows EXE olusturma betigi
REM Kullanim: build_exe.bat   (Python 3.12+ yuklu olmali)
cd /d "%~dp0"

echo [1/5] Sanal ortam hazirlaniyor...
if not exist .venv (
    py -3 -m venv .venv || goto :error
)
call .venv\Scripts\activate.bat || goto :error

echo [2/5] Bagimliliklar yukleniyor...
python -m pip install --upgrade pip >nul
python -m pip install -r requirements.txt || goto :error

echo [3/5] Testler calistiriliyor...
python -m pytest tests -q || goto :error

echo [4/5] Uygulama ikonu uretiliyor...
python tools\make_icon.py || goto :error

echo [5/5] PyInstaller ile EXE olusturuluyor...
python -m PyInstaller --noconfirm --clean filescope.spec || goto :error

echo.
echo Tamamlandi:  dist\FILESCOPE\FILESCOPE.exe
echo (Tum "dist\FILESCOPE" klasorunu tasiyabilirsiniz. Veriler %%LOCALAPPDATA%%\FILESCOPE altinda saklanir.)
exit /b 0

:error
echo.
echo HATA: Derleme basarisiz oldu.
exit /b 1
