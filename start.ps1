# Porvabet - aggiorna tutto e avvia il sito (Windows)
#
# NON serve aprire questo file: fai doppio clic su Porvabet.cmd, che lo esegue.
#
# Cosa fa, nell'ordine:
#   1. La prima volta su questo PC: la preparazione iniziale (setup.ps1).
#   2. Scarica da GitHub la versione nuova del programma.
#   3. Aggiorna le librerie (solo se sono cambiate) e le tabelle del database.
#   4. Scarica risultati, prossime partite e quote.
#   5. Avvia il sito e apre il browser.
#
# Se un aggiornamento non riesce, lo dice e va avanti con quello che c'e' gia'.
# Si ferma solo quando il sito non potrebbe funzionare.
#
# Solo caratteri ASCII in questo file: Windows PowerShell 5.1 sbaglia gli accenti.

param([switch]$AfterUpdate)  # uso interno: rilancio dopo aver scaricato la versione nuova

$ErrorActionPreference = "Stop"
$root = $PSScriptRoot
$backend = Join-Path $root "backend"
$frontend = Join-Path $root "frontend"
$venvPython = Join-Path $backend ".venv/Scripts/python.exe"
$problems = New-Object System.Collections.Generic.List[string]

# Python: testo subito a schermo e accenti giusti.
$env:PYTHONUNBUFFERED = "1"
$env:PYTHONUTF8 = "1"

function Write-Step($msg) { Write-Host ""; Write-Host "==> $msg" -ForegroundColor Cyan }
function Write-Ok($msg) { Write-Host "    OK: $msg" -ForegroundColor Green }

function Add-Problem($msg) {
    Write-Host "    ATTENZIONE: $msg" -ForegroundColor Yellow
    $problems.Add($msg)
}

function Stop-Porvabet($msg, [string[]]$help) {
    Write-Host ""
    Write-Host "    ERRORE: $msg" -ForegroundColor Red
    foreach ($line in $help) { Write-Host "    $line" }
    Write-Host ""
    Read-Host "Porvabet non e' partito. Premi INVIO per chiudere" | Out-Null
    exit 1
}

function Test-Command($name) { return [bool](Get-Command $name -ErrorAction SilentlyContinue) }

function Test-Port($port) {
    $client = New-Object System.Net.Sockets.TcpClient
    try { return $client.ConnectAsync("127.0.0.1", $port).Wait(1000) } catch { return $false } finally { $client.Dispose() }
}

function Wait-ForPort($port, $seconds) {
    for ($i = 0; $i -lt $seconds; $i++) {
        if (Test-Port $port) { return $true }
        Start-Sleep -Seconds 1
    }
    return $false
}

# Le librerie si reinstallano solo quando cambia il file che le elenca: piu' veloce,
# e senza internet il sito parte lo stesso.
function Get-Fingerprint($file) { return (Get-FileHash $file -Algorithm SHA256).Hash }
function Test-Installed($file, $marker) {
    return (Test-Path $marker) -and ((Get-Content $marker -Raw).Trim() -eq (Get-Fingerprint $file))
}

