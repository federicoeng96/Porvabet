# Model Spec

## Scelta dei modelli per mercato

| Mercato | Modello scelto | Perché | Stato |
|---|---|---|---|
| 1X2 / Doppia chance | Dixon-Coles Poisson bivariato | Standard per i mercati a gol nel calcio, interpretabile (rating attacco/difesa per squadra), corregge la sotto-stima dei punteggi bassi correlati (0-0, 1-1) rispetto a due Poisson indipendenti (Dixon & Coles, 1997). | **Implementato** (`app/engine/statistical/dixon_coles.py`); dal 29/12/2026 le forze sono stimate da `market_ratings.py`, v. sotto |
| Over/Under gol | Stessa distribuzione di punteggio del modello Dixon-Coles, sommata sulla matrice di score | Nessun motivo di usare un modello diverso: O/U è una proiezione della stessa distribuzione congiunta dei gol. | **Implementato** |
| Both Teams To Score | Idem, proiezione della stessa matrice | Idem | **Implementato** |
| Handicap asiatico | Stessa matrice di score, soglia sulla differenza gol | Stessa distribuzione, cambia solo l'evento aggregato | Non ancora esposto nel Decision Layer (v. ROADMAP) |
| Corner, cartellini, falli, tiri, tiri in porta | Forza di ogni squadra nel produrre e nel concedere l'evento, livello del campionato, vantaggio casa, dispersione misurata (v. "Corner, cartellini, falli e tiri") | Stessa struttura per tutti i conteggi; un Poisson semplice sbagliava la dispersione. | **Implementato** (`app/engine/statistical/count_ratings.py`), dal 29/12/2026 al posto di `PoissonCountModel`. L'arbitro non è nel modello: il dato manca per la Serie A. |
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
  resta nel codice, testato, non collegato all'analisi dal vivo.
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

## Corner, cartellini, falli e tiri

`app/engine/statistical/count_ratings.py`, attivo dal 29/12/2026. Per ogni conteggio e
campionato:

- **Squadre**: ognuna ha una forza nel produrre l'evento e una nel concederlo, stimate
  insieme su tutte le partite passate: conta quindi l'avversario incontrato. Le partite
  recenti pesano di più (metà peso dopo 240 giorni); una squadra con poche partite resta
  vicina alla media.
- **Casa e trasferta**: un vantaggio per campionato.
- **Livello del campionato**: quanti cartellini o tiri si vedono cambia da una stagione
  all'altra più in fretta delle squadre; ha una memoria sua, più corta (45 giorni).
- **Dispersione** (varianza diviso media) misurata separatamente per casa, ospite e
  totale: corner e tiri di una squadra oscillano più di un Poisson, i cartellini meno.
- **Totale smorzato** per corner, tiri e tiri in porta (0,8): le partite con molti attesi
  e quelle con pochi sono meno diverse di quanto dica la somma delle due squadre, perché
  chi attacca di più lascia meno pallone all'altra.

Parametri scelti solo sul 2017/18–2024/25, gli stessi per tutti i conteggi tranne lo
smorzamento. Il cartellino rosso conta uno, come il giallo.

**Tiri della Serie A.** Da agosto 2018 ad agosto 2021 la fonte li contava in un altro
modo: circa 10 tiri e 5,5 in porta per squadra, invece di 12,9 e 4,2. Quelle tre stagioni
non entrano nel modello dei tiri.

**Linee.** Più linee per ogni conteggio, totali e per squadra, così da coprire le fasce:

| | Totale | Per squadra |
|---|---|---|
| Corner | 7,5–13,5 | 2,5–7,5 |
| Cartellini | 2,5–6,5 | 0,5–3,5 |
| Falli | 19,5–29,5 | 8,5–15,5 |
| Tiri | 20,5–30,5 | 8,5–17,5 |
| Tiri in porta | 5,5–11,5 | 2,5–6,5 |

Sette linee su 107 sono poco affidabili e non vengono mai scelte in automatico: elenco e
regola in `BACKTEST_SPEC.md`, "Linee poco affidabili".

