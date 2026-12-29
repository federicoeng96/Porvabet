# Model Spec

## Scelta dei modelli per mercato

| Mercato | Modello scelto | Perché | Stato |
|---|---|---|---|
| 1X2 / Doppia chance | Dixon-Coles Poisson bivariato | Standard per i mercati a gol nel calcio, interpretabile (rating attacco/difesa per squadra), corregge la sotto-stima dei punteggi bassi correlati (0-0, 1-1) rispetto a due Poisson indipendenti (Dixon & Coles, 1997). | **Implementato** (`app/engine/statistical/dixon_coles.py`); dal 29/12/2026 le forze sono stimate da `market_ratings.py`, v. sotto |
| Over/Under gol | Stessa distribuzione di punteggio del modello Dixon-Coles, sommata sulla matrice di score | Nessun motivo di usare un modello diverso: O/U è una proiezione della stessa distribuzione congiunta dei gol. | **Implementato** |
| Both Teams To Score | Idem, proiezione della stessa matrice | Idem | **Implementato** |
| Handicap asiatico | Stessa matrice di score, soglia sulla differenza gol | Stessa distribuzione, cambia solo l'evento aggregato | Non ancora esposto nel Decision Layer (v. ROADMAP) |
| Corner | Poisson log-lineare attacco/difesa (Maher-style, senza il termine `rho` di Dixon-Coles — non pertinente ai conteggi corner) | I corner non condividono il problema di correlazione a basso punteggio dei gol; una struttura attacco/difesa log-lineare separata, fittata sui dati storici corner reali, è sufficiente come primo modello. | **Implementato** (`app/engine/statistical/count_market_model.py`) — dati storici reali ingeriti da football-data.co.uk (colonne HC/AC), 15.200 righe `TeamMatchStats` popolate su 7.600 partite reali EPL+Serie A. Overdispersione non ancora modellata (Poisson puro, non binomiale negativa) — v. nota sotto. |
| Cartellini | Stessa struttura Poisson attacco/difesa, **senza correzione arbitro** | I cartellini dipendono fortemente dall'arbitro, ma nessun dato arbitro è ancora ingerito (v. DATA_SOURCES.md su AIA-FIGC/PGMOL) — un modello che lo ignori è deliberatamente incompleto, non mal specificato per omissione: la varianza spiegata dall'arbitro resta fuori dal modello finché quella feature non esiste, ed è documentato così invece di essere nascosto. | **Implementato** (stessa classe `PoissonCountModel`, cartellini = gialli+rossi combinati), dati storici reali ingeriti (colonne HY/AY/HR/AR). |
| Falli | Stessa struttura Poisson attacco/difesa (`PoissonCountModel`), stessa classe di corner/cartellini | I falli sono un conteggio per squadra come corner/cartellini, stessa forma statistica — nessun motivo per un modello diverso. | **Implementato** (audit di performance/qualità, sessione successiva): backtest reale su tutta la storia ingerita (EPL: 3709 predizioni risolte, hit-rate 72.9%, Brier 0.188; Serie A: 3705, hit-rate 65.4%, Brier 0.219) mostra una calibrazione **molto migliore** di corner/cartellini nelle fasce alte (gap di 1-5 punti percentuali contro i 15-25 punti di corner/cartellini) — v. BACKTEST_SPEC.md per i numeri completi. Linea standard 24.5 (vicina alla media reale osservata ~24.0 falli/partita). |
| Player props (tiri, assist, cartellini) | Modelli specifici per giocatore (es. Poisson per tiri/gol individuali, corretto per minutaggio atteso), NON lo stesso modello di squadra applicato al singolo giocatore | Il volume di un giocatore dipende da minutaggio, ruolo, sistema di gioco — serve un layer che stimi prima il minutaggio atteso (dipendente da formazione, v. `lineup_reconciliation.py`) e poi la produzione condizionata. | Non implementato (richiede dati minutaggio/formazioni affidabili, v. ROADMAP) |

Nessun "unico modello monolitico": ogni famiglia di mercato ha (o avrà) il proprio
modello, selezionato in base a cosa è statisticamente ragionevole per quel tipo di
evento — coerente con l'indicazione del brief.

## Forza delle squadre dalle quote passate (modello gol attivo)

`app/engine/statistical/market_ratings.py`, attivo dal 29/12/2026 per 1X2 e
Over/Under. Metodo adattato da Popepo-Bet (licenza MIT, v.
`THIRD_PARTY_NOTICES.md`), riscritto per questo progetto.

