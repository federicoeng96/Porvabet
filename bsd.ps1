# Porvabet - scarica i dati sui giocatori da Bzzoiro Sports Data (BSD) e scrive un rapporto
#
# NON serve aprire questo file: fai doppio clic su Dati-Giocatori.cmd, che lo esegue.
#
# La chiave sta solo in backend\.env: qui si controlla che ci sia, senza mai mostrarla.
# Si puo' interrompere quando si vuole: la volta dopo riparte da dove era arrivato.
# Il sito non usa questi dati e puo' restare aperto.
#
# Solo caratteri ASCII in questo file: Windows PowerShell 5.1 sbaglia gli accenti.

$ErrorActionPreference = "Stop"
$backend = Join-Path $PSScriptRoot "backend"
$venvPython = Join-Path $backend ".venv/Scripts/python.exe"
$envFile = Join-Path $backend ".env"
$report = Join-Path $PSScriptRoot "rapporto_bsd.txt"

# Python: testo subito a schermo e accenti giusti.
$env:PYTHONUNBUFFERED = "1"
$env:PYTHONUTF8 = "1"

function Stop-Here($msg, [string[]]$help) {
    Write-Host ""
    Write-Host "    ERRORE: $msg" -ForegroundColor Red
    foreach ($line in $help) { Write-Host "    $line" }
    Write-Host ""
    Read-Host "Premi INVIO per chiudere" | Out-Null
    exit 1
}

function Test-Port($port) {
    $client = New-Object System.Net.Sockets.TcpClient
    try { return $client.ConnectAsync("127.0.0.1", $port).Wait(1000) } catch { return $false } finally { $client.Dispose() }
}

function Test-Key { return [bool](Select-String -Path $envFile -Pattern '^\s*BSD_API_KEY\s*=\s*\S' -Quiet) }

trap {
    Stop-Here "Qualcosa e' andato storto: $($_.Exception.Message)" @(
        "Riga $($_.InvocationInfo.ScriptLineNumber) di bsd.ps1. Riprova; se ricapita, copia questo messaggio.")
}

Write-Host "=================================================="
Write-Host " Porvabet - dati sui giocatori (BSD, in prova)"
Write-Host "=================================================="
Write-Host ""

if (-not (Test-Path $venvPython) -or -not (Test-Path $envFile)) {
    Stop-Here "Porvabet non e' ancora pronto su questo PC." @("Avvia prima Porvabet.cmd, poi torna qui.")
}
if (-not (Test-Port 5432)) {
    Stop-Here "PostgreSQL (il database) e' spento." @(
        "Premi il tasto Windows, scrivi 'Servizi' e aprilo. Cerca 'postgresql-x64-...',",
        "tasto destro -> Avvia. Poi riprova.")
}

# --- Chiave ---------------------------------------------------------------------
if (-not (Test-Key)) {
    if (-not (Select-String -Path $envFile -Pattern '^\s*BSD_API_KEY\s*=' -Quiet)) {
        [System.IO.File]::AppendAllText($envFile, "`r`nBSD_API_KEY=`r`n")
    }
    Write-Host "Manca la chiave BSD. Adesso si apre il file backend\.env con Blocco Note:"
    Write-Host "  1. vai in fondo, alla riga BSD_API_KEY="
    Write-Host "  2. incolla la chiave subito dopo il segno =, senza spazi"
    Write-Host "  3. salva (CTRL+S) e torna in questa finestra"
    Write-Host ""
    Write-Host "Non hai la chiave? E' gratis: registrati su https://sports.bzzoiro.com/register/ ,"
    Write-Host "premi il link nell'email di conferma e copia la chiave dalla tua pagina."
    Write-Host ""
    Start-Process notepad.exe "`"$envFile`""
    Read-Host "Quando hai salvato, premi INVIO" | Out-Null
    if (-not (Test-Key)) {
        Stop-Here "La riga BSD_API_KEY= e' ancora vuota." @("Controlla di aver salvato il file, poi riprova.")
    }
}

# --- Dati e rapporto ----------------------------------------------------------------
Push-Location $backend
& $venvPython -m alembic upgrade head
if ($LASTEXITCODE -ne 0) {
    Pop-Location
    Stop-Here "Non sono riuscito a preparare le tabelle del database." @(
        "Avvia Porvabet.cmd: se anche lui segnala il problema, segui le sue indicazioni.")
}
Write-Host "Scarico i dati. Puo' volerci piu' di un'ora: lascia aperta la finestra e il PC acceso."
Write-Host "Se la chiudi non perdi nulla: la prossima volta riparte da qui."
Write-Host ""
& $venvPython scripts/bsd_players.py
$failed = $LASTEXITCODE -ne 0
Pop-Location

Write-Host "=================================================="
if ($failed) {
    Write-Host " Non e' andato tutto bene: leggi la riga FERMO qui sopra." -ForegroundColor Yellow
    Write-Host " Per cambiare la chiave apri con Blocco Note: $envFile"
} else {
    Write-Host " Fatto. Il rapporto si apre adesso con Blocco Note:" -ForegroundColor Green
    Write-Host " CTRL+A, CTRL+C, e incollalo nella chat. Non contiene la chiave."
    Start-Process notepad.exe "`"$report`""
}
Write-Host "=================================================="
Read-Host "Premi INVIO per chiudere" | Out-Null
exit 0
