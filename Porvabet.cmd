@echo off
rem Porvabet: doppio clic qui per aggiornare tutto e avviare il sito.
rem Un comando per riga, con la sua uscita: GitHub puo' sostituire questo file mentre gira.
title Porvabet
if not exist "%~dp0start.ps1" (echo Non trovo start.ps1: se hai scaricato uno zip, estrai tutta la cartella e riprova. & pause & exit /b 1)
powershell.exe -NoProfile -ExecutionPolicy Bypass -File "%~dp0start.ps1" & exit /b
