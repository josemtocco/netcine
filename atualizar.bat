@echo off
chcp 65001 >nul
cd /d "%~dp0"
echo ==== Netcine IPTV: atualizando listas ====
where ffmpeg >nul 2>nul
if errorlevel 1 (
  echo [AVISO] ffmpeg nao encontrado. Instale o ffmpeg para o teste real de reproducao.
)
python -m pip install -r requirements.txt
set PYTHONUNBUFFERED=1
python scripts\atualizar.py
if errorlevel 1 (
  echo [ERRO] Falha na atualizacao.
  pause
  exit /b 1
)
echo.
echo Listas geradas: netcine.m3u e canais_ao_vivo.m3u
pause
