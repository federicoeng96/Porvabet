# Fonti dati — valutazione e stato di implementazione

## Uso previsto — nota permanente

**Questo strumento è e resterà a uso esclusivamente personale dell'utente
proprietario del progetto. Non verrà mai distribuito, venduto, condiviso con
terzi né reso disponibile ad altri utenti in nessuna forma.** Questa nota
vale per tutte le valutazioni di rischio in questo documento: dove una
clausola ToS distingue (esplicitamente o implicitamente) tra consultazione/uso
personale e ridistribuzione/uso commerciale/servizio a terzi, il contesto reale
di questo progetto è sempre il primo, mai il secondo — **nessuna
ridistribuzione, nessun terzo esposto**. Questo abbassa il rischio pratico di
violazione (chi farebbe valere un ToS contro un uso privato non distribuito?),
ma **non elimina il rischio contrattuale residuo**: se un domani un ToS
vietasse esplicitamente anche il solo uso personale a scopo di scommessa (non
solo la ridistribuzione), quel rischio resterebbe intatto e andrebbe
rivalutato — non va confuso con un generico "rischio basso" indifferenziato.
Ogni fonte di categoria B sotto riporta questa distinzione esplicitamente,
non la assume.

Metodologia: ogni fonte sotto è stata verificata (in questa sessione di sviluppo)
tramite ricerca web (WebFetch/WebSearch, che instradano diversamente dal proxy di
rete sandboxato usato dal codice applicativo — v. nota di ambiente in
ARCHITECTURE.md) e non per assunzione. Dove la verifica è stata solo parziale
(pagina non raggiungibile direttamente, solo corroborata da fonti secondarie), è
segnalato esplicitamente come "confidenza media/bassa — da riverificare" invece
di essere presentato come fatto accertato.

**Aggiornamento**: a metà sviluppo l'ambiente sandbox ha ricevuto accesso di rete
reale (la policy dell'ambiente è stata cambiata dall'utente). Da quel momento,
football-data.co.uk è stato verificato con un fetch HTTP diretto (non solo
tramite WebFetch/ricerca) e usato per un'ingestione reale di 7.600 partite
(10 stagioni Premier League + 10 stagioni Serie A, 2015/16–2024/25) — la sezione
dedicata sotto è stata aggiornata di conseguenza. Le altre fonti non ancora
implementate/verificate restano come descritte (nessuna verifica aggiuntiva
effettuata per loro in questa sessione).

Legenda categoria (usata anche nel codice, `app.models.enums.DataSourceCategory`
e `app/ingestion/source_registry.py`):
- **A** — Utilizzabile senza riserve particolari (ToS compatibili, gratuita).
- **B** — Utilizzabile solo per uso personale non commerciale — rischio accettato esplicitamente dall'utente.
- **C** — Da NON implementare come provider dati diretto — solo interfaccia astratta.
- **D** — API ufficiale e documentata, accesso via account personale dell'utente — nessun rischio ToS/scraping da classificare (diversa per natura da A/B/C, non solo per livello di rischio).

---

## Categoria A — Utilizzabili senza riserve

### football-data.co.uk — **fonte primaria di questo progetto**

> **Condizioni d'uso e novità, lette il 29/12/2026.**
> - **Solo privati.** La pagina `data.php` dichiara: "its use is intended for
>   private individuals only, NOT commerical or data training products using
>   automated bots/scrapers/AI". L'uso personale di questo progetto rientra
>   nello scopo dichiarato, ma "senza riserve" non è più esatto: niente uso
>   commerciale. `robots.txt` ammette tutti gli agenti generici ed esclude per
>   nome i crawler AI (GPTBot, ClaudeBot, Anthropic-AI, ...). Lo script va
>   quindi lanciato dall'utente sul proprio computer; la riclassificazione in
>   categoria B è una decisione lasciata all'utente.
> - **Pinnacle non più affidabile.** Dal 23/07/2025 le sue quote sono
>   "systematically out of date", apertura e chiusura, e da inizio 2026 non sono
>   più pubblicate. Il backtest le ignora da quella data
>   (`PINNACLE_UNRELIABLE_SINCE` in `app/backtest/runner.py`).
> - **Quote Over/Under fino al 2018/19** pubblicate come `BbAv>2.5`/`BbMx>2.5`
>   (fonte Betbrain): il parser non le leggeva, ora sì.
> - **xG dal 2026/27**: colonne `HxG`/`AxG`, presenti in tutte le 330 partite
>   giocate finora. Salvato in `team_stats`; non usato dal modello perché non lo
>   migliora (v. `BACKTEST_SPEC.md`). Nessuna stagione precedente lo ha.
> - **Prossime partite con quote**: `fixtures.csv`, stesse colonne dei file di
>   stagione senza i risultati, tutti i campionati insieme (colonna `Div`).
>   Aggiornato dal sito alcune volte a settimana. **Non scaricato da qui** (il sito
>   non ammette i crawler AI): il lettore è provato su un file costruito a mano con
>   le stesse colonne, il primo download reale avviene sul PC dell'utente.
> - **Orari**: sono quelli del Regno Unito, Serie A compresa. Prima venivano
>   salvati come se fossero UTC, un'ora avanti da fine marzo a fine ottobre.
> - Il dominio `www.` rimanda a `football-data.co.uk` (il client segue il
>   redirect).
> - **Ingestione attuale: 8.690 partite**, 2015/16–2025/26 complete più la
>   2026/27 in corso (170 Premier League fino al 27/12, 160 Serie A fino al
>   20/12), 70 squadre, 443.608 quote, 1X2 e O/U presenti in ogni partita.

- **Cosa offre**: CSV storici risultati + quote di più bookmaker.
- **URL**: `https://www.football-data.co.uk/mmz4281/<YYZZ>/<div>.csv` (es. `2425/E0.csv`
  per Premier League 2024/25, `2425/I1.csv` per Serie A). Nessuna chiave/login.
- **Colonne — verificate con un fetch HTTP reale** (non solo da documentazione
  secondaria) di `notes.txt` e di un CSV Premier League 2024/25 (380 righe) e
  Serie A 2024/25 (380 righe): `Div, Date, Time, HomeTeam, AwayTeam, FTHG, FTAG,
  FTR, HTHG, HTAG, HTR, Referee (assente nei file Serie A), HS, AS, HST, AST, HC,
  AC, HF, AF, HY, AY, HR, AR`, più due pannelli quote per bookmaker: uno
  **pre-chiusura** (es. `B365H/D/A`, `PSH/PSD/PSA`, `1XBH/D/A`, `BFH/D/A`,
  `MaxH/D/A`, `AvgH/D/A`, `BFEH/D/A` — raccolte il venerdì/martedì pomeriggio
  precedente) e uno di **vera chiusura**, stesso prefisso bookmaker con una "C"
  inserita (es. `B365CH/CD/CA`, `PC>2.5`/`PC<2.5`) — distinzione confermata
  testualmente da `notes.txt`: "These are for pre-closing odds... For the
  closing odds, as below but with an additional 'C' character". Il pannello
  bookmaker completo verificato (2024/25): 1XBet, Bet365, Betfair, Bet&Win,
  Pinnacle, William Hill, Market Max, Market Average, Betfair Exchange (più
  storicamente Interwetten/VC Bet/Ladbrokes/Betfred/BetMGM/BetVictor/Blue
  Square/Coral/Gamebookers/Paddy Power/Skybet/Sporting Odds/Sportingbet/Stan
  James/Stanleybet in stagioni più vecchie). Il pannello cambia nel tempo — il
  provider (`app/providers/football_data_co_uk/provider.py`) lo scopre a runtime
  contro una tabella di prefissi nota invece di assumerne uno fisso, e distingue
  esplicitamente pre-chiusura da chiusura (chiave bookmaker `"<Nome>"` vs
  `"<Nome> (closing)"`).
- **Storico**: Premier League dal 1993/94 (dettagli/quote solo da stagioni più
  recenti); aggiornato almeno due volte a settimana durante la stagione —
  confermato: il file 2024/25 di entrambi i campionati è stato scaricato con
  successo e conteneva la stagione completa (380 partite).
- **Confidenza**: **alta, verificata direttamente** — non più solo da fonti
  secondarie. Una volta ottenuto l'accesso di rete in questa sessione, sono stati
  scaricati con successo `notes.txt` e i CSV 2024/25 di entrambi i campionati, e
  sono state ingerite realmente **7.600 partite** (10 stagioni EPL + 10 stagioni
  Serie A, 2015/16–2024/25, 68 squadre, 343.072 righe di quote) tramite
  `scripts/ingest_football_data.py`.
- **Stato nel codice**: implementato e **verificato con dati reali**
  (`FootballDataCoUkProvider`), con test unitari (`tests/test_football_data_provider.py`,
  fixture sintetica ma con lo schema colonne reale incluse le colonne di
  chiusura) e con l'ingestione bulk reale eseguita e funzionante end-to-end
  (analisi, API, frontend, backtest — vedi sotto).
- **Tiri (HS/AS/HST/AST), cambio di conteggio**: in Serie A, da agosto 2018 ad agosto 2021,
  i file riportano circa 10 tiri e 5,5 in porta per squadra; prima e dopo sono circa 12,9
  e 4,2. È un altro modo di contare, non un cambio di gioco: quelle stagioni restano in
  database ma il modello dei tiri non le usa (`SERIE_A_SHOTS_BREAK`).
- **Corner/cartellini/falli (HC/AC/HY/AY/HR/AR/HF/AF)**: il parser li estrae
  da sempre, ma fino a un audit dedicato in questa sessione **venivano
  scartati silenziosamente durante l'ingestione** (mai scritti nel database,
  nonostante fossero già letti dal CSV) — bug corretto:
  `app/ingestion/match_ingestion.py` ora li persiste in `TeamMatchStats` (una
  riga per squadra per partita). Verificato: 15.200 righe popolate su 7.600
  partite reali. **Nessuna colonna quota per corner/cartellini esiste in
  questo CSV** (solo 1X2, Over/Under 2.5 gol, handicap asiatico hanno prezzi)
  — quindi questi dati alimentano un modello di probabilità reale
  (v. MODEL_SPEC.md) ma non un mercato con value/edge verificabile,
  per assenza strutturale di un prezzo di mercato, non per una scelta di
  design. **Ri-verificato dal vivo in una sessione successiva** (non solo
  ricontrollato a memoria), scaricando un CSV reale e fresco
  (`E0.csv`, stagione 2024/25, 120 colonne): l'elenco completo delle colonne
  quota è `B365`/`BW`/`BF`/`PS`/`WH`/`1XB`/`Max`/`Avg`/`BFE` per 1X2 (e le
  stesse con suffisso `C` per la chiusura), `>2.5`/`<2.5` per Over/Under gol,
  `AH*` per l'handicap asiatico — **zero colonne quota per `HC`/`AC` (corner)
  o `HY`/`AY`/`HR`/`AR` (cartellini)**, che restano solo conteggi grezzi
  osservati. Conferma quindi, con un file effettivamente scaricato adesso e
  non solo ricordato, che football-data.co.uk non è e non diventerà mai una
  fonte di quote per questi due mercati — non è un limite temporaneo di
  copertura, è la struttura stessa del formato CSV di questo fornitore.

### Regole di conteggio: dove il bookmaker può contare in un altro modo

Le probabilità di corner, cartellini, falli e tiri valgono per i conteggi di
football-data.co.uk. Il regolamento di ePlay24 **non è stato trovato**: va letto
dall'utente prima di fidarsi di una quota.

