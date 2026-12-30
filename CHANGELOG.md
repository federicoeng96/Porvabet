# Changelog

Un rigo di sintesi per ogni commit di questa (lunga) sessione autonoma, in
ordine cronologico, per una revisione rapida senza dover rileggere ogni
commit singolarmente. Non sostituisce `git log`/i messaggi di commit
completi — è un indice.

## Sessione precedente (contesto)

- `e5dba5b` — Vertical slice iniziale: motore di analisi pre-match (dati
  sintetici, architettura completa).
- `6055d0a` — Prima ingestione reale (7.600 partite EPL+Serie A) e primo
  backtest walk-forward reale.
- `cb791e8` — Mercati corner/cartellini, verifica definitiva accesso ePlay24,
  tracciamento esplicito del rischio legale per fonte dati.

## Sessione corrente

- `540b242` — Binomiale negativa testata contro Poisson per corner/cartellini
  (stesso backtest reale, stesso periodo): non risolve l'overconfidence nelle
  code alte in modo consistente → **Poisson resta il modello di produzione**.
  Chiusura definitiva di diretta.it (gap già coperto da football-data.co.uk).
  Aggiunta `app/backtest/persistence.py` (aggregazione backtest → riga DB).
- `6dffd09` — Roadmap item 1 (persistere risultati di backtest) completato
  con numeri reali: 8 righe `ModelVersion`/`Backtest` scritte in DB.
- `3b8aac6` — Roadmap item 2 (refit più frequente su tutte le stagioni)
  completato: Brier/log loss migliorano leggermente, calibrazione code alte
  non risolta del tutto.
- `8cbc063` — `model_reliability` reale al posto del placeholder 0.5 (gap di
  calibrazione dalla riga `Backtest` persistita, fail-conservative se non
  stimabile). Trovato e corretto un bug di etichettatura (`refit_batch_days`
  mostrato come 21 quando il codice usava 7) in BACKTEST_SPEC.md/ROADMAP.md.
  Aggiunto modulo di calibrazione post-hoc (Platt + isotonica) non ancora
  validato sui dati reali (prossimo commit).
- `fee54c0` — Aggiornato CHANGELOG.
- `45e6d63` — Platt/isotonica testate sugli 8 segmenti reali: nessuna delle
  due migliora la calibrazione code alte in modo consistente → **nessuna
  attivata in produzione**. Terzo tentativo indipendente (dopo NB e più
  stagioni) con la stessa conclusione — rafforza l'ipotesi "feature mancanti"
  sulla struttura media, non un problema di forma/calibrazione.
- `606aafb` — Aggiornato CHANGELOG.
- `2a3d20b` — Verificati fbref/understat con rete reale per la prima volta:
  **entrambi rotti**. understat ha cambiato struttura (dati non più
  incorporati nell'HTML); fbref blocca con una sfida Cloudflare prima del
  contenuto. Item 5 roadmap (Matchup Engine) bloccato sul lato dati,
  documentato onestamente invece di forzare un workaround (bypassare
  Cloudflare richiederebbe un browser reale, decisione non presa
  autonomamente).
- `5620547` — Aggiornato CHANGELOG.
- `1819e94` — Roadmap item 10 (parte 1): endpoint batch
  `POST /matches/analyze-batch` al posto di N chiamate parallele dal
  frontend. Trovato e corretto un gap reale nell'isolamento delle
  transazioni nei test (`join_transaction_mode="create_savepoint"`),
  scoperto scrivendo i primi test a livello API del progetto. Verificato
  anche end-to-end con curl contro il DB dev reale.
- `773b9ab` — Aggiornato CHANGELOG.
- `4f00313` — Roadmap item 10 (parte 2, schedina): **non implementata**,
  segnalata come ambiguità reale — non è chiaro cosa si dovrebbe salvare, e
  non esiste alcun modello utente/sessione in questo progetto su cui
  agganciarla. Nessuna decisione di prodotto presa autonomamente.
- `ba8ed21` — Aggiornato CHANGELOG.
- `07ab9d6` — Audit completo diretta.it/Betson come fonte quote reali per il
  Value/Odds Engine: **categoria C, non implementato** — ToS vieta lo
  scraping senza eccezione per uso personale, e la quota è di un bookmaker
  terzo in licenza solo per la visualizzazione. Aggiunta nota permanente
  "uso esclusivamente personale" in README.md/DATA_SOURCES.md; rivista la
  nota di rischio di WhoScored/SofaScore con la distinzione esplicita
  "uso personale abbassa il rischio pratico, non elimina il rischio
  contrattuale residuo" — nessuna fonte declassata da B ad A.
- `375c8aa` — Aggiornato CHANGELOG.
- `ea4cffb` — understat.com **riparato per davvero** (nuovo endpoint reale
  `getLeagueData`, verificato con richieste live) e **riclassificato da A a
  B** (robots.txt disallow-all, mai controllato prima). fbref non toccato
  (decisione utente). ClubElo verificato: non è xG, non raggiungibile in
  questa sessione. Nessuna altra fonte xG gratuita reale trovata. Risolti
  mismatch nomi squadra reali (Man City/Manchester City ecc.) con una mappa
  di alias esplicita. Prima estrazione reale: 10.640 righe `TacticalFeature`
  (xG/PPDA/deep completions, EPL+Serie A 2023/24) — non ancora usate da
  nessun modello statistico.
- `2e1d35b` — Aggiornato CHANGELOG.
- `d475d63` — Roadmap item 6 (Intelligence Engine): costruito solo il
  livello di **validazione** di un'ipotesi qualitativa contro dati
  `TacticalFeature` reali (fail-conservative, mai un verdetto indovinato) —
  nessuna fonte reale di segnali (news/LLM/manuale) esiste ancora, non
  fabbricata. Nessuna nuova tabella DB (dataclass in memoria).
- `46397fa` — Aggiornato CHANGELOG.
- `c818bfa` — xG di understat collegato a Dixon-Coles (correzione lambda/mu
  basata su xG-vs-gol-reali, leak-free, clippata, mai applicata sotto 5
  partite di dato). Backtestato su EPL+Serie A 2023/24: migliora davvero
  l'EPL (Brier/log loss/calibrazione code alte), non aiuta la Serie A —
  **non attivata di default** per nessuno dei due campionati, decisione
  basata sui numeri, codice testato ma non collegato al layer live.
- `0237c4f` — Correzione corner da PPDA/deep completions: correlazione reale
  confermata prima di costruire nulla (r=-0.264 PPDA, +0.447 deep
  completions) ma la correzione costruita **peggiora** Brier/log
  loss/calibrazione su ogni metrica, per entrambi i campionati — risultato
  negativo più netto di quello xG. **Non attivata**, codice testato ma non
  collegato al layer live.
- `7d42d91` — Betson (via diretta.it): override ToS esplicito richiesto
  dall'utente su un divieto assoluto (categoria C, nessuna eccezione uso
  personale), `LICENSE_RISK` dedicato distinto dai provider B. **Non
  implementato**: le quote renderizzano solo lato client e un tentativo reale
  con Playwright ha verificato che questa sessione non riesce a far passare
  un browser headless attraverso il proxy verso **nessun** host esterno
  (stessa firma di errore anche su google.com) — limite d'ambiente
  documentato, non blocco specifico del sito. livescore.com auditato da zero
  come backup (società distinta, verificata dal footer): quote reali dietro
  un widget affiliato gated per paese/utente, mai osservate dal vivo.
  `FallbackOddsProvider` implementa il fallback tra le due fonti, testato con
  provider finti. ROADMAP.md: colonna ALERT frontend rivalutata, resta non
  sbloccata (nessuna quota reale disponibile da nessuna delle due fonti).
- `939133b` — Audit FantaLab (moduli/titolari/ballottaggi): **bloccato e
  segnalato, nessuna implementazione**. Nessuna API dati piana esiste (bundle
  JS unico ispezionato per intero); i dati reali sono dietro un Firebase
  Realtime Database autenticato con un login Cognito il cui ponte verso
  Firebase non è verificabile staticamente. Richiederebbe login Premium reale
  automatizzato via browser (bloccato in questo ambiente) più un rischio
  verso l'account Premium dell'utente stesso — decisione lasciata
  esplicitamente all'utente, non presa autonomamente. Solo documentazione.
- `e11bd1a` — FantaLab **accantonato su decisione esplicita dell'utente**:
  rifiutata l'autorizzazione ad automatizzare il login Premium/Cognito.
  Documentata la distinzione esplicita da chiarire nel tempo: qui il motivo
  è rischio di autenticazione/account, non un divieto ToS come per le altre
  fonti categoria C di questo documento (nessuna clausola ToS anti-scraping
  è mai stata trovata per FantaLab). Solo documentazione.
- `25e2359` — Riaudit fonti editoriali moduli/tattica (Serie A + Premier
  League), verificato prima se il blocco precedente di SOS Fanta/Gazzetta
  fosse per ToS o altro (era "non verificato", non un divieto) prima di
  riaprirle. **Gazzetta dello Sport confermata categoria C con motivo
  concreto nuovo**: Data Mining Policy esplicita di RCS Mediagroup
  (art. 70-quater, opt-out TDM UE), nessuna eccezione uso personale — il
  nuovo caso d'uso non riapre la fonte. SOS Fanta non perseguita (affiliata
  RCS + prosa non strutturata). Sky Sport Italia bloccato tecnicamente
  (Akamai). **Corriere dello Sport implementato** (`CorriereDelloSportLineupProvider`,
  categoria B, Serie A): pagina Probabili Formazioni reale, dati Opta,
  llms.txt esplicito che autorizza uso informativo — limite dichiarato,
  solo modulo tattico, mai nomi giocatori. Premier League: nessuna fonte
  equivalente trovata (BBC Sport divieto più esplicito del progetto, Sky
  Sports UK non perseguita per assenza di struttura verificata) —
  documentato onestamente invece di forzare un parser fragile.
- `a97db5e` — Aggiunta Betfair Exchange come fonte quote **ufficiale**
  (Betting API, account personale) — nuova categoria distinta
  `D_OFFICIAL_API_PERSONAL_ACCOUNT` (non A/B/C: qui non c'è scraping da
  classificare), con migrazione Alembic dedicata per l'ENUM Postgres.
  Verificata la documentazione ufficiale (login interattivo senza
  certificato, scelto esplicitamente al posto del login "bot"; Application
  Key Delayed gratuita, mai la Live a pagamento) prima di implementare.
  Usata `betfairlightweight` (libreria reale, attiva) invece di un client
  scritto da zero. `BetfairExchangeOddsProvider` sempre etichettato
  "Betfair (exchange, dati ritardati 1-180s)", mai confuso con una quota
  da bookmaker. `FallbackOddsProvider` ora gestisce anche eccezioni
  impreviste da un provider reale, non solo `NotImplementedError`. **Non
  testato contro l'API live** (nessuna credenziale disponibile in questa
  sessione) — solo contro le classi di risorse reali di betfairlightweight.
  149 test passano (7 nuovi), lint pulito.
