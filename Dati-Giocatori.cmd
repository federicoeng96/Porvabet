@echo off
rem Porvabet: doppio clic qui per scaricare i dati sui giocatori da BSD (in prova).
title Porvabet - dati sui giocatori
if not exist "%~dp0bsd.ps1" (echo Non trovo bsd.ps1: avvia prima Porvabet.cmd, che scarica la versione nuova. & pause & exit /b 1)
powershell.exe -NoProfile -ExecutionPolicy Bypass -File "%~dp0bsd.ps1" & exit /b
