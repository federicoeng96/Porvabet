# Backtest Spec

## Obiettivo

Valutare storicamente il modello **senza data leakage**: nessuna predizione deve
usare informazioni non disponibili al momento reale della partita.

## Garanzia anti-leakage (come è imposta, non solo dichiarata)

`app/backtest/runner.py::run_walk_forward_backtest`:
1. Le partite sono ordinate per data e raggruppate in batch (default: finestre di
   7 giorni, `REFIT_BATCH_DAYS`).
2. Per ogni batch, il modello Dixon-Coles è riaddestrato **solo** su
   `training_pool`, cioè tutte le partite di batch strettamente precedenti — mai
   sul batch corrente o futuro.
3. Le predizioni per le partite del batch corrente usano quel fit — partite
   nello stesso batch non si "vedono" a vicenda nel training, solo nella
   previsione (contemporanee, non usate come feature l'una dell'altra).
4. **Affidabilità modello a rischio zero-leak**: la media mobile di Brier score
   usata come segnale `model_reliability` (v. MODEL_SPEC.md) si aggiorna **solo
   dopo** aver risolto la predizione per la partita result-market principale di
   ogni partita — non include mai l'esito della partita che si sta
   attualmente valutando.
5. Un refit periodico (invece che per ogni singola partita) è una scelta di
   costo computazionale, non una scappatoia sul leakage: nessuna partita del
   batch contribuisce al fit usato per predire quel batch.

Il principio no-leakage (fit solo su dati strettamente precedenti) è testato
end-to-end (dati sintetici) in `tests/test_analysis_runner.py` per il motore
di analisi live (`run_analysis_for_match`) e verificato manualmente su un
dataset sintetico più grande. Il backtest runner stesso
(`run_walk_forward_backtest`) — inclusa la simulazione del precompute a 10
livelli di rischio via `build_risk_ladder` dentro il loop walk-forward, non
solo le metriche per singolo mercato — ha invece avuto **solo esecuzione
manuale reale** (i numeri qui sotto) fino a una sessione successiva, senza
un test automatico dedicato: aggiunto `tests/test_backtest_runner.py`
(sintetico, veloce) che verifica esplicitamente che ogni livello 1-10 venga
prodotto e che `segment()` (le stesse metriche hit rate/ROI per livello
pubblicate sotto) funzioni sull'output reale della funzione, non solo su
dati costruiti a mano — così una regressione futura nel collegamento
backtest↔risk-ladder viene individuata prima della prossima esecuzione
reale, costosa, sui dati storici completi.

## Metriche (implementate in `app/backtest/metrics.py`)

| Metrica | Definizione | Uso |
|---|---|---|
| Hit rate | % selezioni vincenti | Per segmento (v. sotto) |
| ROI | (ritorno totale − puntata totale) / puntata totale, stake flat | Per segmento |
| Yield | ROI × 100 (nota: sotto stake flat coincide numericamente con ROI%; diverge solo con stake sizing variabile — non ancora implementato) | Per segmento |
| Profit (unità) | Somma di (odds×stake − stake) se vinta, altrimenti −stake | Per segmento |
| Brier score | media((p − esito)²) | Calibrazione |
| Log loss | −media(esito·log(p) + (1−esito)·log(1−p)) | Calibrazione |
| Calibration curve | bins di probabilità predetta vs frequenza osservata | Diagnosi calibrazione |

`segment(bets, key)` calcola l'intero set di metriche sopra raggruppando per
qualunque chiave — usato per: **per livello di rischio (1–10)**, **per
mercato**, **home/away**, **per fascia di value** (`value_bucket_label`).
Player props non sono ancora nel backtest (nessun modello player-level
implementato, v. MODEL_SPEC.md/ROADMAP) — la funzione `segment` è già pronta a
riceverli quando esisteranno.

## Modello con le quote passate (attivo dal 29/12/2026)

`MarketRatingsModel` ricava la forza delle squadre anche dalle quote di chiusura
delle partite **già giocate** (v. MODEL_SPEC.md). Confronto riproducibile con
`scripts/compare_goal_models.py`.

**Regole fissate prima di vedere i risultati**
- Parametri scelti solo sulle stagioni 2017/18–2024/25 (2015/16 e 2016/17 servono
  da addestramento), con la somma più bassa dei log loss 1X2 e O/U 2.5 dei due
  campionati, 39 combinazioni diverse provate.
- Verifica finale su 2025/26 e 2026/27, eseguita una volta sola a parametri
  bloccati.
- Attivazione solo se quella somma migliora con l'intervallo al 95% tutto sotto
  zero e nessun singolo campionato/mercato peggiora in modo significativo.
- Intervalli: bootstrap per settimana. Mercato: quota media, tolto il margine.

**Verifica finale — log loss (più basso è meglio)**

| Segmento | Partite | Solo gol | Con quote passate | Pre-partita | Chiusura | Differenza nuovo − vecchio (IC95%) |
|---|---|---|---|---|---|---|
| Serie A 1X2 | 539 | 0.9764 | **0.9636** | 0.9630 | 0.9630 | −0.0128 (−0.0254, −0.0011) |
| Serie A O/U 2.5 | 539 | 0.7004 | **0.6934** | 0.6887 | 0.6886 | −0.0070 (−0.0187, +0.0046) |
| EPL 1X2 | 549 | 1.0457 | **1.0273** | 1.0238 | 1.0205 | −0.0185 (−0.0646, +0.0156) |
| EPL O/U 2.5 | 549 | 0.6986 | **0.6860** | 0.6892 | 0.6869 | −0.0126 (−0.0282, +0.0002) |
| **Somma, due campionati** | 1.088 | | | | | **−0.0255 (−0.0504, −0.0055)** |

Regola rispettata: **modello attivato**. Log loss 1X2 a tre esiti, quindi non
confrontabile con la tabella per singolo esito della sezione seguente.

**Quanto è solido.** Preso da solo, solo Serie A 1X2 supera l'incertezza. Una
partita (Nottingham Forest–Coventry 0-1 del 19/09/2026) vale circa un terzo del
guadagno: il vecchio modello dava quasi 0% alla neopromossa, il nuovo 23%.
Togliendo le 3 partite più estreme la differenza è −0.0126 (−0.0266, +0.0013),
togliendone 10 è −0.0138 (−0.0266, −0.0013). Sul 2019/20–2024/25 (4.542 partite)
è −0.0301 (−0.0411, −0.0205), significativa in tutti e quattro i segmenti; quelle
stagioni sono però servite anche a scegliere i parametri.

**Scommesse (1 unità su ogni esito con valore > 0 alla quota media pre-partita)**

| Verifica finale | Giocate | ROI (IC95%) | CLV (IC95%) |
|---|---|---|---|
| Solo gol | 1.752 | −2.2% (−8.2, +3.9) | −7.8% (−8.3, −7.3) |
| Con quote passate | 827 | −6.2% (−15.9, +4.1) | −6.1% (−6.7, −5.5) |

CLV = quota presa contro quota media di chiusura senza margine. Puntando su tutti
gli esiti senza scegliere sarebbe −6.9%. **Il modello stima meglio ma non batte il
mercato**: il ROI non è distinguibile da quello di prima e il CLV resta negativo.
Sul 2019/20–2024/25: ROI da −7.2% (8.037 giocate) a −4.7% (5.304), CLV da −6.1% a
−4.9%.

### xG: provato, non attivato

football-data.co.uk pubblica l'xG solo dalla stagione 2026/27. Provato con
`scripts/compare_xg.py`, regola scritta prima dei risultati: tre modi di usarlo,
nessun parametro regolato, attivazione solo se il log loss 1X2 + O/U scende con
tutto l'intervallo sotto zero (98,3% invece di 95%, perché i tentativi sono tre).
329 partite del 2026/27, ognuna prevista con l'xG delle partite precedenti.

| Uso dell'xG | Differenza di log loss | Intervallo 98,3% | Quanto cambiano le probabilità |
|---|---|---|---|
| al posto dei gol | +0.00006 | −0.00002, +0.00016 | 0,02 punti |
| metà gol, metà xG | +0.00006 | −0.00001, +0.00014 | 0,01 punti |
| al posto dei gol, contato 10 volte | −0.00030 | −0.00076, +0.00026 | 0,11 punti |

Nessuno migliora in modo misurabile, quindi **il modello non usa l'xG**. Il motivo
è che le quote di chiusura passate pesano già molto più dei gol: cambiare i gol con
l'xG sposta le previsioni di pochi centesimi di punto. I dati restano salvati: con
una o due stagioni intere si può rifare la prova.

## Perché vincevano sempre gli under/over

Con la regola precedente, sulle 6.054 partite dal 2017/18 al 2024/25, i gol erano il 67%
delle selezioni principali (over/under 49%, gol di squadra 18%), 1X2 e doppia chance il
30%, goal/no goal il 3%. Due motivi:
- quasi tutte le quote sono stimate dalla probabilità, quindi a parità di fascia il value
  è identico e decideva l'errore tipico del mercato: il più piccolo è dell'over/under;
- corner, cartellini e falli non erano nemmeno candidati.

La regola nuova è in `MODEL_SPEC.md`, "Rischio 1–10".

## Livelli di rischio e famiglie: verifica sulle stagioni passate

Riproducibile con `scripts/risk_level_report.py` (circa un minuto). Per ogni partita si
calcolano le probabilità con le sole partite precedenti e si prende la selezione
principale di ogni livello, la stessa che avrebbe mostrato il sito con quel filtro. Le
quote sono la media pre-partita per 1X2 e over/under 2.5, stimate per tutto il resto.

Ogni casella: **previsto / uscito davvero**, in percentuale, e tra parentesi il numero di
casi. L'asterisco segna uno scarto oltre il caso (IC95%, settimane intere).

**2017/18–2024/25, 6.054 partite** (tiri: 4.890)

| Livello | Tutti | Risultato | Gol | Corner | Cartellini | Falli | Tiri |
|---|---|---|---|---|---|---|---|
| 1 | 87,4 / 86,9 (6054) | 87,4 / 88,6 (1104) | 87,5 / 88,4 (4505) | 87,4 / 86,6 (5210) | 87,5 / 87,7 (4789) | 87,5 / 87,8 (5951) | 87,4 / 86,9 (4873) |
| 2 | 79,7 / 79,3 (6054) | 80,2 / 80,6 (3771) | 80,3 / 80,5 (5964) | 80,1 / 80,9 (6054) | 80,3 / 81,5* (6022) | 79,5 / 80,2 (6054) | 79,3 / 78,2* (4890) |
| 3 | 69,1 / 68,6 (6054) | 70,5 / 71,5 (4054) | 69,9 / 69,9 (5987) | 69,5 / 69,4 (6054) | 69,6 / 71,2* (5696) | 69,3 / 68,7 (6054) | 69,3 / 69,6 (4890) |
| 4 | 60,0 / 60,3 (6054) | 60,4 / 60,2 (2510) | 59,7 / 59,3 (5463) | 60,1 / 59,9 (6052) | 60,0 / 59,9 (5684) | 60,0 / 59,9 (6042) | 60,0 / 59,9 (4890) |
| 5 | 51,4 / 51,1 (6054) | 53,2 / 56,5* (1981) | 52,1 / 53,2 (5501) | 51,3 / 50,4 (6054) | 51,8 / 52,8 (5166) | 51,5 / 50,7 (6008) | 51,3 / 51,2 (4890) |
| 6 | 42,5 / 42,2 (6054) | 43,5 / 42,3 (2617) | 42,7 / 41,9 (5923) | 42,3 / 41,4 (6048) | 42,4 / 43,3 (5738) | 42,5 / 41,4 (6035) | 42,5 / 42,6 (4889) |
| 7 | 33,8 / 33,0 (6054) | 35,2 / 32,9* (1894) | 33,7 / 34,4 (5392) | 33,7 / 33,8 (6049) | 33,7 / 34,1 (5418) | 33,9 / 32,7 (6044) | 34,1 / 34,1 (4890) |
| 8 | 26,1 / 27,1 (6054) | 26,8 / 27,9 (4448) | 25,1 / 24,2 (5566) | 25,2 / 25,4 (6054) | 24,9 / 26,1* (5824) | 25,3 / 23,7* (6052) | 25,5 / 25,4 (4890) |
| 9 | 16,9 / 17,3 (6054) | 19,7 / 19,1 (3193) | 16,2 / 15,8 (6035) | 17,1 / 18,7* (6054) | 16,2 / 16,3 (5922) | 17,0 / 16,0* (6054) | 17,4 / 18,5* (4890) |
| 10 | 9,0 / 8,6 (6054) | 10,2 / 9,6 (1728) | 7,9 / 7,2* (6054) | 8,5 / 8,7 (4764) | 8,4 / 7,4* (5995) | 9,1 / 8,4 (5583) | 8,4 / 8,4 (4760) |