**Nessuna quota di riferimento.** Nessuna fonte integrata pubblica quote per questi
mercati: la quota è "stimata", o la migliore inserita a mano. Con quella inserita a mano
si vedono vantaggio e colore con la scritta "non verificato". Solo il registro può dire,
col tempo, se le probabilità si avverano.

**Regole di conteggio.** Quelle del bookmaker possono essere diverse: v. `DATA_SOURCES.md`.

**Modelli precedenti.** `PoissonCountModel` e le due varianti con binomiale negativa
(`count_market_model.py`) restano per gli esperimenti di `BACKTEST_SPEC.md`; l'analisi
dal vivo non li usa più.

## Probabilità → quota fair → value

- `fair_odds = 1 / probability` (`app/engine/decision/fair_odds.py`) — formula
  pura, nessun aggiustamento nascosto.
- **Probabilità finale = 15% modello + 85% mercato** (dal 29/12/2026,
  `app/engine/decision/final_probability.py`). Il mercato è la quota media
  pre-partita di football-data.co.uk senza margine, tolto col metodo della potenza.
  Il peso è scelto sul 2017/18–2024/25; il suo vantaggio sul solo mercato non è
  distinguibile da zero (v. `BACKTEST_SPEC.md`).
- **Senza quota media di riferimento** (corner, cartellini, falli, tiri; 1X2 e O/U di
  partite non ancora pubblicate): probabilità e quota equa del modello, niente allarme,
  scritta "non verificato", che resta accanto al colore della quota inserita.
- **Quota usata** (per il livello di rischio e per il value): la migliore tra quelle
  inserite a mano, altrimenti la media di mercato, altrimenti una stima, scritta "stimata"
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
- **Vantaggio e colori** (`edge_grade` in `value.py`; dal vivo `gradeOf` in
  `frontend/app/lib/odds.ts`): con una quota inserita, `value` è il vantaggio, calcolato sul
  mercato (v. "Vantaggio confermato dal mercato"). Verde "Vantaggio +5%" sopra zero, giallo "Quasi giusta" fino a −3% compreso
  (`yellow_max_loss` in `config.py`), grigio "Nessun vantaggio" oltre. Sopra +15% "controlla la quota", in tutti i mercati. Se c'è
  solo il modello, sopra zero è grigio ("Solo secondo il modello", grado `MODEL`) e al giallo e al
  grigio si aggiunge "non verificato". Ha sostituito la quota minima (+3% / +8%), quasi impossibile
  da raggiungere. Frequenze storiche dei colori in `BACKTEST_SPEC.md`.
- `value = probabilità finale * quota - 1` (EV per unità puntata), solo con una quota
  vera: una quota stimata nasce dalla probabilità stessa e non direbbe niente — scelta
  sugli altri possibili indicatori (es. rapporto tra quote) perché è la
  grandezza che ROI/yield del backtest già usano nativamente: un'unica
  definizione di "quanto vale una scommessa" attraversa tutto il sistema.
- `discrepancy_pct = (probabilità modello − probabilità di mercato) /
  probabilità di mercato`, quella di mercato senza margine — usata per la soglia di alert, espressa in
  termini relativi apposta (un divario di 5 punti percentuali non è la stessa
  cosa a probabilità 90% o 20%).

## Quote inserite a mano e registro delle giocate simulate

`app/engine/decision/bet_register.py`, tabelle `bookmakers` e `typed_odds` (dal 30/12/2026;
prima c'era solo ePlay24, e le sue quote sono rimaste sue: migration `c4e8a1b97d20`).

- **Più bookmaker**: ogni riga di `typed_odds` ha il suo bookmaker. `offered = false` vuol dire
  che quel sito non ha la selezione, diverso da "quota non ancora inserita".
- **Quota migliore** (`best_price`): la più alta tra i bookmaker accesi. Una oltre +15% conta solo
  se non ce ne sono altre: di solito è un errore di battitura. Su questa si calcolano vantaggio,
  colore e fascia di rischio.
- La quota tipica (`predictions.typical_odds`) si salva a parte con ogni analisi: media di
  mercato o stima, qualunque quota sia stata inserita.

- Ogni quota inserita è una riga nuova con data e ora, mai sovrascritta. Conta
  l'ultima inserita prima del calcio d'inizio; dopo, l'inserimento è rifiutato.
- Con la quota si salva la probabilità finale di quel momento: un'analisi
  successiva non cambia il value registrato.
- Ogni selezione con almeno una quota è **una sola** giocata simulata da 1 unità, sul bookmaker
  che pagava di più, anche se poi viene spento; i totali sono divisi per colore, per
  vedere se le verdi vanno davvero meglio. Oltre il 15% il sito scrive "controlla la
  quota" e la riga resta fuori da ogni totale: nella simulazione con Bet365 è successo
  una volta su oltre 28.000 quote.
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

## Quanto paga di solito ogni bookmaker

`app/engine/decision/bookmaker_comparison.py`, dalle sole quote scritte o importate dall'utente (l'ultima per
selezione e bookmaker, escluse quelle oltre +15%). Non cambia probabilità, fasce o scelte.

