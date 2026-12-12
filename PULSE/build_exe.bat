@echo off
REM PULSE -> tek dosya EXE (PyInstaller). Windows'ta, proje klasorunde calistirin.
setlocal
cd /d "%~dp0"
python -m pip install -r requirements.txt || goto :err
python tools\make_icon.py
python -m PyInstaller --noconfirm --clean pulse.spec || goto :err
echo.
echo Tamam: dist\PULSE.exe
echo Not: EXE standart kullanici olarak acilir. Yonetici gerektiren ozellikler icin sag tik ^> Yonetici olarak calistir.
exit /b 0
:err
echo HATA: derleme basarisiz.
exit /b 1