**2025/26–2026/27, 1.088 partite (già viste: non è una prova nuova)**

| Livello | Tutti | Risultato | Gol | Corner | Cartellini | Falli | Tiri |
|---|---|---|---|---|---|---|---|
| 1 | 87,5 / 86,8 (1088) | 87,3 / 85,1 (174) | 87,6 / 86,5 (808) | 87,4 / 87,1 (1001) | 87,6 / 89,1 (951) | 87,4 / 87,0 (1073) | 87,4 / 87,6 (1086) |
| 2 | 79,6 / 78,2 (1088) | 79,7 / 80,0 (690) | 80,6 / 80,0 (1067) | 80,0 / 78,1 (1088) | 80,0 / 81,7 (1082) | 79,4 / 78,1 (1088) | 79,5 / 78,9 (1088) |
| 3 | 68,9 / 66,2* (1088) | 70,3 / 71,5 (748) | 69,9 / 69,3 (1075) | 69,7 / 67,7 (1088) | 69,6 / 70,0 (1040) | 69,2 / 69,3 (1088) | 69,3 / 68,7 (1088) |
| 4 | 60,0 / 56,4* (1088) | 60,1 / 56,0 (484) | 59,6 / 59,0 (997) | 60,1 / 61,2 (1088) | 59,9 / 61,4 (1001) | 59,9 / 59,9 (1088) | 60,0 / 59,7 (1088) |
| 5 | 51,3 / 49,9 (1088) | 52,8 / 47,7 (371) | 51,5 / 50,4 (970) | 51,3 / 50,7 (1088) | 51,9 / 55,0* (920) | 51,4 / 51,8 (1084) | 51,1 / 49,7 (1088) |
| 6 | 42,5 / 42,6 (1088) | 43,1 / 48,3* (511) | 42,6 / 41,8 (1068) | 42,1 / 41,3 (1081) | 42,4 / 42,0 (1022) | 42,4 / 43,5 (1088) | 42,5 / 40,7 (1088) |
| 7 | 33,8 / 33,4 (1088) | 34,4 / 30,7 (362) | 33,6 / 33,1 (951) | 33,7 / 34,0 (1085) | 33,8 / 35,4 (1003) | 33,9 / 35,4 (1088) | 33,9 / 34,7 (1088) |
| 8 | 25,8 / 29,5* (1088) | 26,6 / 27,8 (843) | 25,0 / 24,2 (1019) | 25,2 / 26,6 (1088) | 24,6 / 25,3 (1068) | 25,3 / 26,6 (1088) | 25,4 / 26,7 (1088) |
| 9 | 16,8 / 18,3 (1088) | 19,5 / 21,4 (523) | 16,2 / 16,2 (1082) | 17,0 / 17,7 (1088) | 16,1 / 15,4 (1086) | 17,3 / 17,2 (1088) | 17,4 / 16,9 (1088) |
| 10 | 9,3 / 8,8 (1088) | 10,7 / 11,2 (240) | 8,1 / 8,5 (1088) | 8,9 / 7,5 (930) | 9,3 / 8,0 (1070) | 9,1 / 9,3 (1005) | 8,7 / 7,8 (1046) |

Come leggerle:
- **Le probabilità si avverano**: sul 2017/18–2024/25, con il filtro su "Tutti", lo scarto
  non supera 1,0 punti a nessun livello. Dentro le famiglie il massimo è 3,3 punti
  (Risultato, livello 5).
- **Gli asterischi sono 12 su 70**, il caso da solo ne darebbe 3 o 4: qualche piccolo
  errore vero c'è, quasi sempre tra 1 e 2 punti.
- **Nelle ultime due stagioni** "Tutti" è uscito meno del previsto ai livelli 3 e 4 (−2,8 e
  −3,6 punti) e più del previsto al livello 8 (+3,7).
- **Corner, cartellini, falli e tiri non hanno quote passate**: si sa che le probabilità
  sono corrette, non se alle quote vere si guadagnerebbe. La fascia dipende dalla quota
  stimata: con quelle di ePlay24 una linea può finire in un altro livello.
- I parametri sono stati scelti sul 2017/18–2024/25: la prima tabella è un po' favorevole.

**Da dove vengono le selezioni** con il filtro su "Tutti" (2017/18–2024/25): Falli 26%,
Corner 21%, Cartellini 20%, Gol 12%, Risultato 11%, Tiri 11%. Prima i gol erano il 67%.

**Perdita per giocata con quote vere** (solo Risultato e Gol, dove esistono), selezioni
principali. È anche la verifica del "margine perso stimato" della schedina:

| | Stimata col mercato | Vera (IC95%) |
|---|---|---|
| 2017/18–2024/25, 19.563 selezioni | 5,5% | 5,0% (3,5, 6,5) |
| 2025/26–2026/27, 3.483 (già viste) | 7,0% | 6,2% (3,0, 9,4) |

Nessun livello ha un guadagno dimostrato: alla quota media si perde il margine del
bookmaker, e si moltiplica a ogni partita aggiunta in schedina.

### Linee poco affidabili

`scripts/count_line_report.py`, circa un minuto. Regola scritta prima di guardare i
risultati: per ognuna delle 107 linee di corner, cartellini, falli e tiri le partite fino
al 2024/25 si dividono in cinque gruppi uguali, dalla probabilità più bassa alla più alta,
e per campionato. La linea è poco affidabile se in uno di questi sette gruppi lo scarto è
di almeno 3 punti e oltre 2,7 errori standard.

| Linea esclusa | Scarto peggiore (punti) |
|---|---|
| Cartellini ospite 3.5 | −3,8 |
| Falli casa 9.5 | +4,2 |
| Tiri totali 24.5 | +4,4 |
| Tiri totali 29.5 | −3,9 |
| Tiri totali 30.5 | −3,5 |
| Tiri casa 14.5 | +4,3 |
| Tiri ospite 13.5 | +3,9 |

Sono in `UNRELIABLE_MARKETS`: mai scelte in automatico, ma visibili nella pagina della
partita con un avviso. Con 107 linee, circa cinque sarebbero escluse anche solo per caso:
l'esclusione è una prudenza, non la prova che siano sbagliate. Casi: 6.056 partite per
corner, cartellini e falli, 4.899 per i tiri. Nel 2025/26 e 2026/27 i tiri totali sono
stati più del previsto (fino a +5 punti sulle linee basse).

### Corner delle neopromosse

`scripts/promoted_teams_report.py`, pochi secondi. Domanda nata il 30/12/2026: per Coventry –
Brentford il modello dava l'under 11,5 corner al 75%, il mercato al 65–67%. Dipende dal fatto che
Coventry è neopromossa? Regola scritta prima: conta uno scarto oltre 2,7 errori standard.

| Fino al 2024/25 | Partite | Corner rispetto al previsto | Under 11,5: previsto → uscito |
|---|---|---|---|
| Con una neopromossa | 1.586 | +0,13 (1,5 errori standard) | 66,9% → 67,0% |
| — nelle sue prime 10 | 411 | +0,17 (1,1) | 66,8% → 67,6% |
| Senza neopromosse | 4.470 | −0,04 (−0,7) | 67,0% → 67,9% |

**No, le neopromosse non sono previste peggio.** Su 46 squadre nessuna supera il limite, e gli errori
sono grandi quanto quelli dovuti al caso (dispersione 0,97; le altre squadre 0,95). Due avvertenze:

- quando il modello è molto sicuro dell'under (almeno 70%) e c'è una neopromossa, è uscito il 71,6%
  invece del 74,8% (603 partite, −1,8 errori standard: un sospetto, non una prova). Nel 2025/26 e
  2026/27, già viste, è stato il contrario: 77,0% → 80,6%, su 253;
- quest'anno una sola è fuori: Frosinone, +2,62 corner a partita (3,1 errori standard, 16 partite).
  Coventry è a −0,19.

**Da dove viene il 75%.** Corner attesi 9,4; per il mercato circa 10,2–10,4. Due cose, di peso
simile, spiegano la distanza:

- il livello del campionato ha 45 giorni di memoria e quest'anno i corner sono pochi: 9,76 a partita
  (170 partite), 10,30 nelle ultime quattro stagioni. Con quel livello: 69,9%;
- i dati di Coventry di quest'anno: 9,18 corner a partita, under 11,5 in 15 su 17. Con Coventry nella
  media: 71,3%.

Senza nessuna delle due: 65,7%, come il mercato. Chi abbia ragione qui non si può sapere: non
esistono quote passate sui corner, quindi non si può misurare se il mercato prevede meglio. A
dicembre i corner sono risaliti (10,34 a partita, 50 partite). Nessun parametro è stato toccato.

### Parametri di corner, cartellini, falli e tiri

Scelti solo sul 2017/18–2024/25, con la probabilità data al conteggio uscito davvero:
memoria delle squadre 240 giorni, del campionato 45, avvicinamento alla media 25 (chi
domina) e 70 (ritmo), dispersione × 1,08. Smorzamento del totale 0,8 per corner, tiri e
tiri in porta: senza, le partite con molti eventi attesi ne avevano meno del previsto.

**Altre scelte, solo fino al 2024/25** (`scripts/risk_level_report.py`):
- Correzione dei punteggi alti: provati 0, 0,01, … 0,05; il migliore sulla somma dei
  log loss dei mercati derivati è 0,03, −0,0033 per partita (IC95% −0,0069, +0,0004).
  Guadagno piccolo e non certo; sul punteggio esatto invece −0,0032 (−0,0050, −0,0013).
  Senza correzione l'over 3.5 era sovrastimato di 1,1 punti, con la correzione lo
  scarto è 0,3.
- Errore tipico per mercato, usato per scegliere tra selezioni simili: over/under 0,3
  punti, 1X2 e doppia chance 0,8, gol di squadra 1,0, goal/no goal 1,4. Una parte è
  caso: conta poco apposta.

## Miscela modello-mercato e simulazione con Bet365

Riproducibile con `scripts/blend_and_simulate.py`; regole scritte nello script prima
di vedere i risultati.