- **Cartellini.** Qui giallo e rosso valgono 1. Le [note della fonte](https://alexandrugris.github.io/assets/data_explanation.txt)
  (copia) dicono che per le partite inglesi il primo giallo non è contato quando il
  secondo diventa rosso; per gli altri campionati europei sì. Quindi un doppio giallo vale
  1 in Premier League e 2 in Serie A. Per i bookmaker il rosso vale 1 o 2 e i cartellini in
  panchina o dopo il fischio finale contano oppure no,
  [secondo l'operatore](https://www.calciomercato.com/scommesse/cartellini-significato-esempi/1605066).
- **Tiri.** La fonte non dà una definizione. Per
  [Opta](https://theanalyst.com/articles/opta-football-stats-definitions) è in porta un
  tiro che diventa gol o che il portiere para; il palo no, il tiro ribattuto no. Alcuni
  operatori contano il palo come tiro in porta; i tiri totali
  [di solito comprendono quelli ribattuti](https://www.calciomercato.com/scommesse/tiri-in-porta-totali-significato-esempi/1581601).
- **Corner.** Assegnati e battuti possono non coincidere.
- **Falli.** Il fuorigioco non è un fallo; il numero può cambiare da un fornitore di dati
  all'altro.

### API-Football (api-football.com / api-sports.io)
- **Cosa offre**: fixture, squadre, giocatori, formazioni, infortuni, statistiche —
  l'API strutturata più completa tra quelle gratuite.
- **Piano gratuito**: **100 richieste/giorno** (dato ricorrente in fonti
  secondarie, **confidenza bassa** — non è stato possibile leggere direttamente
  `api-football.com/pricing` in questa sessione). La profondità storica esatta sul
  piano gratuito e i termini precisi sull'uso commerciale **non sono stati
  verificati** — da controllare manualmente su `api-football.com/terms` prima di
  qualunque uso che ecceda un test personale.
- **Stato nel codice**: implementato (`ApiFootballProvider`) contro la REST API v3
  pubblica e documentata (`v3.football.api-sports.io`, header `x-apisports-key`);
  richiede una chiave (`API_FOOTBALL_KEY`) — senza chiave `is_available()` ritorna
  `False` e il layer di ingestione deve saltare la fonte, mai inventare dati.

### football-data.org — **fonte reale di calendario/fixture future**
- **Dal 29/12/2026 è facoltativa**: il calendario, con le quote, arriva da
  `fixtures.csv` di football-data.co.uk. Questa fonte resta utile solo per
  vedere la giornata intera prima che l'altra la pubblichi; la stessa partita
  dalle due fonti resta una riga sola.
- **Perché era servita una fonte dedicata** (scritto a settembre, prima di
  sapere di `fixtures.csv`): football-data.co.uk veniva usata solo per i CSV
  delle partite già giocate. Verificato con una query diretta sul DB
  reale: 7.600 partite ingerite, 0 con kickoff futuro. Senza una vera fonte
  di fixture, non esiste alcuna "prossima giornata" su cui far girare
  `run_analysis_for_match` per una partita non ancora giocata.
- **Perché football-data.org e non diretta.it**: un piano precedente per
  questo stesso problema considerava diretta.it (già un override ToS
  esplicito accettato dall'utente, ma solo per le *quote* — v.
  `app.providers.betson_diretta`). Verificato dal vivo in questa sessione:
  anche il calendario/le partite di diretta.it sono caricati via JS lato
  client, non presenti nell'HTML server-rendered (fetch diretto di
  `https://www.diretta.it/calcio/inghilterra/premier-league/`: pagina di
  783KB, zero contenitori partita con le classi CSS attese
  `event__match`/`event__participant`; i dati reali arrivano da un feed
  GraphQL su `400.ds.lsapp.eu` il cui schema di firma delle richieste non è
  documentato da nessuna parte raggiungibile in questa sessione) — esattamente
  lo stesso blocco già documentato per le quote Betson. Costruire uno
  scraper su una firma di richiesta indovinata sarebbe esattamente la "fonte
  inventata" che questo progetto evita. football-data.org è invece un'API
  REST pubblica, documentata, pensata esattamente per questo uso.
- **Verificato dal vivo in questa sessione, non assunto**:
  - Base URL `https://api.football-data.org/v4`, raggiungibile da questo
    ambiente sandbox (a differenza di Betfair, bloccato da un WAF
    geografico): una chiamata non autenticata a `/v4/areas/2072` (endpoint
    libero) ha restituito un vero body JSON 200; una chiamata con un token
    sintatticamente non valido ha restituito `400
    {"message": "Your API token is invalid."}` — non un blocco di rete, solo
    l'assenza di una chiave reale.
  - Autenticazione: header `X-Auth-Token: <chiave>` (confermato sia dal
    messaggio d'errore dell'API sia dalla pagina di documentazione ufficiale
    `/documentation/api`).
  - Endpoint usato: `GET /v4/competitions/{PL|SA}/matches?matchday=N` —
    copiato da un esempio `curl` reale sulla documentazione v4 attuale
    (`/documentation/quickstart`). `GET /v4/competitions/{code}` restituisce
    `currentSeason.currentMatchday`, usato per trovare la giornata corrente
    reale invece di indovinare un numero.
  - **Piano gratuito confermato** (pagina pubblica `/pricing`): include sia
    Premier League sia Serie A tra le 12 competizioni gratuite, con
    "Fixtures, Schedules delayed" e **10 chiamate/minuto** — il
    `RateLimiter(10, 60)` nel codice riprende esattamente questa cifra
    pubblicata, non una stima conservativa come per altre fonti.
  - **Nessuna pagina di Termini di Servizio pubblica trovata** (`/terms`,
    `/terms-of-service`, `/legal`, `/tos` → tutti 404 in questa sessione) —
    stessa cautela onesta già applicata ad API-Football: a differenza di un
    sito consumer da cui estrarre dati, lo scopo stesso di questa API è
    l'accesso programmatico di terze parti, quindi non c'è un rischio di
    interpretazione ToS da pesare nello stesso modo di diretta.it — ma
    l'assenza di una pagina da citare non va letta come "verificato pulito",
    solo come "nessun divieto trovato da pesare".
- **Scope, per istruzione esplicita**: solo la **prossima giornata** per
  competizione, non un calendario stagionale completo —
  `currentSeason.currentMatchday` dà già esattamente quel riferimento.
- **Stato nel codice**: `FootballDataOrgFixtureProvider`
  (`app/providers/football_data_org/provider.py`), categoria
  `A_UNRESTRICTED`. Richiede una chiave gratuita
  (`FOOTBALL_DATA_ORG_API_KEY`) — non disponibile in questa sessione, quindi
  **non testato dal vivo**: testato contro una risposta JSON fedele allo
  schema v4 reale verificato sopra, tramite `httpx.MockTransport`. La rete di
  questo ambiente sandbox NON è bloccata verso questa API (a differenza di
  Betfair) — una volta ottenuta una chiave gratuita, questo può essere
  verificato dal vivo anche da qui, non solo dal computer dell'utente (v.
  `RUNNING_LOCALLY.md`). `ingest_upcoming_fixture`
  (`app/ingestion/match_ingestion.py`) persiste ogni fixture come `Match`
  `SCHEDULED`, idempotente su `external_ref`, e non tocca mai una partita già
  `FINISHED` da un'ingestione storica.

### fbref.com
- **Cosa offre**: statistiche avanzate squadra/giocatore (tiri, passaggi, azioni
  difensive, metriche per-90).
- **⚠️ Verificato direttamente in questa sessione (rete reale) — bloccato da
  Cloudflare.** `GET https://fbref.com/en/comps/9/Premier-League-Stats`
  risponde `403` con una pagina "Just a moment..." (la sfida
  JavaScript/challenge anti-bot di Cloudflare), non con i dati richiesti. Il
  limite di 10 richieste/minuto dichiarato da fbref è irrilevante qui: il
  blocco avviene prima, a livello di rilevamento bot generico (nessuna
  richiesta arriva mai al contenuto). Superare una sfida Cloudflare
  richiederebbe un browser reale (es. Playwright) che esegue JavaScript — una
  scelta tecnica più pesante e più vicina al confine dell'elusione di
  anti-bot. **Decisione esplicita dell'utente: non aggirare Cloudflare/fbref**
  (v. ROADMAP.md punto 5) — fbref resta non utilizzabile per questo progetto,
  non solo "in sospeso".
- **Stato nel codice**: `FbrefProvider.fetch_table` esiste (con
  `app/core/rate_limiter.py` e la gestione delle tabelle dentro commenti
  HTML) ma **non funziona** contro il sito reale allo stato attuale — il
  problema non è il parsing, è che nessuna risposta valida arriva mai.

### ClubElo — valutato per il Matchup Engine, non xG, non implementato

- **Cosa offre realmente (non xG)**: rating Elo per squadra, aggiornati
  regolarmente — un segnale di forza-squadra generico, non dati di expected
  goals/tiri. Richiesto esplicitamente di verificare "cosa offre davvero":
  confermato che non è un sostituto di understat/fbref per xG, al più una
  feature aggiuntiva di forza-squadra per il Matchup Engine.
- **⚠️ Non raggiungibile in questa sessione — inconcludente sul motivo.**
  Il sito principale (`https://clubelo.com/`) risponde `200` normalmente. Il
  sottodominio API pubblicamente documentato (`https://api.clubelo.com/...`,
  usato da diversi progetti open-source noti) **non risponde**: la
  connessione TLS viene chiusa a metà handshake (`Connection reset by peer`),
  riproducibile more volte con client diversi (`curl`, `httpx`). Non è chiaro
  se sia un blocco specifico di questo ambiente sandboxato (IP/proxy) o un
  comportamento reale del sito verso traffico automatizzato — non abbastanza
  per una conclusione definitiva in nessuna delle due direzioni. `robots.txt`
  non trovato (redirect 302 alla home, nessun file dedicato).
- **Stato nel codice**: non implementato. Anche se fosse raggiungibile, non
  risolverebbe il gap xG (non è quel tipo di dato) — a bassa priorità rispetto
  a understat/fbref per questo motivo.

### StatsBomb Open Data
- **Cosa offre**: dati event-level molto dettagliati, gratuiti, nessuna chiave.
- **Verificato direttamente** (fetch riuscito di `competitions.json` e README su
  GitHub — non bloccato dal proxy sandboxato): Premier League maschile club coperta
  **solo** per le stagioni 2015/16 e 2003/04; Serie A maschile club **solo** 2015/16
  e 1986/87. **Non copre la stagione corrente**, quindi non è utilizzabile come
  fonte per l'analisi corrente — utile solo per validare la metodologia (es. il
  Matchup Engine) su dati di alta qualità, non come feed di ingestione.
- **Licenza**: attribuzione obbligatoria in ogni pubblicazione derivata.
- **Stato nel codice**: non implementato come provider (registrato nel source
  registry con `is_implemented=False` e la motivazione sopra).

### AIA-FIGC (designazioni arbitrali) e Premier League/PGMOL
- **Cambiato, 29/12/2026**: `pgmol.com` ora risponde e rimanda al nuovo sito
  `www.proref.co.uk` ("Pro Ref"), che ha una sezione "Appointments" e un
  `robots.txt` permissivo. Per la Premier League il blocco di rete descritto
  sotto non vale più: resta da fare un audit dei termini e del formato prima di
  usarla. `aia-figc.it` è ancora dietro la sfida Cloudflare.
- **Cosa offre**: designazioni arbitrali per giornata, come pagine HTML pubbliche
  (non API) — confermato che entrambe pubblicano contenuti per la stagione
  corrente (2025/26).
- **Riverificato dal vivo in questa sessione** (prima del feature arbitro per il
  modello cartellini, v. ROADMAP.md punto 4): entrambe le fonti risultano
  **bloccate a livello di rete da questa sandbox**, non solo "parser non ancora
  scritto":
  - `www.aia-figc.it`: `/robots.txt` e le pagine restituiscono la stessa sfida
    Cloudflare "Just a moment..." (managed challenge, HTTP 403) già vista su
    fbref.com/betfair.com — nessun contenuto reale raggiungibile senza un
    browser reale che risolva la sfida JS.
  - `pgmol.com`: connessione TCP azzerata (`Recv failure: Connection reset by
    peer`) su `/robots.txt` — bloccato a un livello ancora più basso di
    Cloudflare, stesso tipo di blocco geografico/anti-bot già visto per l'intero
    dominio `betfair.com`.
  - `premierleague.com` (dove PGMOL/Premier League a volte pubblicano le
    designazioni come articoli news): `robots.txt` è raggiungibile e permissivo,
    ma il sito è una SPA React lato client — l'HTML servito non contiene alcun
    contenuto articolo (verificato scaricando `/news`: solo lo shell vuoto).
    Servirebbe un browser reale (Playwright) per renderizzare il JS, individuare
    in modo affidabile gli articoli "designazioni arbitrali" tra le news generiche
    (nessun pattern URL/titolo verificato), e comunque non è garantito che la
    designazione sia pubblicata abbastanza in anticipo rispetto al momento in cui
    gira l'analisi pre-match. Non perseguito oltre in questa sessione: la
    sotto-API interna del sito (`footballapi.pulselive.com`, raggiungibile e non
    disallowata da robots.txt, verificata con una query di prova) non è mai
    stata auditata come fonte a sé — usarla per un dominio dati nuovo (designazioni
    arbitrali) senza un audit ToS/rischio legale dedicato violerebbe la stessa
    regola già seguita per ogni altra fonte di questo progetto, quindi non
    utilizzata.
- **Stato nel codice**: non implementato (registrato nel source registry,
  `is_implemented=False`) — ora per un motivo verificato di rete/architettura,
  non solo perché "non ancora scritto" — v. ROADMAP.md punto 4 per il dettaglio
  e cosa resterebbe da fare per sbloccarlo (audit dedicato di `pulselive.com`
  o un tentativo da una rete non bloccata).

### Transfermarkt
- **Cosa offre**: rose, trasferimenti, valori di mercato.
- **Confidenza bassa**: non è stato possibile leggere direttamente il ToS/robots.txt
  di Transfermarkt in questa sessione; una fonte secondaria (aggregatore di
  robots.txt) riporta un file permissivo, e l'ecosistema di scraper open-source
  attorno a questa fonte è ampio, ma questo non sostituisce una lettura diretta
  dei termini. **Da verificare manualmente prima di un uso esteso.**
- **Stato nel codice**: non implementato (registrato nel source registry).

### Open-Meteo (aggiunta non nella lista originale, per il `WeatherProvider`)
- API pubblica, gratuita, senza chiave, per previsioni meteo — usata come
  implementazione reale e verificabile dell'interfaccia `WeatherProvider`
  (`OpenMeteoWeatherProvider`). Uso commerciale richiede un piano a pagamento; l'uso
  qui (tool di analisi personale/di ricerca) non è rivendita del dato meteo, ma va
  ricontrollato se il pattern d'uso cambia.

### Feed RSS/Atom generico (per `NewsProvider`)
- Nessuna fonte specifica hardcoded: `RssNewsProvider` legge qualunque feed
  RSS/Atom valido passato in configurazione — evita di "inventare" un endpoint
  news specifico non verificato.

---

## Categoria B — Solo uso personale non commerciale (rischio accettato dall'utente)

**Nota di verifica**: con accesso di rete reale disponibile in questa sessione,
è stato tentato un fetch diretto di entrambe le pagine ToS sotto (sia via
`curl` con header da browser reale, sia via `WebFetch`) — **entrambe
restituiscono HTTP 403** (stesso tipo di blocco edge osservato per ePlay24).
Le citazioni verbatim sotto restano quindi quelle ottenute tramite estrazione
di ricerca (WebSearch, che ha accesso indicizzato al contenuto anche quando il
fetch diretto della pagina è bloccato) — corroborate due volte, in due sessioni
distinte, con lo stesso testo esatto entrambe le volte, il che ne rafforza
l'affidabilità pur senza un fetch diretto della pagina live.

### WhoScored
- **Clausola ToS specifica sull'uso da piattaforme di scommesse** (non solo la
  clausola generica su copia/ridistribuzione):
  > "The copying, downloading, reproduction, republication, framing, broadcasting
  > and transmission of WhoScored.com content including but not limited to all
  > statistics, data, products, tables, graphics and other information is
  > prohibited without an official licence."
  >
  > **"The use of WhoScored.com ratings by media, betting or fantasy platforms
  > requires an official licence."**