- **Idea**: un risultato dice poco su quanto è forte una squadra, le quote di
  chiusura riassumono quasi tutto ciò che si sapeva prima del calcio d'inizio.
- **Come**: dalle quote di chiusura di ogni partita già giocata si toglie il
  margine e si ricavano i gol attesi che le riproducono. Il modello stima attacco,
  difesa e fattore campo usando sia i gol reali sia questi gol attesi.
- **Mai le quote della partita da prevedere**: nell'addestramento entrano solo
  partite già giocate. Testato in `test_market_ratings.py` e
  `test_analysis_runner.py`.
- **Parametri** (scelti sul 2017/18–2024/25): peso quote 4096, dimezzamento quote
  15 giorni, dimezzamento gol 385 giorni, contrazione verso la media 2. In pratica
  contano soprattutto le quote dell'ultimo mese.
- **Quote usate**: Pinnacle chiusura fino al 22/07/2025, poi media di mercato, poi
  Bet365. Fino al 2018/19 la chiusura O/U non esiste: si usa la media pre-chiusura.
- **Interruttore**: `MARKET_RATINGS_ENABLED=false` in `backend/.env` riporta al
  Dixon-Coles solo gol descritto sotto.
- **Conseguenza pratica**: lo storico va aggiornato ogni settimana, altrimenti il
  modello lavora su quote vecchie (v. RUNNING_LOCALLY.md).
- **Limite**: è vicino alla precisione delle quote pre-partita, non la supera. Un
  "valore" positivo resta un'ipotesi, non un vantaggio dimostrato (v.
  BACKTEST_SPEC.md).

## Dixon-Coles: dettaglio

- Parametri: `attack_i`, `defense_i` per ogni squadra, `home_advantage` (γ),
  correlazione `rho` per le celle (0,0),(0,1),(1,0),(1,1).
- `λ_home = exp(attack_home + defense_away + home_advantage)`,
  `μ_away = exp(attack_away + defense_home)`.
- Stima per massima verosimiglianza pesata (`scipy.optimize.minimize`,
  L-BFGS-B), con penalità che vincola la media degli `attack` a zero
  (identificabilità, invece di fissare una squadra di riferimento).
- **Pesatura temporale**: peso `exp(-xi * days)`, `xi=0.0018/giorno` di default
  (valore di partenza dal paper originale, esplicitamente da ricalibrare via
  backtest — v. BACKTEST_SPEC.md).
- **Limite esplicito**: il modello stima solo dai gol segnati/subiti; non
  incorpora ancora trasferibilità per squadre promosse, continuità
  allenatore/sistema, o correzione H2H selettiva — queste sono responsabilità
  del layer di feature engineering "a monte" del modello (ingestion +
  Intelligence Engine), non del modello stesso. Il modello oggi tratta la
  storia recente allo stesso modo per qualunque squadra; il fattore di
  trasferibilità per le neopromosse (menzionato nel brief) è pianificato come
  un peso aggiuntivo sui match di stagioni precedenti in categorie diverse
  (v. ROADMAP), non ancora implementato.