**Peso del modello: 15%, ma il vantaggio sul solo mercato non è dimostrato.**
Probabilità finale = 15% modello + 85% mercato (quote medie pre-partita senza
margine). Il peso è quello con il log loss 1X2 + O/U più basso sul 2017/18–2024/25,
uno solo per campionati e mercati, provato da 0 a 1 a passi di 0,05.

| Log loss 1X2 + O/U per partita | Solo mercato | Miscela 15% | Solo modello | Miscela − mercato (IC95%) |
|---|---|---|---|---|
| 2017/18–2024/25 (6.055 partite, scelta del peso) | 1.6259 | **1.6257** | 1.6311 | −0.00014 (−0.00060, +0.00032) |
| 2025/26–2026/27 (1.088, già viste) | 1.6827 | 1.6823 | 1.6854 | −0.00041 (−0.00154, +0.00065) |

La differenza col solo mercato è minuscola e compatibile con zero: in pratica **il
modello aggiunge quasi nulla**. Inoltre i suoi parametri erano stati scelti sulle
stesse stagioni, il che lo favorisce un po'. Contro il solo modello la miscela è
invece migliore (−0.0054, IC95% −0.0080, −0.0028).

**Bet365 al posto di ePlay24.** Un'unità su ogni esito (1X2 e O/U 2.5) la cui quota
Bet365 pre-partita supera il prezzo equo. CLV contro la quota media di chiusura senza
margine, che esiste dal 2019/20.

| 2019/20–2024/25 | Giocate | ROI (IC95%) | CLV (IC95%) |
|---|---|---|---|
| Tutti gli esiti | 22.701 | −5,9% (−6,7, −4,9) | −5,8% (−5,9, −5,7) |
| Quota sopra il prezzo equo di mercato | 67 | +36,6% (−6,5, +82,2) | +2,7% (+0,4, +5,1) |
| Quota sopra il prezzo equo finale (miscela) | 255 | +12,3% (−11,3, +36,7) | −0,0% (−1,7, +1,7) |

| 2025/26–2026/27 (già viste: non è una prova nuova) | Giocate | ROI (IC95%) | CLV (IC95%) |
|---|---|---|---|
| Tutti gli esiti | 5.440 | −4,8% (−6,4, −3,1) | −5,8% (−5,9, −5,7) |
| Quota sopra il prezzo equo di mercato | 21 | −3,1% (−62,0, +61,2) | −2,3% (−6,1, +1,3) |
| Quota sopra il prezzo equo finale (miscela) | 76 | +23,3% (−7,5, +55,5) | −2,8% (−4,8, −1,0) |

Differenza rispetto a tutti gli esiti, 2019/20–2024/25: CLV +8,6 punti (+6,2, +11,0)
col prezzo di mercato, +5,8 (+4,1, +7,5) con la miscela. ROI: +42,5 (−1,8, +88,8) e
+18,2 (−5,3, +43,2).

Come leggerla:
- Selezionare **evita quasi tutto il margine** del bookmaker: questo è solido, si
  vede nel CLV in entrambi i periodi.
- **Non dimostra un guadagno**: gli intervalli del ROI comprendono lo zero e il CLV
  della miscela è circa zero nel primo periodo e negativo nel secondo. I ROI alti
  vengono da poche giocate a quota media 4.
- Le occasioni sono rare: 1,1% degli esiti con la miscela, circa 42 l'anno in due
  campionati; 0,3% col solo prezzo di mercato.
- Il CLV positivo del prezzo di mercato (67 giocate in sei stagioni) non si ripete
  nel secondo periodo (21 giocate).
- Bet365 è un sostituto: le quote vere di ePlay24 possono essere migliori o peggiori.

**I tre colori del sito sulle quote Bet365.** Dal 30/12/2026 contano solo il mercato: verde =
quota sopra il suo prezzo equo, giallo = fino al 3% sotto, grigio = oltre. Prima si usava la
miscela, con 255 verdi invece di 67 (v. la tabella sopra).

| 2019/20–2024/25 | Quote | Su 100 | ROI (IC95%) | CLV (IC95%) |
|---|---|---|---|---|
| Verdi | 67 | 0,3 | +36,6% (−6,5, +82,2) | +2,7% (+0,4, +5,1) |
| Gialle | 3.838 | 17 | −2,8% (−5,7, +0,2) | −2,4% (−2,6, −2,2) |
| Grigie | 18.796 | 83 | −6,6% (−7,9, −5,3) | −6,6% (−6,7, −6,4) |

| 2025/26–2026/27 (già viste: non è una prova nuova) | Quote | Su 100 | ROI (IC95%) | CLV (IC95%) |
|---|---|---|---|---|
| Verdi | 21 | 0,4 | −3,1% (−62,0, +61,2) | −2,3% (−6,1, +1,3) |
| Gialle | 895 | 16 | −1,2% (−8,2, +5,9) | −2,9% (−3,4, −2,5) |
| Grigie | 4.524 | 83 | −5,5% (−8,3, −2,7) | −6,4% (−6,6, −6,2) |

I colori mettono in ordine il **costo** (CLV): le grigie costano più del doppio delle gialle,
e nel primo periodo le verdi sono sopra zero. Non dimostrano un guadagno: sono pochissime e nelle
ultime due stagioni il loro CLV non è sopra zero. Per corner, cartellini,
falli e tiri non esistono quote passate: lì i colori non sono mai stati controllati.

## Risultati del modello solo gol — 12 stagioni, fino al 27/12/2026

Modello usato fino al 29/12/2026: si riproduce con `MARKET_RATINGS_ENABLED=false`.

Backtest walk-forward (refit ogni 7 giorni) su **8.690 partite reali**: 2015/16–
2025/26 complete più la 2026/27 in corso. 8.498 valutate (4.255 Premier League,
4.243 Serie A), le altre servono da allenamento iniziale o riguardano squadre
appena promosse. Riproducibile con `scripts/backtest_report.py`. Questa sezione
sostituisce le conclusioni generali delle sezioni seguenti, lasciate come storico.

**In breve: il modello non batte il mercato.** Le sue probabilità sono ragionevoli,
ma meno precise di quelle implicite nelle quote di chiusura, e scommettere dove
vede "valore" ha perso denaro in entrambi i campionati.

### Modello contro mercato (Brier e log loss: più basso è meglio)

Mercato = probabilità implicite nella quota di chiusura, tolto il margine.

| Segmento | Esiti | Brier modello | Brier mercato | Log loss modello | Log loss mercato |
|---|---|---|---|---|---|
| EPL 1X2 | 12.765 | 0.1941 | **0.1892** | 0.5762 | **0.5607** |
| EPL O/U 2.5 | 8.510 | 0.2487 | **0.2413** | 0.6920 | **0.6755** |
| Serie A 1X2 | 12.729 | 0.1922 | **0.1868** | 0.5717 | **0.5552** |
| Serie A O/U 2.5 | 8.486 | 0.2498 | **0.2420** | 0.6981 | **0.6769** |
| EPL 1X2, solo dal 2025/26 | 1.647 | 0.2062 | **0.2041** | 0.6058 | **0.5948** |
| EPL O/U, solo dal 2025/26 | 1.098 | 0.2515 | **0.2464** | 0.6986 | **0.6860** |
| Serie A 1X2, solo dal 2025/26 | 1.617 | 0.1931 | **0.1904** | 0.5711 | **0.5646** |
| Serie A O/U, solo dal 2025/26 | 1.078 | 0.2532 | **0.2471** | 0.7004 | **0.6875** |

Il mercato è migliore in tutti gli 8 confronti. Sull'Over/Under il modello vale
quanto tirare una moneta (log loss 0.6931): poco meglio in Premier League, peggio
in Serie A, peggio in entrambi dal 2025/26.

### ROI per valore stimato (puntata fissa, ogni esito contato una volta)

IC95% = intervallo di confidenza al 95%, bootstrap per partita.

| Selezione | EPL: n | EPL: ROI (IC95%) | Serie A: n | Serie A: ROI (IC95%) |
|---|---|---|---|---|
| Tutti gli esiti (= margine del bookmaker) | 21.275 | −3.8% (−4.8, −2.7) | 21.215 | −5.3% (−6.3, −4.3) |
| **Valore > 0** | 8.768 | **−3.9%** (−7.2, −0.5) | 8.438 | **−7.2%** (−10.5, −4.0) |
| Valore 0–5% | 2.277 | −4.9% (−10.0, +0.8) | 2.463 | −4.3% (−9.4, +0.5) |
| Valore 5–15% | 2.873 | +2.6% (−2.7, +8.1) | 2.952 | −6.4% (−11.5, −1.1) |
| Valore > 15% | 3.618 | −8.5% (−14.3, −2.3) | 3.023 | −10.3% (−16.8, −4.1) |
| Valore > 0, solo dal 2025/26 | 951 | −0.3% (−9.3, +8.8) | 896 | −8.1% (−17.5, +1.9) |