- La seconda clausola nomina **esplicitamente** le piattaforme di scommesse
  ("betting platforms") — non è una clausola generica sul copyright applicata
  per estensione: il documento stesso distingue questo caso d'uso e richiede
  una licenza ufficiale che questo progetto non ha. Qualunque uso che ecceda
  l'uso privato personale dell'utente è quindi una violazione diretta e
  esplicita dei termini, non un'interpretazione.
- **Stato nel codice**: `WhoScoredProvider` porta un flag esplicito
  `LICENSE_RISK = "personal_use_only_betting_platform_clause"` (non solo un
  commento — un attributo di classe leggibile/ispezionabile a runtime) e
  richiede `acknowledge_personal_use_only=True` per essere istanziato
  (altrimenti solleva `PersonalUseNotAcknowledgedError`); lo scraping vero e
  proprio **non è implementato** — gli endpoint reali non sono stati
  verificati in questo progetto, e implementarli "a naso" violerebbe il
  principio di non inventare endpoint.
- **Nel contesto reale d'uso di questo progetto** (v. nota a inizio
  documento — personale, mai distribuito): l'assenza di ridistribuzione
  abbassa il rischio *pratico* di questa clausola specifica (che vieta
  esplicitamente "media, betting or fantasy platforms" — un uso personale
  non distribuito non è, letteralmente, nessuno di questi tre). Questo non
  elimina il rischio: se un domani la clausola vietasse anche il solo uso
  personale (non solo l'operare come piattaforma), il rischio tornerebbe
  pieno. Il flag `LICENSE_RISK` e la classificazione B restano invariati.

### SofaScore
- **Clausola ToS specifica sui bookmaker**:
  > License "does not include any resale or commercial use of the Platform or its
  > contents, derivative use, or use of data mining, robots, or similar data
  > gathering tools."
  >
  > **"SofaScore states that they do not supply sports data to bookmakers, and
  > bookmakers should not rely on their site to verify bets."**
- **Conferma ufficiale aggiuntiva** (dalla loro stessa FAQ pubblica,
  `sofascore.helpscoutdocs.com/article/129-sports-data-api-availability`,
  verificata in questa sessione): *"a causa di accordi con i nostri fornitori
  di dati, non possiamo condividere le fonti dati sotto forma di endpoint
  API"* — nessuna procedura di licenza commerciale è menzionata; l'unica
  opzione per terze parti è un widget per partner media, non un'API dati.
- **Stato nel codice**: stessa logica di `WhoScoredProvider` —
  `SofaScoreProvider` porta lo stesso flag esplicito
  `LICENSE_RISK = "personal_use_only_betting_platform_clause"` e richiede
  `acknowledge_personal_use_only=True`, scraping non implementato.
- **Nel contesto reale d'uso di questo progetto** (personale, mai
  distribuito): stessa lettura di WhoScored sopra — il disclaimer di
  SofaScore è rivolto esplicitamente a "bookmakers" (un operatore
  commerciale), non a un singolo utente che consulta dati per sé; l'uso
  reale di questo progetto abbassa quindi il rischio pratico. Resta però un
  divieto scritto di "data mining, robots, or similar data gathering tools"
  **senza eccezione esplicita per uso personale** — più simile, su questo
  punto, alla clausola di diretta.it/Flashscore sotto che a quella di
  WhoScored. Rischio contrattuale residuo non eliminato; classificazione B
  invariata.

### understat.com — **riclassificato da A a B in questa sessione**

> **Offline, verificato il 29/12/2026.** Ogni pagina, `robots.txt` compreso,
> restituisce "We will come back soon" (pagina datata 03/11/2026). Le 106.400
> righe xG/PPDA descritte sotto stavano in un database locale non più
> disponibile e oggi non si possono riscaricare. Nessun impatto sulle analisi:
> le correzioni xG e corner sono state testate e mai attivate.


- **Cosa offre**: xG/xGA/npxG/PPDA/deep completions per team e per partita,
  Premier League e Serie A dal 2014/15 — verificato essere, per fonti
  indipendenti, "una delle ultime fonti gratuite di dati xG" per questi
  campionati (nessuna alternativa gratuita realmente equivalente trovata in
  questa sessione, v. ROADMAP.md punto 5 per la ricerca completa).
- **⚠️ Il parser precedente era rotto — ora riparato con l'endpoint reale.**
  Il sito non incorpora più i dati in uno `<script>` della pagina; verificato
  con richieste reali che la pagina `/league/{league}/{season}` carica
  `js/league.min.js`, che a sua volta chiama
  `GET /getLeagueData/{league}/{season}` via AJAX, autenticato dal cookie di
  sessione (`PHPSESSID`) impostato dal caricamento della pagina stessa —
  nessun login, nessuna chiave, solo lo stesso meccanismo che usa il sito per
  sé. Verificato per EPL e Serie A, stagione 2023: risposta reale con i dati
  completi (`teams`, `dates`, `players`). `UnderstatProvider` riscritto per
  usare questo endpoint (visita la pagina lega, poi chiama l'endpoint dati
  con lo stesso client/cookie) — stesso schema di output di prima
  (`get_historical_matches`), più un nuovo metodo
  `get_team_match_tactical_stats` per xG/PPDA/deep completions per il
  Matchup Engine.
- **⚠️ `robots.txt` disallowa tutto — riclassificato da A a B.**
  `https://understat.com/robots.txt` è `User-agent: *` / `Disallow: /` — un
  disallow totale, senza eccezioni, per qualunque crawler (verificato con
  fetch diretto in questa sessione — non era mai stato controllato quando
  questa fonte fu classificata A in origine). **Nessun Terms of Service
  pubblicato è stato trovato** per understat.com (ricerca approfondita) a cui
  attribuire una clausola specifica come per WhoScored/SofaScore/diretta.it
  — il rischio qui è la sola direttiva robots.txt, non un testo legale
  esplicito. Contesto (non un lasciapassare): esistono strumenti/librerie
  open source attivamente mantenuti per anni per questo sito (es. il pacchetto
  PyPI `understatapi`), senza segnali di enforcement attivo osservabile (a
  differenza della sfida Cloudflare di fbref o del blocco edge di ePlay24).
- **Nel contesto reale d'uso di questo progetto** (personale, mai
  distribuito): abbassa il rischio pratico di violare un semplice
  `robots.txt` (pensato più per crawler di massa/motori di ricerca che per
  un singolo script personale a basso volume), ma non lo elimina — resta un
  segnale tecnico esplicito di "non vogliamo bot qui", non ignorabile solo
  perché non è un ToS. Rischio contrattuale/tecnico residuo non eliminato.
- **Stato nel codice**: `UnderstatProvider` richiede
  `acknowledge_personal_use_only=True` per essere istanziato (altrimenti
  `PersonalUseNotAcknowledgedError`), con
  `LICENSE_RISK = "personal_use_only_robots_disallow_all"` — un valore
  distinto da quello di WhoScored/SofaScore, perché il motivo del rischio è
  diverso (robots.txt, non una clausola ToS betting-specifica) — verificato
  da `tests/test_understat_provider.py` (parsing testato su un fixture
  sintetico che replica lo schema JSON reale, senza chiamate di rete nei
  test, stessa convenzione di `test_football_data_provider.py`).

---

## Categoria C — Solo interfaccia astratta, non implementare

### ePlay24 (bookmaker target) — **VERIFICA DEFINITIVA (accesso di rete reale)**

**Conclusione: NO. Non esiste alcun modo tecnicamente lecito di ottenere le
quote ePlay24 in modo automatico.** Non è più una conclusione per assenza di
prove (come nella verifica iniziale, fatta senza accesso di rete diretto) —
è stata testata direttamente, in questa sessione, con accesso di rete reale:

- **Cosa si sa**: ePlay24 è un bookmaker italiano reale, con licenza ADM
  (E-PLAY24 ITA LTD, concessione GAD n. 16004) — confermato tramite siti di
  recensioni scommesse italiani.
- **API pubblica**: nessuna trovata in nessuna ricerca (né direttamente, né
  presso i principali aggregatori commerciali di quote — OpticOdds,
  SportsDataIO, The Odds API, OddsJam, Sportradar — nessuno dei quali elenca
  ePlay24 tra i bookmaker coperti).
- **Test tecnico diretto eseguito in questa sessione** (con accesso di rete
  reale, non solo tramite ricerca): richieste HTTP dirette (`curl`, con e senza
  header da browser reale) e tramite `WebFetch` (instrada diversamente dal
  proxy di rete della sandbox) verso:
  - `https://www.eplay24.it/` → **HTTP 403 "Access Denied"** (pagina di errore
    Akamai/edgesuite.net)
  - `https://www.eplay24.it/robots.txt` → **HTTP 403**, stesso blocco
  - `https://account.eplay24.it/pages/termini-condizioni` (la pagina termini e
    condizioni stessa) → **HTTP 403**, stesso blocco, sia via `curl` sia via
    `WebFetch`
  
  **Il sito blocca ogni richiesta automatizzata a livello di infrastruttura
  edge (Akamai/WAF)**, indipendentemente da User-Agent o percorso richiesto —
  incluso il semplice recupero della pagina dei propri termini di servizio.
  Questo è più forte della precedente conclusione "ToS non verificato": qui è
  stato verificato che **non è nemmeno possibile leggere in modo automatizzato
  il testo dei ToS** per controllarne la clausola specifica sullo scraping,
  perché il blocco tecnico avviene prima, a livello di rete/edge.
- **Conclusione operativa**: non esiste (a) un'API pubblica, (b) un feed
  documentato, né (c) una modalità tecnica di accesso automatizzato che superi
  il blocco edge del sito stesso. `EPlay24OddsProvider` resta un'interfaccia
  `OddsProvider` **senza alcuna implementazione reale** (`is_available()`
  ritorna sempre `False`, ogni metodo dati solleva `NotImplementedError`) —
  esiste solo perché il resto del codice dipenda dall'astrazione
  `OddsProvider`, mai da ePlay24 direttamente. Un'integrazione futura
  richiederebbe un accordo diretto/commerciale con l'operatore (o l'accesso
  manuale dell'utente stesso alle proprie quote, mai uno scraping bypassato
  dell'edge block), non un semplice miglioramento del codice.
- **Implicazione per il resto del sistema**: v. la nota dedicata in
  `ARCHITECTURE.md` — finché questo provider non è implementabile, il sistema
  **stima probabilità e quote fair, ma non calcola un value/edge reale
  rispetto al mercato ePlay24** (il "value" oggi mostrato è sempre calcolato
  contro le quote della fonte realmente disponibile — football-data.co.uk —
  mai contro una quota ePlay24 reale o simulata).

### Lega Serie A (legaseriea.it)
- I termini del sito vietano esplicitamente "data mining, robot o simili
  dispositivi di acquisizione o estrazione" e limitano l'uso a scopi personali
  non commerciali; inoltre i dati ufficiali di partita sono in licenza esclusiva a
  Genius Sports fino alla stagione 2028/29 — non acquistabili liberamente nemmeno
  a pagamento indipendente.
- **Stato nel codice**: `LegaSerieAProvider` è solo interfaccia, non implementata.

### diretta.it / Flashscore — quote reali (bookmaker "Betson"), per il Value/Odds Engine

**Audit completo eseguito in questa sessione, mai fatto prima** (era stato
accantonato in precedenza solo perché il caso d'uso — corner/cartellini/falli
— non serviva più, senza alcuna verifica ToS/tecnica: v. nota storica più
sotto). Il caso d'uso ora è diverso e più sensibile: quote reali per
calcolare edge/value, non statistiche di partita.