- `7bfbdff`/`855c1a4`/(finale) — Roadmap item 5: estensione dell'ingestione
  reale `TacticalFeature` (understat) da 1 a **tutte e 10 le stagioni**
  disponibili (2015/16–2024/25), EPL+Serie A: **106.400 righe reali**,
  verificate 15.200/15.200 apparizioni squadra-partita attese (100%). Tre
  nuovi alias squadra trovati e verificati durante il backfill (stesso
  pattern hand-curated già in uso): West Bromwich Albion→West Brom, SPAL
  2013→Spal, Parma Calcio 1913→Parma. Un ciclo di retry troppo aggressivo
  contro understat ha prodotto un pattern di errori coerente con un
  rate-limit/soft-block (non instabilità casuale) — corretto lo script:
  pausa 2s→10s tra richieste, e un controllo solo-DB che salta del tutto la
  richiesta live per una stagione già completamente persistita invece di
  rifarla sempre. Una singola esecuzione pulita ha poi completato il resto
  senza errori. 149 test passano, lint pulito.
- Rifinitura interfaccia Betfair (utente in attesa di KYC, nessuna
  credenziale ancora disponibile — nessun tentativo contro l'API live).
  Aggiunto `.env.example` con `BETFAIR_APP_KEY`/`BETFAIR_USERNAME`/
  `BETFAIR_PASSWORD` (verificato che `app.config.Settings` li legge
  correttamente). Due nuovi test: il messaggio d'errore per credenziali
  mancanti nomina esplicitamente le variabili da impostare e il livello di
  chiave richiesto (mai criptico), e la lettura reale da variabili
  d'ambiente (non solo dagli argomenti costruttore, unico percorso testato
  finora) è ora verificata. 151 test passano, lint pulito.
- `0f4feee` — Riconfermata correlazione PPDA/deep-completions vs corner su
  10 stagioni (r=−0.310/+0.424 su 15.122 oss., contro −0.264/+0.447 su
  1.516) — non un artefatto di campione piccolo. Backtest walk-forward
  completo non ripetuto: la riconferma della correlazione grezza risponde
  già alla domanda posta (il problema è nel meccanismo della correzione,
  non nella scarsità di dati) — motivato esplicitamente invece di rifare
  un test dall'esito già prevedibile.
- `11d2dfb` — Scaffolding frontend (tabella con probabilità/quota-modello
  per partite future senza quota reale): **fermato prima di implementare**,
  due blocchi architetturali reali trovati investigando, non un rinvio
  arbitrario. (1) `_build_candidates_and_predictions` salta un mercato
  senza `OddsQuote` reale — non produce mai un `Candidate` senza quota
  bookmaker, `RiskFactors.bookmaker_odds` è obbligatorio e usato nel risk
  score. (2) Verificato via query diretta: 0 partite future/senza
  risultato nei 7.600 match reali ingeriti — nessuna fonte di calendario
  fixture future è mai stata collegata. Nessuna decisione di design presa
  autonomamente su come rappresentare una "stima senza quota" nel Decision
  Layer già testato.
- `22e2a46` — Ri-testata la correzione xG su Dixon-Coles con tutte le 10
  stagioni (~12x più dati): **il precedente segnale positivo per l'EPL non
  regge** — differenze aggregate ora marginali (±0.0005-0.0007) e
  incoerenti per entrambi i campionati, compatibili con rumore. Il
  miglioramento osservato su una sola stagione era verosimilmente un
  artefatto di campione piccolo. Decisione (non attivata) confermata, ora
  su base molto più solida. Nota tecnica: riscritta la comparazione con uno
  storico per-squadra precomputato (la versione naive, O(n²) via query
  per-match, è stata uccisa dopo 7+ minuti senza output su 10 stagioni).
  151 test passano, lint pulito.