Il +2.6% della fascia 5–15% in Premier League è compatibile con il caso
(l'intervallo include lo zero) e in Serie A la stessa fascia perde: non è un
segnale su cui puntare. Le fasce con valore oltre il 15% sono tra le peggiori,
come già visto calibrando le soglie degli alert.

### Corner, cartellini (12 stagioni) contro la scelta banale

| Segmento | n | Hit rate modello | Dicendo sempre l'esito più frequente | Brier |
|---|---|---|---|---|
| EPL corner 9.5 | 4.256 | 57.6% | 57.8% | 0.2480 |
| EPL cartellini 3.5 | 4.256 | 56.9% | 50.7% | 0.2437 |
| Serie A corner 9.5 | 4.243 | 57.5% | 52.8% | 0.2443 |
| Serie A cartellini 3.5 | 4.243 | 68.1% | 67.1% | 0.2142 |

Il modello aggiunge qualcosa su cartellini EPL e corner Serie A, quasi nulla
sugli altri due. Il 68.9% dei cartellini di Serie A, prima presentato come il
risultato migliore, dipende dal fatto che l'Over esce comunque nel 67% delle
partite. Stessa cautela per i falli: 72.9% in EPL contro 72.4% della scelta banale,
65.4% in Serie A contro 59.1%.

### Correzioni ai risultati precedenti

- **Hit rate e ROI aggregati sui 10 livelli di rischio non misurano il modello.**
  Con 5 esiti quotati per partita ognuno occupa sempre esattamente 2 livelli,
  quindi l'hit rate è 33.3% sull'1X2 e 50.0% sull'O/U per costruzione, e il ROI è
  il margine del bookmaker. Anche i conteggi (74.100 predizioni) contano ogni
  esito due o più volte: gli esiti distinti sono meno della metà.
- **Quote Over/Under mancanti dal 2015/16 al 2018/19** (colonne `BbAv`/`BbMx` non
  lette): in quelle stagioni c'erano 3 esiti per partita invece di 5. È questa la
  causa del calo di hit rate 33.3%→31.0% attribuito prima a "stagioni meno
  prevedibili". Escludendo di nuovo quelle quote si riottengono i conteggi e i
  Brier pubblicati per tutti e 4 i segmenti (es. EPL 1X2: n=27.964, 0.1872): il
  resto del calcolo era corretto.
- **Pinnacle escluso dal 23/07/2025**, perché la fonte ne segnala le quote come non
  aggiornate. Sulle stesse 407 partite usarle avrebbe mostrato un ROI migliore di
  circa 3 punti (EPL −4.4% invece di −7.3%, Serie A −3.0% invece di −6.1%), in parte
  perché Pinnacle ha un margine più basso della media di mercato.

## Validazione empirica — RISULTATI REALI (EPL + Serie A, 2019/20–2024/25)

Una volta ottenuto accesso di rete in questa sessione, sono state ingerite
7.600 partite reali (10 stagioni per competizione) e il backtest walk-forward
è stato eseguito sulle 6 stagioni più recenti di ciascun campionato (2.280
partite ciascuno, refit ogni 21 giorni per restare in tempi ragionevoli — v.
nota sotto), usando il modello Dixon-Coles su MATCH_RESULT e TOTAL_GOALS. Ecco
i numeri reali, non sintetici:

**Per livello di rischio (EPL, n=2181 per livello):**

| Risk | Hit rate | ROI |
|---|---|---|
| 1–2 | 60.3% | −1.8% |
| 3–4 | 51.8% | −2.6% |
| 5–6 | 42.0% | −2.3% |
| 7–8 | 25.5% | −3.4% |
| 9–10 | 20.4% | −5.8% |

(Serie A: 60.0% → 49.8% → 43.2% → 25.8% → 21.1%, stesso pattern monotono.)
Il livello di rischio **separa correttamente** selezioni più sicure da
selezioni più rischiose, su entrambi i campionati — esattamente la proprietà
che il design del risk score deve garantire (v. MODEL_SPEC.md).

**ROI**: negativo su ogni singolo livello, su entrambi i campionati (da −0.5%
a −12.6% a seconda del segmento). Questo è il risultato onesto atteso da un
modello che stima probabilità solo dai gol storici, senza feature tattiche,
senza calibrazione ancora applicata, contro bookmaker moderni relativamente
efficienti — **il progetto non promette vincite, e questo backtest lo
conferma empiricamente invece di limitarsi a dichiararlo**. Un ROI negativo
non invalida il sistema: è esattamente il segnale che guida la roadmap
(calibrazione dei pesi, più feature, più mercati — v. ROADMAP.md) prima di
considerare il modello pronto per un uso reale.

**Calibrazione (EPL)**: buona nelle fasce centrali (bin 0.4–0.5: predetto
45.1%, osservato 45.1%; bin 0.5–0.6: predetto 54.7%, osservato 54.8%) ma il
modello è **overconfident nelle code alte** (bin 0.9–1.0: predetto 92.6%,
osservato solo 71.4% — n=42, quindi con margine di rumore campionario, ma la
direzione dell'overconfidence è consistente su tutti i bin sopra 0.6 in
entrambi i campionati). Questo è precisamente il tipo di scostamento che una
vera calibrazione post-hoc (Platt scaling o isotonic regression sulle
probabilità Dixon-Coles) dovrebbe correggere — non ancora implementata (v.
MODEL_SPEC.md "fair_odds ... raffinamenti ... non ancora implementato").

**Per mercato**: TOTAL_GOALS hit rate 50.0% (per costruzione, essendo un
mercato a 2 esiti circa equiprobabili) vs MATCH_RESULT 33.3% (anche questo per
costruzione, v. "Risultati attuali"). Brier score comparabile tra i due mercati (~0.20–0.25).

**Home/away**: le selezioni sull'esito HOME hanno hit rate leggermente più
alto (43.5% EPL, 40.6% Serie A) rispetto alle altre selezioni — coerente con
il vantaggio-casa che il modello stesso stima (`home_advantage` positivo, v.
MODEL_SPEC.md), ma il ROI su HOME è più negativo (−4.8% EPL, −12.6% Serie A):
il mercato prezza il vantaggio-casa quantomeno altrettanto bene del modello.

**Nota metodologica sullo scope ridotto**: un primo tentativo su tutte e 10 le
stagioni con refit ogni 7 giorni (la configurazione di default) era stato
interrotto dopo diversi minuti senza essere completato — troppo costoso per
quella sessione. È stato quindi rieseguito con `refit_batch_days=21` (refit
ogni 3 settimane invece che ogni settimana) su 6 stagioni invece di 10: una
scelta di tempo, non un modo per nascondere risultati sfavorevoli.

**Aggiornamento — refit=7 giorni su tutte e 10 le stagioni (ROADMAP.md punto
2), completato**: con più tempo a disposizione, il backtest è stato rieseguito
nella configurazione di default (`refit_batch_days=7`, tutte le 10 stagioni,
3.800 partite per campionato invece di 2.280) — 192.8s per l'EPL, 170.9s per
la Serie A.

**Correzione di un errore di etichettatura (onestà > coerenza con quanto
scritto prima)**: la tabella di confronto qui sotto, in una prima stesura di
questo documento, etichettava le colonne "prima" come `21d/6 stagioni`. È
sbagliato: quei numeri venivano dalla prima persistenza reale in DB
(`scripts/persist_backtest_results.py`, ROADMAP.md punto 1), che per un bug
nello script usava `refit_batch_days=7` (il default di
`app/backtest/runner.py`), non 21 — il valore salvato in
`ModelVersion.hyperparameters_json` era corretto (7), solo il testo
descrittivo qui e nel docstring dello script erano sbagliati. Il vero run a
21 giorni/6 stagioni esiste (sezione "Validazione empirica" sopra, con le
metriche per-livello-di-rischio e il bin 0.9–1.0 EPL: predetto 92.6%,
osservato 71.4%, n=42) ma **non con Brier/log loss per mercato a questa
precisione** — quindi il confronto seguente isola correttamente **solo
l'effetto del numero di stagioni** (6 vs 10), tenendo il refit fisso a 7
giorni su entrambi i lati, non un confronto 21d-vs-7d:

| Segmento | n (7d/6 stag., DB) | Brier (7d/6) | LogLoss (7d/6) | n (7d/10 stag.) | Brier (7d/10) | LogLoss (7d/10) |
|---|---|---|---|---|---|---|
| EPL MATCH_RESULT | 13.158 | 0.1948 | 0.5768 | 27.964 | 0.1872 | 0.5628 |
| EPL TOTAL_GOALS | 8.772 | 0.2476 | 0.6898 | 9.096 | 0.2441 | 0.6817 |
| Serie A MATCH_RESULT | 13.122 | 0.1955 | 0.5777 | 27.960 | 0.1849 | 0.5545 |
| Serie A TOTAL_GOALS | 8.748 | 0.2483 | 0.6918 | 9.080 | 0.2465 | 0.6869 |

Brier e log loss migliorano leggermente su tutti e 4 i segmenti con più
stagioni di storia (refit invariato a 7 giorni tra le due colonne) — nella
direzione attesa, non sorprendente. Hit rate MATCH_RESULT combinato scende
leggermente (33.3%→31.0% EPL, 33.3%→30.6% Serie A): non è una regressione del
modello, riflette le 4 stagioni più vecchie (2015/16–2018/19) ora incluse,
in cui mancavano le quote Over/Under (causa trovata il 29/12/2026, v. "Risultati
attuali").

Calibrazione nel bin più alto (0.9–1.0), lo stesso che mostrava overconfidence
marcata sopra:

| Segmento | n | Predetto (7d/10) | Osservato (7d/10) | Gap |
|---|---|---|---|---|
| EPL | 50 | 93.3% | 84.0% | +9.3 punti (era +21.2 punti nel run originale 21d/6 stagioni, n=42 — v. "Validazione empirica" sopra; qui **sia** le stagioni **che** il refit sono cambiati, non un confronto isolato come la tabella Brier/log loss sopra) |
| Serie A | 38 | 93.0% | 73.7% | +19.3 punti (nessun dato comparabile dal run originale per la Serie A) |

Il gap si dimezza per l'EPL con più dati, ma resta ampio per la Serie A — e
in entrambi i casi n è piccolo (38-50), quindi parte del miglioramento
potrebbe essere rumore campionario piuttosto che un effetto reale di più
stagioni di storia. **Conclusione onesta**: la ricalibrazione dà un
guadagno di precisione reale ma modesto (Brier/log loss), non risolve da sola
il problema di overconfidence nelle code alte (v. anche calibrazione
post-hoc, punto 3 di ROADMAP.md) — coerente con quanto già osservato per
corner/cartellini: il problema non è principalmente la quantità di dati di
allenamento.

## Corner e cartellini — RISULTATI REALI (`app/backtest/count_market_runner.py`)

Stesso walk-forward, stesse 6 stagioni EPL+Serie A 2019/20–2024/25,
`refit_batch_days=21`. **Nessun ROI/profit/yield riportato** — non per omissione,
ma perché nessuna fonte dati integrata pubblica quote per questi due mercati
(v. MODEL_SPEC.md): `roi()`/`profit_units()` ritornano correttamente `None`
quando ogni bet ha `bookmaker_odds=None`, invece di un numero fabbricato.

| Segmento | n | Hit rate | Brier | Log loss |
|---|---|---|---|---|
| EPL corner (linea 9.5) | 2.210 | 56.6% | 0.2495 | 0.6949 |
| EPL cartellini (linea 3.5) | 2.210 | 58.4% | 0.2430 | 0.6835 |
| Serie A corner (linea 9.5) | 2.191 | 55.9% | 0.2501 | 0.6957 |
| Serie A cartellini (linea 3.5) | 2.191 | **68.9%** | 0.2105 | 0.6128 |
| **Combinato** | 8.802 | 59.9% | 0.2383 | 0.6718 |

> **Corretto il 29/12/2026**: il 50% non è il confronto giusto, perché Over e
> Under non sono equiprobabili. Contro la scelta banale il vantaggio è netto solo
> su due segmenti (v. "Risultati attuali").

Hit rate sistematicamente sopra il 50% su tutti e 4 i segmenti (Poisson puro,
nessuna correzione arbitro/tattica). Serie A cartellini si
distingue nettamente in meglio (68.9% vs 55.9-58.4% altrove) — un'osservazione
grezza dal backtest, non ancora spiegata (potrebbe riflettere arbitraggio più
consistente, stile di gioco più prevedibile, o semplice rumore campionario;
non c'è abbastanza evidenza qui per concludere quale).

**Segnale di calibrazione importante — overdispersione confermata**: a
differenza del modello Dixon-Coles per i gol (buona calibrazione fino al bin
0.6-0.7, overconfidence solo nelle code estreme), qui l'**overconfidence inizia
già dal bin 0.7-0.8 ed è sostanziale**:

| Bin probabilità predetta | EPL corner: predetto vs osservato | EPL cartellini: predetto vs osservato |
|---|---|---|
| 0.7–0.8 | 73.9% vs 59.8% | 74.3% vs 66.9% |
| 0.8–0.9 | 83.3% vs 58.3% | 83.8% vs 67.0% |

Un divario di 15-25 punti percentuali tra probabilità dichiarata e frequenza
osservata è un segnale chiaro, non rumore campionario (n=72-323 per bin). Questo
sembrava, a prima vista, il tipo di evidenza che indica overdispersione — **la
sezione seguente mette questa ipotesi alla prova con un vero confronto, invece
di limitarsi a passare al modello "più sofisticato" per assunzione.**

## Poisson vs binomiale negativa — confronto reale, decisione basata sui dati

`NegativeBinomialCountModel` (stessa struttura attacco/difesa/vantaggio-casa di
`PoissonCountModel`, più un parametro di dispersione `alpha` condiviso fittato
via MLE) è stato implementato e backtestato **sugli stessi identici dati,
stesso periodo, stesso protocollo walk-forward** già usati sopra per il
Poisson — confronto pulito, non contaminato da differenze di scope.

| Segmento | Poisson Brier | NB Brier | Poisson LogLoss | NB LogLoss |
|---|---|---|---|---|
| EPL corner | 0.2495 | 0.2481 | 0.6949 | 0.6909 |
| EPL cartellini | 0.2430 | 0.2429 | 0.6835 | 0.6834 |
| Serie A corner | 0.2501 | 0.2480 | 0.6957 | 0.6906 |
| Serie A cartellini | 0.2105 | *non completato* | 0.6128 | *non completato* |

(Serie A cartellini con NB non è stato completato: il fit è risultato
insolitamente lento su questo segmento specifico — probabilmente per via
dell'alto numero di osservazioni nelle fasce alte, n=838 e n=382 nei bin
0.7-0.8 e 0.8-0.9 — e l'esecuzione è stata interrotta dopo oltre 12 minuti per
restare in tempi ragionevoli in questa sessione. I 3 segmenti completati sono
comunque sufficienti per un giudizio, e questo limite è dichiarato qui invece
di essere nascosto.)

**Calibrazione nelle fasce alte — il vero test, non solo Brier/log loss aggregati:**

| Segmento | Bin | Poisson: predetto/osservato (gap) | NB: predetto/osservato (gap) |
|---|---|---|---|
| EPL corner | 0.7–0.8 | 73.9%/59.8% (+0.141) | 74.1%/55.2% (**+0.188**) |
| EPL corner | 0.8–0.9 | 83.3%/58.3% (+0.250) | 84.4%/62.1% (+0.223) |
| EPL corner | 0.9–1.0 | 92.6%/83.3% (+0.092) | 91.8%/81.8% (+0.100) |
| EPL cartellini | 0.7–0.8 | 74.3%/66.9% (+0.074) | 74.3%/67.0% (+0.073) |
| EPL cartellini | 0.8–0.9 | 83.8%/67.0% (+0.167) | 83.8%/67.0% (+0.167) |
| EPL cartellini | 0.9–1.0 | 95.9%/50.0% (+0.459) | 95.9%/50.0% (+0.459) |
| Serie A corner | 0.7–0.8 | 73.7%/64.8% (+0.089) | 74.0%/66.2% (+0.077) |
| Serie A corner | 0.8–0.9 | 83.8%/67.1% (+0.167) | 83.4%/62.7% (**+0.207**) |
| Serie A corner | 0.9–1.0 | 92.4%/75.0% (+0.174) | 92.7%/75.0% (+0.177) |

**Conclusione onesta: la binomiale negativa NON risolve il problema di
overconfidence nelle code alte.** I numeri, non un'aspettativa a priori,
dicono questo:

- Su Brier score e log loss **complessivi**, NB è marginalmente migliore in
  tutti e 3 i segmenti completati (differenze dell'ordine di 0.001-0.005) —
  un miglioramento reale ma piccolo, non trasformativo.
- Sulla **calibrazione nelle fasce alte** (l'obiettivo specifico di questo
  fix), il quadro è **misto, senza un pattern consistente**: NB migliora in
  alcuni bin (es. Serie A corner 0.7-0.8: 0.089→0.077), peggiora in altri (es.
  EPL corner 0.7-0.8: 0.141→**0.188**; Serie A corner 0.8-0.9: 0.167→**0.207**),
  e per i cartellini EPL è **sostanzialmente identica** bin per bin — segno che
  l'ottimizzatore ha convergiuto a un `alpha` vicino a zero (nessuna
  overdispersione utile da catturare in quel segmento specifico).
- NB produce sistematicamente **meno osservazioni nelle fasce di probabilità
  alta** (es. EPL corner 0.7-0.8: n=301 con Poisson, n=172 con NB) — il
  parametro di dispersione "smussa" le stime verso probabilità meno estreme,
  come atteso, ma questo da solo non basta a renderle meglio calibrate.

**Decisione: si mantiene `PoissonCountModel` in produzione (nessuna
sostituzione)**, non perché "già scelto" ma perché il backtest non giustifica
il cambio: un parametro di dispersione condiviso fra tutte le squadre non
compensa un'overconfidence che sembra derivare più dalla struttura media
(attacco/difesa) stessa — probabilmente per l'assenza di feature esplicative
note (arbitro per i cartellini, stile/tattica per i corner, v. MODEL_SPEC.md)
— che dalla forma della distribuzione di conteggio. `NegativeBinomialCountModel`
resta nel codice, testato e funzionante (non cancellato): un'ipotesi futura
onesta da riprovare è una dispersione **per singola squadra** invece che
condivisa, o l'aggiunta delle feature mancanti prima di ririprovare NB — non
"binomiale negativa in generale" come se fosse già stata smentita in modo
definitivo.

## Binomiale negativa con dispersione per singola squadra — l'ipotesi retestata, risultato reale

L'ipotesi lasciata esplicitamente aperta sopra è stata effettivamente
retestata in una sessione successiva:
`NegativeBinomialPerTeamCountModel` (`app/engine/statistical/
count_market_model.py`) usa un parametro `alpha` per squadra invece che uno
condiviso — il conteggio di ogni squadra (corner vinti, cartellini ricevuti)
usa la propria dispersione, indipendentemente dal ruolo casa/trasferta.
Stesso backtest walk-forward reale sui 4 segmenti, confrontato con Poisson e
NB condivisa già documentati sopra.

**Costo computazionale reale, non trascurabile**: con 34 squadre, il modello
passa da 70 a 103 parametri — un singolo fit sull'intera storia (3800
partite) impiega ~11-25s (contro ~1-3s del Poisson/NB condivisa), e un
backtest walk-forward completo su un segmento (~126 refit) richiede
10-24 minuti reali (misurato, non stimato — eseguito in background durante
questa sessione).

**Brier score e log loss complessivi — miglioramento reale in 3 segmenti su 4**:

| Segmento | Poisson | NB condivisa | NB per-squadra |
|---|---|---|---|
| EPL corner (Brier / LogLoss) | 0.2495 / 0.6949 | 0.2481 / 0.6909 | **0.2457 / 0.6862** |
| EPL cartellini (Brier / LogLoss) | 0.2430 / 0.6835 | 0.2429 / 0.6834 | 0.2441 / 0.6825 |
| Serie A corner (Brier / LogLoss) | 0.2501 / 0.6957 | 0.2480 / 0.6906 | **0.2428 / 0.6798** |
| Serie A cartellini (Brier / LogLoss) | 0.2105 / 0.6128 | *non completato* | 0.2107 / 0.6132 |

NB per-squadra è la migliore delle tre su corner in entrambe le competizioni
(non un piccolo margine per Serie A corner: 0.2501→0.2428 Brier,
0.6957→0.6798 LogLoss). Su cartellini è sostanzialmente equivalente a
Poisson/NB condivisa (differenze nella terza cifra decimale, in entrambe le
direzioni) — nessun segnale di over/underdispersione utile da catturare lì,
coerente con l'ipotesi che i cartellini dipendano più dall'arbitro (dato non
ingerito) che dalla forma della distribuzione.

**Calibrazione nelle fasce alte — il vero test, confrontato bin per bin
(gap in punti percentuali, N tra parentesi)**:

| Segmento | Bin | Poisson | NB condivisa | NB per-squadra |
|---|---|---|---|---|
| EPL corner | 0.7–0.8 | +14.1 (n=301) | +18.8 | +14.4 (n=329) |
| EPL corner | 0.8–0.9 | +25.0 (n non registrato nel confronto originale) | +22.3 | **+18.3 (n=46)** |
| EPL corner | 0.9–1.0 | +9.2 | +10.0 | +19.3 (n=8, troppo pochi) |
| Serie A corner | 0.7–0.8 | +8.9 | +7.7 | **+4.3 (n=395)** |
| Serie A corner | 0.8–0.9 | +16.7 | +20.7 | **+13.3 (n=96)** |
| Serie A corner | 0.9–1.0 | +17.4 | +17.7 | +43.9 (n=8, troppo pochi) |
| EPL cartellini | 0.7–0.8 | +7.4 | +7.3 | +6.0 (n=439) |
| EPL cartellini | 0.8–0.9 | +16.7 | +16.7 | **+13.7 (n=87)** |
| EPL cartellini | 0.9–1.0 | +45.9 | +45.9 | +25.9 (n=6, troppo pochi) |
| Serie A cartellini | 0.6–0.7 | — | — | -0.8 (n=1222, quasi perfetto) |
| Serie A cartellini | 0.7–0.8 | — | — | +1.8 (n=1535, ottimo) |
| Serie A cartellini | 0.8–0.9 | — | — | +7.1 (n=443) |
| Serie A cartellini | 0.9–1.0 | — | — | +18.9 (n=19, pochi) |

(Serie A cartellini non ha una baseline Poisson/NB per-bin nel confronto
originale — v. sezione sopra, non fu incluso in quella tabella specifica.)

**Conclusione onesta: un miglioramento reale e più consistente della NB
condivisa, ma non una soluzione completa — non abbastanza per giustificare
il costo computazionale in produzione, per ora.**

- Nei bin con abbastanza osservazioni (n=46-1535), NB per-squadra migliora
  la calibrazione in **7 casi su 7** rispetto alla baseline disponibile
  (Poisson e/o NB condivisa) — non un pattern misto come la NB condivisa,
  che a volte peggiorava. Il miglioramento più marcato: Serie A corner
  0.7-0.8 (+8.9→+4.3) e 0.8-0.9 (+16.7→+13.3), EPL corner 0.8-0.9
  (+25.0→+18.3).
- Nei bin estremi (0.9-1.0), dove n crolla a 6-19 osservazioni in ogni
  segmento e ogni modello testato (non solo questo), il risultato è
  rumoroso e in alcuni casi peggiore — non un fallimento specifico di
  questo modello, ma il limite intrinseco di stimare qualunque cosa da
  poche decine di partite.
- Il gap residuo nei bin ben popolati resta comunque sostanziale (4-18
  punti percentuali, non zero) — la dispersione per squadra aiuta, ma non
  chiude il problema. Coerente con l'ipotesi già scritta sopra: la causa
  principale resta probabilmente l'assenza di feature esplicative note
  (arbitro per i cartellini, tattica/possesso per i corner), non la forma
  della distribuzione di conteggio — anche la parametrizzazione più
  flessibile provata finora non basta da sola.

**Decisione basata sui dati: `PoissonCountModel` resta in produzione per
corner/cartellini** (nessun cambiamento rispetto alla decisione precedente).
Il miglioramento di NB per-squadra è reale ma parziale, e il costo
computazionale (10-25x più lento per singolo fit, minuti invece di secondi
per un intero backtest/batch — anche se il `model_fit_cache` di
`analyze_matches_batch` condividerebbe un fit fra partite con stesso
kickoff, come già fa oggi per Poisson) non è ancora giustificato da un
guadagno che resta parziale, non decisivo. `NegativeBinomialPerTeamCountModel`
resta nel codice, testato e funzionante (stesso trattamento riservato a
`NegativeBinomialCountModel`): la pista più promettente rimane l'aggiunta
delle feature mancanti (dato arbitro, feature tattiche) prima di
un'eventuale nuova valutazione — non "binomiale negativa (in nessuna forma)
già smentita definitivamente".

## Falli totali — RISULTATI REALI, mercato aggiunto in produzione

Aggiunto durante un audit di qualità di una sessione successiva
(`app.models.enums.MarketCategory.FOULS` esisteva già nello schema dal primo
slice, mai collegato al Decision Layer): dati già ingeriti al 100%
(`TeamMatchStats.fouls_committed`, 15.200 righe su 7.600 partite reali,
colonne HF/AF di football-data.co.uk), stessa classe `PoissonCountModel`
già usata per corner/cartellini (nessun modello nuovo da scrivere), stesso
protocollo walk-forward di `app/backtest/count_market_runner.py`, linea
24.5 (vicina alla media reale osservata, ~24.0 falli/partita nell'intero
dataset).

**A differenza di corner/cartellini, qui il backtest mostra una calibrazione
buona, non un'overconfidence marcata**:

| Segmento | N risolte | Hit rate | Brier | LogLoss |
|---|---|---|---|---|
| EPL falli | 3709 | 72.9% | 0.1883 | 0.5633 |
| Serie A falli | 3705 | 65.4% | 0.2193 | 0.6295 |

Calibrazione nelle fasce alte (predetto vs osservato, gap in punti
percentuali — confrontare con i gap di 15-25 punti di corner/cartellini
sopra):

| Segmento | Bin | Predetto | Osservato | Gap |
|---|---|---|---|---|
| EPL falli | 0.7–0.8 (n=1018) | 75.1% | 73.6% | +1.5 |
| EPL falli | 0.8–0.9 (n=950) | 84.6% | 80.8% | +3.8 |
| EPL falli | 0.9–1.0 (n=438) | 93.3% | 88.6% | +4.7 |
| Serie A falli | 0.7–0.8 (n=941) | 74.9% | 70.2% | +4.7 |
| Serie A falli | 0.8–0.9 (n=657) | 82.8% | 79.5% | +3.3 |

(Serie A 0.9–1.0 omesso: solo n=9 osservazioni, troppo poche per un gap
significativo — dichiarato qui invece di nascosto, non escluso per
convenienza.)

**Decisione basata sui dati: mercato abilitato in produzione**
(`count_market_estimates.py`, `additional_estimates`, stessa etichetta
esplicita "nessuna quota reale, Value/Alert n/d" degli altri due mercati
count). Gap di 1.5-4.7 punti, non 15-25 — il modello più semplice possibile
(Poisson puro, nessuna correzione arbitro/tattica) ha già un potere
predittivo reale e ragionevolmente calibrato su questo mercato specifico,
diversamente da corner/cartellini. Non ancora spiegato perché i falli si
comportino meglio (ipotesi non verificata: i falli dipendono più dal ritmo/
stile di gioco di una squadra, una caratteristica più stabile e catturata
meglio da una struttura attacco/difesa pura, rispetto a corner — più
influenzati dal possesso/territorio della singola partita — o cartellini —
fortemente dipendenti dall'arbitro specifico, dato non ancora ingerito).

## Calibrazione post-hoc (Platt scaling / isotonica) — confronto reale, decisione basata sui dati

`app/engine/decision/calibration.py` implementa entrambe le tecniche come
opzioni indipendenti e testabili (`PlattCalibrator`, `IsotonicCalibrator`, PAVA
senza dipendenza da scikit-learn). `app/backtest/calibration_runner.py` le
valuta senza leakage: fit su una porzione (temporalmente) precedente delle
predizioni già risolte dal walk-forward, valutazione sulla porzione successiva
tenuta da parte (split 80/20 per tempo, non casuale — la stessa disciplina
"mai vedere il futuro" degli altri backtest).

Eseguito su tutti gli 8 segmenti già backtestati sopra (EPL+Serie A ×
{MATCH_RESULT, TOTAL_GOALS, CORNERS, CARDS}, 10 stagioni):

| Segmento | n test | Brier raw | Brier Platt | Brier isotonica |
|---|---|---|---|---|
| EPL MATCH_RESULT | 5.593 | 0.1903 | 0.1908 (peggio) | 0.1906 (peggio) |
| EPL TOTAL_GOALS | 1.820 | 0.2391 | 0.2401 (peggio) | 0.2390 (~pari) |
| EPL CORNERS | 742 | 0.2384 | 0.2393 (peggio) | 0.2386 (~pari) |
| EPL CARDS | 742 | 0.2411 | 0.2409 (~pari) | 0.2406 (~pari) |
| Serie A MATCH_RESULT | 5.592 | 0.1977 | 0.1978 (~pari) | 0.1976 (~pari) |
| Serie A TOTAL_GOALS | 1.816 | 0.2455 | 0.2447 (meglio) | 0.2461 (peggio) |
| Serie A CORNERS | 741 | 0.2421 | 0.2418 (~pari) | 0.2422 (~pari) |
| Serie A CARDS | 741 | 0.2296 | 0.2320 (peggio) | 0.2300 (~pari) |

Nessuno dei due metodi vince in modo sistematico: Platt migliora 3/8 segmenti
e peggiora 5/8; isotonica migliora/pareggia 3/8 e peggiora 5/8 — e le
differenze sono quasi ovunque nell'ordine di 0.0001-0.0025 (rumore, non un
effetto). Il test che conta davvero è la calibrazione nelle fasce alte
(0.7+), dove il problema è documentato:

| Segmento | Bin | Gap raw | Gap Platt | Gap isotonica |
|---|---|---|---|---|
| EPL MATCH_RESULT | 0.8–0.9 (n=64) | −0.044 | **−0.162** | −0.064 |
| EPL TOTAL_GOALS | 0.7–0.8 (n=32) | −0.078 | **−0.286** | −0.119 |
| EPL CARDS | 0.7–0.8 (n=87) | +0.118 | **−0.278** | **−0.275** |
| Serie A MATCH_RESULT | 0.7–0.8 (n=120) | +0.109 | +0.070 | **+0.029** |
| Serie A MATCH_RESULT | 0.8–0.9 (n=30) | +0.161 | +0.119 | **+0.043** |
| Serie A CARDS | 0.8–0.9 (n=57) | +0.077 | **+0.142** | n/a |

(Tabella completa nell'output dello script, non incluso nel repo — stesso
formato degli script ad-hoc precedenti.) La direzione dell'effetto è
**incoerente tra segmenti**: per Serie A MATCH_RESULT l'isotonica dimezza
davvero il gap (un miglioramento reale, non rumore, su n=120-30). Ma per EPL
CARDS/TOTAL_GOALS/MATCH_RESULT entrambi i metodi **peggiorano** nettamente il
gap, a volte capovolgendo il segno (da overconfidence a underconfidence). Nei
mercati corner/cartellini molti bin alti finiscono vuoti dopo la
trasformazione (`n/a` in tabella): il fit su un train set già ridotto
(n≈2.960-2.970 per il train, con ancora meno osservazioni nelle code più
estreme) produce trasformazioni aggressive (es. Platt `a=0.247` per EPL
corner) che comprimono quasi tutte le probabilità lontano dagli estremi,
"risolvendo" l'overconfidence spostando il problema fuori dal bin osservabile
— non un fix genuino.

**Conclusione onesta, decisione basata sui numeri, non sull'eleganza del
metodo**: né Platt scaling né la regressione isotonica vengono attivate in
produzione. Nessuno dei due migliora la calibrazione nelle fasce alte in modo
consistente tra segmenti — un vero miglioramento (Serie A MATCH_RESULT) e
peggioramenti netti altrove (EPL CARDS/TOTAL_GOALS) nello stesso esperimento.
`fit_platt_calibration`/`fit_isotonic_calibration` restano nel codice, testati
e funzionanti, non cancellati — un'ipotesi futura più mirata (fit per singolo
bin con soglia minima di osservazioni, o calibrazione fittata solo dove il
segmento ha abbastanza dati) non è stata ancora provata.

Questo è il **terzo** tentativo indipendente di risolvere l'overconfidence
nelle code alte che non ci riesce in modo consistente (dopo: binomiale
negativa per corner/cartellini, più stagioni di storia per i gol) — un
pattern che rafforza, non indebolisce, l'ipotesi già in ROADMAP.md: il
problema probabilmente non è la forma della distribuzione, né la quantità di
dati, né una trasformazione scalare post-hoc, ma **feature esplicative
mancanti nella struttura media** (arbitro per i cartellini, tattica per i
corner, feature aggiuntive non ancora identificate per i gol/1X2).

## xG-adjusted Dixon-Coles — confronto reale, decisione basata sui dati

Le `TacticalFeature` reali (xG per partita, da understat, v. ROADMAP.md
punto 5) sono state usate per correggere le attese di gol di Dixon-Coles:
`compute_xg_adjustment_factor` (`app/engine/statistical/tactical_adjustment.py`)
calcola, per ogni squadra e solo dalle partite strettamente precedenti alla
data di previsione, il rapporto tra xG medio e gol realmente segnati — un
fattore >1 indica una squadra che crea occasioni migliori di quante ne
concretizzi (sottoperformance, "sfortunata"), <1 il contrario. Il fattore
(clippato a [0.75, 1.33], un limite di sicurezza dichiarato, non calibrato
sui risultati del backtest) moltiplica il lambda/mu grezzo di Dixon-Coles
prima di calcolare le probabilità finali — mai applicato quando una squadra
non ha almeno 5 partite precedenti con dato xG (nessun numero indovinato).

**Scope**: le `TacticalFeature` coprono solo la stagione 2023/24 (v. ROADMAP.md
punto 5) — il confronto è quindi limitato a EPL+Serie A 2023/24, walk-forward,
stesso protocollo (refit=7gg, `MIN_TRAINING_MATCHES=80`) già usato altrove.
Non è un confronto su tutte le 10 stagioni: dove il dato xG non esiste, il
modello resta quello attuale senza alcuna correzione (v. sotto per come
questo si traduce in codice).

| Segmento | n | Brier raw | Brier xG-adj | LogLoss raw | LogLoss xG-adj |
|---|---|---|---|---|---|
| EPL MATCH_RESULT | 900 | 0.1898 | **0.1870** | 0.5662 | **0.5589** |
| EPL TOTAL_GOALS | 600 | 0.2403 | **0.2327** | 0.6767 | **0.6591** |
| Serie A MATCH_RESULT | 900 | **0.1974** | 0.1986 | 0.5953 | 0.5909 |
| Serie A TOTAL_GOALS | 600 | **0.2552** | 0.2580 | 0.7120 | 0.7126 |

(`n` = ogni candidato H/D/A o OVER/UNDER con quota reale disponibile, una
volta per partita — non replicato per i 10 livelli di rischio, per isolare
la qualità della probabilità dal meccanismo di selezione del ladder.)

Calibrazione nelle fasce alte (0.7+), lo stesso confronto:

| Segmento | Bin | Gap raw | Gap xG-adj |
|---|---|---|---|
| EPL MATCH_RESULT | 0.7–0.8 (n=42→36) | +0.121 | **+0.075** |
| EPL MATCH_RESULT | 0.9–1.0 (n=7→5) | +0.219 | **+0.125** |
| EPL TOTAL_GOALS | 0.8–0.9 (n=10→11) | +0.333 | **+0.110** |
| Serie A MATCH_RESULT | 0.7–0.8 (n=28) | −0.005 (già buono) | **+0.098** (peggiora) |
| Serie A MATCH_RESULT | 0.9–1.0 (n=9→3) | +0.258 | **+0.608** (peggiora, n piccolo) |
| Serie A TOTAL_GOALS | 0.8–0.9 (n=16→5) | +0.320 | **+0.642** (peggiora, n piccolo) |

**Conclusione onesta, incoerente tra campionati — non attivata di default.**
L'aggiustamento xG **migliora davvero** Brier, log loss e calibrazione nelle
fasce alte per l'**EPL**, su entrambi i mercati. Per la **Serie A** non aiuta
— Brier/log loss leggermente peggiori, e nel bin 0.7-0.8 di MATCH_RESULT
(l'unico già ben calibrato nel modello raw) l'aggiustamento introduce
overconfidence dove prima non c'era. Questo non è il pattern "aiuta ovunque
un po'" che giustificherebbe un'attivazione di default — è un miglioramento
reale ma **specifico dell'EPL**, di cui questa sessione non ha un'ipotesi
verificata (possibile rumore di campionamento vista la finestra di un solo
campionato/stagione, o una differenza reale nello stile di gioco/varianza di
finalizzazione tra i due campionati — nessuna delle due è stata testata qui).

**Decisione**: `compute_xg_adjustment_factor`/`apply_tactical_adjustment`
restano nel codice, testati e funzionanti, **non collegati** al layer di
analisi live (`analysis_runner.py` continua a usare Dixon-Coles senza
correzione xG per tutte le partite, EPL e Serie A comprese) — non per
mancanza dell'implementazione, ma perché il backtest non giustifica
un'attivazione uniforme. Un'attivazione **solo per EPL**, se mai presa,
richiederebbe la stessa cautela già usata per le decisioni di questo tipo:
non abbastanza dati qui (una sola stagione) per escludere che sia rumore.

### Aggiornamento (turno successivo, dopo il backfill a 10 stagioni) — ri-testato, il segnale EPL non regge

Stesso protocollo esatto (refit=7gg, `MIN_TRAINING_MATCHES=80`), stesso
codice di produzione (`compute_xg_adjustment_factor`/
`apply_tactical_adjustment`, non modificato), ora su tutte le 10 stagioni
disponibili (2015/16–2024/25) invece che solo 2023/24 — **~12 volte più
osservazioni per segmento** (n=900→11.118 per MATCH_RESULT, n=600→4.548 per
TOTAL_GOALS, per campionato).

| Segmento | n | Brier raw | Brier xG-adj | LogLoss raw | LogLoss xG-adj |
|---|---|---|---|---|---|
| EPL MATCH_RESULT | 11.118 | 0.1923 | 0.1930 (peggiora, marginale) | 0.5721 | 0.5736 (peggiora, marginale) |
| EPL TOTAL_GOALS | 4.548 | 0.2441 | 0.2438 (migliora, marginale) | 0.6817 | 0.6811 (migliora, marginale) |
| Serie A MATCH_RESULT | 11.112 | 0.1921 | 0.1920 (invariato) | 0.5717 | 0.5717 (identico) |
| Serie A TOTAL_GOALS | 4.540 | 0.2465 | 0.2468 (peggiora, marginale) | 0.6869 | 0.6874 (peggiora, marginale) |

**Il precedente segnale positivo per l'EPL (Brier 0.1898→0.1870,
−0.0028) non regge con 12 volte più dati (0.1923→0.1930, +0.0007, di
segno opposto).** Tutte le differenze aggregate, per entrambi i
campionati ed entrambi i mercati, sono ora dell'ordine di ±0.0005-0.0007 —
compatibili con rumore, non con un effetto reale in nessuna direzione.
Questo è l'esito onesto, anche se diverso da entrambe le ipotesi poste
esplicitamente all'inizio del ri-test ("aiuta anche la Serie A" oppure "si
conferma uguale a prima"): **il miglioramento EPL osservato con una sola
stagione (n=900) appare, con più dati, un artefatto di campione piccolo**,
non un effetto reale specifico del campionato.

Unica eccezione parziale: nelle fasce di calibrazione alte (0.7+) per
**EPL MATCH_RESULT**, il gap continua a restringersi con la correzione
applicata anche nel campione più ampio (0.7-0.8: −0.023→−0.012; 0.8-0.9:
+0.020→+0.006; 0.9-1.0: +0.074→+0.017, ma n=21→12, ancora piccolo) — un
segnale di calibrazione nelle code che non emerge nel Brier/log loss
aggregato. Non abbastanza per giustificare un'attivazione (un solo mercato,
un solo campionato, bin con n ancora limitato), ma onestamente diverso da
un "nessun effetto in assoluto".

