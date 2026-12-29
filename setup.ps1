# Porvabet - Setup iniziale per Windows (PowerShell)
#
# NON serve aprire questo file: fai doppio clic su Porvabet.cmd, che lo esegue
# da solo la prima volta e poi completa il resto (librerie, tabelle, dati).
#
# Prepara: controllo dei programmi necessari, ambiente Python, database, chiavi.
# Si puo' rieseguire senza problemi: salta i passi gia' fatti.

$ErrorActionPreference = "Stop"
$root = $PSScriptRoot

function Write-Step($msg) {
    Write-Host ""
    Write-Host "==> $msg" -ForegroundColor Cyan
}

function Write-Ok($msg) {
    Write-Host "    OK: $msg" -ForegroundColor Green
}

function Write-Warn($msg) {
    Write-Host "    ATTENZIONE: $msg" -ForegroundColor Yellow
}

function Write-Fail($msg) {
    Write-Host "    ERRORE: $msg" -ForegroundColor Red
}

# In Windows PowerShell 5.1 "2>&1" con "Stop" ferma lo script al primo avviso.
function Get-NativeOutput($command) {
    $ErrorActionPreference = "Continue"
    return (& $command 2>&1 | Out-String).Trim()
}

function Test-Command($name) {
    return [bool](Get-Command $name -ErrorAction SilentlyContinue)
}

Write-Host "=================================================="
Write-Host " Porvabet - Setup iniziale"
Write-Host "=================================================="

# --- 1. Prerequisiti ---------------------------------------------------
Write-Step "Controllo prerequisiti (Python, Node.js, PostgreSQL)"

$pythonCmd = $null
foreach ($candidate in @("python", "py")) {
    if (Test-Command $candidate) {
        $verOutput = Get-NativeOutput { & $candidate --version }
        if ($verOutput -match "Python (\d+)\.(\d+)") {
            $major = [int]$Matches[1]; $minor = [int]$Matches[2]
            if ($major -gt 3 -or ($major -eq 3 -and $minor -ge 11)) {
                $pythonCmd = $candidate
                Write-Ok "Python trovato: $verOutput ($candidate)"
                break
            } else {
                Write-Warn "$candidate e' $verOutput, ma serve Python 3.11 o superiore."
            }
        }
    }
}
if (-not $pythonCmd) {
    Write-Fail "Python 3.11+ non trovato."
    Write-Host "    Scaricalo da https://www.python.org/downloads/ (durante l'installazione,"
    Write-Host "    spunta 'Add python.exe to PATH'), poi riavvia Porvabet."
    exit 1
}

if (-not (Test-Command "node")) {
    Write-Fail "Node.js non trovato."
    Write-Host "    Scaricalo da https://nodejs.org/ (versione LTS, va bene qualunque versione 20 o piu' recente),"
    Write-Host "    poi riavvia Porvabet."
    exit 1
} else {
    $nodeVer = (node --version) -replace "v", ""
    $nodeMajor = [int]($nodeVer.Split(".")[0])
    if ($nodeMajor -lt 20) {
        Write-Warn "Node.js $nodeVer trovato, ma questo progetto e' stato testato con Node 20+. Puo' comunque funzionare."
    } else {
        Write-Ok "Node.js trovato: v$nodeVer"
    }
}

$psqlFound = Test-Command "psql"
if (-not $psqlFound) {
    Write-Fail "PostgreSQL (comando 'psql') non trovato nel PATH."
    Write-Host "    Se non hai ancora installato PostgreSQL: scaricalo da"
    Write-Host "    https://www.postgresql.org/download/windows/ (versione 16), durante"
    Write-Host "    l'installazione ricorda la password che scegli per l'utente 'postgres'."
    Write-Host "    Se lo hai gia' installato ma 'psql' non si trova, aggiungi al PATH la cartella"
    Write-Host "    tipo 'C:\Program Files\PostgreSQL\16\bin' (Impostazioni di sistema -> Variabili"
    Write-Host "    d'ambiente -> Path), poi riavvia Porvabet."
    exit 1
} else {
    Write-Ok "PostgreSQL (psql) trovato nel PATH."
}

# --- 2. Ambiente virtuale Python ------------------------------------------
Write-Step "Preparazione ambiente Python"
Set-Location "$root\backend"

if (-not (Test-Path ".venv")) {
    Write-Host "    Creo l'ambiente virtuale Python in backend\.venv ..."
    & $pythonCmd -m venv .venv
} else {
    Write-Ok "Ambiente virtuale gia' presente (backend\.venv)."
}

$venvPython = "$root\backend\.venv\Scripts\python.exe"
if (-not (Test-Path $venvPython)) {
    Write-Fail "Creazione dell'ambiente virtuale fallita: $venvPython non trovato."
    exit 1
}
Write-Ok "Ambiente Python pronto."