**1. Verifica tecnica di accesso — raggiungibile, non bloccato come fbref/ePlay24.**
`GET https://www.diretta.it/` risponde `200` con contenuto reale (nessuna
sfida Cloudflare, nessun blocco edge Akamai come ePlay24). `robots.txt`
(`https://www.diretta.it/robots.txt`, verificato con fetch reale) per
`User-agent: *` disallowa solo `/classifiche/`, `/tabellone/`, `/newsfeed/` e
un pattern di file JS — non le pagine partita/quote. Disallowa esplicitamente
per intero una lista di bot nominati (CCBot, FacebookBot, Meta-ExternalAgent/
Fetcher, Diffbot, AI2Bot, Bytespider, cohere-ai, Webzio-Extended, YouBot,
SmartViper) — chiaramente mirata a crawler di training AI e aggregatori di
contenuto, non a scraper generici con User-Agent da browser normale.
**Conclusione tecnica da sola: accessibile.** Ma l'accesso tecnico non è il
problema qui — lo sono i ToS (punto 2) e la catena di diritti sulle quote
(punto 3).

**2. ToS — trovata una clausola esplicita e diretta sull'estrazione dati,
più ampia di quelle già documentate per WhoScored/SofaScore.**
Verificato via fetch diretto di `https://www.flashscore.com/terms-of-use/`
(diretta.it fa parte dello stesso gruppo Livesport/Flashscore — nessuna
pagina ToS separata trovata specifica per il dominio .it):

> **Clausola 2.9 (Database Protection)**: "The contents of the database
> contained in the Site ("Database Content") are protected by a special
> right of the database provider. Unless otherwise agreed in writing with
> us, Database Content may only be lawfully used to the extent and in the
> manner provided by the applicable law. In particular, no extraction
> (copying) or utilization (making available to the public) of Database
> Content or of a qualitatively or quantitatively substantial part thereof
> is permitted without our explicit consent."
>
> **Clausola 2.10 (Unauthorized Interference)**: "You must not use any
> mechanism, tool, software or procedure that has or could adversely affect
> the operation of our facilities... You may not burden our server... nor
> may you assist any third party in such activity... Furthermore, you are
> not permitted to use the content of the website by embedding, aggregating,
> **scraping** or recreating it without our express consent."

Differenza importante rispetto a WhoScored/SofaScore: quelle clausole
nominano esplicitamente "betting platforms"/bookmaker come caso d'uso
proibito, distinguendo (almeno linguisticamente) l'uso personale ordinario
da un uso commerciale come piattaforma scommesse. Questa clausola **non fa
questa distinzione — vieta scraping/estrazione in generale, senza un'eccezione
esplicita per uso personale**. L'unico spiraglio è il riferimento della
clausola 2.9 a "qualitatively or quantitatively substantial part" del
database (linguaggio che ricalca il diritto sui generis sulle banche dati
UE, Direttiva 96/9/CE, che distingue estrazione di parte sostanziale da
estrazione insostanziale) — un'estrazione minima, per un numero ridotto di
partite di interesse personale, potrebbe non costituire "parte sostanziale"
sotto quella specifica normativa. Non è però una zona franca dichiarata dal
sito, è un'interpretazione giuridica di un margine stretto — non da trattare
come autorizzazione.

**3. La quota non è di diretta.it — è del bookmaker (es. "Betson"), solo
licenziata per la visualizzazione.** Verificato tramite la FAQ ufficiale
Flashscore (`flashscore.com/faq/odds`): il sito mostra le quote **"from
bookmakers we have agreements with, as they need to share their odds data
with us"** — diretta.it/Flashscore è un aggregatore che **licenzia** le quote
da bookmaker terzi per la visualizzazione sul proprio sito, non le possiede.
Nessuna fonte trovata conferma "Betson" come fornitore dati generico
dietro le quinte (a differenza di aggregatori noti come Betradar/Betgenius/
Genius Sports) — è più plausibile sia uno dei bookmaker licenziati le cui
quote live sono mostrate sul sito italiano, analogamente al caso verificato
di Betnacional/Flashscore Brasile. **Questo significa che riutilizzare quella
quota altrove non tocca solo i ToS di diretta.it, ma potenzialmente anche i
termini dell'accordo (privato, non pubblico, non leggibile) tra Betson e
diretta.it/Flashscore** — un accordo di licenza per la sola visualizzazione
sul sito quasi certamente non include il diritto di diretta.it stesso a
concedere a terzi l'estrazione e il riuso altrove, quindi a maggior ragione
non lo concede implicitamente a un utente che fa scraping.

**4. Classificazione: CATEGORIA C — da non implementare come provider dati
diretto.** Motivazione, non solo applicazione meccanica della regola:
- La clausola ToS è più ampia e assoluta di quella già accettata come
  "rischio B" per WhoScored/SofaScore (nessuna eccezione per uso personale,
  divieto di scraping/estrazione/embedding esplicito e diretto).
- A differenza di WhoScored/SofaScore (dati/rating **proprietari** di quelle
  piattaforme), qui il dato **non è nemmeno di diretta.it** — è di un terzo
  (il bookmaker) che lo ha concesso in licenza solo per la visualizzazione:
  un secondo livello di rischio che le altre fonti B non hanno.
- Il caso d'uso è centrale e diretto (calcolo di edge/value reale su cui
  potrebbero basarsi decisioni con soldi reali), non periferico come le
  statistiche tattiche di WhoScored/SofaScore.

**Nota sull'uso personale non distribuito** (v. sezione dedicata a inizio
documento): anche applicando la stessa lettura "uso personale, mai
ridistribuito" già usata per abbassare il rischio pratico di WhoScored/
SofaScore, qui non è sufficiente a spostare la classificazione — il problema
non è solo "il sito non vuole essere ridistribuito" (un rischio che l'uso
personale attenua), ma che **la clausola vieta lo scraping in sé, e il dato
appartiene a un terzo con cui questo progetto non ha alcun rapporto** — due
motivi indipendenti dalla ridistribuzione. Per questo diretta.it/Betson resta
C anche sotto la lente "uso personale", non B.

**Nota storica**: questa fonte era stata precedentemente "chiusa" in questo
documento perché il gap dati (corner/cartellini/falli) non esisteva più,
**senza alcun audit legale condotto allora** — quella chiusura è ora superata
da questo audit completo, motivato dal nuovo caso d'uso (quote).

#### Aggiornamento — override esplicito richiesto dall'utente (quote pre-match)

L'utente, informato per intero del punto 4 sopra (categoria C, clausola
assoluta senza eccezione per uso personale, quota di un terzo in licenza solo
per la visualizzazione), **ha richiesto esplicitamente di procedere comunque**,
con questi vincoli auto-imposti: solo quote pre-match indicative (mai
live/in-play, anche se tecnicamente disponibili sulla stessa pagina), rate
limiting ragionevole per non farsi bloccare l'IP, ed etichettatura ovunque
(codice/log/UI) come **"Betson (via diretta.it)"**, mai genericamente
"bookmaker" — perché la quota resta di un bookmaker terzo che diretta.it
licenzia solo per la visualizzazione (punto 3 sopra), non un dato proprio di
diretta.it.

> **Override richiesto dall'utente in data odierna (12/09/2026), rischio
> accettato consapevolmente nonostante l'assenza di eccezione per uso
> personale nei ToS.** Questo è distinto, nel codice, da un rischio B
> interpretato in favore dell'utente (WhoScored/SofaScore): qui non c'è
> un'ambiguità da risolvere, c'è un divieto esplicito e assoluto
> (clausola 2.10, "Unauthorized Interference", citata sopra) che l'utente ha
> scelto consapevolmente di ignorare. `BetsonDirettaOddsProvider.LICENSE_RISK`
> porta il valore `explicit_tos_prohibition_no_personal_use_exception_user_override`
> — una stringa diversa da quella dei provider B, proprio per rendere questa
> distinzione verificabile nel codice, non solo nella prosa.

**Verifica tecnica reale del punto di accesso alle quote (questa sessione,
richieste live, non da documentazione di terzi):**

`GET https://www.diretta.it/partita/calcio/as-roma-zVqqL0ma/inter-Iw7eKK25/`
(una partita Serie A reale) risponde `200`, ma l'HTML servito dal server **non
contiene alcuna quota** — la tab "Quote pre-partita" (stringa UI confermata
presente altrove sul sito: `"Quote pre-partita"`, `"Quote scommesse sportive"`)
si popola solo dopo l'esecuzione del JS lato client. La pagina espone nel suo
stesso script di configurazione inline l'URL base del feed proprietario
(`"default_url":"https://global.flashscore.ninja"`,
`"url":"https://400.flashscore.ninja"` — 400 è l'id di progetto "calcio" già
visto in altri riferimenti della pagina), ma **nessuno schema di firma delle
richieste a quel feed è documentato o deducibile in modo affidabile** da
questa sola ispezione statica — ho verificato con richieste dirette che alcuni
percorsi plausibili (`/x/feed/d_od_1_<eventId>...`) rispondono `404`: **non ho
proseguito a indovinare ulteriori varianti**, perché sarebbe esattamente
l'endpoint "inventato" che lo standard di qualità di questo progetto vieta.

L'unica via verificabile per leggere quella tab è quindi un browser reale che
esegua la pagina. È stato tentato con Playwright/Chromium (binario reale
disponibile in questo ambiente), fallito per un motivo di infrastruttura di
questa sessione, non per un blocco specifico di diretta.it: il proxy di rete
di questo ambiente sandboxato azzera l'handshake TLS per **qualsiasi** host
esterno raggiunto tramite un motore browser reale — verificato anche contro
google.com e accounts.google.com, con la stessa identica firma di errore
(`ws_closed_mid_exchange`, handshake interrotto a ~1.7KB inviati/39B ricevuti,
sempre la stessa dimensione indipendentemente dall'host). Il file
`/root/.ccr/README.md` di questo ambiente conferma che certe classi di
traffico non sono supportate dal proxy e vanno segnalate, non aggirate — ho
seguito quell'istruzione.

**Conclusione pratica**: l'override è reale e autorizzato dall'utente, la
quota esiste davvero e la UI che la mostra è stata confermata dal vivo, ma
**nessun percorso di codice funzionante per recuperarla esiste in questa
sessione**. `BetsonDirettaOddsProvider` (`app/providers/betson_diretta/`) è
quindi implementato come uno stub onesto — stesso trattamento già riservato a
fbref (bloccato da Cloudflare) ed ePlay24 (bloccato da Akamai): `is_available()`
restituisce sempre `False`, il metodo di fetch solleva `NotImplementedError`
con una spiegazione, mai quote finte o simulate. Chi completerà
l'implementazione in futuro (in un ambiente dove un browser headless raggiunge
davvero internet) dovrà usare un browser reale — non un endpoint feed
indovinato — e leggere solo la tab pre-match.

### livescore.com — backup per le quote pre-match (Betson/diretta.it)

**Auditato da zero, indipendentemente da diretta.it/Flashscore, come richiesto
esplicitamente** (gruppo societario diverso, non un mirror).

**1. Verifica di identità societaria (confidenza alta, verificata dal vivo)**:
il footer di `https://www.livescore.com/en/` (fetch reale) riporta
`"© 1998-2026 LiveScore Limited"` — una società distinta da Livesport
a.s./Flashscore (operatore di diretta.it). Il brand di scommesse proprio di
LiveScore Limited, `LiveScoreBet` (`livescorebet.com`), compare direttamente
nella configurazione client dell'app — diretta.it non ha un equivalente.

**2. Accesso tecnico e robots.txt (verificati dal vivo)**:
`https://www.livescore.com/` risponde `200` (redirect a `/en/`).
`https://www.livescore.com/robots.txt`: `User-agent: *` → `Allow: /`,
`Disallow: /api/`, `/*/news/*/s/`, `/serve/*` — permissivo sulle pagine
normali, esplicito nel vietare l'accesso diretto a `/api/`. Il mirror "legacy"
citato dal sito stesso (`https://www.livescores.com`, robots.txt verificato
anch'esso) è più esplicito: oltre a `Disallow: /api/*`, vieta per nome una
lista di crawler AI/dati (`ClaudeBot`, `GPTBot`, `Amazonbot`,
`meta-externalagent`, `Baiduspider`, `AhrefsBot`, `SleepBot`) — nota
particolarmente rilevante essendo `ClaudeBot` esplicitamente nominato: non
identifica questa sessione (che non opera come quel crawler), ma è un segnale
in più di quanto il sito consideri indesiderata l'estrazione automatica di
massa.

**3. Struttura tecnica delle quote (verificata dal vivo, risultato negativo
concreto)**: le pagine partita di livescore.com sono Next.js **server-side
rendered** — a differenza di diretta.it, la pagina di una partita reale
(`https://www.livescore.com/en/football/italy/serie-a/atalanta-vs-cagliari/1785358/`,
Atalanta-Cagliari, Serie A odierna) incorpora un blob JSON reale
`__NEXT_DATA__` lato server con i dati della partita. **Le quote dei
bookmaker, però, non sono in quel JSON**: la tab "Odds" della stessa
configurazione mostra un sistema di widget esterni (`e2Widgets`:
`odds-comparison`, `smart-odds`, `odds-boost`) con un cancello per
paese/utente — `"user":["isAdult","notSelfExcluded","hasBetFeatures"]` — cioè
livescore.com stesso tratta questa funzione come contenuto di scommessa
regolamentato dietro consenso, non come un feed dati pubblico.
`odds-comparison` risulta abilitato per `"IT"` nella configurazione live, ma
**nessun nome di bookmaker (es. "bet365") o quota reale è mai stato
osservato** in questa sessione: la tab "Odds" della partita di test verificata
risultava `"isVisible": false` lato server.

**4. ToS non recuperabile per intero**: `https://www.livescore.com/en/terms/`
(e le varianti localizzate) servono solo un breve riassunto pre-hydration
("has terms of use covering areas such as the use of LiveScore material...")
senza clausola esplicita su scraping/automazione visibile in quel testo — il
corpo completo carica lato client dopo l'hydration React, che (come per
diretta.it) non è stato possibile eseguire in questa sessione per lo stesso
blocco tecnico del browser headless (v. sopra).