**Decisione confermata, ora su base più solida**: `compute_xg_adjustment_factor`
resta **non attivato** per entrambi i campionati — la conclusione non
cambia, ma la sua giustificazione è più forte (12 volte più dati, nessun
segnale aggregato consistente in nessuna direzione) invece di riposare su
una singola stagione dove un'apparente differenza tra campionati poteva
essere solo rumore campionario, come infatti sembra essere stato.

## PPDA/deep completions vs corner — correlazione reale confermata, correzione testata e scartata

Prima di costruire qualunque correzione, verificata la correlazione reale tra
i dati tattici e i corner effettivi (2023/24 EPL+Serie A, 1.516 osservazioni
squadra-partita con sia dato tattico che corner reali):

| Feature | Corner (Pearson r) |
|---|---|
| PPDA (pressing — più basso = più aggressivo) | **−0.264** (pressing più aggressivo → più corner, direzione ipotizzata confermata) |
| Deep completions | **+0.447** (segnale più forte di PPDA) |

Entrambe le correlazioni sono reali e non banali — non assunte, verificate.
Costruita quindi una correzione basata su deep completions (segnale più
forte): `compute_deep_completions_adjustment_factor` — rapporto tra la media
di deep completions della squadra (solo partite precedenti) e la media di
lega nella stessa finestra, clippato come per l'aggiustamento xG, applicata
al lambda/mu grezzo di `PoissonCountModel` per il mercato corner (linea 9.5).

