@echo off
cd /d "C:\Users\piard\Desktop\TrawmaProject"
title Trawma - Multi-Asset Sentinel (Paper Trading Only)
color 0b
echo ======================================================================
echo  TRAWMA v1.0 ORDER FLOW TICARET SISTEMI BASLATILIYOR (PAPER MOD)...
echo  - Mod: Paper Trading (Gercek MT5 Emir Iletimi Kalici Olarak Kapali)
echo  - Izleme: --scan-all (--interval-sec 15)
echo ======================================================================

set PYTHON_EXE=C:\Users\piard\AppData\Local\Programs\Python\Python312\python.exe

"%PYTHON_EXE%" -u run_pipeline.py --scan-all --watch --interval-sec 15 --execute-mode paper

pause