- Per ogni quota: `potenza = ln(quota) / ln(quota giusta)`. Vale 1 se paga il giusto, meno se paga
  meno; come per la quota stimata, toglie di più alle quote alte.
- **Quota tipica** di un bookmaker in una famiglia: `quota giusta ^ potenza mediana`. La mediana
  non si sposta per un errore di battitura. Servono almeno 10 quote (`MIN_PRICES`), altrimenti
  "pochi dati".
- **Famiglie**: risultato, gol, corner totali, corner di squadra, cartellini, falli, tiri (con quelli
  in porta), più "tutte insieme".
- **Chi paga meglio**: la potenza più alta tra almeno due bookmaker con abbastanza quote. La tabella
  li mostra sullo stesso esempio, la quota giusta mediana della famiglia.
- **Da dove partire**: il primo della famiglia tra i siti senza risposta; con pochi dati, il primo
  su tutte insieme.
- **Limite**: la quota giusta è la nostra. Un errore del modello sposta tutti allo stesso modo se
  le selezioni sono le stesse, altrimenti può favorire un sito. Con poco più di 10 quote le
  differenze piccole possono essere un caso.

## Vantaggio confermato dal mercato

`app/engine/decision/market_check.py`, dal 30/12/2026. Prima il vantaggio usava la probabilità
finale: Coventry – Brentford, under 11,5 corner a 1,37, era verde perché il modello dava 75%, mentre
la linea di Sisal (1,42 / 2,60) dava 65–67%.

- **Probabilità con cui si giudica una quota** (`OutcomeCheck.probability`), nell'ordine:
  1. gli **altri** bookmaker con tutti gli esiti della linea, se almeno due: margine tolto con i due
     metodi di "Errori di quota" e si tiene la probabilità **più bassa**. Quindi verde vuol dire che i
     due metodi sono d'accordo, come "Interessante" e "Possibile errore" in quella pagina;
  2. la media di mercato di football-data.co.uk (`market_probability`);
  3. la probabilità finale, che senza media è quella del modello: mai verde.
- La quota di un bookmaker non entra mai nel proprio confronto.
- **Modello lontano dal mercato** (`is_far`): più di 5 punti tra `model_probability` e il mercato,
  cioè la media dei due metodi su tutte le linee complete se sono almeno due, altrimenti la media di
  football-data.co.uk, altrimenti l'unica linea completa. Un solo bookmaker non basta a confermare
  una quota, ma basta a dire che il modello è lontano.
- `POST /register/odds` restituisce il mercato di tutta la linea: il sito si aggiorna senza ricaricare.
- **Registro**: il colore si ricalcola con le quote in vigore prima dell'inizio, anche dei
  bookmaker spenti dopo. "Previsto" resta la probabilità finale, perché serve a controllare il modello.
- **Schedine salvate**: conservano la probabilità usata e `verified` (falso = solo il modello). Le
  schedine salvate prima hanno ancora la probabilità finale di allora.
- La scelta automatica e le probabilità mostrate non sono cambiate.

## Errori di quota: il prezzo equo degli altri bookmaker

`app/engine/decision/price_errors.py`, su tutte le quote in vigore delle partite non iniziate. Per
la quota `q` di un bookmaker:

- si prendono gli **altri** bookmaker accesi con tutti gli esiti della stessa linea, almeno due; di
  ognuno si toglie il margine e si fa la media delle probabilità `p`;