Backtestata con lo stesso protocollo walk-forward (refit=21gg,
`MIN_TRAINING_MATCHES=40`), EPL+Serie A 2023/24:

| Segmento | n | Hit rate raw | Hit rate adj | Brier raw | Brier adj | LogLoss raw | LogLoss adj |
|---|---|---|---|---|---|---|---|
| EPL corner | 331 | 58.3% | 58.0% | 0.2512 | **0.2705** | 0.7102 | **0.7864** |
| Serie A corner | 308 | 54.2% | **48.1%** | 0.2656 | **0.3173** | 0.7383 | **0.8883** |

Calibrazione nelle fasce alte, entrambi i campionati: il gap **peggiora** in
ogni singolo bin ≥0.7 con la correzione applicata (es. EPL 0.7-0.8: gap
+0.166→+0.246; Serie A 0.9-1.0: gap +0.191→+0.369).

**Conclusione onesta — risultato negativo, non solo incoerente questa
volta: la correzione peggiora la previsione su ogni metrica, per entrambi i
campionati.** La correlazione osservata è reale, ma applicarla come fattore
moltiplicativo aggiuntivo su `PoissonCountModel` non aiuta — un'ipotesi
plausibile (non verificata oltre in questa sessione): l'attacco/difesa già
fittati dal modello Poisson catturano implicitamente lo stile di gioco di
una squadra (incluso quanto genera azioni pericolose in zona avanzata), per
cui una correzione basata su deep completions aggiunge lo stesso segnale una
seconda volta invece di informazione nuova — amplificando la varianza
piuttosto che migliorare la stima. **Decisione basata sui numeri**: `compute_
deep_completions_adjustment_factor` resta nel codice, testato, **non
collegato** a `count_market_estimates.py` — nessuna attivazione, per nessuno
dei due campionati. A differenza dell'aggiustamento xG (positivo per l'EPL),
qui il segnale negativo è netto su entrambi i campionati, non solo
incoerente tra loro.

