@echo off
cd /d "%~dp0"
title Hasta Gecmisi - Kurulum
echo.
echo  HASTA GECMISI - KURULUM (bir kez calistirilir)
echo  ----------------------------------------------
echo.
where python >nul 2>nul
if errorlevel 1 (
    echo  Python bulunamadi. https://www.python.org adresinden Python 3 kurun;
    echo  kurulumda "Add python.exe to PATH" kutusunu isaretleyin. Sonra bu dosyayi tekrar calistirin.
    echo.
    pause
    exit /b 1
)
echo  Gerekli bilesenler kuruluyor (internet gerekir, birkac dakika surebilir)...
python -m pip install --disable-pip-version-check -q -r requirements.txt
if errorlevel 1 (
    echo.
    echo  Bilesenler kurulamadi. Internet baglantisini kontrol edip tekrar deneyin.
    pause
    exit /b 1
)
python -m hastagecmisi.launcher --kurulum
if errorlevel 1 (
    echo.
    echo  Masaustu kisayolu olusturulamadi. Programi HastaGecmisi.pyw dosyasina cift tiklayarak acabilirsiniz.
    pause
)
echo.
echo  Kurulum tamam. Bundan sonra masaustundeki "Hasta Gecmisi" simgesine cift tiklayin.
echo  Program aciliyor...
start "" pythonw "%~dp0HastaGecmisi.pyw"
timeout /t 4 >nul