# Nota sui comandi esterni (git, pip, npm): mai "2>&1" o "2>$null". In PowerShell 5.1
# trasformano un semplice avviso in un errore che ferma lo script.
function Update-Program {
    if (-not (Test-Path (Join-Path $root ".git"))) {
        Add-Problem "Questa cartella non e' collegata a GitHub (scaricata come zip?): il programma non si aggiorna da solo."
        return $false
    }
    if (-not (Test-Command "git")) {
        Add-Problem "Git non e' installato: il programma non si aggiorna da solo. Si scarica da https://git-scm.com/download/win"
        return $false
    }
    $before = git -C $root rev-parse HEAD
    $branch = git -C $root symbolic-ref -q --short HEAD
    $upstream = ""
    if ($branch) { $upstream = git -C $root for-each-ref "--format=%(upstream:short)" "refs/heads/$branch" }
    if (-not $upstream) {
        Add-Problem "Non so da quale versione su GitHub aggiornare: uso il programma cosi' com'e'."
        return $false
    }
    git -C $root fetch --quiet | Out-Host
    if ($LASTEXITCODE -ne 0) {
        Add-Problem "Non riesco a scaricare da GitHub (internet assente, o accesso a GitHub scaduto): uso la versione del programma gia' presente."
        return $false
    }
    # File che npm e il sito riscrivono da soli: nessuna modifica tua va persa.
    foreach ($file in git -C $root diff --name-only -- frontend/package-lock.json frontend/next-env.d.ts frontend/tsconfig.json) {
        git -C $root checkout --quiet -- $file | Out-Host
    }
    git -C $root merge --quiet --ff-only $upstream | Out-Host
    if ($LASTEXITCODE -ne 0) {
        $changed = @(git -C $root diff --name-only HEAD) -join ", "
        if ($changed) {
            Add-Problem "Programma non aggiornato: su questo PC sono stati modificati dei file ($changed). Per buttare via quelle modifiche apri PowerShell in questa cartella, scrivi 'git checkout -- .' e riavvia."
        } else {
            Add-Problem "Programma non aggiornato: la copia su questo PC e' diversa da quella su GitHub. Uso quella di questo PC."
        }
        return $false
    }
    if ((git -C $root rev-parse HEAD) -eq $before) {
        Write-Ok "Hai gia' l'ultima versione."
        return $false
    }
    Write-Ok "Scaricata la versione nuova."
    return $true
}

function Update-Libraries {
    $list = Join-Path $backend "pyproject.toml"
    $marker = Join-Path $backend ".venv/porvabet-librerie.txt"
    if (Test-Installed $list $marker) {
        Write-Ok "Librerie del motore gia' aggiornate."
    } else {
        Write-Host "    Installo le librerie del motore (la prima volta qualche minuto)..."
        & $venvPython -m pip install --quiet --disable-pip-version-check -e $backend
        if ($LASTEXITCODE -ne 0) {
            Stop-Porvabet "Non sono riuscito a installare le librerie del motore." @(
                "Di solito e' la connessione internet: controllala e riavvia Porvabet.",
                "Il motivo esatto e' scritto qui sopra.")
        }
        Set-Content $marker (Get-Fingerprint $list)
        Write-Ok "Librerie del motore aggiornate."
    }

    $list = Join-Path $frontend "package-lock.json"
    $marker = Join-Path $frontend "node_modules/porvabet-librerie.txt"
    if (Test-Installed $list $marker) {
        Write-Ok "Librerie del sito gia' aggiornate."
    } else {
        Write-Host "    Installo le librerie del sito (la prima volta qualche minuto)..."
        Push-Location $frontend
        & $npm ci --no-audit --no-fund --loglevel=error
        $failed = $LASTEXITCODE -ne 0
        Pop-Location
        if ($failed) {
            Stop-Porvabet "Non sono riuscito a installare le librerie del sito." @(
                "Controlla la connessione internet, chiudi le altre finestre di Porvabet e riavvia.",
                "Il motivo esatto e' scritto qui sopra.")
        }
        Set-Content $marker (Get-Fingerprint $list)
        Write-Ok "Librerie del sito aggiornate."
    }
}

function Start-Window($title, $folder, $command) {
    Start-Process powershell -WorkingDirectory $folder -ArgumentList @(
        "-NoProfile", "-NoExit", "-Command", "`"`$Host.UI.RawUI.WindowTitle = '$title'; $command`"")
}

# Qualunque errore non previsto: niente finestra che si chiude da sola.
trap {
    Stop-Porvabet "Qualcosa e' andato storto: $($_.Exception.Message)" @(
        "Riga $($_.InvocationInfo.ScriptLineNumber) di start.ps1. Riprova; se ricapita, copia questo messaggio.")
}

Write-Host "=================================================="
Write-Host " Porvabet"
Write-Host "=================================================="

# --- 1. Preparazione iniziale, solo la prima volta ---------------------------
if (-not (Test-Path $venvPython) -or -not (Test-Path (Join-Path $backend ".env"))) {
    Write-Step "Primo avvio su questo PC: preparazione iniziale"
    & (Join-Path $root "setup.ps1")
    if ($LASTEXITCODE -ne 0) {
        Stop-Porvabet "La preparazione iniziale non e' finita." @("Segui le indicazioni qui sopra, poi riavvia Porvabet.")
    }
}
if (-not (Test-Command "node")) {
    Stop-Porvabet "Node.js non trovato." @("Installalo da https://nodejs.org/ (versione LTS), poi riavvia Porvabet.")
}
$npm = if (Test-Command "npm.cmd") { "npm.cmd" } else { "npm" }
$envLocal = Join-Path $frontend ".env.local"
if (-not (Test-Path $envLocal)) { Copy-Item (Join-Path $frontend ".env.local.example") $envLocal }