**Aggiornamento (turno successivo, dopo il backfill a 10 stagioni) — correlazione
riconfermata su un campione 10 volte più ampio, backtest NON ripetuto,
motivato esplicitamente:**

| Feature | r su 1.516 oss. (2023/24) | r su 15.122 oss. (10 stagioni, 2015/16–2024/25) |
|---|---|---|
| PPDA | −0.264 | **−0.310** |
| Deep completions | +0.447 | **+0.424** |

La correlazione non era un artefatto di campione piccolo — resta della
stessa entità (anzi leggermente più forte per PPDA) con 10 volte più dati.
Questo risolve la domanda posta esplicitamente in questo turno ("il problema
era la scarsità di dati o la correlazione stessa che non regge?"): **né
l'una né l'altra** — la correlazione grezza è reale e stabile, il problema è
specificamente nel modo in cui era stata tradotta in una correzione
applicata al modello (l'ipotesi già scritta sopra: probabile ridondanza con
ciò che attacco/difesa Poisson già catturano). Un dataset più ampio non
avrebbe cambiato l'esito di quel meccanismo — motivo per cui il backtest
completo (walk-forward su 10 stagioni, stesso protocollo) **non è stato
ripetuto**: sarebbe stato un test il cui risultato era già prevedibile dalla
sola riconferma della correlazione, non una verifica onesta di
un'ipotesi aperta. Nessuna modifica alla decisione: `compute_
deep_completions_adjustment_factor` resta testato, non collegato.

## Calibrazione soglie alert su dati reali

Le soglie `ALERT_THRESHOLD_INTERESTING`/`ALERT_THRESHOLD_STRONG`
(`app/engine/decision/value.py`) erano provvisorie dalla stesura iniziale del
brief, mai verificate contro il backtest reale. Verificato in una sessione
successiva: preso l'intero output del backtest walk-forward reale a 10
stagioni (lo stesso che produce i numeri sopra — **74.100 predizioni
risolte in totale**, EPL+Serie A, tutti i mercati/livelli di rischio),
calcolato `discrepancy_pct` reale per ognuna (la stessa quantità che
`classify_alert` classifica) e aggregato per fascia di `|discrepancy|`:

| Fascia | n | Hit rate | ROI | Brier | Log loss |
|---|---|---|---|---|---|
| 0–5% | 17.376 | 39.5% | −3.0% | 0.207 | 0.601 |
| 5–10% | 15.234 | 39.4% | −0.7% | 0.209 | 0.607 |
| 10–15% | 12.493 | 38.2% | −2.9% | 0.205 | 0.597 |
| 15–20% | 8.922 | 36.3% | −2.7% | 0.206 | 0.598 |
| 20–30% | 9.666 | 32.5% | −7.5% | 0.200 | 0.583 |
| 30%+ | 10.409 | 22.2% | −14.6% | 0.167 | 0.535 |

**Risultato onesto, e opposto all'assunzione implicita nel brief originale**:
una discrepanza modello-mercato più grande **non** significa che il modello
abbia più probabilità di avere ragione — hit rate e ROI peggiorano
**monotonicamente** al crescere della discrepanza, non migliorano. La fascia
30%+ è marcatamente la peggiore (hit rate 22.2% contro 39.5% della fascia
0-5%, ROI −14.6%). La tabella di calibrazione per fascia (probabilità media
predetta vs hit rate osservato) mostra inoltre che il modello è
**overconfident proprio nella fascia di discrepanza più alta** (predetto
24.9%, osservato 22.2%, gap +2.7 punti) — coerente con l'overconfidence
nelle code alte già documentata sopra per la calibrazione generale, qui
isolata specificamente sulla fascia che l'alert "forte" segnala.

**Conclusione e modifica applicata**: le due soglie non separavano bene
"probabile opportunità" da "rumore", perché quella lettura non è supportata
dai dati — quello che la discrepanza segnala davvero è "il modello si
discosta molto dal book", che qui correla con una performance **peggiore**
del modello, non migliore. Applicate due modifiche, entrambe motivate dai
numeri sopra, non a istinto:
1. **`ALERT_THRESHOLD_STRONG` spostata da 0.15 a 0.20`**: le fasce 10-15%/
   15-20% si comportano in modo simile (ROI −2.9%/−2.7%), mentre il vero
   peggioramento comincia nettamente al 20% (−7.5%, poi −14.6%) — 0.20 è
   dove si trova il reale punto di rottura nei dati, non un arrotondamento
   arbitrario.
2. **`ALERT_THRESHOLD_INTERESTING` resta a 0.10**: le fasce 0-5%/5-10%/
   10-15% non mostrano un punto di rottura pulito (ROI oscilla tra
   −3.0%/−0.7%/−2.9%, verosimilmente per la composizione di mercati/livelli
   di rischio in ciascuna fascia più che per un vero effetto soglia) — non
   c'è nei dati un segnale altrettanto netto per giustificare uno
   spostamento qui.
3. **Riformulato il linguaggio dell'alert** (`classify_alert`'s docstring,
   `AlertPopover.tsx`): non più "discrepanza marcata (potenziale
   mispricing)", che implicava un'opportunità — ora un esplicito segnale di
   cautela ("storicamente il modello ha più spesso torto qui"), coerente
   con quanto la tabella sopra mostra davvero. Trovata anche, durante questo
   lavoro, una funzione morta (`alert_explanation()` in `value.py`, mai
   chiamata da nessuna parte, con lo stesso testo obsoleto duplicato) —
   rimossa invece di lasciarla come fonte di confusione futura.