- `730c3e5` — Credenziali Betfair reali configurate (Delayed App Key
  generata manualmente dall'utente); **login verificato bloccato da questa
  sandbox, non dalle credenziali o dal codice**: HTTP 403 Cloudflare
  (geo/anti-frode) sia con credenziali placeholder sia reali, stesso
  risultato in entrambi i casi — l'utente conferma che funziona da un IP
  italiano/residenziale. Nessuna credenziale reale stampata/loggata/
  committata in nessun momento. `BetfairExchangeOddsProvider` ora interroga
  anche `OVER_UNDER_25` (non solo 1X2); corretto un bug reale nel sorgente
  di `betfairlightweight` letto direttamente (`login()` è cert-based, va
  usato `login_interactive()`); aggiunti locale italiano e rinnovo
  automatico della sessione (`keep_alive`/re-login). Nuova
  `ingest_live_odds_quotes` collega il provider al Decision Layer
  (`run_analysis_for_match` la chiama per ogni partita non `FINISHED`,
  mai un crash o una quota inventata se la fonte fallisce). I due blocchi
  architetturali già segnalati (Candidate senza quota obbligatoria;
  nessuna fixture futura reale in DB) restano aperti, non risolti da
  questo collegamento — documentato onestamente, non forzato. Nuovo
  `RUNNING_LOCALLY.md` per completare la verifica dal computer dell'utente.
  161 test passano, lint pulito.
- `fc37ef8` — **Decision Layer: "n/d" invece di riga saltata.**
  `_build_candidates_and_predictions` fa ora get-or-create di
  `Market`/`MarketOutcome` per MATCH_RESULT/TOTAL_GOALS e persiste sempre
  una `Prediction` per ogni esito con probabilità calcolabile — con quota
  reale (`Candidate`/`RiskSelection`) quando esiste, altrimenti
  `bookmaker_odds=None`/`value=None` esplicito, mai una riga assente.
  `CountEstimateOut` generalizzato in `NoOddsEstimateOut` (uno per esito,
  non solo coppie Over/Under). Frontend aggiornato. 163 test passano
  (2 nuovi end-to-end), lint pulito, build frontend verificata.
- `ac68684` — **Fixture provider reale: football-data.org, non diretta.it**
  (correzione esplicita dell'utente). diretta.it verificato dal vivo avere
  lo stesso blocco JS-rendering delle quote Betson anche per il calendario.
  `FootballDataOrgFixtureProvider` (categoria A): endpoint reale
  `GET /v4/competitions/{PL|SA}/matches?matchday=N` verificato dal vivo
  (non assunto), rete della sandbox NON bloccata verso questa API (a
  differenza di Betfair). Nessuna chiave disponibile — testato con
  `httpx.MockTransport` sullo schema JSON reale verificato.
  `ingest_upcoming_fixture` persiste `Match` `SCHEDULED`, idempotente.
  172 test passano, lint pulito.
- `10b860a` — Indagine Betfair corner/cartellini: il blocco di rete copre
  in realtà l'intero dominio betfair.com (confermato anche su
  `docs.developer.betfair.com`), non solo login/Betting API — non
  verificabile da questa sandbox. `betfairlightweight` non ha un catalogo
  market type, ma il suo In-Play Service traccia corner/cartellini come
  statistiche live (indizio reale, non conferma di un market type
  exchange). Corner/cartellini restano "n/d" per istruzione esplicita
  dell'utente — nessuna modifica di codice, solo documentazione.
- **Sessione notturna autonoma** (istruzioni: procedere con piena autorità
  decisionale tranne su due punti — nessuna spesa di denaro, nessuna fonte
  nuova con divieto ToS assoluto mai vista prima): verificato direttamente
  nel codice, non a memoria, che il precompute dei 10 livelli di rischio
  (`build_risk_ladder`, 1 principale + 2 alternative) e la sua simulazione
  nel backtest walk-forward (hit rate/ROI per livello, già in
  `BACKTEST_SPEC.md`) **erano già entrambi implementati e testati prima di
  questa sessione** — nessun lavoro necessario, solo verifica e conferma
  nei documenti (v. `ROADMAP.md` punto 19). Stesso per il frontend
  (tabella, rischio di gruppo/per-partita senza ricalcolo, schedina
  automatica, popover alert con le soglie provvisorie richieste
  10%/15%) — già completo. Aggiornati ARCHITECTURE.md/MODEL_SPEC.md/
  README.md per coerenza con lo stato reale del codice.
- `eb520ab` — Aggiunto `MORNING_SUMMARY.md`: riepilogo della sessione
  notturna (Betfair collegato, "n/d" generalizzato, fixture reali via
  football-data.org, verifica precompute 10 livelli, coerenza documentale).
- `f7e907b` — `football-data.org`: nuova `FootballDataOrgInvalidApiKeyError`
  distingue "chiave assente" da "chiave presente ma rifiutata" (400/403
  verificati dal vivo), con messaggio che nomina la variabile d'ambiente.
  Box "Azione richiesta ora" aggiunto in `RUNNING_LOCALLY.md`. 174 test
  passano, lint pulito.
- `4d8a929` — `tests/test_backtest_runner.py`: primo test automatico
  dedicato per la simulazione a 10 livelli di rischio dentro il backtest
  walk-forward (prima solo eseguita manualmente). 178 test passano.
- `2213806` — Ri-scaricato un CSV reale e fresco (E0.csv, Premier League
  2024/25): confermato che football-data.co.uk non ha mai avuto colonne
  quota per corner/cartellini (solo conteggi) — limite strutturale del
  formato, non temporaneo. Corretto un riferimento obsoleto in
  `MODEL_SPEC.md` su Betfair.
- `500c848` — Scansione completa di tutti i file tracciati: nessuna
  credenziale reale committata. Corretta un'ultima imprecisione in
  `BACKTEST_SPEC.md` (corner/cartellini elencati per errore come bloccati
  da assenza di modello — hanno già risultati reali; solo i player props
  sono bloccati da modello mancante).
- `9d6f474` — Aggiunta sezione 13/09 a `MORNING_SUMMARY.md`.
- `b4f5a79` — **Ricalibrate le soglie alert sul backtest reale** (74.100
  predizioni risolte, 10 stagioni): hit rate/ROI peggiorano
  monotonicamente al crescere della discrepanza modello-quota (39,5%→22,2%
  hit rate, ROI -3,0%→-14,6%) — il contrario dell'assunzione implicita del
  brief. `ALERT_THRESHOLD_STRONG` spostata da 0.15 a 0.20 (punto di
  rottura reale nei dati), `ALERT_THRESHOLD_INTERESTING` confermata a
  0.10. Testo di `classify_alert`/`AlertPopover.tsx` corretto: STRONG è
  ora un segnale di cautela, non più descritto come "potenziale
  mispricing". Rimossa `alert_explanation()`, funzione morta mai chiamata.
  178 test passano, lint pulito, build frontend verificata.
- Verificato che Gazzetta/Sky/BBC (auditate mesi fa in `DATA_SOURCES.md`)
  non avessero un gap implementazione-vs-audit: nessun gap trovato, il
  verdetto era già correttamente negativo per tutte tranne Corriere dello
  Sport (già implementato, ma copre solo il modulo tattico, mai i nomi
  giocatore — non sblocca i player props). `ROADMAP.md` aggiornato con un
  nuovo "Quadro onesto: verificato con dati reali vs costruito vs
  bloccato" che distingue esplicitamente cosa è verificato end-to-end con
  dati reali, cosa è costruito ma mai verificato dal vivo (in primis
  `FootballDataOrgFixtureProvider` senza chiave funzionante in questo
  ambiente) e cosa resta bloccato con motivo verificato.
- Roadmap punto 7 (prossimo item): **riverificata dal vivo la feature
  arbitro per il modello cartellini** (item 4 di "Prossimi passi
  concreti"), bloccata da mesi solo come "parser non ancora scritto".
  Verificato con richieste di rete reali da questa sandbox: `aia-figc.it`
  dietro sfida Cloudflare "Just a moment..." (stesso blocco di
  fbref.com/betfair.com), `pgmol.com` con connessione TCP azzerata (stesso
  blocco geografico di betfair.com). `premierleague.com` è raggiungibile
  ma è una SPA React lato client (nessun contenuto articolo nell'HTML
  grezzo) — non perseguita oltre: la sua API interna
  (`footballapi.pulselive.com`) non è mai stata auditata come fonte a sé,
  e usarla per un dominio dati nuovo senza lo stesso audit ToS/rischio
  già applicato a ogni altra fonte violerebbe la regola di questo
  progetto. `DATA_SOURCES.md`/`source_registry.py`/`ROADMAP.md`
  aggiornati con il motivo reale del blocco. Nessun cambio di codice
  (solo documentazione + note del registry), 178 test passano, lint
  pulito.
- **Trovata la causa reale del blocco `football-data.org` di più sessioni**:
  la chiave era presente nell'ambiente fin dall'inizio, ma sotto il nome
  `FOOTBALL_DATA_API_KEY` — il codice (via `pydantic-settings`) leggeva solo
  `FOOTBALL_DATA_ORG_API_KEY`, un nome diverso di una sola parola
  (`_ORG_`). Corretto in `app/config.py` con un `AliasChoices` che accetta
  entrambi i nomi, mantenendo `_ORG_` come nome primario per continuare a
  distinguere questa fonte (fixture live) da football-data.co.uk (CSV
  storico) in tutto il resto del codice/documentazione.
- **Prima ingestione reale di fixture future da football-data.org**
  (`scripts/ingest_upcoming_fixtures.py`): 9 partite reali della prossima
  giornata (EPL 3, Serie A 6) — inclusa esattamente la stessa classe di
  problema già vista con Man City/Man United/Milan (nomi completi
  football-data.org, es. "Manchester United FC", "FC Internazionale
  Milano", "AS Roma") che senza correzione creava un `Team` duplicato per
  ogni club già esistente da football-data.co.uk (16 duplicati su 18
  squadre, confermato interrogando il DB prima/dopo). Aggiunta
  `FOOTBALL_DATA_ORG_TEAM_NAME_ALIASES` + `resolve_or_create_team` in
  `app/ingestion/match_ingestion.py` (stesso pattern hand-curated di
  `UNDERSTAT_TEAM_NAME_ALIASES`), rieseguita l'ingestione: tutte le 17
  squadre già note ora si risolvono sulla riga `Team` esistente, solo
  Coventry City (mai vista nelle 10 stagioni storiche EPL/Serie A
  ingerite) crea una riga nuova, correttamente. 3 nuovi test dedicati,
  181 test passano, lint pulito.
- **Primo giro end-to-end reale completo, documentato in
  `VERIFICATION_LOG.md`**: fixture reale → Dixon-Coles (probabilità
  sensate su Man United–Man City e Napoli–Bologna) → tentativo quota
  Betfair (403 reale confermato di nuovo dal vivo) → Decision Layer.
  Qui il giro reale ha trovato quello che nessun test sintetico aveva mai
  potuto trovare: quando **nessun mercato ha una quota da nessuna fonte**
  (il caso normale per ogni fixture futura reale in questa sandbox),
  `run_analysis_for_match` interrompe l'intera analisi con
  `InsufficientDataError` invece di salvare le righe "n/d" — un
  comportamento preesistente e deliberatamente testato (non un bug di
  stanotte, v. `test_run_analysis_survives_live_odds_provider_failure`),
  le cui conseguenze reali (nessuna fixture futura appare mai nel
  frontend da questa sandbox) diventano visibili solo ora. Non corretto
  autonomamente: è una vera decisione di prodotto, documentata con le due
  opzioni concrete in `VERIFICATION_LOG.md`, rimandata all'utente.
  Playwright confermato: homepage con dati reali storici (non più il seed
  sintetico), pagina dettaglio della fixture reale mostra correttamente
  "nessuna analisi disponibile" (nessun crash, nessun dato inventato), un
  piccolo bug UI trovato (errore 422 non mostrato all'utente, solo in
  console) e non corretto perché dipende dalla decisione sopra.
  `ROADMAP.md`/`RUNNING_LOCALLY.md` aggiornati di conseguenza.
- **Ri-verificato di nuovo dal vivo (non solo riletto)**, su richiesta
  esplicita dell'utente: `CorriereDelloSportLineupProvider` è codice reale
  e funzionante, non uno stub — chiamata live proprio ora a
  `corrieredellosport.it/probabili-formazioni/calcio/serie-a` (HTTP 200, 6
  fixture reali della prossima giornata correttamente estratte, le stesse
  6 già ingerite da football-data.org). `GazzettaLineupProvider`/
  `SosFantaLineupProvider` confermati stub veri (`NotImplementedError`),
  nessuna classe provider esiste per Sky/BBC — coerente con l'audit
  negativo già in `DATA_SOURCES.md`. Conferma anche che questo non sblocca
  i player props (solo modulo di squadra, mai nomi giocatore).
  `ROADMAP.md` aggiornato con questa ri-verifica.
- **Decisione dell'utente implementata: risk ladder completa con "n/d" anche
  quando NESSUN mercato ha una quota reale**, chiudendo l'unico punto aperto
  di `VERIFICATION_LOG.md`. `Candidate.bookmaker_odds`/
  `RiskFactors.bookmaker_odds`/`ScoredCandidate.value` diventano `float |
  None`; `_build_candidates_and_predictions` costruisce sempre un `Candidate`
  per ogni esito MATCH_RESULT/TOTAL_GOALS (mai più un ramo che salta la sua
  costruzione); `compute_risk_raw` redistribuisce il peso "odds_magnitude"
  sugli altri fattori reali quando la quota manca, invece di inventare un
  prezzo sostitutivo; rimossa la riga che interrompeva l'analisi con
  `InsufficientDataError` quando `candidates` era vuota (non più raggiungibile).
  `additional_estimates` ora esclude le Prediction già coperte da una
  `RiskSelection`, per non duplicare MATCH_RESULT/TOTAL_GOALS n/d sia nella
  ladder che lì — resta riservato a CORNERS/CARDS. Frontend (`types.ts`,
  `page.tsx`, `AlertPopover.tsx`, `BetSlip.tsx`, `match/[id]/page.tsx`)
  aggiornato per `bookmaker_odds`/`value` nullable, renderizzati "n/d"; la
  schedina automatica esclude le selezioni n/d (nessun prezzo reale da
  moltiplicare). Audit dell'intero codebase per assunzioni simili: trovato un
  solo altro punto (`app/backtest/runner.py`), lasciato deliberatamente
  invariato perché il backtest valuta solo scommesse storicamente piazzabili,
  problema diverso dal Decision Layer live.

  Ri-verificato con le stesse due fixture reali di stanotte (Man United–Man
  City, Napoli–Bologna): entrambe producono ora una ladder a 10 livelli
  completa (Betfair fallisce ancora con lo stesso 403 reale, invariato), sia
  via chiamata diretta sia via API/frontend — nuovi screenshot Playwright
  mostrano le due fixture visibili in tabella con quota "n/d" e la pagina
  dettaglio con la ladder completa, non più la pagina d'errore.
  `VERIFICATION_LOG.md`/`ROADMAP.md`/`MODEL_SPEC.md`/`DATA_SOURCES.md`
  aggiornati di conseguenza.

  6 nuovi test dedicati (`test_decision_layer.py`: quota assente in
  `compute_risk_raw`, ladder tutta n/d, ladder mista) + 3 test esistenti
  riscritti per il nuovo comportamento invece del vecchio. 185 test passano,
  lint pulito, build/typecheck frontend puliti.
- **Ri-audit Betfair corner/cartellini, su richiesta esplicita**: confermato
  con fonti web reali e indipendenti (materiale educativo Betfair
  sull'Exchange, siti di trading/recensioni indipendenti) che questi mercati
  esistono davvero sull'Exchange (non solo Sportsbook, un prodotto diverso)
  — più forte del precedente indizio circostanziale (campi
  `numberOfCorners` dell'In-Play Service). Il codice esatto del market type
  resta però bloccato: ogni sotto-dominio della documentazione ufficiale
  Betfair restituisce lo stesso 403 Cloudflare, confermato di nuovo anche
  tramite uno strumento di fetch web assistito da AI (non solo richieste
  dirette dalla sandbox). Invece di indovinare un codice, aggiunto
  `BetfairExchangeOddsProvider.discover_market_types_for_match`: chiama
  `listMarketTypes` (operazione reale e documentata dell'API-NG) per la
  fixture specifica e restituisce l'elenco vero dei market type che Betfair
  offre, segnalando quelli che sembrano corner/cartellini con un'euristica
  su sottostringa (mai usata per scegliere un mercato automaticamente).
  Aggiunto `scripts/discover_betfair_market_types.py` per farlo girare su
  ogni fixture reale già in DB dal computer dell'utente. 2 nuovi test
  dedicati con risposte mock realistiche (stesso standard di
  MATCH_ODDS/OVER_UNDER_25). `DATA_SOURCES.md`/`ROADMAP.md`/docstring del
  provider aggiornati con l'evidenza rafforzata. 187 test passano, lint
  pulito.
- **Setup locale automatizzato, priorità esplicita dell'utente**: aggiunti
  `setup.ps1`/`start.ps1` (Windows PowerShell, il sistema dell'utente) e
  `setup.sh`/`start.sh` (macOS/Linux, per parità). `setup.*` controlla i
  prerequisiti (Python 3.11+, Node 20+, PostgreSQL) con messaggi d'errore
  che spiegano cosa installare e da dove, crea l'ambiente virtuale, installa
  le dipendenze backend/frontend, crea utente/database Postgres (idempotente
  — rieseguibile senza rompere nulla), applica le migrazioni, e crea
  `backend/.env` da `.env.example` aprendolo in Blocco Note/editor per la
  compilazione. `start.*` (da usare ogni volta) verifica che Postgres
  risponda, avvia backend e frontend ciascuno in una finestra separata
  (mai con `Activate.ps1`, per evitare il blocco da policy di esecuzione
  PowerShell su una nuova finestra), attende che entrambi rispondano,
  scarica le fixture reali della prossima giornata se la chiave
  football-data.org è configurata, e apre il browser sulla homepage.
  `RUNNING_LOCALLY.md` riscritto da zero per un utente che non ha mai usato
  un terminale (linguaggio semplice, passi numerati, sezione "Problemi
  comuni" con la causa e la soluzione esatta per: policy di esecuzione
  PowerShell bloccata, porta già occupata, password Postgres sbagliata,
  servizio Postgres non avviato, versione Python sbagliata, comando non
  riconosciuto, pagina vuota dopo "AGGIORNA ANALISI").
- **Audit qualità: copertura test — colmati i gap reali, non solo
  documentati**. Generato un report di copertura reale (`pytest-cov`, ora
  anche dipendenza dev dichiarata in `pyproject.toml`): partiva da 86% totale
  su 187 test. Classificati tutti i file a copertura 0%/parziale in due
  categorie — stub deliberatamente non implementati (eplay24, legaseriea,
  probable_lineups: già decisioni esplicite di sessioni precedenti per
  rischio ToS, 0% atteso e accettato) vs. codice reale mai testato. Per la
  seconda categoria:
  - `lineup_reconciliation.py` (0% → 100%): logica di decisione reale (non
    un provider) che alimenta `RiskFactors.data_quality`/
    `Candidate.lineup_conflict` — 6 nuovi test coprono tutti e 5 i rami
    (lineup ufficiale, nessuna fonte probabile, una sola fonte, fonti
    concordi, fonti in conflitto).
  - `rate_limiter.py` (68% → 100%): 3 nuovi test, incluso il ramo di blocco
    reale (`time.sleep`) con finestre minuscole per restare veloci.
  - `db/session.py` (64% → 100%): 2 nuovi test — il resto della suite
    sovrascrive sempre `get_db` con una sessione di test, quindi il generator
    reale (yield/finally/close) non veniva mai eseguito davvero.
  - `api/routers/matches.py` (69% → 98%): 7 nuovi test — `GET /matches`
    (mai testato: lista, validazione risk_level), 404 su match sconosciuto,
    dettaglio senza alcuna analisi, `POST /matches/{id}/analyze` (successo,
    422 dati insufficienti, 404) con la odds-provider chain mockata per non
    tentare mai un vero login Betfair (questa sandbox ha credenziali reali in
    `.env`), e il caso `additional_estimates` con stime CORNERS/CARDS reali.
  - 4 provider reali ma mai testati, ora coperti con
    `httpx.MockTransport` (stesso pattern di `test_understat_provider.py`):
    `open_meteo` (100%), `rss_news` (95%), `api_football` (100%), `fbref`
    (97%). Scrivere i test per `fbref` ha scoperto un bug reale e non
    ipotetico, non un problema del test: `pandas.read_html` su questa
    versione di pandas tratta una stringa HTML letterale come percorso file
    e fallisce con `FileNotFoundError` a meno di incapsularla in
    `io.StringIO` — corretto in `fbref/provider.py`, con `flavor="lxml"`
    fissato esplicitamente per evitare un fallback implicito a html5lib (non
    installato) quando una tabella non viene trovata. `lxml` era inoltre
    assente come dipendenza dichiarata pur essendo necessario a runtime per
    `pandas.read_html`: aggiunto a `pyproject.toml`. Il provider fbref era
    quindi, prima di questa correzione, completamente non funzionante in
    questo stesso ambiente installato — scoperto solo scrivendo i test, non
    da un problema segnalato dall'utente.
  - `source_registry.py` (0% → 100%): 4 test di coerenza sui dati statici
    (chiavi uniche, nome/note non vuoti, categoria enum valida) — guardia
    contro un typo/duplicato silenzioso, non logica da esercitare.
  Risultato: 187 → 240 test, copertura totale 86% → 95%. Gap residui
  onestamente non chiusi (nessuno riguarda codice reale non testato):
  due `continue` difensivi in `matches.py` (righe 141/188, scenari di ladder
  incompleta mai prodotti dalla pipeline attuale) e gli stub C-category già
  citati sopra. Lint pulito su tutti i file toccati.
- **Audit qualità: gestione errori / punti di interruzione brusca**. Passata
  critica sul codice che gira su dati reali esterni (network/CSV/API), non
  solo sul percorso di analisi live già indurito in sessioni precedenti (la
  `FallbackOddsProvider` già isola i fallimenti per singolo provider; il
  guard `if not candidates: raise ValueError` in `build_risk_ladder` rende
  di fatto irraggiungibile il `RuntimeError` difensivo in
  `_nearest_non_empty_bucket`, verificato non un bug reale). Trovati e
  corretti 4 punti dove un singolo elemento malformato interrompeva
  bruscamente un intero batch invece di degradare in modo controllato —
  stesso pattern già usato per `analyze_matches_batch` (isolamento per
  singolo elemento), qui assente:
  - `scripts/ingest_football_data.py` e `scripts/ingest_upcoming_fixtures.py`:
    un singolo record malformato (es. nome squadra mancante/nullo) durante
    l'ingestione di 10 stagioni × 2 competizioni interrompeva l'intero script
    — nessun commit per la stagione in corso, e nessun'altra
    stagione/competizione successiva veniva processata. Corretto con una
    SAVEPOINT (`db.begin_nested()`) per record: un record malformato viene
    ora saltato e loggato, i record già ingeriti nella stessa stagione
    restano. Verificato con una prova funzionale end-to-end contro il
    database reale (poi ripulita) prima di considerarlo risolto.
  - `scripts/ingest_understat_tactical_features.py`: il proprio commento nel
    codice descriveva già un `RemoteProtocolError` osservato realmente
    durante il backfill di sessioni precedenti — eppure un fallimento di una
    singola stagione avrebbe interrotto l'intero backfill multi-stagione.
    Corretto isolando per stagione (try/except attorno a `persist_season`),
    coerente con il suo stesso design idempotente ("stagione già
    persistita, salto").
  - `app/providers/football_data_co_uk/provider.py::parse_csv`: `FTHG`/
    `FTAG` erano castati con `int()` diretto (a differenza di ogni altra
    colonna numerica, che passa per `_safe_int`) — un singolo valore non
    numerico in una riga CSV reale avrebbe fatto fallire l'intera stagione
    (~380 partite), non solo quella riga. Corretto isolando per riga
    (try/except attorno alla costruzione di ogni `HistoricalMatchRecord`,
    riga malformata saltata e loggata). Nuovo test di regressione dedicato.
  Verificato inoltre (nessuna modifica necessaria): FastAPI senza un
  exception handler globale restituisce già un 500 generico senza fuga di
  stack trace su un'eccezione non gestita in un singolo endpoint (non
  abbatte il processo); `matches.py` non ha ancora isolamento per riga nel
  caso di un record DB corrotto/orfano (es. `MarketOutcome` mancante) — non
  corretto perché richiederebbe validazioni difensive su un invariante
  interno garantito da vincoli FK, non un confine di sistema, coerente con
  lo stile di questo progetto ("non validare scenari che non possono
  accadere"); documentato qui come rischio residuo teorico, non come bug.
  241 test passano (4 nuovi), lint pulito.
- **Audit qualità: performance su più partite reali contemporaneamente** —
  la domanda esplicita dell'utente ("il precompute a 10 livelli per molte
  fixture insieme"). Misurato tutto contro i dati reali già nel database di
  sviluppo (7600+ partite storiche, 10 stagioni), non solo stimato:
  - **`GET /matches` (tabella principale) — il bug più grave trovato in
    questo audit**: l'endpoint iterava su OGNI partita mai ingerita (10
    stagioni di risultati storici) invece che solo sulle partite con
    un'analisi corrente, interrogando il database una volta per ogni
    partita per verificare se avesse un'analisi — misurato **7733 query SQL
    per 18 righe reali restituite**. Corretto con una singola query JOIN
    diretta `Match`/`AnalysisVersion` invece di scansionare tutto: **124
    query per le stesse 18 righe** (62 volte meno). Peggiorava
    progressivamente a ogni stagione aggiuntiva ingerita — ora è
    indipendente dalla quantità di storico.
  - **`count_market_estimates.py::_load_count_training_matches`**: N+1 query
    reale — una query `TeamMatchStats` per ogni partita storica dentro un
    ciclo Python invece di una query in batch, misurato **~3800 round-trip
    individuali** (una history completa), chiamato due volte per ogni
    partita analizzata (corner + cartellini). Corretto con una singola
    query batch (`WHERE match_id IN (...)`), poi raggruppata in Python:
    tempo di calcolo delle stime corner/cartellini sceso da **7.68s a
    3.67s** per partita. Nuovo test di regressione che conta le query SQL
    reali (guardia contro una futura reintroduzione dell'N+1).
  - **Refit ridondante del modello per un batch di più partite reali**: sia
    `DixonColesModel` (mercato 1X2/Over-Under) sia `PoissonCountModel`
    (corner/cartellini) venivano rifittati da zero per OGNI partita
    analizzata in un batch, anche quando più partite della stessa
    competizione condividono esattamente lo stesso set di allenamento (es.
    più partite con lo stesso orario di calcio d'inizio, comune nel calcio
    reale). Misurato contro i dati reali: **~2.2s per il fit Dixon-Coles +
    ~3.7s per i due fit corner/cartellini ≈ 10s per partita**, moltiplicato
    per ogni partita di un batch — il pulsante "AGGIORNA ANALISI" (che già
    usa `analyze-batch`, non N chiamate parallele, per la scelta fatta nella
    roadmap item 10) avrebbe richiesto minuti per un turno completo di
    partite reali. Aggiunto un parametro opzionale `model_fit_cache` (mai
    attivo di default — nessun cambiamento di comportamento per l'endpoint
    singolo `/analyze` né per nessun test esistente) condiviso da
    `analyze_matches_batch` tra tutte le partite dello stesso batch: due
    partite con la stessa competizione e lo stesso orario esatto di calcio
    d'inizio (chiave di cache rigorosa, mai un'approssimazione per data —
    garantisce che il set di allenamento sia sempre identico, non solo
    simile) riusano lo stesso modello già fittato invece di rifittarlo.
    Verificato con test dedicati che contano le chiamate a `.fit()` (una
    sola volta condivisa, non una per partita) sia per il modello dei gol
    sia per i due modelli corner/cartellini, oltre a un test che conferma
    che senza cache il comportamento resta invariato (ogni chiamata rifitta,
    esattamente come prima di questa ottimizzazione).
  - Verificato anche cosa NON è stato corretto in questo giro, con la
    stessa misurazione reale: `GET /matches/{id}` (pagina dettaglio) fa
    circa 138 query SQL per singola partita — un N+1 minore ma reale
    (~3 selezioni × 10 livelli, `_selection_out` non battuta), NON corretto
    perché non peggiora con la crescita dello storico (è limitato alla
    struttura fissa a 10 livelli di una singola partita, non scala con il
    database) — categoria di problema diversa da quelli sopra, a priorità
    più bassa, documentata qui onestamente.
  246 test passano (7 nuovi), lint pulito. Verificato anche end-to-end
  contro 4 fixture reali già in database (Coventry-Brighton, Man
  United-Man City, Leeds-Newcastle, Lecce-Monza): 3 analizzate con successo,
  nessun crash, comportamento identico a prima delle correzioni (stesso
  fallimento Betfair 403 già noto e documentato).
- **Mercato falli abilitato in produzione** — ROADMAP.md item 4 segnalava
  dati già ingeriti (`TeamMatchStats.fouls_committed`, 100% popolato,
  15.200 righe) ma nessun modello/mercato costruito sopra, priorità bassa.
  `MarketCategory.FOULS` esisteva già nello schema dal primo slice, mai
  collegato al Decision Layer — nessuna nuova fonte dati, nessuna decisione
  di prodotto, solo completare un collegamento già scaffolded. Prima di
  abilitarlo: backtest reale con lo stesso protocollo walk-forward già
  usato per corner/cartellini (`PoissonCountModel`, nessun modello nuovo),
  linea 24.5 (vicina alla media reale osservata, ~24.0 falli/partita).
  Risultato, a differenza di corner/cartellini: **calibrazione buona nelle
  fasce alte** (EPL: hit-rate 72.9%, gap 1.5-4.7 punti percentuali nei bin
  0.7-1.0; Serie A: hit-rate 65.4%, gap 3.3-4.7 punti) — non i 15-25 punti
  di overconfidence osservati per corner/cartellini. Decisione basata sui
  numeri, non presa a priori: abilitato in `count_market_estimates.py`
  (`compute_count_market_estimates`, `_fouls_extractor`,
  `STANDARD_LINES["FOULS"]`) ed `analysis_runner.py` (`MARKET_LABELS`).
  Nessuna modifica frontend necessaria (già generico su `market_category`/
  `market_label`). `BACKTEST_SPEC.md`/`MODEL_SPEC.md`/`ROADMAP.md`
  aggiornati con i numeri completi. Test esistenti estesi (non solo
  aggiunti) per includere falli nella verifica end-to-end di
  `additional_estimates` e nella cache di fit condivisa. 246 test passano,
  lint pulito.
- **Ipotesi dispersione NB per singola squadra — retestata con un backtest
  reale, decisione presa dai numeri**. BACKTEST_SPEC.md aveva lasciato
  esplicitamente aperta questa ipotesi dopo che la NB condivisa non aveva
  risolto in modo consistente l'overconfidence di corner/cartellini.
  Implementato `NegativeBinomialPerTeamCountModel` (un `alpha` per squadra
  invece che condiviso, stessa struttura attacco/difesa) e backtestato sugli
  stessi 4 segmenti (EPL/Serie A × corner/cartellini), stesso protocollo
  walk-forward — eseguito in background per via del costo computazionale
  reale (~126 refit/segmento, singolo fit fino a ~25s con 103 parametri
  contro ~1-3s del modello condiviso; backtest completo 10-24 minuti/segmento,
  misurato non stimato). Risultato: **miglioramento reale e più consistente
  della NB condivisa** — Brier/log loss migliori in 3 segmenti su 4 (netto
  su entrambe le competizioni per i corner), e calibrazione nelle fasce alte
  migliorata in **7 bin su 7** con abbastanza osservazioni (non più un
  pattern misto) — ma il gap residuo resta sostanziale (4-18 punti
  percentuali) e il costo (10-25x più lento) non ancora giustificato da un
  miglioramento parziale. **Decisione: `PoissonCountModel` resta in
  produzione**, `NegativeBinomialPerTeamCountModel` resta nel codice
  testato e funzionante (stesso trattamento di `NegativeBinomialCountModel`).
  3 nuovi test dedicati + esteso il set parametrizzato esistente a tutte e
  tre le classi modello (24 test totali in `test_count_market_model.py`).
  `BACKTEST_SPEC.md`/`MODEL_SPEC.md`/`ROADMAP.md` aggiornati con la tabella
  completa. 255 test passano, lint pulito.
- **Due bug reali in setup.ps1 trovati dall'utente durante il primo test
  locale, corretti alla radice e verificati con un vero PostgreSQL (non solo
  letti)**:
  - **Encoding**: `setup.ps1`/`start.ps1` contenevano caratteri accentati
    (è, à) e trattini lunghi (—) salvati come UTF-8 senza BOM — Windows
    PowerShell 5.1 (a differenza di PowerShell 7+) non rileva UTF-8 senza
    BOM e li interpreta con la code page ANSI di sistema di default,
    corrompendo quei caratteri e causando errori di parsing. Corretto alla
    radice invece di aggiungere un BOM (che dipende comunque da quale editor/
    tool lo preserva): sostituiti tutti i caratteri non-ASCII con equivalenti
    ASCII (`e'`, `gia'`, `-` — stesso stile già usato altrove in questi
    stessi file). Verificato non con un'ispezione visiva ma per davvero:
    installato PowerShell reale (`pwsh`) in questa sessione per fare un vero
    parse AST dei due file (zero errori) e confermato via Python che UTF-8 e
    Windows-1252 ora decodificano i file in modo byte-per-byte identico —
    l'ambiguità di encoding che causava il bug non può più esistere,
    indipendentemente dalla code page del sistema Windows dell'utente.
    Aggiunto anche `.gitattributes` (mai esistito prima): fissa `eol=crlf`
    per `.ps1` ed `eol=lf` per `.sh`, cosi' un clone Windows non rischia di
    convertire gli script bash con terminatori di riga che ne romperebbero
    la shebang line.
  - **Non idempotente**: `setup.ps1`/`setup.sh` dichiaravano nei propri
    commenti di essere "pensati per essere rieseguiti", ma la creazione di
    ruolo/database PostgreSQL si basava sul testo dell'errore di ritorno
    ("already exists" in inglese) — PostgreSQL pero' traduce i propri
    messaggi nella lingua di sistema, quindi su un Windows in italiano il
    messaggio reale e' diverso e il controllo falliva silenziosamente,
    fermando l'intero script con un errore anche quando non c'era nulla di
    rotto. Riprodotto il bug originale per davvero contro un vero
    PostgreSQL in questa sessione (stesso testo d'errore inglese qui,
    quindi non riproducibile byte-per-byte, ma la causa e' verificata:
    PostgreSQL ha localizzazione NLS reale e la traduce di default in base
    al locale del sistema operativo). Corretto eliminando la dipendenza dal
    testo dell'errore del tutto: un unico script SQL (`DO` + `\gexec`)
    controlla l'esistenza di ruolo/database tramite query di sistema
    (`pg_roles`/`pg_database`, mai testo umano) prima di creare solo cio'
    che manca — verificato che `\gexec` richiede un vero file di script
    (`-f`), non funziona in modo affidabile passando piu' `-c` separati
    (comportamento diverso da quanto documentato, scoperto testando contro
    un vero PostgreSQL). Testato end-to-end con un vero PostgreSQL in
    questa sessione, non solo letto: eseguito due volte di seguito (stato
    "tutto gia' esistente", esattamente lo scenario del bug reale) — zero
    errori, stesso messaggio di successo onesto. Verificato anche che il
    percorso di errore genuino (password sbagliata) continua a fallire
    correttamente con un messaggio chiaro. **Autocorrezione durante questo
    stesso lavoro**: la prima versione di `setup.sh` aveva un bug nuovo,
    introdotto qui — con `set -e` attivo, un'assegnazione semplice come
    `VAR="$(comando_che_fallisce)"` termina lo script immediatamente senza
    mai eseguire il controllo dell'errore successivo (comportamento reale
    di bash, verificato con un test dedicato) — scoperto testando lo
    scenario di password sbagliata prima di committare, corretto avvolgendo
    la chiamata in `set +e`/`set -e`, e ri-testato per confermare che ora
    raggiunge davvero il messaggio d'errore invece di uscire in silenzio.
  - `start.ps1` verificato per lo stesso tipo di problemi: incontrata solo
    la stessa questione di encoding (corretta); l'idempotenza era gia'
    corretta per design (controllo della porta occupata prima di avviare
    backend/frontend, mai un errore bloccante).
  - `RUNNING_LOCALLY.md`: aggiunta una nota esplicita che rilanciare
    `setup.ps1` piu' volte e' sicuro e normale, e un promemoria (`git pull`)
    per chi ha gia' clonato il progetto prima di questa correzione.
- Audit generale di qualita' sugli script di setup (RUNNING_LOCALLY.md,
  setup.ps1/sh, start.ps1/sh), richiesto esplicitamente per anticipare altri
  problemi prima che l'utente ci arrivi. Trovata una **seconda istanza,
  preesistente** (non introdotta in questa sessione) della stessa classe di
  bug gia' corretta sopra per psql: in `setup.sh`, il rilevamento della
  versione Python (`grep -oE '[0-9]+'` sull'output di `--version`) e' dentro
  un'assegnazione semplice `major="$(...)"` — con `set -e`/`pipefail`
  attivi, un output senza cifre riconoscibili (mai osservato con un vero
  python3, ma un limite reale del codice) avrebbe fatto uscire grep con
  stato 1 e terminato l'intero script in silenzio invece di mostrare
  l'errore "Python 3.11+ non trovato" gia' previsto poco sotto. Riprodotto
  il meccanismo con un test minimo dedicato prima di correggere (non solo
  letto). Corretto con `|| true` sulle due pipeline e default
  `${major:-0}`/`${minor:-0}` nel confronto successivo; ri-testato lo stesso
  scenario per confermare che ora lo script prosegue invece di abortire.
  Riletto anche `start.sh`: nessun problema di idempotenza (nessuna
  operazione "CREATE", solo controllo porta prima di avviare backend/
  frontend, come `start.ps1`); lo script non usa `set -e` (solo `-u` e
  `pipefail`) quindi la stessa classe di bug non si applica qui. Trovati e
  corretti due punti reali:
  - `start.sh`: nel fallback senza terminale grafico (ne' `osascript` ne'
    `gnome-terminal` ne' `xterm` disponibili — il caso di questa stessa
    sandbox, verificato), il messaggio diceva solo "log in /tmp" senza il
    nome del file, costringendo a indovinarlo. Corretto per mostrare il
    percorso esatto del file di log. Verificato con un test dedicato che
    isola la funzione: il messaggio ora stampa il percorso reale e il file
    viene scritto esattamente li'.
  - `setup.sh`: il messaggio d'errore per la preparazione del database
    copriva solo "password sbagliata"/"connessione rifiutata", ma
    assumeva implicitamente che un ruolo PostgreSQL chiamato `postgres`
    esista gia' — vero sull'installer Windows EDB (documentato e
    verificato in questa sessione) ma **non** su un'installazione
    Homebrew su macOS, che di default non crea alcun ruolo `postgres` (usa
    il nome utente del sistema operativo) — comportamento noto e
    ampiamente documentato di Homebrew, non verificabile dal vivo in
    questa sandbox Linux (nessun macOS disponibile). Aggiunto un terzo
    messaggio d'errore che nomina esplicitamente "role \"postgres\" does
    not exist" e il comando risolutivo (`createuser -s postgres`), invece
    di lasciare un utente macOS senza indicazioni per un errore che
    incontrerebbe quasi certamente al primo avvio.
- Ricalibrazione di `risk_score.WEIGHTS` sui dati reali — ultimo punto
  rimasto esplicitamente "resta aperto" in BACKTEST_SPEC.md. **Trovato,
  prima di lanciare l'esperimento e verificato con un test dedicato (non
  solo argomentato)**: 5 dei 7 pesi (uncertainty/data_quality/
  model_reliability/prediction_stability/lineup_dependency) sono identici
  tra tutti i candidati della stessa partita nel backtest attuale (per
  design — v. `runner.py::_build_candidates`) — dato che il ranking è
  sempre relativo ad altri candidati della stessa partita, un termine
  costante non può mai cambiarlo: strutturalmente non identificabili da
  questo backtest, non semplicemente "non ancora testati". Aggiunto un
  parametro opzionale `weights` a `compute_risk_raw`/`score_candidates`/
  `build_risk_ladder` (default invariato) e diviso
  `run_walk_forward_backtest` in `generate_match_candidates` (costoso,
  indipendente dai pesi) + `resolve_match_candidates` (economico,
  dipendente dai pesi), così una griglia di split costa un solo fit per
  competizione. Estratto `app/backtest/data_loading.py` da
  `persist_backtest_results.py` (un vero script non può importare da un
  altro script — scoperto eseguendo il nuovo script la prima volta, non
  ipotizzato). Nuovo `scripts/calibrate_risk_weights.py`: testato lo split
  improbability/odds_magnitude (l'unico grado di libertà rimasto) su una
  griglia reale, EPL+Serie A, tutte le stagioni ingerite. **Risultato**:
  la separazione hit-rate tra livelli di rischio migliora leggermente
  spostando peso verso odds_magnitude (le quote di chiusura reali predicono
  l'esito meglio di questo Dixon-Coles senza feature tattiche attive di
  default), ma a parità di quota `value = probability * odds - 1` cresce con la
  probabilità del modello, che odds_magnitude non vede — seguire il segnale fino in
  fondo renderebbe risk_raw ridondante con la sola quota di mercato e
  penalizzerebbe come "alto rischio" proprio le value bet genuine.
  **`WEIGHTS` non modificato** — decisione basata sui numeri E su questo
  vincolo strutturale insieme, stesso standard delle altre decisioni
  "testato, non adottato" di questa sessione (Platt/isotonica, correzioni
  xG/deep completions). V. BACKTEST_SPEC.md "Calibrazione risk_score.WEIGHTS
  su dati reali" per la tabella completa e il ragionamento esteso;
  MODEL_SPEC.md/ROADMAP.md aggiornati di conseguenza. 255 test passano,
  lint pulito.
- **Bug reale trovato dall'utente durante il primo test in locale**: il
  pulsante "AGGIORNA ANALISI" chiamava `POST /matches/analyze-batch` con
  `match_ids: []` nonostante 20 fixture reali già ingerite (10 EPL + 10
  Serie A). **Causa**: `handleRefreshAll` (`page.tsx`) costruiva
  `match_ids` da `matches.map((m) => m.id)`, ma `matches` viene popolato
  solo da `listMatchesAtRiskLevel`/`GET /matches?risk_level=N`, che
  restituisce esclusivamente partite con un'`AnalysisVersion` **già
  esistente** — vuoto per definizione prima della primissima analisi mai
  eseguita, quindi il primo click su un database appena ingerito mandava
  sempre una lista vuota. **Non un bug recente**: preesistente da quando
  l'endpoint batch fu introdotto (ROADMAP.md item 10), mai notato prima
  perché mai testato end-to-end con dati reali fino a questa sessione — con
  dati sintetici lo scenario "fixture ingerite ma zero analisi mai
  eseguita" non era mai stato l'ordine di operazioni provato. Il backend
  era già corretto: `BatchAnalyzeRequest.match_ids: list[int] | None`
  distingue correttamente `[]` esplicito (analizza quella lista, vuota) da
  omesso/`None` (analizza tutto il DB, storico incluso — comportamento
  testato e voluto, non toccato). **Corretto** aggiungendo
  `GET /matches/fixtures` (`app/api/routers/matches.py`): ogni partita non
  `FINISHED`, analizzata o no — l'universo reale di fixture che il
  frontend deve passare ad `analyze-batch`, a differenza di
  `GET /matches?risk_level=N` che presuppone un'analisi già esistente.
  `handleRefreshAll` ora chiama questo endpoint prima di
  `analyzeMatchesBatch`, non più lo stato locale `matches`. **Verificato
  end-to-end contro il DB dev reale** (non solo con test): riprodotto per
  primo il payload vuoto esatto del bug (`{"match_ids": []}` →
  `{"total":0,...}`), poi confermato che con gli id reali da
  `/matches/fixtures` l'analisi produce risultati veri (9 fixture, 8
  riuscite, 1 `insufficient_data` per una squadra neopromossa senza
  storico — atteso, non un errore) e che la tabella (`GET /matches?
  risk_level=5`) mostra davvero le righe dopo. Aggiunto test di
  regressione `test_fixtures_endpoint_lists_scheduled_matches_with_no_
  analysis_yet` (`tests/test_matches_api.py`) che riproduce lo stato esatto
  del bug (zero analisi in DB, fixture reali presenti) end-to-end via
  `TestClient`, così non passa inosservato di nuovo. 256 test passano
  (255+1), lint pulito, `tsc --noEmit` pulito lato frontend.
- **Ultimo tassello mancante nel setup locale, trovato dall'utente**: il DB
  aveva le 20 fixture future (football-data.org) ma zero storico —
  `scripts/ingest_football_data.py` (già esistente, mai chiamato da
  `setup.ps1`/`setup.sh`) è lo script che in questa sandbox ha popolato le
  ~3.800 partite/campionato usate per tutti i backtest del progetto:
  default già `--competitions EPL SERIE_A --seasons 2015 2024`, nessun
  argomento necessario. Comando immediato dato all'utente per sbloccarsi
  subito, prima ancora di correggere gli script: `python
  scripts/ingest_football_data.py` (venv attivo, dentro `backend`).
  Aggiunto poi il passaggio a `setup.ps1`/`setup.sh`, dopo le migrazioni:
  domanda interattiva "Scaricare lo storico ora? [S/n]" (default sì),
  chiarendo che football-data.co.uk (questo passo) non richiede alcuna
  chiave, a differenza di football-data.org (partite future). In
  `setup.sh`, avvolto con il pattern `if comando; then ... else ... fi`
  (non `set +e`/`set -e`) per restare esente da `set -e` — stessa classe di
  bug già trovata e corretta due volte in questo file in sessioni
  precedenti, verificata di nuovo qui con un test isolato dedicato prima di
  committare (branch riuscita/fallita/saltata, tutte e tre raggiungono la
  fine dello script). `setup.ps1` verificato con un vero parse AST
  (`pwsh`), zero errori, zero caratteri non-ASCII introdotti (coerente con
  il fix di encoding di una sessione precedente). `RUNNING_LOCALLY.md`
  aggiornato: Passo 2 menziona il nuovo prompt, e l'entry "Problemi comuni"
  già esistente per "la pagina resta vuota dopo AGGIORNA ANALISI" estesa
  con questa causa (storico mancante) accanto a quella già documentata
  (chiave football-data.org).
- **Nuova fonte quote: The Odds API (the-odds-api.com), categoria E
  (nuova) — API commerciali di aggregazione quote**. Richiesta esplicita:
  valutare servizi commerciali pensati per questo uso (a differenza di
  diretta.it/livescore.com), stesso rigore di verifica delle fonti
  precedenti ma sul rischio pratico, non ToS. Tre candidati verificati dal
  vivo (pagine primarie, mai riassunti di blog di terzi):
  - **odds-api.io — scartato**: nuove chiavi gratuite sospese a tempo
    indeterminato (verificato sulla pagina prezzi reale), e il piano
    gratuito comunque esclude Betfair Exchange/sharp book (solo 2
    bookmaker generici) — contrario all'assunzione iniziale.
  - **oddspapi.io — scartato per limite pratico**, non ToS: email sola,
    tutti i bookmaker inclusi, ma 250 richieste/mese con endpoint per
    singola fixture (non per campionato) → ~10-11 aggiornamenti/mese per
    20 fixture reali, non utilizzabile per un pulsante "AGGIORNA ANALISI".
  - **The Odds API (the-odds-api.com, con trattino) — scelto**. Da non
    confondere con `theoddsapi.com` (azienda diversa, piano gratuito senza
    calcio) — verificato con footer/branding distinti. 500 crediti/mese
    gratis, nessuna carta; una singola chiamata restituisce le quote
    dell'intero campionato (non per fixture) → ~4 crediti per un giro
    completo EPL+Serie A → ~125 aggiornamenti/mese, calcolo reale non
    stimato. Betfair Exchange incluso (`betfair_ex_uk`/`betfair_ex_eu`,
    nessuna annotazione "solo a pagamento" a differenza di altri
    bookmaker). Bonus reale non atteso: mercati corner/cartellini esistono
    nell'API (mai implementati qui, copertura EPL/Serie A non verificabile
    senza una chiave reale — lasciato come passo successivo onesto).
    Termini letti direttamente: permettono esplicitamente "training
    statistical and machine learning models"/"displaying... in a UI", solo
    vietano la rivendita dei dati grezzi come prodotto a sé.
  - Implementato `TheOddsApiOddsProvider`
    (`app/providers/the_odds_api/provider.py`): preferenza
    Betfair Exchange > Pinnacle > bookmaker generici tra quelli presenti
    in risposta (stessa `BOOKMAKER_PREFERENCE` già in uso nel backtest),
    ogni quota etichettata "via The Odds API (non diretto)" per non essere
    mai confusa con una quota Betfair diretta. Cache di 10 minuti per
    campionato per non consumare crediti una volta a partita durante un
    batch `analyze-batch`. Collegato a `build_default_odds_provider_chain`
    **dopo** Betfair (budget gratuito scarso riservato come fallback,
    motivato nel docstring del modulo). Nuova categoria
    `E_COMMERCIAL_AGGREGATOR_API` in `DataSourceCategory` (migrazione
    Alembic `47e8dcc15c1c`), distinta da D (Betfair è la fonte originale
    via account personale; questo è un rivenditore terzo commerciale).
    `THE_ODDS_API_KEY` da variabile d'ambiente, stesso standard già in uso.
  - **Non testato dal vivo, ma per un motivo diverso da Betfair**:
    `api.the-odds-api.com` è raggiungibile da questa sandbox (verificato:
    risposta JSON pulita 401 con chiave non valida, non un blocco di
    rete) — manca solo una chiave utente reale (registrazione email).
    Istruzioni esatte date all'utente in DATA_SOURCES.md/RUNNING_LOCALLY.md.
    Logica di richiesta/parsing testata contro la forma JSON v4 reale
    (documentazione letta direttamente), `httpx.MockTransport`, 8 nuovi
    test (`tests/test_the_odds_api_provider.py`).
  - DATA_SOURCES.md (nuova sezione "Categoria E" con tabella riepilogo),
    ARCHITECTURE.md (aggiornata la sezione value-betting: ora due fonti
    quote reali, non solo Betfair, una raggiungibile da questa sandbox).
    264 test passano (256+8), lint pulito.
- **29/12/2026 — ingestione completata fino alla stagione in corso, backtest
  rifatto su 12 stagioni.** 8.690 partite reali (aggiunte 2025/26 completa e
  2026/27 fino al 27/12). Esito: il modello non batte le quote di chiusura in
  nessun confronto e le selezioni con valore > 0 perdono (EPL −3.9%, Serie A
  −7.2%). Nuovo `scripts/backtest_report.py` per rigenerare le tabelle.
  Problemi trovati e corretti:
  - quote Over/Under 2015/16–2018/19 mai lette dal parser;
  - 21 squadre su 40 non agganciate allo storico dalle fixture future;
  - fixture future mai completate dal risultato (restavano doppie);
  - Pinnacle ignorato dal 23/07/2025, quote segnalate come non aggiornate;
  - cache di The Odds API senza effetto e bookmaker di riserva inesistenti nella
    regione richiesta: il costo reale era ~60 crediti a giro, non 4;
  - conclusioni sbagliate in BACKTEST_SPEC.md: hit rate e ROI aggregati sui 10
    livelli misurano solo il margine del bookmaker.
  Fonti riverificate: understat offline, PGMOL raggiungibile su `proref.co.uk`,
  football-data.co.uk riservato a uso privato. 271 test passano, lint pulito.
- **29/12/2026 — sicurezza: aggiornamenti e accesso solo da questo PC.**
  - Next.js 15.5.25 → 15.5.31 (chiude una vulnerabilità critica e altre minori);
    `postcss` e `source-map-js` forzati alle versioni corrette, perché Next.js 15
    ne blocca una vulnerabile. `npm audit`: 0 vulnerabilità.
  - Librerie Python: `certifi` e `urllib3` di settembre avevano 4 vulnerabilità
    note. Versioni minime alzate in `pyproject.toml`: rilanciando `setup.ps1`
    si aggiornano da sole. `pip-audit`: 0 vulnerabilità.
  - Il sito era raggiungibile da tutta la rete locale (`next dev` ascolta ovunque
    se non gli si dice altro): ora sito e API ascoltano solo su 127.0.0.1, e l'API
    rifiuta richieste con un altro nome host. Verificato dal vivo.
- **29/12/2026 — modello gol: forza delle squadre dalle quote di chiusura passate.**
  - Nuovo `market_ratings.py`, metodo adattato da Popepo-Bet (MIT, testo in
    `THIRD_PARTY_NOTICES.md`); il codice originale non è stato eseguito.
  - Parametri scelti sul 2017/18–2024/25, verifica unica su 2025/26 e 2026/27: log
    loss 1X2 + O/U −0.0255 (IC95% −0.0504, −0.0055) su 1.088 partite. Regola
    rispettata, **modello attivato**; `MARKET_RATINGS_ENABLED=false` lo spegne.
  - Non batte il mercato: valore > 0 a quote pre-partita, ROI da −2.2% a −6.2%
    (differenza dentro il caso), CLV da −7.8% a −6.1%. Dettagli e limiti in
    `BACKTEST_SPEC.md`.
  - Nuovo `scripts/compare_goal_models.py`; caricamento delle quote storiche in una
    sola query (stessi dati, verificato su tutte le 8.690 partite).
- **29/12/2026 — dati: xG, prossime partite con quote, avvio con doppio clic.**
  - Prossime partite e quote da `fixtures.csv` di football-data.co.uk, senza chiave;
    la stessa partita da football-data.org resta una riga sola. Non scaricato dal
    vivo da qui, solo provato su un file con le stesse colonne.
  - Il sito mostra data e ora dell'ultimo aggiornamento e avvisa se risultati (oltre
    3 giorni) o quote (oltre 24 ore) sono vecchi. Nuova tabella `data_updates`.
  - xG 2026/27 salvato ma non usato: tre prove, nessun miglioramento misurabile
    (`scripts/compare_xg.py`, `BACKTEST_SPEC.md`).
  - `Porvabet.cmd`: un doppio clic per aggiornare programma, librerie, database e
    dati e avviare il sito, con errori in italiano. Provato con PowerShell 7 su
    Linux, guasti compresi; non su Windows.
  - Corretto: gli orari di football-data.co.uk sono del Regno Unito, erano salvati
    come UTC. La migrazione corregge anche le partite già presenti.
- **29/12/2026 — value più credibile: miscela modello-mercato.**
  - Probabilità finale = 15% modello + 85% mercato (quote medie pre-partita senza
    margine). Peso scelto sul 2017/18–2024/25; vantaggio sul solo mercato −0.00014
    di log loss (IC95% −0.00060, +0.00032): non dimostrato.
  - Simulazione con Bet365, 2019/20–2024/25: 255 giocate su 22.701 possibili, ROI
    +12,3% (−11,3, +36,7), CLV −0,0% (−1,7, +1,7); puntando su tutto ROI −5,9% e CLV
    −5,8%. Evita il margine, non dimostra un guadagno.
  - Value calcolato sulla quota Bet365, al posto di ePlay24. Allarme sul divario tra
    modello e mercato, non più tra modello e quota col margine.
  - Senza quote di riferimento (corner, cartellini, falli): "non verificato", niente
    value né allarme.
  - Nuovo `scripts/blend_and_simulate.py`.
- **29/12/2026 — analisi più veloce.** Corner, cartellini e falli si stimano una
  volta per campionato invece che per ogni orario di partita: 20 partite in 18
  secondi invece di 170. Stesse probabilità (differenza massima 0,05 punti
  percentuali, la tolleranza del calcolo).
- **29/12/2026 — quote ePlay24 a mano e registro delle giocate simulate.**
  - Campo quota per ogni selezione, in tabella e nella pagina della partita: value e
    schedina ricalcolati subito, "controlla la quota" oltre il 15%.
  - Ogni quota salvata con data e ora (tabella `eplay24_odds`), separata dalle quote
    usate da modello e backtest. Rifiutata dopo il calcio d'inizio.
  - Pagina `/registro`: selezione, quota, esito, CLV, totali delle giocate simulate
    e di tutte le quote inserite.
  - La tabella mostra solo partite non ancora iniziate; esiti scritti 1, X, 2.
  - La schedina mostra anche probabilità e value totali.
- **29/12/2026 — livello di rischio in base alla quota.**
  - Dieci fasce di quota al posto del vecchio punteggio a pesi, scritte solo in
    `backend/app/config.py`. Un valore al confine va nel livello più alto; una fascia
    vuota resta vuota ("nessuna selezione in questa fascia").
  - Nuovi mercati: doppia chance, over/under da 0,5 a 5,5, goal/no goal, gol di squadra.
    Tutte le probabilità vengono da un'unica tabella di punteggi che rispetta 1X2 e
    over/under 2.5 finali.
  - Quota usata: ePlay24, poi media di mercato, poi "stimata". Bet365 non è più al
    posto di ePlay24; Betfair e The Odds API restano solo salvate.
  - Selezione migliore per value e affidabilità del mercato, più due alternative mai
    equivalenti.
  - Verifica per livello con `scripts/risk_level_report.py`: scarti entro 1,4 punti sul
    2017/18–2024/25; livello 5 poco affidabile (−5,0 punti nelle ultime due stagioni),
    livelli 9 e 10 con ROI −10,7% e −21,3%.
  - Dopo l'aggiornamento la tabella è vuota finché non si preme AGGIORNA ANALISI: le
    analisi vecchie avevano livelli con un altro significato.
  - Tolti `risk_score.py`, `reliability.py` e `scripts/calibrate_risk_weights.py`.
- **29/12/2026 — quota ePlay24 per tutte le selezioni.**
  - Campo quota anche per corner, cartellini e falli (value sempre "non verificato");
    nel registro l'esito viene dalle statistiche della partita.
  - "Fuori fascia" quando la quota inserita non appartiene al livello scelto, in
    tabella e nella pagina della partita. La selezione non cambia da sola.
- **29/12/2026 — schedina a scelta.**
  - Numero di partite (predefinito 3), "togli", "Aggiungi una partita". Una quota scritta
    in tabella cambia i totali, mai le partite.
  - Quota totale, probabilità stimata che esca, margine perso stimato. Quest'ultimo usa
    le probabilità di mercato: sulle selezioni passate 5,5% stimato contro 6,9% vero.
- **29/12/2026 — scelta più varia.**
  - Perché vincevano gli under/over: con quote stimate il value è uguale per tutti e
    decideva il mercato con l'errore tipico più piccolo; corner, cartellini e falli non
    erano candidati. Erano il 67% delle selezioni principali.
  - Ora, senza un value vero, vince la selezione più insolita per il campionato.
    Principale e alternative da famiglie diverse, quando esistono nella fascia.
  - Filtro Tutti, Risultato, Gol, Corner, Cartellini, Falli; alternative anche in tabella;
    nella pagina della partita tutti i mercati per famiglia, con probabilità e quota equa.
  - Nuovo modello per corner, cartellini e falli (`count_ratings.py`): avversario,
    casa/trasferta, livello del campionato e dispersione misurata.
  - Migrazione: le analisi vecchie non si vedono più, serve AGGIORNA ANALISI.
- **29/12/2026 — tiri e tiri in porta.**
  - Totali e per squadra, con i dati di football-data.co.uk già in database: stesso
    modello di corner, cartellini e falli (avversario, casa/trasferta, solo partite
    precedenti). Parametri scelti sul 2017/18–2024/25.
  - Escluse tre stagioni di Serie A (2018/19–2020/21) in cui la fonte contava i tiri in
    un altro modo.
- **29/12/2026 — corner, cartellini, falli e tiri: linee, affidabilità, registro.**
  - 107 linee, totali e per squadra. Tabella previsto/uscito per famiglia e livello in
    `BACKTEST_SPEC.md`: con il filtro su Tutti scarti entro 1,0 punti fino al 2024/25.
  - Sette linee poco affidabili escluse dalla scelta automatica
    (`scripts/count_line_report.py`), visibili con un avviso.
  - Con la quota ePlay24: "value indicativo … non verificato", senza allarme.
  - Registro: statistiche per famiglia (previsto, uscito, ROI, CLV).
  - Note "Come si conta" dove il bookmaker può contare in un altro modo.
- **30/12/2026 — quota minima.**
  - "Gioca solo se paga almeno X" accanto a ogni selezione, alternativa e mercato: quota
    equa + 3% per risultato e gol, + 8% per gli altri mercati (`config.py`). Verde o grigia
    quando c'è la quota ePlay24.
  - Il motivo della scelta: "value", "esito insolito, convenienza da verificare" o "esito
    nella norma, convenienza da verificare".
  - Il value è verde solo se la quota raggiunge il minimo.
  - Con quote Bet365 il minimo si raggiungeva circa una volta ogni 150 partite.
- **30/12/2026 — schedina salvata.**
  - La schedina, il livello di rischio e il filtro restano dopo un ricarico, l'apertura di
    una partita o un riavvio (memoria del browser). Una quota inserita non scambia più le
    partite della scelta automatica.
  - "Salva come giocata simulata" con importo finto: nuove tabelle `simulated_slips` e
    `simulated_slip_legs` (migration `d4f1b6c82e35`). Quote, probabilità e quote minime
    sono copiate al salvataggio e non cambiano più.
  - Registro diviso in "Schedine" e "Giocate singole", con conti separati.
  - Avviso se una selezione è sotto la quota minima.
- **30/12/2026 — inserimento veloce.** Nuova pagina con tutte le selezioni del giorno: si
  scrive la quota ePlay24 e con Invio si passa alla successiva. Livello di rischio e tipo di
  mercato sono gli stessi della tabella. Sul telefono il registro non esce più dallo schermo.
- **30/12/2026 — costo medio a colori al posto della quota minima.**
  - Accanto a ogni proposta: "Probabilità 80,7% · Quota giusta 1,24 · Quota tipica 1,21
    (stimata)". Tolte "Gioca solo se paga almeno X", le percentuali 3% / 8% e la colonna
    `min_odds` delle schedine salvate (migration `e7a2c95d1b40`).
  - Con la quota ePlay24: "Buona", "Quasi giusta" o "Cara", con quanto si guadagna o si
    perde in media ogni 100 €. Soglia del 3% in `config.py` (`yellow_max_loss`).
  - "Controlla la quota" oltre +15% ora vale anche per i mercati "non verificati".
  - Schedina: costo medio totale (al posto del margine perso stimato) e selezione più cara,
    con il pulsante per toglierla.
  - Registro: totali divisi in verdi, gialle e rosse. Con quote Bet365 del 2019/20–2024/25
    il CLV è 0,0%, −2,6% e −6,6% (`BACKTEST_SPEC.md`).
  - Virgola nei decimali ovunque, icona "?" che spiega i numeri.
- **30/12/2026 — tre riquadri quota per partita.**
  - La tabella mostra le 3 proposte di ogni partita, ognuna con la sua quota ePlay24 e il suo
    esito. Invio salva e passa al riquadro dopo, come nell'inserimento veloce.
  - "La meno cara" tra le proposte con la quota inserita.
  - "In schedina" sceglie quale usare, una per partita. La schedina composta dall'utente ora
    ricorda gli esiti, non solo le partite: non cambia più con rischio, filtro o nuova analisi.
    La schedina aperta riparte una volta dalla scelta automatica; quelle salvate non cambiano.
  - Con la finestra stretta tabella e inserimento veloce diventano schede: niente scorrimento
    di lato.
- **30/12/2026 — dati sui giocatori da BSD, in prova.**
  - Licenza e termini riletti: niente vieta l'uso personale (`DATA_SOURCES.md`).
  - `Dati-Giocatori.cmd`: scarica partite, formazioni, assenze e statistiche dei giocatori di
    Serie A e Premier League. Chiave solo in `backend\.env` (`BSD_API_KEY`), mai mostrata.
    Resta nel limite gratuito e riparte da dove si era fermato.
  - Tabelle proprie, `bsd_events` e `bsd_answers` (migration `f3b8c1d7a4e6`): il sito non le
    legge.
  - Rapporto finale con completezza per stagione e differenze da football-data.co.uk.
  - Nessun modello. Provato solo con risposte finte, non ancora sull'API vera.
- **30/12/2026 — incasso, probabilità e vantaggio al posto dei costi.**
  - Scritte: "Vantaggio +5%" (verde), "Quasi giusta" (giallo), "Nessun vantaggio" (grigio, prima
    rosso), "Controlla la quota" sopra +15%. "La meno cara" diventa "La migliore delle 3". Soglie
    e calcoli non cambiano; nel codice `cost_grade` diventa `edge_grade` e `RED` diventa `GREY`.
  - Schedina: riquadro grande sempre visibile con importo, incasso, probabilità e vantaggio;
    selezione più debole con pulsante per scambiarla.
  - Pulsante "Crea la schedina migliore": solo quote ePlay24 in fascia, una per partita, prima le
    verdi, poi le gialle, mai le grigie. Dice quando non bastano o quando non c'è vantaggio.
  - Il registro mostra ancora i risultati reali, perdite comprese.
- **30/12/2026 — vantaggio della schedina sul totale, "non verificato" nelle schedine salvate.**
  - Il riquadro mostra sempre il risultato del conto totale, anche con selezioni gialle o grigie;
    la stessa regola decide "Schedina senza vantaggio".
  - "Senza [selezione] sarebbe +9%", con il pulsante per togliere quella che lo abbassa di più.
  - Corretto: nelle schedine salvate 1X2 e over/under 2,5 risultavano sempre verificati, anche
    senza la media dei bookmaker. Ora il dato si salva con la schedina (migration
    `a9d2e6f41b73`); per quelle già salvate si legge dall'analisi di allora, e dove manca il sito
    scrive "dato non disponibile".
- **30/12/2026 — più bookmaker.**
  - Pagina Impostazioni: ePlay24, Sisal e Betsson, da accendere, spegnere o aggiungere. Le quote
    già salvate restano a ePlay24 (migration `c4e8a1b97d20`: `eplay24_odds` diventa `typed_odds`
    con il bookmaker).
  - Un riquadro per bookmaker acceso accanto a ogni proposta, tutti facoltativi; "no" se il sito
    non ha la selezione. La quota migliore è evidenziata e decide vantaggio, colore e fascia di
    rischio. Una oltre +15% non passa davanti alle altre.
  - Invio scorre le selezioni sullo stesso sito, Tab passa al sito accanto.
  - Registro: una sola giocata per selezione, sul bookmaker che pagava di più.
  - API: `/eplay24/…` diventa `/register/…`; nuova `/bookmakers`.
- **30/12/2026 — la schedina si gioca su un solo bookmaker.**
  - Incasso e vantaggio calcolati su ogni bookmaker acceso, solo con le sue quote, e "Il
    migliore". Chi non ha una quota o una selezione lo scrive e resta fuori dal confronto.
  - Riquadro grande, "Scambia" e "Crea la schedina migliore" ragionano su un solo sito.
  - Senza un sito completo il conto è "provvisorio", con le quote tipiche dove mancano.
  - Il registro salva e mostra il bookmaker (migration `d7b3f0c62e95`); le schedine di prima con
    quote ePlay24 restano a ePlay24.
- **30/12/2026 — chi paga meglio e da quale bookmaker partire.**
  - Quota tipica stimata per bookmaker e tipo di mercato, dalle quote inserite a mano. Prima ce
    n'era una sola, uguale per tutti: resta per la fascia di rischio.
  - Pagina "Confronto bookmaker": sette tipi di mercato, con i corner totali separati da quelli di
    squadra, e chi paga meglio. Sotto le 10 quote "pochi dati".
  - "Parti da Sisal: di solito qui paga circa 1,12" accanto alle proposte senza quote.
  - Il conto provvisorio della schedina usa la quota tipica di quel bookmaker, quando è nota.
- **30/12/2026 — importa quote.**
  - Pagina "Importa quote": testo incollato o file, una quota per riga separata da ";". Prima
    un'anteprima con le righe riconosciute e quelle scartate, ognuna con il motivo; poi il
    salvataggio, che aggiorna l'analisi di quelle partite.
  - Nomi diversi della stessa squadra (`app/ingestion/team_names.py`); un nome sconosciuto non
    viene indovinato. Le partite che mancano nascono dal file e poi si uniscono a quelle della
    fonte dei calendari.
  - Storico completo in `typed_odds`, legato alla sua importazione (`price_imports`, migration
    `e5a17c93b4d8`). Vale la quota letta per ultima, non quella salvata per ultima.
  - Nuovo mercato "1X2 corner", solo per le quote importate: il modello non lo calcola.
  - bet365 aggiunto ai bookmaker. Le quote importate non entrano tra le giocate del registro.
- **30/12/2026 — le quote importate in tutto il sito.**
  - Riquadri, quota migliore, schedina su ogni bookmaker e "Crea la schedina migliore" usano le
    quote importate come quelle scritte a mano.
  - Pagina della partita: "Altre quote importate" per i mercati che il modello non calcola.
  - Corretto il livello di rischio accanto alle selezioni della schedina: ora è quello della quota
    del bookmaker su cui si gioca, non della quota più alta tra tutti.
- **30/12/2026 — errori di quota.**
  - Pagina "Errori di quota" (`app/engine/decision/price_errors.py`): ogni quota contro la media
    degli altri bookmaker senza margine, tolto in due modi (proporzionale e potenza). Il vantaggio
    è un intervallo; servono almeno 3 bookmaker sulla stessa linea.
  - "Possibile errore" sopra +5% e "Interessante" sopra zero con entrambi i metodi, "Fuori dal
    gruppo" almeno 8% sopra la media degli altri. Il nostro modello non decide nulla: si legge
    accanto se è d'accordo.
  - "Confermata" e "Non c'è più" sono nuove letture nello storico; "In schedina" e "Copia elenco".
  - Il riepilogo di "Importa quote" dice quante ne ha trovate.
  - Sul file del 30/12 (759 quote): 6 fuori dal gruppo, nessun possibile errore, nessuna
    interessante.
- **30/12/2026 — le segnalazioni nel registro.**
  - Ogni importazione salva da sola le sue segnalazioni come giocate simulate da 1 unità, con
    bookmaker, esito e CLV (`price_signals`, migration `f2d86b1c70a3`).
  - Il CLV usa le ultime quote degli altri bookmaker prima dell'inizio, lette dopo la
    segnalazione: senza un'altra importazione resta "–".
  - Totali per tipo, tutte, solo le confermate; quelle che non c'erano più sono contate a parte.
- **30/12/2026 — verde solo se il mercato lo conferma.**
  - Il vantaggio si calcola sugli altri bookmaker (almeno 2 con tutta la linea), poi sulla media di
    mercato; mai verde se lo vede solo il modello: "Solo secondo il modello, da confrontare con altri
    siti" (`app/engine/decision/market_check.py`).
  - "Il modello è lontano dal mercato" oltre 5 punti: la selezione non entra in "Crea la schedina
    migliore", che ora usa solo quote confrontate con il mercato.
  - Stessa regola per totale della schedina, schedine salvate e registro, con la riga "Solo secondo il
    modello". Nel registro il ROI per famiglia è di tutte quelle con vantaggio.
  - La casella "Cosa vogliono dire i numeri" non è più tagliata sugli schermi bassi.
- **30/12/2026 — corner delle neopromosse.**
  - `scripts/promoted_teams_report.py`: 1.586 partite fino al 2024/25, under 11,5 previsto 66,9% e
    uscito 67,0%. Non sono previste peggio delle altre; nessun parametro toccato.
  - Coventry – Brentford: il 75% viene dai pochi corner di quest'anno, nel campionato e nelle partite
    di Coventry (`BACKTEST_SPEC.md`).