- **proporzionale**: `p = (1/quota) / somma(1/quote)`, la stessa parte da ogni esito;
- **potenza**: `p = (1/quota)^k`, con `k` tale che la somma torni (`remove_margin`, la stessa delle
  forze delle squadre). Toglie di più dagli esiti improbabili, dove i bookmaker mettono più margine;
- nella doppia chance vincono due esiti su tre: le probabilità sommano a 2, non a 1;
- vantaggio = `p × q − 1`, il più basso e il più alto dei due.

I due metodi si allontanano quando il margine è alto e l'esito improbabile. Nel file del
30/12/2026, su un singolo bookmaker, le due probabilità distano al massimo il 9% negli over/under
2,5, ma fino al 25% nell'1X2 e al 38% nella doppia chance. Per questo una quota conta solo se i due
metodi sono d'accordo.

"Fuori dal gruppo" confronta invece i prezzi così come sono, margine compreso, con la media semplice
degli altri (almeno due). Le soglie (+5%, zero, 8%) le ha scelte l'utente e non sono state tarate su
dati: se funzionano lo dirà il registro delle segnalazioni.

**Registro delle segnalazioni** (`signal_register.py`, tabella `price_signals`):

- ogni importazione salva da sola le segnalazioni delle sue partite, a 1 unità e alla quota di quel
  momento. Una nata da una quota scritta a mano si salva solo con "Confermata": un 22,50 al posto di
  2,25 sarebbe il miglior "errore" di tutti;
- una riga per selezione, bookmaker e nome della segnalazione; nel totale ogni quota conta una volta
  sola, la prima. Quelle segnate "Non c'è più" senza essere mai state confermate restano fuori dai
  totali: non si potevano giocare;
- **CLV** = quota × probabilità di chiusura − 1. La chiusura è la media dei due metodi sulle ultime
  quote degli altri bookmaker prima dell'inizio, almeno due e **lette dopo la segnalazione**: contro
  le quote da cui è nata, ogni segnalazione sembrerebbe buona. È una chiusura vera solo se
  l'ultima importazione è vicina all'inizio; accanto si legge l'ora.

## Schedina

`frontend/app/lib/slip.ts`. Una selezione per partita: gli esiti sono indipendenti e tutto
si moltiplica.

- **Un solo sito** (`slipBySite`, `playOf`): quota totale, incasso e vantaggio si calcolano per
  ogni bookmaker acceso, solo con le sue quote. Chi non le ha tutte non entra nel confronto. Il
  migliore è quello con la quota totale più alta; uno con una quota oltre +15% viene dopo gli
  altri. Riquadro, colori delle selezioni e salvataggio usano quel sito.
- **Conto provvisorio**: se nessun sito è completo, quello con più quote inserite (tra chi non
  manca di una selezione), con la quota tipica al posto delle altre: quella di quel sito se è nota, altrimenti la
  generale. Non è un confronto.

- **Scelta automatica**: la selezione principale di 3 partite, quelle con la perdita stimata più bassa. Prima le
  partite con una media di mercato; in fondo le quote da controllare. Una quota scritta
  dopo il caricamento non cambia le partite.
- **Scelta dell'utente**: dalla prima modifica ("In schedina", togli, aggiungi, numero di
  partite, rischio di una partita) valgono gli esiti scelti, uno per partita, qualunque cosa
  cambi in tabella.
- **Quota totale** e **probabilità** della schedina: prodotto delle quote e delle probabilità
  con cui si giudica ogni quota (v. "Vantaggio confermato dal mercato"). Incasso = importo × quota totale.
- **Vantaggio della schedina** = probabilità × quota totale − 1, con le stesse probabilità delle
  singole selezioni. Sopra zero "Vantaggio +Z%", altrimenti "Nessun vantaggio", qualunque
  colore abbiano le selezioni; nessun limite del +15%, che vale per le singole quote. Se per
  almeno una selezione c'è solo il modello, il numero resta ma è grigio, con "solo secondo il modello".
- **Che cosa lo abbassa** (`loweringItem`): la selezione gialla o grigia con il vantaggio più
  basso, e il vantaggio della schedina senza di lei.