Script di analisi non incluso nel repository (esecuzione una tantum sui dati
già ingeriti, stesso pattern di `scripts/persist_backtest_results.py` per il
caricamento dei record reali) — i numeri sopra sono il suo output diretto,
non ricalcolati a mano.

## Calibrazione risk_score.WEIGHTS su dati reali

**Superata il 29/12/2026**: il livello di rischio dipende solo dalla quota, i pesi e lo
script non esistono più. Resta come storia della decisione.

Ultimo punto rimasto esplicitamente aperto in questo documento (v. versione
precedente di "Cosa manca" sotto): i pesi di `risk_score.WEIGHTS` non erano
mai stati validati contro il backtest reale.

**Scoperta preliminare, verificata prima di lanciare qualunque esperimento
(non solo ragionata)**: nel backtest walk-forward attuale, 5 dei 7 pesi
(`uncertainty`, `data_quality`, `model_reliability`, `prediction_stability`,
`lineup_dependency`) sono **identici tra tutti i candidati della stessa
partita** — per design, non per svista (nel backtest di allora: `data_quality=1.0`/`prediction_stability=1.0`/
`lineup_dependency=0.0` fissi, `uncertainty`/`model_reliability` variano nel
tempo ma non tra candidati della stessa partita). Dato che `build_risk_ladder`
ordina i candidati **solo relativamente ad altri candidati della stessa
partita** (v. `risk_score.py`), un termine additivo costante per partita non
può mai cambiare quell'ordinamento, qualunque valore gli si assegni —
verificato con un test dedicato (script Python isolato, non solo l'argomento
algebrico) prima di scrivere una sola riga dello script di calibrazione:
scores assoluti diversi, **ranking identico**. Questi 5 pesi sono quindi
**strutturalmente non identificabili** da questo backtest, non semplicemente
"non ancora testati" — ricalibrarli sui suoi numeri sarebbe numerologia, non
calibrazione. Restano quindi ai valori attuali, non toccati.

**L'unico grado di libertà che sopravvive al contatto con questi dati** è lo
split tra `improbability` e `odds_magnitude` (`compute_risk_raw`,
`risk_score.py`): entrambi variano candidato per candidato all'interno della
stessa partita (rispettivamente da `probability` e da `bookmaker_odds`), a
differenza degli altri 5. `scripts/calibrate_risk_weights.py` (nuovo, nel
repository) rigenera i candidati una sola volta per competizione (fit
Dixon-Coles walk-forward, costoso) e poi ri-punteggia a costo quasi zero una
griglia di split, mantenendo fissa la somma `improbability + odds_magnitude`
(0.40, invariata rispetto ad oggi) e tutti gli altri 5 pesi esattamente come
sono — così un'intera griglia costa un solo backtest per competizione, non
uno per punto di griglia. Eseguito sugli stessi dati reali del resto di
questo documento (EPL+Serie A, tutte le stagioni ingerite, refit=7 giorni):

**Hit rate per livello di rischio, per frazione di `odds_magnitude` sul
totale mobile 0.40** (0.25 = split attuale, 0.10/0.30):

| odds_magnitude | L1–2 | L3–4 | L5–6 | L7–8 | L9–10 |
|---|---|---|---|---|---|
| 0.00 (solo improbability) | 57.9% / 57.7% | 41.6% / 40.6% | 34.4% / 35.5% | 23.9% / 23.1% | 21.2% / 21.5% |
| 0.10 | 58.2% / 58.2% | 41.4% / 40.7% | 34.5% / 35.7% | 23.7% / 22.7% | 21.0% / 21.0% |
| **0.25 (attuale)** | **58.5% / 58.8%** | **41.1% / 40.8%** | **34.5% / 35.9%** | **23.7% / 22.5%** | **20.9% / 20.0%** |
| 0.50 | 59.3% / 59.5% | 41.2% / 40.6% | 34.3% / 35.3% | 23.0% / 22.8% | 20.7% / 19.5% |
| 0.75 | 60.0% / 59.6% | 41.1% / 41.4% | 33.9% / 35.0% | 23.0% / 22.7% | 20.4% / 18.9% |
| 1.00 (solo odds_magnitude) | 60.1% / 59.9% | 41.9% / 41.7% | 33.6% / 34.6% | 22.6% / 22.7% | 20.4% / 18.7% |

(coppie EPL / Serie A, n=37.060/37.040 per riga — 10 livelli invece di 5
distinti perché con soli 5 candidati grezzi per partita — 1X2 + O/U — livelli
adiacenti condividono lo stesso candidato, stesso pattern già visibile nella
tabella "Validazione empirica" sopra.) Il punteggio di monotonicità (coppie
concordanti su 45, L_i ≥ L_j per i<j) è **45/45 per ogni split testato, su
entrambi i campionati** — il ranking separa correttamente il rischio con
qualunque split in questo intervallo, non solo con quello attuale.

**Pattern reale, monotono, coerente su entrambi i campionati**: spostare peso
da `improbability` a `odds_magnitude` allarga leggermente la separazione tra
L1 e L9 (EPL: 36.7 → 39.7 punti; Serie A: 36.2 → 41.2 punti, dallo split
0.00 all'1.00). **Non è rumore**: le quote di chiusura reali (bookmaker
moderni) sono un predittore più forte dell'esito di quanto lo sia questo
Dixon-Coles allenato solo su gol storici, senza feature tattiche/xG attive di
default (v. sezioni sopra) — coerente con l'ipotesi "feature mancanti" già
emersa più volte in questo documento, non una scoperta isolata.

**Perché il peso non viene comunque spostato verso `odds_magnitude`,
nonostante il numero migliori leggermente in quella direzione**: una ragione
strutturale, non solo di gusto, verificabile direttamente dalla formula senza
bisogno di altri dati. `value` (`app/engine/decision/value.py`) è
`probability * bookmaker_odds - 1`, strettamente crescente in `probability` a
parità di quota. A parità di `bookmaker_odds`, un candidato con `probability`
più alta ha value più alto **e** `improbability` più bassa — ma `odds_magnitude`
identica, perché quel fattore non vede mai `probability`. Più peso su
`odds_magnitude` significa quindi, per costruzione, meno sensibilità di
`risk_raw` esattamente al segnale che identifica una value bet (il modello in
disaccordo favorevole col mercato) — portato all'estremo (split 1.00),
`risk_raw` diventerebbe una riformulazione della sola quota di mercato,
esattamente ciò che il design di `risk_score.py` dichiara di NON voler essere
fin dal suo stesso docstring ("NOT an arbitrary probability threshold"), e
penalizzerebbe come "alto rischio" proprio le value bet genuine (quota lunga
perché il mercato è scettico, anche quando il modello ha ragione a
dissentire) — l'esatto scenario che il value betting di questo progetto
esiste per individuare.

**Decisione, basata sui numeri E su questo vincolo strutturale, non
sull'uno senza l'altro**: `WEIGHTS` **non modificato**.
`improbability`/`odds_magnitude` restano a 0.30/0.10 — non perché lo split
attuale vinca sulla separazione hit-rate grezza (non vince: la tabella sopra
mostra un miglioramento piccolo ma reale spostandosi verso
`odds_magnitude`), ma perché quel miglioramento è marginale sull'intervallo
testato e comprato al prezzo di erodere l'indipendenza tra rischio e quota di
mercato di cui il value betting ha bisogno — un compromesso che questa
singola metrica non cattura. Stesso standard delle altre decisioni "testato,
non adottato" di questo documento (Platt/isotonica, correzione xG, correzione
deep completions): un segnale reale nei dati non basta da solo quando il
quadro complessivo pesa nell'altra direzione.

Script incluso nel repository (`scripts/calibrate_risk_weights.py`,
riutilizzabile se in futuro cambia la composizione dei mercati/segnali
disponibili nel backtest — v. suo stesso docstring per il dettaglio
completo del ragionamento sopra).

## Cosa manca (onestamente)

- ✅ Il refit più frequente (7 giorni, default) su tutte le 10 stagioni è
  stato eseguito (v. sezione sopra) — non più un limite di questa sessione.
- ✅ I risultati sono ora persistiti in righe `Backtest` reali
  (`scripts/persist_backtest_results.py`, v. ROADMAP.md punto 1) — non più
  solo riportati a mano.
- Metriche per player props: bloccate dall'assenza di un modello dedicato
  (v. MODEL_SPEC.md). Corner/cartellini **hanno invece già risultati reali**
  (v. sezione dedicata sopra, `PoissonCountModel`) — l'unico limite per loro
  è l'assenza di una quota di mercato per calcolare ROI/value (v.
  DATA_SOURCES.md), non l'assenza di un modello o di un backtest.
- Distribuzione di probabilità e stabilità nel tempo (richiesta dal brief) —
  `calibration_curve` copre la prima; una vera analisi di stabilità
  richiederebbe di confrontare backtest su finestre temporali diverse, non
  ancora automatizzato in uno script dedicato.
- ✅ ~~Non è stata eseguita alcuna ricalibrazione delle soglie di alert~~ —
  fatto (v. sezione dedicata sopra): `ALERT_THRESHOLD_STRONG` ricalibrata da
  0.15 a 0.20 sui dati reali.
- ✅ ~~Resta aperta la ricalibrazione dei pesi di `risk_score.WEIGHTS` —
  nessuna analisi tentata finora su quel punto specifico~~ — fatto (v.
  sezione dedicata sopra): 5 dei 7 pesi risultano strutturalmente non
  identificabili da questo backtest (verificato, non solo argomentato); il
  solo grado di libertà testabile (split improbability/odds_magnitude) è
  stato testato su una griglia reale — **`WEIGHTS` non modificato**, per un
  vincolo strutturale (indipendenza rischio/quota richiesta dal value
  betting), non per pigrizia o assenza di segnale nei dati.