- **Correzione xG di Dixon-Coles — testata sui dati reali, non attivata di
  default.** xG, xGA, npxG, PPDA e deep completions per partita (da
  understat.com, v. DATA_SOURCES.md categoria B) sono stati estratti e
  persistiti in `TacticalFeature` per EPL+Serie A 2023/24 (`scripts/
  ingest_understat_tactical_features.py`, 10.640 righe reali). `app/engine/
  statistical/tactical_adjustment.py` usa il rapporto xG/gol-reali di una
  squadra (solo partite precedenti, mai leakage) per correggere il lambda/mu
  di Dixon-Coles prima di calcolare le probabilità finali — un fattore
  esplicitamente clippato a [0.75, 1.33] (limite di sicurezza dichiarato, non
  tarato sui risultati del backtest), applicato solo quando esistono >= 5
  partite precedenti con dato xG per quella squadra (altrimenti il modello
  resta quello attuale, senza correzione — v. BACKTEST_SPEC.md "xG-adjusted
  Dixon-Coles" per il perché di questo comportamento).
  **Risultato del backtest reale, aggiornato dopo il backfill a 10
  stagioni (2015/16–2024/25, ~12 volte più osservazioni della prima
  verifica)**: sulla sola stagione 2023/24 sembrava migliorare Brier/log
  loss/calibrazione per l'**EPL** ma non per la Serie A. **Ri-testato sullo
  stesso identico protocollo con tutte le 10 stagioni: quel segnale EPL non
  regge** — le differenze aggregate diventano marginali (±0.0005-0.0007) e
  di segno incoerente per entrambi i campionati/mercati, compatibili con
  rumore, non con un effetto reale. L'apparente beneficio EPL osservato con
  una sola stagione era, con più dati, verosimilmente un artefatto di
  campione piccolo (v. BACKTEST_SPEC.md per la tabella comparativa
  completa). **Decisione confermata, su base più solida**: non attivata di
  default per nessuno dei due campionati. Il codice resta testato e pronto,
  non cancellato.
- **Correzione corner da PPDA/deep completions — correlazione reale
  confermata (due volte), correzione scartata.** Verificato prima di
  costruire nulla: PPDA e deep completions correlano davvero con i corner
  reali (Pearson r=−0.264 e +0.447 su 1.516 osservazioni 2023/24). La
  correzione costruita su deep completions (stesso meccanismo
  dell'aggiustamento xG: rapporto squadra/media-lega, clippato, mai
  applicato senza >= 5 partite di dato) **peggiora** però Brier, log loss e
  calibrazione su **ogni** metrica, per **entrambi** i campionati (v.
  BACKTEST_SPEC.md "PPDA/deep completions vs corner" per la tabella
  completa) — un risultato negativo netto, non solo incoerente tra
  segmenti. **Riconfermato dopo il backfill a 10 stagioni**: la correlazione
  resta della stessa entità su 15.122 osservazioni (r=−0.310/+0.424) — non
  era un artefatto di campione piccolo. Il backtest completo non è stato
  ripetuto: la riconferma della correlazione grezza già risponde alla
  domanda (il problema è nel meccanismo della correzione, non nella
  scarsità di dati), ripetere il backtest walk-forward avrebbe avuto un
  esito già prevedibile. Ipotesi sul perché la correzione non aiuta (non
  verificata oltre): l'attacco/difesa già fittati da `PoissonCountModel`
  catturano implicitamente lo stesso segnale, per cui la correzione aggiunge
  rumore, non informazione. `compute_deep_completions_adjustment_factor`
  resta nel codice, testato, non collegato a `count_market_estimates.py`.
- **Intelligence Engine — solo il livello di validazione, non un generatore
  di segnali**: `app/engine/intelligence/validation.py` confronta
  un'ipotesi qualitativa (`IntelligenceSignal`, es. "pressing più aggressivo
  da quando è arrivato il nuovo allenatore") con un cambiamento misurabile
  reale in una `TacticalFeature` prima/dopo la data del segnale —
  fail-conservative (nessun giudizio forzato sotto una soglia minima di
  osservazioni). Nessuna fonte reale produce ancora un `IntelligenceSignal`
  (nessun feed news, nessuna pipeline LLM, nessun inserimento manuale
  collegato) — il layer quantitativo di validazione esiste ed è testato, il
  layer qualitativo che dovrebbe alimentarlo no.

## Corner e cartellini: modello e limite strutturale sul value

`PoissonCountModel` (`app/engine/statistical/count_market_model.py`) fitta,
separatamente per corner e per cartellini, un rating attacco/difesa/vantaggio
casa via massima verosimiglianza Poisson — stessa idea di Dixon-Coles ma senza
il termine di correlazione `rho` (specifico alla sotto-stima dei punteggi
bassi nei gol, non pertinente a un conteggio come i corner). Proprietà usata:
la somma di due Poisson indipendenti è essa stessa Poisson(λ+μ), quindi il
mercato "totale partita" (es. Over/Under 9.5 corner) non richiede costruire
una matrice congiunta come per i gol.

**Limite strutturale, non implementativo**: **nessuna fonte di quote oggi
integrata in questo progetto** pubblica prezzi per corner o cartellini —
football-data.co.uk (solo 1X2, Over/Under 2.5 gol e handicap asiatico hanno
colonne quota nel CSV, ri-verificato dal vivo su un file fresco 2024/25, v.
DATA_SOURCES.md) e Betfair Exchange (indagine approfondita, non verificabile
da questa sandbox se offra questi mercati, v. DATA_SOURCES.md) sono entrambe
escluse per motivi diversi, non per la stessa causa. Di conseguenza:
- Il modello produce una **probabilità reale**, stimata su dati storici reali
  (15.200 righe `TeamMatchStats`, 7.600 partite EPL+Serie A).
- Ma **non esiste un prezzo di mercato con cui calcolare value/edge** per
  questi due mercati in nessuna fonte dati oggi integrata.
- Queste stime (`app/engine/decision/count_market_estimates.py`) sono quindi
  **volutamente escluse dai livelli di rischio** (senza una quota non c'è fascia) e esposte separatamente via API (`additional_estimates`) e
  frontend, etichettate esplicitamente come "stima statistica, nessuna quota
  di mercato disponibile" — mai presentate come una selezione scommettibile
  con value calcolato.
- Le linee usate (9.5 corner, 3.5 cartellini, 24.5 falli) sono le **linee
  convenzionali note nel mercato delle scommesse sportive** (dominio
  pubblico, non il prezzo proprietario di un bookmaker — 24.5 è inoltre
  vicina alla media reale osservata in questo stesso dataset, ~24.0
  falli/partita), scelte solo per esprimere la probabilità del modello a un
  livello riconoscibile — non sono una quota inventata.

**Poisson vs binomiale negativa — testato, non solo ipotizzato.** Un primo
backtest reale aveva mostrato overconfidence marcata nelle probabilità sopra
0.7 (v. BACKTEST_SPEC.md), suggerendo overdispersione non catturata da un
Poisson puro. `NegativeBinomialCountModel`
(`app/engine/statistical/count_market_model.py`, stessa struttura
attacco/difesa + un parametro di dispersione `alpha` condiviso, fittato via
MLE) è stato implementato e backtestato sugli stessi dati/periodo per
verificarlo — **risultato: la binomiale negativa migliora marginalmente
Brier/log loss aggregati, ma NON risolve in modo consistente la
calibrazione nelle fasce alte** (in alcuni bin migliora, in altri peggiora, in
un segmento converge quasi esattamente a Poisson) — v. BACKTEST_SPEC.md per
la tabella completa. **`PoissonCountModel` resta il modello in produzione**;
`NegativeBinomialCountModel` resta nel codice come alternativa testata e
funzionante, non come modello "in attesa di essere attivato" — l'ipotesi più
plausibile ora è che l'overconfidence osservata venga più dalla struttura
media (mancanza di feature come l'arbitro per i cartellini) che dalla forma
Poisson vs NB della distribuzione stessa.

**Ipotesi di dispersione per singola squadra — retestata in una sessione
successiva, stesso verdetto di fondo.** `NegativeBinomialPerTeamCountModel`
(un `alpha` per squadra invece che condiviso) è stato implementato e
backtestato sugli stessi 4 segmenti: migliora Brier/log loss aggregati in
modo più netto della NB condivisa (specialmente sui corner) e migliora la
calibrazione nelle fasce alte **in modo consistente**, non misto, nei bin
con abbastanza osservazioni — ma il gap residuo resta sostanziale (4-18
punti percentuali) e il costo computazionale è reale (10-25x più lento per
singolo fit). **Decisione invariata**: `PoissonCountModel` resta in
produzione — un miglioramento parziale non giustifica ancora il costo,
finché la causa più probabile (feature mancanti: arbitro, tattica) resta
non affrontata. V. BACKTEST_SPEC.md per la tabella completa.

## Probabilità → quota fair → value

- `fair_odds = 1 / probability` (`app/engine/decision/fair_odds.py`) — formula
  pura, nessun aggiustamento nascosto.
- **Probabilità finale = 15% modello + 85% mercato** (dal 29/12/2026,
  `app/engine/decision/final_probability.py`). Il mercato è la quota media
  pre-partita di football-data.co.uk senza margine, tolto col metodo della potenza.
  Il peso è scelto sul 2017/18–2024/25; il suo vantaggio sul solo mercato non è
  distinguibile da zero (v. `BACKTEST_SPEC.md`).
- **Senza quota media di riferimento** (corner, cartellini, falli; 1X2 e O/U di
  partite non ancora pubblicate): solo probabilità e quota equa del modello, niente
  value né allarme, scritta "non verificato".
- **Quota usata** (per il livello di rischio e per il value): quella di ePlay24 se
  inserita, altrimenti la media di mercato, altrimenti una stima, scritta "stimata"
  (v. "Rischio 1–10"). Le quote di un solo operatore (Betfair, The Odds API, Bet365)
  restano salvate ma non si usano qui; quelle di chiusura mai.
- **Gli altri mercati dei gol** (doppia chance, over/under da 0,5 a 5,5, goal/no goal,
  gol di squadra a 0,5, 1,5 e 2,5) si leggono tutti dalla stessa tabella dei punteggi
  esatti, `app/engine/statistical/coherent_scores.py`: si parte dai punteggi di
  Poisson più vicini e si ritoccano il meno possibile finché 1X2 e over/under 2.5
  coincidono con le probabilità finali. Così 1X è sempre 1 più X, e l'over 1.5 non è
  mai meno probabile dell'over 2.5.
- **Punteggi alti**: Poisson dà troppo ai punteggi con molti gol di una squadra; una
  correzione fissa (0,03) li abbassa un po'. Scelta sul 2017/18–2024/25, guadagno
  piccolo (v. `BACKTEST_SPEC.md`).
- **Calibrazione post-hoc (Platt/isotonica) — testata, non attivata.**
  `app/engine/decision/calibration.py` implementa entrambe
  (`PlattCalibrator`, `IsotonicCalibrator` via PAVA) e sono state
  backtestate senza leakage (`app/backtest/calibration_runner.py`, split
  temporale 80/20) su tutti gli 8 segmenti reali già backtestati
  (EPL+Serie A × MATCH_RESULT/TOTAL_GOALS/CORNERS/CARDS). Risultato: nessuna
  delle due migliora la calibrazione nelle fasce alte in modo consistente —
  un miglioramento reale su Serie A MATCH_RESULT, ma peggioramenti netti su
  EPL CARDS/TOTAL_GOALS/MATCH_RESULT nello stesso esperimento (v.
  BACKTEST_SPEC.md per la tabella completa). **Decisione basata sui numeri**:
  la pipeline usa ancora la probabilità grezza del modello, non calibrata —
  non per mancanza di un'implementazione, ma perché quella implementazione,
  testata, non ha dimostrato di migliorare le cose. Questo è il terzo
  tentativo indipendente (dopo binomiale negativa e più stagioni di storia)
  che non risolve l'overconfidence nelle code alte in modo consistente —
  prova indiretta ma convergente che il problema è nella struttura media
  (feature mancanti), non nella forma della distribuzione o in una
  trasformazione scalare post-hoc.
- `value = probabilità finale * quota - 1` (EV per unità puntata), solo con una quota
  vera: una quota stimata nasce dalla probabilità stessa e non direbbe niente — scelta
  sugli altri possibili indicatori (es. rapporto tra quote) perché è la
  grandezza che ROI/yield del backtest già usano nativamente: un'unica
  definizione di "quanto vale una scommessa" attraversa tutto il sistema.
- `discrepancy_pct = (probabilità modello − probabilità di mercato) /
  probabilità di mercato`, quella di mercato senza margine — usata per la soglia di alert, espressa in
  termini relativi apposta (un divario di 5 punti percentuali non è la stessa
  cosa a probabilità 90% o 20%).

## Quote ePlay24 a mano e registro delle giocate simulate

`app/engine/decision/bet_register.py`, tabella `eplay24_odds`.

- Ogni quota inserita è una riga nuova con data e ora, mai sovrascritta. Conta
  l'ultima inserita prima del calcio d'inizio; dopo, l'inserimento è rifiutato.
- Con la quota si salva la probabilità finale di quel momento: un'analisi
  successiva non cambia il value registrato.
- È una giocata simulata (1 unità) se il value è sopra zero e non oltre il 15%.
  Oltre il 15% il sito scrive "controlla la quota" e la riga resta fuori dai
  totali: nella simulazione con Bet365 è successo una volta su oltre 28.000 quote.
- Esito dal risultato della partita; CLV = quota × probabilità di chiusura − 1, con
  la quota media di chiusura senza margine. Intervalli al 95% da 30 giocate in poi.
- Queste quote non entrano mai nella tabella `odds`: né il modello né i backtest
  possono vederle. Decidono solo la fascia di rischio e il value, dalla prima
  AGGIORNA ANALISI dopo l'inserimento.
- Per i mercati senza quota di chiusura (tutti tranne 1X2 e O/U 2.5) il CLV è "–".
- Il campo c'è per ogni selezione mostrata, anche corner, cartellini e falli: lì il
  value resta "non verificato". L'esito viene dalle statistiche della partita
  (cartellini = gialli + rossi) e resta "in attesa" se mancano.
- Una quota fuori dalla fascia del livello mostra "fuori fascia". La selezione non
  cambia finché non si preme AGGIORNA ANALISI.

## Schedina

`frontend/app/lib/slip.ts`. Una selezione per partita, quella principale del livello
scelto: gli esiti sono indipendenti e tutto si moltiplica.

- **Scelta automatica**: 3 partite, quelle con la perdita stimata più bassa. Prima le
  partite con una media di mercato; in fondo le quote da controllare. Una quota scritta
  dopo il caricamento non cambia le partite.
- **Quota totale** e **probabilità stimata che esca**: prodotto delle quote e delle
  probabilità finali.
- **Margine perso stimato** = 1 − prodotto di (probabilità di mercato senza margine ×
  quota). Usa il mercato e non la probabilità finale: il 15% del modello non è un
  vantaggio dimostrato e non deve far sparire una perdita (v. `BACKTEST_SPEC.md`).
  Senza media di mercato vale il margine tipico delle quote stimate; se la quota è vera,
  "non verificato".

## Alert: soglie (calibrate sul backtest reale, non più provvisorie)

`<10%` nessun alert, `10–20%` interessante, `>20%` forte
(`app/engine/decision/value.py`, `ALERT_THRESHOLD_*`). La soglia STRONG era
`15%` nella stesura iniziale del brief; spostata a `20%` dopo aver verificato
contro le 74.100 predizioni reali del backtest walk-forward a 10 stagioni
(v. BACKTEST_SPEC.md "Calibrazione soglie alert su dati reali" per la
tabella completa) — hit rate/ROI peggiorano monotonicamente con la
discrepanza, e il punto di rottura reale nei dati è al 20%, non al 15%.
**Anche il significato di "forte" è cambiato**: non più "potenziale
opportunità/mispricing" (l'assunzione implicita del brief), ma un segnale di
cautela — storicamente, quando questo modello si discosta molto dal
mercato, ha più spesso torto, non ragione.

## Rischio 1–10: la fascia della quota

Deciso dall'utente il 29/12/2026: il livello dipende **solo dalla quota del
bookmaker**. Il vecchio punteggio a sette pesi è stato tolto.

| Livello | Quota | Livello | Quota |
|---|---|---|---|
| 1 | da 1,10 a 1,15 | 6 | da 2,00 a 2,40 |
| 2 | da 1,15 a 1,30 | 7 | da 2,40 a 3,00 |
| 3 | da 1,30 a 1,50 | 8 | da 3,00 a 4,00 |
| 4 | da 1,50 a 1,70 | 9 | da 4,00 a 6,00 |
| 5 | da 1,70 a 2,00 | 10 | da 6,00 in su |

- Le fasce sono scritte in un solo punto, `risk_band_starts` in
  `backend/app/config.py`; il sito le riceve dall'API. Un valore al confine va nel
  livello più alto. Sotto 1,10 non c'è livello.
- **Quota stimata**: quota equa ridotta del margine tipico, 6,7% (`typical_margin`,
  misurato sulle quote medie over/under 2.5 del 2025/26 e 2026/27). Come fanno i
  bookmaker, toglie di più alle quote alte. Quanto somigli alle quote vere di ePlay24
  su questi mercati non è verificabile: conta solo per scegliere la fascia.
- **Scelta nella fascia** (`app/engine/decision/selection.py`): vince il rendimento
  atteso più alto, calcolato dopo aver tolto alla probabilità l'errore tipico del
  mercato (`TYPICAL_ERROR`: 0,3 punti per l'over/under, 0,8 per 1X2 e doppia chance,
  1,0 per i gol di squadra, 1,4 per goal/no goal). Una quota da controllare (value
  oltre il 15%) passa in fondo.
- **Alternative**: fino a due, una per famiglia di mercato. 1X2 e doppia chance sono
  la stessa famiglia, come tutte le linee dell'over/under: 1 e 1X non compaiono mai
  insieme.
- **Fascia vuota**: "nessuna selezione in questa fascia". Non si prende mai dalla
  fascia vicina.
- Quanto i livelli mantengono quello che dicono: `BACKTEST_SPEC.md`, "Livelli di
  rischio: verifica sulle stagioni passate".

**Incertezza** mostrata nella pagina della partita: `max(0, 1 − min(partite, 300)/300)`,
cioè quante partite passate ha visto il modello. Non entra nel livello.

## Formazioni e player props — gestione conflitto

`app/engine/decision/lineup_reconciliation.py` implementa esattamente la
regola del brief: formazione ufficiale → confidence 1.0; due fonti probabili
concordi → confidence 0.85; fonti in conflitto → confidence 0.35 e
`is_conflicting=True`. Oggi nessun mercato giocatori entra nei livelli di rischio;
quando succederà, una formazione in conflitto non dovrà mai essere la selezione
principale.