**5. Classificazione: CATEGORIA C, non implementata.** Non per la stessa
ragione di diretta.it (qui non c'è una clausola ToS assoluta verificata), ma
per somma di segnali concreti: funzione trattata come scommessa regolamentata
dietro consenso, nessuna quota reale mai osservata, nessun testo ToS completo
verificato, e lo stesso blocco tecnico del browser headless di questa sessione.
Se il caso venisse ripreso in futuro, va prima recuperato il testo ToS
completo e un esempio reale di quota renderizzata — entrambi richiedono un
motore browser funzionante, non solo richieste HTTP dirette.

**Stato nel codice**: `LivescoreOddsProvider` (`app/providers/livescore/`) è
uno stub onesto — `is_available()` sempre `False`, fetch che solleva
`NotImplementedError`. `FallbackOddsProvider`
(`app/providers/base/odds_provider_chain.py`) implementa la logica di
fallback richiesta dal brief — Betson/diretta.it come priorità di default
(fonte primaria nominata esplicitamente dall'utente), livescore.com come
backup (nominato esplicitamente come backup) — testata con provider finti,
pronta per quando (e se) una delle due fonti reali verrà completata. Nessuna
delle due fonti fornisce oggi quote reali al Value/Odds Engine, che continua
a usare esclusivamente football-data.co.uk per le quote storiche.

## Categoria D — API ufficiali (accesso via account personale, non scraping)

Questa categoria è concettualmente diversa da A/B/C: quelle classificano il
**rischio ToS di uno scraping**. Qui non c'è scraping — è un'API ufficiale e
documentata, usata tramite l'account personale dell'utente, esattamente come
il fornitore si aspetta che le app di terze parti la usino. Non ha senso
applicarle la stessa scala A/B/C; da qui la nuova categoria
`D_OFFICIAL_API_PERSONAL_ACCOUNT` in `app.models.enums.DataSourceCategory`
(richiede la migrazione Alembic `8f3b1c9d4a21`, perché la colonna `category`
di `sources` è un ENUM nativo Postgres).

### Betfair Exchange — quote pre-match ufficiali (Betting API)

**Perché è diversa da ogni altra fonte quote di questo progetto**: ePlay24,
Betson (via diretta.it) e livescore.com sono tutti siti da cui *estrarre*
dati (scraping, con relativo rischio ToS). Betfair Exchange è invece
un'**API ufficiale e documentata** (`developer.betfair.com`), autenticata con
l'account Betfair personale dell'utente — nessuno scraping, nessuna
interpretazione ToS da fare.

**1. Autenticazione — verificata via lettura diretta del sorgente installato
di `betfairlightweight`, non assunta, con una correzione rispetto a una
versione precedente di questa sezione:**
- **Interactive Login** (`POST https://identitysso.betfair.<tld>/api/login`,
  header `X-Application: <AppKey>`, form-encoded `username`/`password`) —
  **nessun certificato SSL richiesto**. Scelta di questo progetto.
  **Correzione verificata questa sessione**: `betfairlightweight.APIClient`
  NON sceglie automaticamente Interactive Login quando non viene passato un
  certificato, come una versione precedente di questa nota affermava per
  assunzione — `client.login()` è sempre l'endpoint cert-based
  (`identitysso-cert...`), mentre l'Interactive Login è un endpoint
  distinto, `client.login_interactive()`, che va chiamato esplicitamente
  (confermato leggendo `apiclient.py`/`endpoints/login.py`/
  `endpoints/logininteractive.py` della libreria installata). Il provider
  ora chiama `login_interactive()` esplicitamente.
- **Locale italiano**: `APIClient(..., locale="italy")` instrada le chiamate
  identity/keep-alive su `identitysso.betfair.it` invece del default `.com`
  (confermato da `BaseClient.IDENTITY_URLS`, un dizionario fisso di locale
  supportati dalla libreria) — la Betting API (`api.betfair.com`) non ha
  invece varianti per paese.
- **Durata sessionToken e rinnovo automatico — verificato dal sorgente
  della libreria, non assunto**: `BaseClient.SESSION_TIMEOUT` fissa 20 minuti
  (1200s) per il locale italiano; la property `client.session_expired`
  ritorna `True` una volta passata più di metà di quel tempo (10 minuti)
  dall'ultimo login/keep-alive — cadenza di rinnovo raccomandata dalla
  libreria stessa, non un numero scelto da questo progetto. Il provider
  controlla questa property a ogni chiamata e rinnova con `client.keep_alive()`
  (stessa sessione, nessuna credenziale da reinserire); solo se anche questo
  fallisce (token troppo vecchio per essere rinnovato) fa un
  `login_interactive()` completo. Effetto: **l'utente non deve mai
  reinserire nulla manualmente**, per tutta la durata del processo.
- **Non-Interactive/"bot" Login** (`identitysso-cert.betfair.<tld>`) —
  richiede generare e caricare sul proprio account un certificato SSL
  auto-firmato; è il metodo che Betfair raccomanda per bot/uso non
  presidiato, ma aggiunge complessità di gestione certificati non
  giustificata per un uso intermittente di analisi pre-match personale (non
  trading ad alta frequenza) — scelta ingegneristica esplicita, non una
  svista.
- **Application Key**: `createDeveloperAppKeys`/`getDeveloperAppKeys`
  (Accounts API, `AccountAPING/v1.0/...`, JSON-RPC su
  `api.betfair.com/exchange/account/json-rpc/v1`) creano/leggono sia una
  chiave **Delayed** (gratuita, attiva subito, dati con ritardo 1-180s) sia
  una **Live** (inattiva, richiede verifica KYC completa + una tantum di
  circa £499 di attivazione). Questo progetto **usa solo la Delayed key** —
  la Live non serve e non viene mai richiesta. **Nell'uso reale, l'utente ha
  generato la Delayed App Key manualmente** (tool "Accounts API Demo Tool" /
  `createDeveloperAppKeys`, da un IP italiano) — nessun codice di questo
  progetto ha automatizzato quel passo in questa sessione (vedi più sotto sul
  perché: blocco di rete dell'ambiente sandbox, non una scelta di design).

**2. Endpoint usati — Sports API-NG (Betting API), operazioni verificate
tramite la documentazione ufficiale**: `listEventTypes` (trova l'id di
"Soccer"), `listMarketCatalogue` (filtrato per `eventTypeIds`,
`marketTypeCodes`, `textQuery` con i nomi delle due squadre,
`marketStartTime` centrato sul kickoff — con proiezione
`RUNNER_DESCRIPTION`/`EVENT` per avere nomi giocatori/squadre), `listMarketBook`
(quote back/lay correnti per i mercati trovati, con `priceProjection:
EX_BEST_OFFERS`). **Due market type interrogati**, entrambi codici Betfair
reali e documentati: `MATCH_ODDS` (1X2) e `OVER_UNDER_25` (Over/Under 2.5
gol, runner standard `"Over 2.5 Goals"`/`"Under 2.5 Goals"`). Corner e
cartellini **non sono implementati**: nessun codice market type Betfair
verificato per questi mercati in questa sessione (a differenza di
`MATCH_ODDS`/`OVER_UNDER_25`, ampiamente documentati) — indovinarne uno
sarebbe esattamente la "fonte dati inventata" che questo progetto evita;
serve verifica live prima di aggiungerli (v. `RUNNING_LOCALLY.md`).

**Indagine corner/cartellini, ri-audit successivo: i mercati Exchange
esistono davvero — il codice esatto resta da confermare dal vivo, non più
"forse esistono".** Richiesta esplicita dell'utente (due volte, in sessioni
diverse) di verificare se Betfair Exchange offra davvero mercati corner/
cartellini per il calcio.

**Primo giro** (esito originale, mantenuto per cronologia):
1. **Documentazione ufficiale Betfair**: `docs.developer.betfair.com` e
   `developer.betfair.com` restituiscono **entrambi lo stesso `HTTP 403`
   Cloudflare "Restricted"** già trovato per `identitysso.betfair.it` (v.
   sopra) — il blocco di rete di questa sandbox copre **l'intero dominio
   betfair.com**, non solo gli endpoint di login/Betting API.
2. **Libreria `betfairlightweight` installata**: nessun elenco/costante dei
   market type code esiste nel pacchetto — solo un indizio circostanziale
   (`inplayserviceresources.py` ha campi nativi `numberOfCorners`/
   `numberOfYellowCards`/`numberOfRedCards`), non la conferma di un market
   type code per l'exchange.

**Secondo giro, ri-verificato tramite ricerca web** (non solo la sandbox
diretta — anche uno strumento di fetch web assistito da AI, per escludere
che il blocco fosse specifico al metodo usato prima): confermato con fonti
indipendenti reali, non solo circostanziali, che **i mercati corner e
cartellini/bookings esistono davvero sul Betfair Exchange** (il prodotto
peer-to-peer usato da questo provider, non solo il Betfair Sportsbook, un
prodotto diverso con una API diversa):
- Il materiale educativo ufficiale di Betfair sull'Exchange descrive
  esplicitamente esempi di back/lay su "fewer corners"/"more corners" come
  mercato reale dell'exchange.
- Siti indipendenti di trading/recensioni Betfair (non affiliati, es.
  goalprofits.com, predictmarkets.com) confermano mercati corner e
  bookings/cartellini con liquidità reale sull'Exchange per le partite
  principali, e citano persino sviluppo prodotto 2025 ("Asian Corners
  line") — quindi un'area attiva, non dismessa.
- **Ancora non trovato**: il market type code letterale (es. "CORNERS_1X2"
  o simile) e la convenzione di naming dei runner — ogni fonte di
  documentazione ufficiale Betfair resta bloccata (stesso HTTP 403 su tutte
  le sotto-directory, confermato di nuovo anche tramite lo strumento di
  fetch web), e nessuna fonte terza documenta il codice letterale.
  **Indovinarlo resterebbe la "fonte dati inventata" che questo progetto
  evita.**
- **Soluzione implementata invece di aspettare**:
  `BetfairExchangeOddsProvider.discover_market_types_for_match` (nuovo
  metodo) chiama `listMarketTypes` di Betfair — un'operazione reale e
  documentata dell'API-NG — per la fixture specifica, e restituisce
  l'elenco vero di ogni market type che Betfair offre per quella partita,
  segnalando quelli che sembrano corner/cartellini (match euristico su
  "CORNER"/"BOOKING"/"CARD" nel codice restituito, mai usato per scegliere
  un mercato automaticamente). Non chiede di indovinare nulla: chiede a
  Betfair stesso cosa esiste davvero. `scripts/discover_betfair_market_types.py`
  esegue questo per ogni fixture reale già in DB — l'utente lo lancia dal
  proprio computer (dove Betfair non è bloccato) e riporta l'output, dopo
  di che il market type/naming reale può essere collegato a
  `get_odds_for_match` con lo stesso rigore già usato per
  `MATCH_ODDS`/`OVER_UNDER_25`.
- **Conclusione aggiornata**: non più "forse non esistono affatto" — **esistono,
  confermato da fonti reali indipendenti** — ma restano "n/d" nel Decision
  Layer (probabilità del modello mostrata, Value/Alert non calcolabili) fino
  a quella conferma dal vivo del codice esatto, per lo stesso motivo di
  sempre: mai un codice API indovinato.

**3. Libreria Python**: usata `betfairlightweight` (reale, repo attivo su
GitHub sotto l'organizzazione `betcode-org`, installata e verificata in
questo ambiente) invece di costruire un client HTTP/JSON-RPC da zero, come
richiesto — gestisce sessione, login, costruzione richieste e parsing delle
risposte nei suoi tipi (`MarketCatalogue`, `MarketBook`, ecc.), riducendo il
rischio di un formato richiesta sottilmente sbagliato scritto a mano.
`flumine` (stesso gruppo, framework di trading più pesante costruito sopra
`betfairlightweight`) è stato considerato ma non usato: questo progetto legge
solo quote, non piazza ordini, quindi non serve un framework di trading
completo.

**4. Rate limiting**: nessun limite numerico ufficiale documentato per le
operazioni di sola lettura della Betting API è stato trovato (il login è
limitato a 100 tentativi/minuto, documentato). Il rate limiting nel codice
(`RateLimiter(30, 60)`) è quindi un budget conservativo scelto da questo
progetto, non una cifra pubblicata da Betfair — dichiarato come tale nel
codice, non spacciato per un vincolo ufficiale.

**5. Betfair è un exchange, non un bookmaker — mai confuso nel codice/UI.**
Le quote sono il miglior prezzo "back" (scommessa contro altri utenti), non
il prezzo di un banco. Ogni quota è etichettata
`"Betfair (exchange, dati ritardati 1-180s)"`, mai genericamente
"bookmaker", e il `market_label` di ogni quota include esplicitamente
"Betfair" per la stessa ragione.

**6. Copertura mercati — NON verificata dal vivo (blocco di rete
dell'ambiente sandbox, non un limite di Betfair o del codice)**: fonti
secondarie indicano che i mercati Match Odds per Premier League/Serie A
vengono tipicamente creati con giorni di anticipo, con liquidità bassa
nelle fasi iniziali — non è una garanzia ufficiale Betfair. **Non è stato
possibile confermarlo con una richiesta live in questa sessione**: vedi il
blocco di rete descritto sotto. Copertura reale di 1X2/O-U 2.5 sulle
partite principali, e presenza/liquidità di corner/cartellini, **restano da
verificare dal computer dell'utente** (v. `RUNNING_LOCALLY.md`). Se un
mercato non esiste o non ha un prezzo back disponibile, il provider
restituisce nulla per quell'esito, mai un prezzo inventato.

**7. Non testato contro l'API live in questa sessione — causa verificata:
blocco di rete dell'ambiente, non mancanza di credenziali.** Le credenziali
Betfair (`BETFAIR_USERNAME`/`BETFAIR_PASSWORD`/`BETFAIR_APP_KEY`, quest'ultima
una Delayed key v1.0-DELAY generata manualmente dall'utente) **sono
configurate**. Il login diretto (`POST identitysso.betfair.it/api/login`) è
stato testato dal vivo da questa sessione **due volte**: prima con
credenziali placeholder finte, poi con le credenziali reali dell'utente —
**stesso risultato in entrambi i casi**: `HTTP 403`, pagina HTML servita da
Cloudflare, testo `"Restricted — Our Software detects that you may be
accessing the Betfair website from a country that Betfair does not accept
bets from or the traffic from your network was detected as being
unusual."`. Questo è un blocco geografico/anti-frode di Betfair stesso
(Cloudflare WAF) sull'IP di uscita di questo ambiente sandbox (verosimilmente
un IP datacenter, non italiano/residenziale) — applicato **prima** di
qualunque elaborazione delle credenziali, quindi indipendente da esse.
**L'utente ha confermato che lo stesso login funziona correttamente da un
IP italiano/residenziale** (è così che ha ottenuto la Delayed App Key). Non
è stato tentato alcun aggiramento (VPN, spoofing, ecc.) — sarebbe elusione
di una misura di sicurezza/compliance di un vero servizio scommesse, fuori
perimetro per questo progetto. La logica di costruzione richieste/parsing
risposte è testata con un client finto costruito con le **classi di risorse
reali** di `betfairlightweight` (`EventTypeResult`, `MarketCatalogue`,
`MarketBook`, ecc., con gli stessi nomi di campo camelCase delle risposte
JSON reali di Betfair), non contro dati live. **Un vero test end-to-end deve
essere eseguito dal computer dell'utente** (v. `RUNNING_LOCALLY.md`) prima
di potersi fidare di questa fonte per un'analisi vera.

**Stato nel codice**: `BetfairExchangeOddsProvider`
(`app/providers/betfair/provider.py`), categoria
`D_OFFICIAL_API_PERSONAL_ACCOUNT`, `is_implemented=True` nel registro. Le
credenziali (`betfair_app_key`/`betfair_username`/`betfair_password`) sono
lette da variabili d'ambiente tramite `app.config.Settings` (stesso standard
già in uso per `API_FOOTBALL_KEY`) — mai hardcoded, mai in chiaro nei log.
`is_available()` ritorna `False` senza tutte e tre; l'assenza degrada
correttamente, non fabbrica quote. Il provider è collegato al Decision
Layer (`app/engine/decision/analysis_runner.py`,
`app/ingestion/match_ingestion.ingest_live_odds_quotes`): per ogni partita
non ancora `FINISHED`, `run_analysis_for_match` interroga la catena di
provider quote (Betfair per primo — v. `build_default_odds_provider_chain`
in `app/providers/base/odds_provider_chain.py`) e persiste quanto trovato
come nuove righe `OddsQuote`. Se Betfair (o qualunque provider) non ha una
quota liquida per un mercato — incluso il caso limite in cui NESSUN mercato
ne ha una da nessuna fonte, il caso normale per una fixture reale in questa
sandbox (v. VERIFICATION_LOG.md) — quel mercato produce comunque un
`Candidate`/`Prediction` con probabilità/quota-modello reali, solo senza un
valore/quota bookmaker (mai fabbricato): Value/Alert = "n/d", stesso
principio già in uso per corner/cartellini tramite `additional_estimates`,
ma con il `Candidate` che partecipa comunque alla risk ladder invece di
starne fuori.

### Bzzoiro Sports Data (BSD) — dati sui giocatori — **IN PROVA, non usata dal sito**

Esclusa dall'utente nel confronto con Popepo-Bet, rivalutata il 30/12/2026 su sua richiesta
per i mercati sui giocatori (tiri, tiri in porta, gol, ammonizioni). Per ora solo raccolta e
controllo: nessun modello.

**Condizioni, lette il 30/12/2026.** Nulla vieta l'uso di questo progetto.

- [Licenza dell'API 4.0](https://sports.bzzoiro.com/docs/api-license/), in vigore dal
  1/10/2026: si possono conservare i dati per uso interno, analisi statistiche, backtest e
  sviluppo di modelli, anche dopo la fine dell'accesso. Vietato rivendere o ridistribuire i
  dati grezzi, condividere la chiave, aprire più account per aggirare i limiti. Nessuna
  citazione obbligatoria.
- [Termini 1.0](https://sports.bzzoiro.com/docs/terms/): almeno 16 anni, un account a persona.
  Citano le scommesse e lasciano all'utente il rispetto delle regole che lo riguardano. Nessuna
  garanzia su correttezza, puntualità e continuità: il servizio può chiudere.
- [Limiti](https://sports.bzzoiro.com/docs/conventions/): 7.500 richieste al giorno per
  account, azzerate a mezzanotte UTC, e 25 al secondo. Calcio gratuito, senza carta.
- `robots.txt` esclude `/api/` dai programmi che esplorano il web: da questo ambiente l'API non
  è mai stata chiamata. La usa solo l'utente, dal suo PC e con la sua chiave, come previsto.

**Riserve.**

- Le fonti di BSD non sono dichiarate.
- Le stagioni disponibili si sanno solo con la chiave. Formazioni di tutti i campionati, dichiarate
  da BSD il 15/08/2026: 98,6% nel 2026, 69% nel 2025, 8% nel 2024, 3% nel 2023, quasi nulla
  prima del 2022. L'archivio è ancora in riempimento.
- Le stagioni più complete sono quindi 2025/26 e 2026/27, già usate per la verifica finale.
- Un numero che BSD non conosce, nelle righe dei giocatori, vale 0 e non "manca".
- Le assenze lette dopo la partita possono non essere quelle note prima. Per questo lo script
  salva a parte formazioni previste e assenze delle partite dei prossimi 7 giorni.

**Come funziona.** `Dati-Giocatori.cmd` → `bsd.ps1` → `backend/scripts/bsd_players.py`. Codice
in `backend/app/bsd/`, che il sito non carica (c'è un test). Tabelle `bsd_events` e
`bsd_answers`, senza collegamenti con le altre: si possono cancellare senza conseguenze. Le
risposte sono conservate come arrivano. Quattro richieste al secondo al massimo, stop a 100 dalla
fine della quota. Prima le stagioni recenti; se in 20 partite di una stagione non c'è nessun dato
sui giocatori, la stagione viene saltata e riprovata dopo 30 giorni.

**Rapporto.** Partite per stagione, completezza e differenze da football-data.co.uk, sia sulle
statistiche di squadra sia sulla somma dei giocatori. Le squadre si riconoscono dal calendario
(stessi giorni di gara), non dal nome.

**Verificato solo con risposte finte** nella forma descritta dalla documentazione, non ancora
sull'API vera.

### FantaLab — moduli/titolari/tiratori/ballottaggi (Serie A) — **ACCANTONATO**

> **Stato finale: accantonato su decisione esplicita dell'utente, per
> complessità/rischio di autenticazione (AWS Cognito + Premium login
> automatizzato), non per un divieto ToS.** Questa è una distinzione
> importante da non confondere con gli accantonamenti "categoria C" delle
> altre fonti di questo documento (diretta.it/Flashscore, legaseriea.it,
> WhoScored/SofaScore a un livello più attenuato): lì il blocco viene da una
> clausola ToS esplicita che vieta scraping/estrazione. Qui **nessuna
> clausola ToS di questo tipo è stata trovata** (v. punto 2 sotto) — il
> blocco è puramente tecnico/di rischio: i dati reali sono raggiungibili solo
> autenticandosi come l'utente Premium tramite un flusso di login (AWS
> Cognito) che richiederebbe automazione GUI ripetuta del proprio account
> pagante, con relativo rischio di sospensione. L'utente, informato di
> questo, **ha scelto esplicitamente di non autorizzare l'automazione del
> login Premium/Cognito** — non per un problema di legittimità della fonte,
> ma perché il rischio per il proprio account è troppo alto. Nessun
> `LineupProvider`/`TacticalProvider` verrà quindi costruito per FantaLab in
> questo progetto, salvo un cambio di decisione esplicito e futuro
> dell'utente.

**Audit tecnico eseguito, implementazione bloccata e segnalata all'utente
invece di essere risolta unilateralmente** — non per scelta, ma perché la
premessa tecnica data ("verifica se esiste un'API sottostante come per
understat, prima di considerare un browser headless") si è risolta in
negativo in un modo qualitativamente diverso da ogni altra fonte di questo
progetto.

**1. Verifica tecnica (fetch reali di questa sessione)**: `fantalab.it` è
un'app React a bundle unico (`main.adb6a8b9.js`, ~2.7MB — confermato via
`asset-manifest.json` che non esiste alcun altro chunk JS, quindi tutta la
logica client è in quel file). Ispezionando il bundle:
- `api.fantalab.it` esiste ma serve **solo** funzioni di marketing/deep-link
  (`update_state`, `sign-out-marketing`, `links/click`, `links/deferred`,
  `kite/link/.../redeem`) — nessun endpoint dati calcio.
- I dati reali (moduli, titolari, ballottaggi, tiratori) risiedono in un
  **Firebase Realtime Database** (`fantalab-79eaa-default-rtdb...`).
  Verificato dal vivo: `GET /.json` senza auth → `401 "Permission denied"` —
  serve un token valido per ogni lettura.
- Il login utente passa per **AWS Cognito via Amplify SDK** (flusso SRP) — un
  sistema di identità diverso da Firebase Auth. **Non è stata trovata da
  nessuna parte nel bundle** una chiamata a `identitytoolkit.googleapis.com`
  né un endpoint di scambio custom-token che colleghi Cognito → Firebase:
  non è determinabile da analisi statica se/come una sessione Cognito
  autenticata dia accesso in lettura al RTDB.
- Nessuna API pubblica/developer scopribile: le stringhe `"no api key"`
  trovate sono errori interni generici dell'SDK Amplify, non specifici di
  FantaLab. La clausola ToS "Condizioni d'uso dell'API" (v. punto 2) è
  boilerplate del template legale, senza endpoint/documentazione concreti.

**2. ToS reali di FantaLab (non di fantacalcio.it — società distinta, verifica
esplicitamente richiesta e rispettata)**: recuperati su Iubenda
(`https://www.iubenda.com/termini-e-condizioni/96070560`, dominio proprio di
"FantaLab LTD", confermato dal testo). Nessuna clausola esplicita su
bot/scraping/crawling/automazione trovata. C'è un divieto generico di
"copiare, scaricare, condividere oltre i limiti... senza consenso scritto"
oltre l'uso personale non commerciale, e un divieto di far agire terzi
tramite il proprio account "anche a propria insaputa" — quest'ultimo
inquadrato come sicurezza/frode dell'account, non esplicitamente come
automazione.

**3. Perché mi sono fermato invece di implementare**: a differenza di
understat (endpoint JSON semplice trovato e chiamabile con `httpx`), qui non
esiste alcuna API piana raggiungibile senza risolvere un ponte di
autenticazione non visibile staticamente tra due sistemi di identità diversi
(Cognito per il login, Firebase per i dati). L'unica via praticabile sarebbe:
un browser headless con login Premium reale e ripetuto contro un login
protetto da Cognito (tipicamente abbinato a bot-detection AWS WAF), più
un tentativo di reverse-engineering del collegamento Cognito→Firebase
osservabile solo con traffico live da una sessione autenticata vera. Questo è
un salto di rischio/impegno — automazione GUI reale sul conto Premium
dell'utente, non semplici richieste HTTP dirette — rispetto a tutto ciò che è
stato implementato finora in questo progetto, e rientra esplicitamente nel
caso "ambiguità che richiede una decisione dell'utente" piuttosto che una
scelta risolvibile autonomamente. **Nessun `LineupProvider`/`TacticalProvider`
per FantaLab è stato implementato.** Non è stato inoltre possibile verificare
se il "Centro Dati" copra davvero Premier League/Liga/Bundesliga/Ligue 1 o solo
Serie A in pratica, perché la verifica richiederebbe lo stesso accesso
autenticato bloccato sopra.

**Nota sul rischio verso il proprio account (categoria distinta dai rischi
ToS verso terzi)**: se in futuro l'utente autorizzasse l'automazione del
login Premium, quel rischio andrebbe documentato come categoria a sé —
sospensione del proprio account per automazione ripetuta, un rischio che
ricade sull'utente stesso, non su un terzo — distinto dai rischi ToS-verso-
il-sito già visti per WhoScored/SofaScore/Betson. Uno standard di gestione configurazione esiste già in questo progetto
(`app/config.py`, `pydantic_settings.BaseSettings`, valori letti da un file
`.env` non versionato, con la convenzione esplicita che l'assenza di una
chiave deve degradare a "provider non disponibile", mai a un fallback con
dati fabbricati — v. `api_football_key` come esempio già in uso). Andrebbe
esteso con campi analoghi (es. `fantalab_email`/`fantalab_password`, opzionali,
mai hardcoded né in chiaro nel codice o nei log) solo se e quando questo
lavoro verrà sbloccato dall'utente.

**Decisione dell'utente (turno successivo a questo audit): non autorizzato.**
L'utente ha esplicitamente rifiutato di autorizzare l'automazione del login
Premium/Cognito, per il rischio verso il proprio account — non ha messo in
discussione la legittimità della fonte in sé. FantaLab resta quindi
**accantonato per complessità/rischio di autenticazione, non per ToS**, a
differenza delle altre fonti categoria C di questo documento.


### Moduli/tattica/formazioni da fonti editoriali — Serie A + Premier League

**Riaudit completo in questa sessione** (il blocco precedente per SOS Fanta e
Gazzetta era etichettato solo "ToS ed endpoint non verificati" — un'assenza di
verifica, non un divieto ToS accertato — quindi riaprire l'analisi con il
nuovo scopo (moduli/tattica invece di probabili formazioni player-level) era
legittimo, non un modo per aggirare un vincolo già noto. Il riaudit ha però
**confermato categoria C per Gazzetta con una motivazione nuova e concreta**,
non l'ha declassata.)

#### Gazzetta dello Sport — confermata CATEGORIA C, motivo nuovo trovato

Verificato dal vivo: la pagina di ogni articolo (es.
`/calcio/fantanews/.../genoa-frosinone-formazioni-ufficiali-tutti-i-titolari.shtml`)
contiene davvero le formazioni in formato strutturato e affidabile
(`"genoa (3-5-2) — Bijlow; Marcandalli, Ostigard, Vasquez; ...; Colombo,
Osmajic. Allenatore: De Rossi"` — convenzione giornalistica italiana
rigida, regex-parsabile), ma il footer del sito linka una
**`Data Mining Policy`** (`https://www.gazzetta.it/data_mining_policy.shtml`,
fetch reale) che recita:

> "L'estrazione di testo e dati dal sito web o dai servizi... è espressamente
> riservata a RCS Mediagroup s.p.a. ai sensi dell'art. 70-quater l. 633/1941...
> senza il preventivo consenso scritto... l'utente o terzi non potranno...
> utilizzare alcuno strumento... (tra cui... robot, spider, script...) per
> estrarre, conservare, copiare, trattare... o per effettuare raccolta
> massiva (ad esempio mediante strumenti di 'web/data scraping')... o
> altrimenti... accedere o raccogliere contenuti... utilizzando mezzi
> automatici (tra cui... bot, crawlers), salvo che per finalità di
> indicizzazione delle pagine del sito web su motori di ricerca... con
> esclusione di ogni altra utilizzazione."

Questa è l'esplicita clausola di opt-out del text-and-data-mining prevista
dall'art. 4 della Direttiva UE 2019/790 (recepita in Italia come art. 70-quater
l. 633/1941) — **nessuna eccezione per uso personale**, stesso livello di
assolutezza della clausola di diretta.it/Flashscore. **Il cambio di caso
d'uso (moduli/tattica invece di probabili formazioni player-level) non
riapre questa fonte**: il divieto è generale e riguarda l'estrazione in sé,
non uno scopo specifico. Gazzetta dello Sport resta categoria C, ora
verificata con un motivo concreto invece che per assenza di verifica.

#### SOS Fanta — non perseguita (affiliazione di rischio + contenuto non strutturato)

Verificato dal vivo: il footer di sosfanta.com dichiara "SOS Fanta SRL...
è affiliato al network Gazzanet di RCS Mediagroup S.p.a." (metadati del
player video interni confermano `data-dailymotion-owner-value="rcs-gazzetta"`)
— **una società legalmente distinta ma affiliata allo stesso gruppo
editoriale di Gazzetta**, non un'omonimia casuale. Il contenuto stesso
dell'articolo "probabili formazioni" verificato
(`/news/como-parma-probabili-formazioni-.../`) è **prosa libera**
("Occhio alle possibili rotazioni di Fabregas post-Champions League nel
Como. In difesa è tutto apertissimo: Smolcic e Kaiki sono pronti se
dovessero riposare Couto e Valle...") — non il formato strutturato
"Squadra (modulo) — Titolare1, Titolare2..." di Gazzetta, quindi richiede
interpretazione/NLP per essere estratto in modo affidabile, esattamente il
caso in cui non forzare un parser fragile. Non perseguita per la somma di
questi due motivi (non ho trovato la Data Mining Policy identica su
sosfanta.com stesso, quindi non è un C dello stesso tipo di Gazzetta — è
"non perseguita per rischio di affiliazione + dati inaffidabili").

#### Sky Sport Italia — bloccato tecnicamente (non un motivo ToS)

`https://sport.sky.it/` e `https://sport.sky.it/calcio` restituiscono
entrambi `HTTP 200` ma con il corpo di una pagina di errore Akamai
("This page can't be displayed... Contact support...", header
`server-timing: ak_p` confermato) — stessa classe di blocco già vista per
ePlay24/fbref (edge/WAF, non un contenuto reale). Non è stato quindi
possibile verificare né la struttura né i ToS reali di questa fonte in
questa sessione.

#### Corriere dello Sport — **VIABILE, categoria B, implementata (solo modulo tattico, Serie A)**

Verificato dal vivo, tutti e tre gli assi richiesti:
- **robots.txt permissivo**: nessun disallow generale su `/calcio/` o
  `/probabili-formazioni/`, nessuna esclusione di crawler AI per nome (a
  differenza di Gazzetta/BBC/livescores.com).
- **`llms.txt` esplicito** (`https://www.corrieredellosport.it/llms.txt`,
  fetch reale) — un file volontario, machine-readable, che **autorizza
  esplicitamente** "discovery, indexing guidance and informational
  reference" alle pagine pubbliche del sito, richiedendo solo attribuzione,
  e **vieta solo** "model training, dataset creation, commercial
  redistribution, large-scale extraction or automated republication...
  requires a separate commercial license" — nessuna di queste è il caso
  d'uso di questo progetto (uso singolo, personale, non commerciale, lookup
  puntuali per singola partita, mai bulk né ridistribuzione). Nessuna
  clausola equivalente alla Data Mining Policy di Gazzetta trovata nei ToS
  principali del sito (verificati dal vivo) — una differenza reale tra due
  testate che altrimenti si potrebbero assumere equivalenti, non
  un'assunzione.
- **Struttura tecnica reale**: `GET /probabili-formazioni/calcio/serie-a`
  restituisce HTML server-renderizzato (non un guscio SPA) con un blocco
  per ogni partita della giornata, esplicitamente etichettato **"dati
  OPTA"** nel testo della pagina, con classi CSS fisse
  `ProbabiliFormazioni_teamName__*` / `ProbabiliFormazioni_teamFormation__*`
  — il div del modulo è vuoto finché la fonte non lo conosce, popolato con
  una stringa tipo `"4-3-3"` una volta annunciato. Verificato con 8 partite
  reali della giornata odierna (12-14/09/2026).

**Limite esplicito, non nascosto**: questa pagina **non espone mai nomi di
giocatori**, solo il modulo tattico di squadra. `CorriereDelloSportLineupProvider`
(`app/providers/corriere_dello_sport/provider.py`) restituisce quindi sempre
`player_names_starting=[]` — **non copre probabili titolari, tiratori di
rigori/punizioni, né ballottaggi a livello di singolo giocatore**. Nessuna
fonte auditata in questa sessione (Gazzetta, SOS Fanta, Sky Sport Italia)
si è rivelata utilizzabile per quel livello di dettaglio a un rischio
accettabile E in forma strutturata affidabile — documentato onestamente
come limite, non forzato con un parser di prosa fragile. Solo Serie A:
nessuna pagina equivalente `/probabili-formazioni/calcio/premier-league`
esiste su questo sito (verificato, `404`).

#### Premier League — nessuna fonte equivalente trovata

- **BBC Sport**: **CATEGORIA C, il divieto più esplicito trovato in questo
  progetto.** Il `robots.txt` stesso (fetch reale, `bbc.com/robots.txt`)
  dichiara in inglese semplice, come commento non normativo ma
  programmatico: *"No scraping, crawling, or systematic extraction of
  content... No text and data mining (TDM) under Article 4 of the EU
  Directive on Copyright in the Digital Single Market... The BBC reserves
  all rights in its content and expressly opts out of any statutory
  exceptions in any jurisdiction for text and data mining."* Nessuna
  ambiguità da interpretare, nessuna eccezione per uso personale.
- **Sky Sports UK**: **non perseguita, onestamente per insufficiente
  verifica/struttura, non per un blocco trovato.** `robots.txt` è permissivo
  sulle sezioni calcio generali; non è stata però trovata una pagina/widget
  con probabili formazioni strutturate equivalente a quella di Corriere
  dello Sport — il "team news" sembra incorporato come prosa dentro gli
  articoli di preview, non in campi strutturati estratti in questa sessione.
  Non è stata inoltre individuata la pagina ToS specifica di skysports.com
  (il link nel footer porta a termini di sky.com relativi al servizio
  broadband/TV, non al sito sportivo). **Nessuna fonte equivalente per
  qualità/rischio a Corriere dello Sport è stata trovata per la Premier
  League in questa sessione** — documentato onestamente come limite, non
  forzato.

**Stato nel codice**: `CorriereDelloSportLineupProvider` è l'unico
`LineupProvider` con dati reali in questo progetto (categoria B, Serie A,
solo modulo tattico). `SosFantaLineupProvider`/`GazzettaLineupProvider`
restano stub non implementati (categoria C, confermata con motivo concreto).
Nessun provider Premier League aggiunto.

---

## Categoria E — API commerciali di aggregazione quote (rivendita di terzi, non scraping)

**Perché non è categoria D.** D (v. sopra) è la fonte *originale* stessa,
usata tramite l'account personale dell'utente con quella fonte — Betfair è
Betfair. Qui invece si tratta di un prodotto commerciale di terze parti che
rivende/riaggrega i dati di ALTRE fonti (incluso Betfair Exchange stesso)
come proprio business a pagamento, sotto propri termini commerciali — non
c'è scraping da classificare per rischio ToS (a differenza di A/B/C), ma
nemmeno è "la fonte stessa" (a differenza di D). Da qui la nuova categoria
`E_COMMERCIAL_AGGREGATOR_API` in `app.models.enums.DataSourceCategory`
(richiede la migrazione Alembic `47e8dcc15c1c`, stesso motivo di D: la
colonna `category` di `sources` è un ENUM nativo Postgres).

Richiesta esplicita dell'utente: valutare servizi API commerciali pensati
per questo esatto caso d'uso (a differenza di diretta.it/livescore.com, siti
consumer con ToS ostili allo scraping), verificando ciascuno con lo stesso
rigore delle fonti precedenti ma sul rischio pratico (affidabilità,
copertura, limiti) più che sul rischio ToS.

### Tre candidati verificati dal vivo, uno solo utilizzabile

**1. odds-api.io — SCARTATO, verificato dalla pagina prezzi reale
(`odds-api.io/pricing/free`), non dal marketing.** Due problemi reali,
diversi da quanto assunto inizialmente:
- **Le nuove chiavi gratuite sono sospese a tempo indeterminato**: "New
  free keys are paused indefinitely; existing free keys keep working under
  the same limits." Senza una chiave già esistente da prima, oggi non è
  possibile nemmeno registrarsi al piano gratuito.
- **Il piano gratuito NON include Betfair Exchange**, contrariamente
  all'assunzione iniziale: "Limited to 2 recreational bookmakers... Sharp
  books, exchanges, and prediction markets require paid plans." Solo
  bookmaker generici (Bet365/DraftKings/FanDuel), non l'exchange.
  Nessuna carta di credito richiesta (confermato), ma questo non basta a
  renderlo utilizzabile per questo progetto.

**2. oddspapi.io — tecnicamente utilizzabile, ma limite pratico
disqualificante, verificato con un calcolo reale (non stimato).** Email
sola per la registrazione (nessuna carta, confermato dalla stringa
`create_account` incorporata nella pagina reale), **tutti** i bookmaker
inclusi (Betfair Exchange incluso — confermato dalla stessa fonte: "our
free plan with ALL sports & bookmakers"), ma **250 richieste/mese**
(verificato nell'HTML grezzo della pagina, non un titolo di blog).
L'endpoint è per singola fixture (`GET /fixtures/{fixtureId}/odds`), non
per intero campionato: aggiornare le 20 fixture reali di questo progetto
costa ~20-24 richieste per singolo giro completo → **~10-11 aggiornamenti
possibili al mese in totale**, non un "aggiornamento periodico" utilizzabile
per un pulsante "AGGIORNA ANALISI" pensato per essere cliccato quando
serve. Scartato per questo motivo pratico, non per ToS (i termini
permettono esplicitamente questo uso, vietano solo la rivendita dei dati
grezzi come prodotto a sé).

**3. The Odds API (`the-odds-api.com`) — SCELTO, implementato.** V.
dettaglio sotto. **Attenzione al nome**: esiste un prodotto diverso,
`theoddsapi.com` (senza trattini), di un'altra azienda (footer: "© 2026
TheOddsAPI · theoddsapi.com", contro "© 2026 The Odds API" del sito con
trattino) — il suo piano gratuito è limitato a NBA/MLB `h2h`, nessun
calcio, quindi irrilevante per questo progetto. Ogni affermazione sotto è
verificata sul dominio **con trattino**, letta dalle sue pagine primarie
(pricing, docs v4, termini), non da un riassunto di terzi (compresi i blog
di oddspapi.io stesso, che confronta sé stesso ai concorrenti — trattati
con lo scetticismo dovuto a un conflitto di interesse, mai come fonte
primaria).

### The Odds API — dettaglio

**Piano gratuito "Starter", verificato dalla pagina prezzi reale**: $0/mese,
**500 crediti/mese**, nessuna carta di credito, "all sports"/"all betting
markets", "most bookmakers" (i piani a pagamento sbloccano "all
bookmakers" — quali specificamente restano esclusi sul gratuito non è
documentato da nessuna parte raggiunta in questa sessione).

**Calcolo realistico dei limiti (richiesto esplicitamente, non stimato a
occhio)**: il costo per chiamata è `mercati × regioni` crediti (es. 2
mercati × 1 regione = 2 crediti). **Una singola chiamata restituisce le
quote di OGNI fixture futura dell'intero campionato**, non per singola
partita (`GET /v4/sports/{sport}/odds`, verificato: "Returns a list of
upcoming and live games... for a given sport, region and market") — quindi
aggiornare le 20 fixture reali (EPL+Serie A) costa **~4 crediti per giro
completo** (2 campionati × 2 mercati × 1 regione), indipendentemente da
quante partite ci sono davvero in quel momento. 500/4 ≈ **125 aggiornamenti
completi al mese**, circa 4 al giorno — realisticamente utilizzabile per un
pulsante "AGGIORNA ANALISI" cliccato quando serve, a differenza di
oddspapi.io. Il provider aggiunge una cache di 10 minuti per campionato
(`TheOddsApiOddsProvider._events_cache`) proprio per evitare che un batch di
20 partite in una sola richiesta `analyze-batch` consumi 4 crediti per
partita invece di 4 crediti totali.

> **Correzione, 29/12/2026.** Fino a questa data la cache non aveva effetto: la
> catena di provider veniva ricreata per ogni partita, quindi un giro da 20
> partite sarebbe costato circa 60 crediti (~8 giri al mese, non 125). Ora
> `analyze-batch` usa una sola catena per tutto il batch. L'analisi di una
> singola partita dalla sua pagina costa 2-4 crediti.

**Copertura EPL/Serie A**: chiavi di sport dedicate e documentate
(`soccer_epl`, `soccer_italy_serie_a`), non un generico "soccer" da
filtrare a mano. Mercati **1X2 (`h2h`, include il pareggio per il calcio) e
Over/Under (`totals`)** confermati sulla stessa pagina, stesso costo in
crediti indipendentemente dal mercato.

**Betfair Exchange incluso**: `betfair_ex_uk`/`betfair_ex_eu`/`betfair_ex_au`
compaiono nell'elenco bookmaker pubblico senza l'annotazione "Only available
on paid subscriptions" che invece compare esplicitamente per altri
bookmaker (es. Caesars, Fanatics) — indizio concreto (non una garanzia
assoluta, la pagina non lo dichiara esplicitamente per ogni singolo
bookmaker) che sia incluso anche sul piano gratuito. Il provider chiede solo la
regione `uk` (ogni regione in più raddoppia il costo) e preferisce Betfair
Exchange, poi Smarkets, Matchbook, William Hill e Unibet. Una versione
precedente indicava Pinnacle e Bet365 come riserve, ma nell'elenco ufficiale
Pinnacle è nella regione `eu` e Bet365 non è disponibile per il calcio —
**mai confuso con una quota Betfair diretta**: `bookmaker_name` include
sempre "via The Odds API (non diretto)" quando la fonte scelta è Betfair,
o il nome del bookmaker effettivo altrimenti — non c'è mai un'etichetta
generica "quota" che nasconda quale dei due canali (diretto vs relay) ha
prodotto il numero, esattamente perché i due possono differire leggermente
(tempi di cattura/cache diversi).

**Bonus reale, non atteso: mercati corner/cartellini esistono**
(`alternate_totals_corners`, `alternate_totals_cards`,
`alternate_spreads_corners`, `alternate_spreads_cards`, `corners_1x2`), ma solo
con l'endpoint per singolo evento (`/events/{eventId}/odds`): una richiesta per
partita, quindi fino a 20 crediti per mercato a ogni giro, non lo stesso costo
dei mercati principali come scritto in precedenza — qualcosa che Betfair
Exchange non ha mai potuto confermare da questa sandbox (bloccata di rete).
**Non implementato in questo giro**, perché la stessa documentazione
ammette onestamente: "coverage of non-featured markets is currently limited
to selected bookmakers and sports, and expanding over time" — collegarli
alla cieca senza una risposta reale che confermi la copertura EPL/Serie A
specifica sarebbe lo stesso errore di "fonte inventata" che questo progetto
evita sistematicamente. Resta un passo successivo concreto, non un vicolo
cieco.

**Termini di servizio, letti direttamente (non riassunti da terzi)**:
`the-odds-api.com/terms-and-conditions.html` permette esplicitamente
"training statistical and machine learning models", "displaying our data in
a UI... including for commercial use", "research papers and analytical
dashboards" — esattamente il caso d'uso di questo progetto. Vieta solo
rivendere/ridistribuire i dati grezzi "as a standalone data product", cosa
che questo progetto non fa mai. Nessuna garanzia di accuratezza dei dati
(clausola standard, come per ogni altra fonte quote di questo documento).

**Non testato dal vivo in questa sessione — ma per un motivo diverso da
Betfair.** `api.the-odds-api.com` è **raggiungibile da questa sandbox**
(verificato: `GET /v4/sports/soccer_epl/odds?apiKey=chiave-non-valida`
risponde `401` con un errore JSON pulito e ben formato — `{"message":"API
key is not valid...", "error_code":"INVALID_KEY"}` — non un blocco di rete
come per Betfair). Manca solo una chiave gratuita reale, che richiede una
registrazione (verosimilmente con verifica email, come per
`API_FOOTBALL_KEY`/`FOOTBALL_DATA_ORG_API_KEY` prima che l'utente le
fornisse) — questa sessione non ha una casella email reale da usare. **A
differenza di Betfair, una volta ottenuta la chiave questo provider può
essere verificato dal vivo anche da questa stessa sandbox**, non solo dal
computer dell'utente.

**Istruzioni esatte per ottenere la chiave (passo dell'utente, non
automatizzabile da qui)**:
1. Vai su <https://the-odds-api.com/> (con il trattino — non
   `theoddsapi.com`).
2. Scorri alla sezione prezzi, scegli il piano **"Starter" (gratuito)**.
3. Registrati con la tua email (nessuna carta di credito richiesta).
4. La chiave API appare nella dashboard dopo la registrazione.
5. Aggiungi `THE_ODDS_API_KEY=<la tua chiave>` a `backend/.env`.

**Logica di richiesta/parsing della risposta testata** contro la forma JSON
reale documentata su `the-odds-api.com/liveapi/guides/v4/` (letta
direttamente da questa sessione, non assunta) — `httpx.MockTransport`,
`tests/test_the_odds_api_provider.py`, non contro l'API live. Il matching
nome-squadra è un confronto case-insensitive per sottostringa, non una
mappa di alias verificata come `UNDERSTAT_TEAM_NAME_ALIASES` (nessuna
risposta reale osservata in questa sessione da cui costruirne una) —
segnalato esplicitamente nel docstring del provider come punto da rivedere
con dati reali. Una partita è accettata solo se anche l'orario coincide (±12
ore), perché "Milan" per sottostringa corrisponde anche a "Inter Milan".

**Stato nel codice**: `TheOddsApiOddsProvider`
(`app/providers/the_odds_api/provider.py`), categoria
`E_COMMERCIAL_AGGREGATOR_API`. Collegato a `build_default_odds_provider_chain`
**dopo** Betfair Exchange, non prima: Betfair (una volta raggiungibile) non
ha un tetto di richieste paragonabile, quindi provarlo per primo non costa
nulla quando funziona e usa questa fonte a budget limitato solo quando
Betfair davvero non è configurato/raggiungibile — l'ordine inverso
brucerebbe crediti del piano gratuito a ogni chiamata anche quando la fonte
ufficiale va bene, senza alcun beneficio. `THE_ODDS_API_KEY` letta da
variabile d'ambiente tramite `app.config.Settings`, stesso standard già in
uso — mai hardcoded. `is_available()` ritorna `False` senza chiave;
l'assenza degrada correttamente, non fabbrica quote.

---

## Riepilogo implementazione (anche in `app/ingestion/source_registry.py`)

| Fonte | Categoria | Implementata | Note |
|---|---|---|---|
| football-data.co.uk | A | ✅ | Fonte primaria. Solo uso privato (v. nota del 29/12/2026) |
| football-data.org | A | ✅ | Fixture/calendario (prossima giornata) — chiave gratuita propria, verificata dal vivo (29/12/2026: 20 partite) |
| API-Football | A | ✅ | Richiede chiave propria |
| Open-Meteo | A | ✅ | Meteo |
| RSS/Atom generico | A | ✅ | News, URL da configurazione |
| fbref.com | A | ❌ | Bloccato da Cloudflare — decisione utente: non aggirare |
| StatsBomb Open Data | A | ❌ | Non copre stagioni correnti |
| AIA-FIGC / PGMOL | A | ❌ | AIA bloccata da Cloudflare; PGMOL ora raggiungibile su proref.co.uk (29/12/2026), audit da fare |
| Transfermarkt | A | ❌ | ToS non verificato a fondo |
| understat.com | B | ⚠️ | **Sito offline** (verificato 29/12/2026). Provider implementato ma senza dati; flag richiesto |
| WhoScored | B | ❌ | Flag di conferma richiesto, scraping non implementato |
| SofaScore | B | ❌ | Flag di conferma richiesto, scraping non implementato |
| SOS Fanta | C | ❌ | Affiliata RCS (Gazzanet) + contenuto prosa non strutturato — non perseguita |
| Gazzetta dello Sport | C | ❌ | **Confermata con motivo concreto**: Data Mining Policy esplicita (art. 70-quater), no eccezione uso personale |
| Corriere dello Sport (moduli, Serie A) | B | ✅ | Solo modulo tattico (mai nomi giocatori) — Opta, llms.txt permissivo, no clausola TDM |
| Sky Sport Italia | C | ❌ | Bloccato tecnicamente (Akamai edge), non un motivo ToS |
| BBC Sport (Premier League) | C | ❌ | Divieto più esplicito del progetto: robots.txt vieta scraping/TDM in inglese semplice |
| Sky Sports UK (Premier League) | C | ❌ | Non perseguita — nessuna struttura equivalente trovata, ToS specifico non individuato |
| ePlay24 | C | ❌ | Solo interfaccia — nessun accesso reale noto |
| legaseriea.it | C | ❌ | Vietato dai propri termini |
| Betson (via diretta.it, quote) | C | ❌ | Override utente esplicito accettato; bloccato da limite tecnico ambiente (browser headless) |
| livescore.com (quote, backup) | C | ❌ | Auditata da zero; quote dietro widget affiliato gated, mai osservate dal vivo |
| Betfair Exchange (quote ufficiali) | D | ✅ | API ufficiale via account personale, credenziali configurate — collegata al Decision Layer; non testata dal vivo da questa sessione (blocco di rete Cloudflare sull'IP sandbox, confermato funzionante da IP italiano — v. RUNNING_LOCALLY.md) |
| Bzzoiro Sports Data (giocatori) | D | ⚠️ | **In prova**: solo raccolta e controllo, tabelle separate, non usata dal sito (30/12/2026) |
| The Odds API (the-odds-api.com, quote aggregate) | E | ✅ | Fallback dopo Betfair — 500 crediti/mese, ~125 aggiornamenti/mese realistici per 20 fixture; rete raggiungibile da qui, manca solo una chiave utente (registrazione email) |
| odds-api.io (quote aggregate) | E | ❌ | Nuove chiavi gratuite sospese a tempo indeterminato; piano gratuito comunque esclude Betfair Exchange/sharp book |
| oddspapi.io (quote aggregate) | E | ❌ | Tecnicamente utilizzabile (tutti i bookmaker, no carta) ma 250 richieste/mese, per-fixture non per-campionato → ~10-11 aggiornamenti/mese, non utilizzabile in pratica |
| FantaLab (moduli/titolari/ballottaggi) | C | ❌ | **Accantonato per rischio autenticazione (Cognito), non per ToS** — utente ha rifiutato l'automazione del login Premium |