# --- 2. Programma e librerie --------------------------------------------------
$alreadyRunning = (Test-Port 8000) -or (Test-Port 3000)
if ($alreadyRunning) {
    Write-Step "Programma"
    Add-Problem "Porvabet e' gia' aperto: aggiorno solo risultati e quote. Per aggiornare anche il programma chiudi le sue finestre e riavvia."
} else {
    if (-not $AfterUpdate) {
        Write-Step "Cerco una versione nuova del programma su GitHub"
        if (Update-Program) {
            # Anche questo script puo' essere cambiato: riparte da quello nuovo.
            & $PSCommandPath -AfterUpdate
            exit $LASTEXITCODE
        }
    }
    Write-Step "Controllo le librerie"
    Update-Libraries
}

# --- 3. Database ----------------------------------------------------------------
Write-Step "Controllo il database"
if (-not (Test-Port 5432)) {
    Stop-Porvabet "PostgreSQL (il database) e' spento." @(
        "Premi il tasto Windows, scrivi 'Servizi' e aprilo. Cerca 'postgresql-x64-...',",
        "tasto destro -> Avvia. Poi riavvia Porvabet.")
}
Push-Location $backend
if (-not $alreadyRunning) {
    & $venvPython -m alembic upgrade head
    if ($LASTEXITCODE -ne 0) {
        Pop-Location
        Stop-Porvabet "Non sono riuscito ad aggiornare le tabelle del database." @(
            "Se sopra leggi 'password authentication failed', la riga DATABASE_URL in backend\.env e' sbagliata.",
            "Altrimenti riavvia Porvabet; se ricapita, copia il messaggio qui sopra.")
    }
    Write-Ok "Database pronto."
}

# --- 4. Risultati e quote ---------------------------------------------------------
Write-Step "Scarico risultati, prossime partite e quote (circa un minuto)"
& $venvPython scripts/update_data.py
$dataFailed = $LASTEXITCODE -ne 0
Pop-Location
if ($dataFailed) {
    Add-Problem "Non tutti i dati sono stati scaricati: internet assente, oppure football-data.co.uk non risponde. Il sito usa quelli che ha gia' e dice quanto sono vecchi."
} else {
    Write-Ok "Dati aggiornati."
}

# --- 5. Sito ------------------------------------------------------------------------
Write-Step "Avvio il sito"
if (-not (Test-Port 8000)) {
    Start-Window "Porvabet - motore (non chiudere)" $backend "& '.venv/Scripts/python.exe' -m uvicorn app.main:app --host 127.0.0.1 --port 8000"
    if (-not (Wait-ForPort 8000 120)) {
        Stop-Porvabet "Il motore non e' partito entro 2 minuti." @("Il motivo e' scritto nella finestra 'Porvabet - motore'.")
    }
}
if (-not (Test-Port 3000)) {
    Start-Window "Porvabet - sito (non chiudere)" $frontend "& $npm run dev"
    if (-not (Wait-ForPort 3000 120)) {
        Stop-Porvabet "Il sito non e' partito entro 2 minuti." @("Il motivo e' scritto nella finestra 'Porvabet - sito'.")
    }
}
Start-Process "http://localhost:3000"

Write-Host ""
Write-Host "=================================================="
Write-Host " Porvabet e' in funzione: http://localhost:3000" -ForegroundColor Green
Write-Host "=================================================="
if ($problems.Count -gt 0) {
    Write-Host "Da sapere:" -ForegroundColor Yellow
    foreach ($problem in $problems) { Write-Host " - $problem" -ForegroundColor Yellow }
    Write-Host ""
}
Write-Host "Nel sito premi AGGIORNA ANALISI per ricalcolare con i dati appena scaricati."
Write-Host "Lascia aperte le finestre 'motore' e 'sito'; per spegnere Porvabet, chiudile."
Read-Host "Premi INVIO per chiudere questa finestra" | Out-Null
exit 0