# --- 3. Database PostgreSQL ---------------------------------------------
Write-Step "Preparazione database PostgreSQL"
Write-Host "    Ora verranno creati l'utente e i database 'porvabet'/'porvabet_test'"
Write-Host "    (se non esistono gia')."
Write-Host "    Se richiesto, inserisci la password dell'utente PostgreSQL 'postgres'"
Write-Host "    (quella scelta durante l'installazione di PostgreSQL)."
Write-Host ""

# Un solo script SQL invece di 3 comandi CREATE separati: controlla prima se
# ruolo/database esistono gia' (query di sistema, mai testo d'errore) e crea
# solo quello che manca. Questo e' l'unico modo davvero affidabile di essere
# idempotenti: il vecchio approccio si basava sul fatto che l'errore di
# PostgreSQL per "esiste gia'" contenesse la frase inglese "already exists" -
# ma PostgreSQL traduce i suoi messaggi nella lingua del sistema operativo, e
# su un Windows in italiano il messaggio reale e' diverso (es. "il ruolo
# esiste gia'"), quindi il controllo falliva silenziosamente e lo script si
# fermava con un errore anche se non c'era nulla di rotto. Verificato con un
# vero PostgreSQL: eseguito due volte di seguito, la seconda volta non crea
# nulla e non genera alcun errore.
$dbSetupSql = @'
DO $do$
BEGIN
   IF NOT EXISTS (SELECT FROM pg_roles WHERE rolname = 'porvabet') THEN
      CREATE ROLE porvabet WITH LOGIN PASSWORD 'porvabet_dev' SUPERUSER;
   END IF;
END
$do$;

SELECT 'CREATE DATABASE porvabet OWNER porvabet' WHERE NOT EXISTS (SELECT FROM pg_database WHERE datname = 'porvabet')
\gexec

SELECT 'CREATE DATABASE porvabet_test OWNER porvabet' WHERE NOT EXISTS (SELECT FROM pg_database WHERE datname = 'porvabet_test')
\gexec
'@

# \gexec funziona in modo affidabile solo leggendo da un vero file di script
# (-f), non passando piu' comandi -c separati (verificato: con -c multipli
# \gexec non esegue il comando generato, fallisce silenziosamente) - da qui
# il file temporaneo invece di una singola riga -c.
$dbSetupSqlPath = Join-Path $env:TEMP "porvabet_db_setup_$PID.sql"
Set-Content -Path $dbSetupSqlPath -Value $dbSetupSql -Encoding ASCII
$psqlOutput = Get-NativeOutput { & psql -U postgres -h localhost -v ON_ERROR_STOP=1 -f $dbSetupSqlPath }
$dbOk = ($LASTEXITCODE -eq 0)
Remove-Item $dbSetupSqlPath -ErrorAction SilentlyContinue

if (-not $dbOk) {
    Write-Fail "Preparazione database non completata - vedi i messaggi sopra."
    Write-Host "    Dettaglio: $psqlOutput"
    Write-Host "    Errore comune: 'password authentication failed for user postgres' significa"
    Write-Host "    che la password inserita non e' quella giusta per l'utente postgres - riprova."
    Write-Host "    Errore comune: 'connection refused' o 'server non risponde' significa che il"
    Write-Host "    servizio PostgreSQL non e' avviato - apri 'Servizi' di Windows (cerca 'Servizi'"
    Write-Host "    nel menu Start), trova un servizio che inizia con 'postgresql-x64-', e verifica"
    Write-Host "    che sia 'In esecuzione' (se non lo e', tasto destro -> Avvia)."
    exit 1
} else {
    Write-Ok "Database pronti (porvabet, porvabet_test) - creati se mancanti, lasciati invariati se gia' presenti."
}

# --- 4. File .env --------------------------------------------------------
Write-Step "Configurazione backend\.env"
$envPath = "$root\backend\.env"
if (-not (Test-Path $envPath)) {
    Copy-Item "$root\backend\.env.example" $envPath
    Write-Warn "Creato backend\.env da .env.example - ora si aprira' con Blocco Note."
    Write-Host "    Le chiavi sono tutte facoltative: puoi lasciarle vuote e chiudere."
    Write-Host "    DATABASE_URL e' gia' corretto per il database appena creato, non toccarlo."
    Write-Host ""
    Start-Process notepad.exe $envPath
    Read-Host "    Premi INVIO qui nel terminale quando hai salvato e chiuso Blocco Note" | Out-Null
} else {
    Write-Ok "backend\.env gia' presente - non lo tocco (per non perdere le tue chiavi)."
}

Set-Location $root
Write-Host ""
Write-Ok "Preparazione iniziale completata."
exit 0