- **Schedine salvate**: ogni selezione conserva se allora c'era un confronto con il mercato
  (`simulated_slip_legs.verified`). Per quelle salvate prima del 30/12/2026 la migration
  `a9d2e6f41b73` la legge dall'analisi usata in quel momento; se non la trova resta vuota e il
  sito scrive "dato non disponibile". Si salva anche il bookmaker (`simulated_slips.bookmaker`,
  migration `d7b3f0c62e95`): ePlay24 per quelle di prima con almeno una sua quota, vuoto se le
  quote erano tutte tipiche.
- **Crea la schedina migliore** (`bestItems`), ripetuta per ogni bookmaker acceso: per ogni
  partita la selezione con il vantaggio più alto tra quelle con la sua quota dentro la fascia di
  rischio, in tutti i mercati del filtro; escluse grigie, quote da controllare, linee poco affidabili,
  quote giudicate solo dal modello e selezioni dove il modello è lontano dal mercato. Poi le partite in
  ordine di vantaggio, quindi prima le verdi, fino al numero scelto. Vince il bookmaker con più
  partite, poi quello con il vantaggio totale più alto.
- **La più debole**: la selezione con il vantaggio più basso. Lo scambio propone la migliore tra
  le altre proposte della tabella per quella partita, se è migliore sullo stesso sito.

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
  bookmaker, toglie di più alle quote alte. Conta solo per scegliere la fascia:
  quanto paga davvero ogni bookmaker lo dice il confronto qui sotto.
- **Famiglie**: Risultato (1X2, doppia chance), Gol, Corner, Cartellini, Falli, Tiri. Le
  selezioni si calcolano con il filtro su "Tutti" e dentro ogni famiglia.
- **Scelta nella fascia** (`app/engine/decision/selection.py`), nell'ordine:
  1. il rendimento atteso più alto con una quota vera, dopo aver tolto alla probabilità
     l'errore tipico del mercato (`TYPICAL_ERROR`). Una quota da controllare (value oltre
     il 15%) passa in fondo;
  2. senza un value vero, la selezione **più insolita**: quella la cui probabilità in
     questa partita supera di più quella delle altre partite del campionato. Il confronto
     è con tutti gli accoppiamenti tra le squadre della stagione, e tiene conto di quante
     scommesse diverse ha ogni famiglia, altrimenti vincerebbe quella con più mercati.
  Sotto il 3% di probabilità non si propone nulla: lì l'errore è grande quanto la stima.
- **Perché così**: quasi tutte le quote sono stimate dalla probabilità stessa, quindi
  nella fascia hanno tutte lo stesso value. Prima il pareggio lo decideva l'errore tipico
  più piccolo, cioè sempre l'over/under gol. Essere insolita **non** vuol dire essere
  conveniente: dice solo dove questa partita è diversa dalle altre.
- **Perché è stata scelta** (`reason_for`): "value" solo nel caso 1; "esito insolito" se la
  probabilità supera quella di solito nel campionato; altrimenti "esito nella norma".
- **Alternative**: fino a due, da famiglie diverse tra loro e dalla principale quando
  nella fascia ce ne sono abbastanza; altrimenti un'altra scommessa della stessa
  famiglia. Mai due linee della stessa scommessa (over 2.5 e under 3.5).
- **Fascia vuota**: "nessuna selezione in questa fascia". Non si prende mai dalla
  fascia vicina.
- Quanto i livelli mantengono quello che dicono: `BACKTEST_SPEC.md`, "Livelli di
  rischio e famiglie".

**Incertezza** mostrata nella pagina della partita: `max(0, 1 − min(partite, 300)/300)`,
cioè quante partite passate ha visto il modello. Non entra nel livello.

## Formazioni e player props — gestione conflitto

`app/engine/decision/lineup_reconciliation.py` implementa esattamente la
regola del brief: formazione ufficiale → confidence 1.0; due fonti probabili
concordi → confidence 0.85; fonti in conflitto → confidence 0.35 e
`is_conflicting=True`. Oggi nessun mercato giocatori entra nei livelli di rischio;
quando succederà, una formazione in conflitto non dovrà mai essere la selezione
principale.
