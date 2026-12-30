# Usare Porvabet sul tuo PC (Windows)

Un solo file da ricordare: **`Porvabet.cmd`**. Doppio clic, e fa tutto lui.

## Se lo usi già

La prima volta dopo questo aggiornamento bisogna scaricare a mano la versione
nuova (poi lo farà da solo):

1. Chiudi le finestre di Porvabet, se sono aperte.
2. Apri la cartella di Porvabet, tasto destro in uno spazio vuoto → **"Apri nel
   terminale"**, incolla queste due righe e premi Invio:
   ```powershell
   git checkout -- frontend/package-lock.json
   git pull
   ```
3. Fai doppio clic su **`Porvabet.cmd`**.

Le tue chiavi e il database restano come sono.

## Ogni volta

**Doppio clic su `Porvabet.cmd`.** Nell'ordine:

1. scarica la versione nuova del programma da GitHub;
2. aggiorna le librerie, se sono cambiate, e le tabelle del database;
3. scarica risultati, prossime partite e quote (circa un minuto);
4. apre due finestre, "motore" e "sito", e poi il browser.

Nel sito premi **AGGIORNA ANALISI** per ricalcolare con i dati nuovi. In alto
vedi quando sono stati aggiornati risultati e quote: se sono vecchi il riquadro
diventa arancione e dice cosa fare.

### Il livello di rischio

Da 1 a 10, dipende solo dalla quota: accanto al cursore c'è la fascia, per esempio
"quota da 1,70 a 2,00". Per ogni partita vedi una selezione con una quota in quella
fascia e, sotto, due alternative ("oppure…") di tipo diverso quando esistono. Se non c'è
nulla leggi "nessuna selezione in questa fascia".

Con i pulsanti in alto scegli il **tipo di mercato**: Tutti, Risultato, Gol, Corner,
Cartellini, Falli, Tiri. Selezione, alternative e schedina vengono solo da lì.

Quando manca una quota vera, la selezione è quella che distingue di più la partita dalle
altre: se di solito un esito capita il 45% delle volte e qui il 70%, viene prima. Non
vuol dire che convenga: vuol dire che qui è più probabile del solito.

**Perché** è stata scelta è scritto sotto la selezione: "una quota vera paga più della quota
giusta", "esito insolito, vantaggio da verificare", oppure "esito nella norma,
vantaggio da verificare" quando nella fascia non c'era di meglio.

La quota usata è la migliore tra quelle che hai inserito, altrimenti la media dei bookmaker,
altrimenti una "stimata" (di doppia chance, goal/no goal, corner, cartellini, falli, tiri e
delle altre linee nessuno pubblica la media).

Vuoi cambiare le fasce? Sono in un solo punto: `risk_band_starts` in
`backend/app/config.py`. Poi riavvia e premi AGGIORNA ANALISI.

### I numeri accanto a ogni proposta

> Probabilità 80,7% · Quota giusta 1,24 · Quota tipica 1,21 (stimata)

- **Probabilità**: quante volte su 100 ci aspettiamo che esca.
- **Quota giusta**: quella che paga esattamente quanto vale la probabilità.
- **Quota tipica**: quanto pagano di solito i bookmaker, **non** la quota di un sito preciso.
  "(media bookmaker)" viene da quote vere, "(stimata)" è un nostro calcolo. Quando scrivi
  almeno una quota, al suo posto leggi la migliore, per esempio "Sisal 1,21".

Quando scrivi almeno una quota compare il **vantaggio**, cioè quanto paga più del giusto la
migliore (probabilità × quota − 1). La probabilità è quella **del mercato**, non del nostro
modello:

1. se almeno **altri 2 bookmaker** hanno tutti gli esiti della stessa linea (per esempio under
   **e** over 11,5), conta la media delle loro quote, senza il margine. Sotto leggi "Per altri 2
   bookmaker: probabilità 66,1% · quota giusta 1,51";
2. altrimenti conta la media dei bookmaker, che esiste solo per 1X2 e over/under 2,5;
3. altrimenti resta solo il modello, e il verde non compare mai.

- 🟢 **Vantaggio +5%**: sopra zero, confermato dal mercato.
- 🟡 **Quasi giusta**: fino al 3% sotto zero.
- ⚪ **Nessun vantaggio**: oltre.
- ⚪ **Solo secondo il modello, da confrontare con altri siti**: il vantaggio lo vede solo il
  modello. Non è una conferma. Inserisci la stessa linea, con tutti gli esiti, da altri 2 siti.
- **Controlla la quota**: sopra +15%. Di solito è un errore di battitura o una quota vecchia.

**"Non verificato"**, accanto a giallo e grigio: anche qui c'è solo il modello.

**"Il modello è lontano dal mercato: 75,0% contro 65,7%"**: le due probabilità distano più di 5
punti. Di solito sbaglia il modello, e "Crea la schedina migliore" non usa quella selezione. Per
questo avviso basta un solo altro bookmaker con tutti gli esiti.

Che cosa aspettarsi: nelle quote Bet365 del passato su 1X2 e over/under 2,5 le verdi erano
circa 3 su **mille**, le gialle 17 su 100, le grigie 83. Una giornata senza verdi è normale. Il
vantaggio vale solo se la probabilità del mercato è giusta: verde non vuol dire guadagno sicuro.

Il **?** in alto riassume tutto. La soglia del 3% è `yellow_max_loss` in
`backend/app/config.py`: poi riavvia, non serve AGGIORNA ANALISI.

### Quali bookmaker

In alto a destra apri **Impostazioni**. All'inizio trovi ePlay24, Sisal, Betsson e bet365,
tutti accesi. Spegni quelli che non usi e aggiungi quelli che vuoi.

- Le quote salvate prima di questa versione sono di ePlay24.
- Se spegni un bookmaker il suo riquadro sparisce, ma le quote restano salvate: riaccendilo e
  le ritrovi. Si elimina solo un nome senza quote, per esempio scritto male.
- Porvabet non legge i siti: le quote le scrivi o le importi tu.

### Le quote dei bookmaker

Ogni partita mostra fino a **3 proposte**, una sotto l'altra: la principale (con il "Perché") e
le alternative. Ognuna ha un riquadro per ogni bookmaker acceso, tutti facoltativi.

1. Scrivi la quota che vedi sul sito (`2,10` o `2.10`). Con due o più quote la più alta è in
   verde, **"la migliore"**, e il vantaggio si calcola su quella. Quel verde dice solo chi paga di
   più, non che la quota conviene. Se il sito non ha quella
   selezione scrivi **no**: comparirà "non c'è".
2. Premi **Invio**: la quota si salva, con data e ora, e passi alla selezione dopo **sullo
   stesso sito**. Così apri un sito alla volta e scorri tutte le partite; in fondo si riparte
   dall'alto con il sito dopo. Con **Tab** passi invece al sito accanto. Un riquadro vuoto si
   salta. Se la quota è scritta male il cursore resta lì. Si salva anche se esci dal campo con
   il mouse.
3. **"La migliore delle 3"** segna quella con il vantaggio più alto, tra quelle con la quota
   inserita. Una quota da controllare (oltre +15%) non conta: né qui, né come "la migliore" se
   ce n'è un'altra.
4. **"Fuori fascia"**: la quota migliore non appartiene al livello di rischio scelto
   (al livello 5, per esempio, 2,10). La selezione resta lì; passa al livello giusto
   solo quando premi AGGIORNA ANALISI.
5. Ogni quota resta legata alla sua selezione: se cambi rischio o filtro e poi torni indietro,
   la ritrovi. Per correggerla riscrivila: conta sempre l'ultima. Per toglierla svuota il
   campo. Dopo il calcio d'inizio non si può più inserire nulla.
6. Nella pagina della partita (clic sul nome) c'è **Tutti i mercati**, divisi per tipo:
   apri un riquadro per vedere ogni linea e inserire la quota. "Poco affidabile" segna le
   linee che in passato hanno sbagliato: il sito non le propone mai da solo.

**Attenzione a come si conta.** Il regolamento del bookmaker può essere diverso dai dati del
sito, e cambiare da un bookmaker all'altro: rosso e doppio giallo, cartellini in panchina, pali e
tiri ribattuti, corner non battuti. La nota "Come si conta" è in cima a ogni riquadro; i dettagli in `DATA_SOURCES.md`.

**Tante quote insieme?** In alto a destra apri **Inserimento veloce quote**: trovi in elenco
tutte le selezioni del giorno, alternative comprese, con lo stesso uso di **Invio**. Giorno, livello
di rischio e tipo di mercato si cambiano in alto; gli ultimi due sono gli stessi della tabella.

### Importa quote

Per portare dentro centinaia di quote in una volta. In alto a destra apri **Importa quote**:

1. Incolla il testo e premi **Controlla le quote**, oppure carica il file.
2. Leggi l'anteprima: quante righe sono riconosciute, quali sono scartate e perché. Fin qui non
   è cambiato nulla. Se un nome è scritto male, correggilo nel testo e ricontrolla. Un bookmaker
   che non hai ancora si aggiunge con il suo pulsante.
3. Premi **Salva**: alla fine leggi il riepilogo. L'analisi delle partite si aggiorna da sola.

Il testo ha una quota per riga, con il punto e virgola in mezzo e i titoli nella prima riga:

```
data;ora;campionato;casa;ospite;mercato;linea;esito;bookmaker;quota;letta_il
30/12/2026;20:30;Premier League;Coventry;Brentford;1X2;;1;Sisal;4.50;30/12/2026 15:35
30/12/2026;20:30;Premier League;Coventry;Brentford;GOL_TOTALI;2.5;OVER;Sisal;1.60;30/12/2026 15:35
```

- **Mercati**: `1X2`, `DOPPIA_CHANCE`, `GOAL_NOGOAL`, `CORNER_1X2`; con la linea `GOL_TOTALI`,
  `CORNER_TOTALI`, `CARTELLINI_TOTALI`, `FALLI_TOTALI`, `TIRI_TOTALI`, `TIRI_IN_PORTA_TOTALI`, e
  gli stessi con `_CASA` o `_OSPITE` per una squadra sola (`CORNER_CASA`).
- **Esiti**: `1` `X` `2`, `1X` `12` `X2`, `OVER` `UNDER`, `SI` `NO`.
- **Squadre**: i nomi più comuni sono riconosciuti (Nottingham, Man Utd, Inter Milan). Uno
  sconosciuto non viene mai indovinato: la riga è scartata, con il nome più simile.
- **Partite**: se in Porvabet manca, la crea il file. Se l'orario è diverso resta quello di
  Porvabet, e l'anteprima lo segnala.
- **Storico**: ogni quota resta salvata con la sua ora di lettura. Vale quella letta per ultima,
  anche se importi i file in disordine; lo stesso file due volte non crea doppioni. Le quote
  lette dopo il calcio d'inizio sono scartate.
- Le quote importate riempiono i riquadri accanto alle proposte e valgono come quelle scritte a
  mano: quota migliore, schedina su ogni bookmaker e "Crea la schedina migliore" le usano.
- I mercati che Porvabet non calcola, come `CORNER_1X2`, sono in fondo alla pagina della partita,
  sotto **Altre quote importate**: vedi chi paga di più, non se conviene.
- Nel registro le quote importate non contano come giocate: sono centinaia, e non le hai scelte.

### Errori di quota

In alto a destra apri **Errori di quota**: le quote delle prossime partite che pagano troppo
rispetto agli altri bookmaker. Servono almeno **3 bookmaker** sulla stessa linea.

Il **prezzo equo** è la media degli altri bookmaker, senza il loro margine e senza la quota che si
sta giudicando. Il margine si può togliere in due modi e nessuno sa quale sia quello giusto, perciò
il vantaggio è un intervallo, per esempio "da -0,1% a +4,5%".

- **Possibile errore**: sopra +5% con entrambi i metodi.
- **Interessante**: sopra zero con entrambi.
- **Fuori dal gruppo**: almeno l'8% sopra la media degli altri. Da sola non vuol dire che
  conviene: guarda l'intervallo.

Accanto trovi se il nostro modello è d'accordo e quanto è vecchia la quota: oltre 60 minuti è **da
ricontrollare**. I pulsanti:

- **In schedina**: la aggiunge alla schedina. È spento dove manca una nostra probabilità.
- **Confermata**: l'hai rivista adesso sul sito, allo stesso prezzo. L'ora di lettura si aggiorna.
- **Non c'è più**: la quota è cambiata o sparita. Porvabet non la usa più, da nessuna parte.
- **Copia elenco**: copia tutto come testo.

Due casi da sapere:

- Con soli 3 bookmaker una quota sbagliata sposta anche il prezzo equo degli altri due. Se vedi
  segnalati insieme un esito e il suo contrario, il primo da ricontrollare è quello più lontano
  dagli altri.
- "Vantaggio non calcolabile": per togliere il margine servono tutti gli esiti della linea, in
  almeno due degli altri bookmaker.

### Da quale bookmaker partire

Prima che tu cerchi una quota, accanto alla proposta leggi per esempio:

> Parti da **Sisal**: di solito qui paga circa 1,12 (Betsson 1,10 · ePlay24 1,04).

Sono stime, fatte solo con le quote che hai scritto o importato tu. Spariscono appena inserisci una quota; se
scrivi **no** su Sisal, il consiglio passa al bookmaker dopo.

In alto a destra apri **Confronto bookmaker**: una riga per tipo di mercato (risultato, gol,
corner totali, corner di squadra, cartellini, falli, tiri), quanto paga di solito ognuno a parità
di quota giusta e **chi paga meglio**.

- Sotto le **10 quote** leggi "pochi dati". Per dire chi paga meglio servono due bookmaker con
  almeno 10 quote.
- Se i dati bastano solo mettendo insieme tutti i mercati, il consiglio diventa "in generale paga
  di più". Se non bastano nemmeno così, sopra la tabella leggi "Ancora pochi dati".
- Il confronto è più giusto se scrivi le quote delle **stesse selezioni** su tutti i bookmaker.
- Le quote da controllare (oltre +15%) non contano.

### La schedina

A destra della tabella, una selezione per partita. Se la finestra è stretta l'elenco va sotto
la tabella e il riquadro grande resta fisso in basso.

**Una schedina si gioca su un solo sito.** Porvabet la calcola quindi su ogni bookmaker acceso,
con le sue quote e basta, e usa il migliore: "Sisal: incassi 12,88 € · ePlay24: incassi 10,92 €".

- L'elenco è in **"La stessa schedina su ogni bookmaker"**, con incasso e vantaggio di ognuno.
- Se a un sito manca qualcosa leggi "manca la quota di…" oppure "non ha la selezione di…" (dove
  hai scritto **no**). Quel sito resta fuori dal confronto: niente stime.
- Un sito con una quota da controllare non è mai "il migliore", se ce n'è un altro.
- Per questo la schedina può usare una quota che non è la migliore di quella partita: conta il
  totale sullo stesso sito.

**Il riquadro grande**, sempre visibile. In cima c'è il sito usato:

- **Giochi 10 € → incassi X € se esce**: importo × quota totale. L'importo si cambia lì.
- **Probabilità Y% (circa 1 volta su N)**: quella di tutta la schedina.
- **Vantaggio +Z%** se il conto su tutta la schedina (probabilità × quota totale − 1) è sopra
  zero, altrimenti **Nessun vantaggio**. È verde solo se il mercato conferma tutte le selezioni;
  altrimenti leggi "solo secondo il modello, da confrontare con altri siti", in grigio.
- **Senza [selezione] sarebbe +9%**: la selezione gialla o grigia che abbassa di più il
  vantaggio, con il pulsante per toglierla.
- "Controlla la quota" (sopra +15%) vale solo per le singole quote: il totale può superarlo,
  perché i vantaggi si moltiplicano. Se il conto usa una quota da controllare il sito lo scrive.
- Finché nessun sito ha tutte le quote leggi **"Conto provvisorio"**: al posto di quelle che
  mancano c'è la quota tipica (quella di quel sito, se ha abbastanza quote per stimarla). Serve
  solo a farsi un'idea.

**Crea la schedina migliore**: scegli il **numero di partite** e premi il pulsante.

- Usa solo le quote di **un** bookmaker, dentro la fascia di rischio, una selezione per partita.
  Prova tutti i bookmaker accesi e sceglie quello che riempie più partite; a parità, quello con
  il vantaggio più alto. Ti scrive "Da giocare su Sisal". Guarda tutti i mercati della partita, non solo le 3 proposte, e segue il filtro
  della tabella. Lascia fuori le linee poco affidabili e le quote da controllare.
- Usa solo quote confrontate con il mercato, e mai dove il modello ne è lontano. Per corner,
  cartellini e gli altri mercati senza media servono quindi le quote di almeno 3 bookmaker.
- Prende prima le verdi, poi le gialle, mai le grigie. Dice quante sono gialle e, se il totale
  non è sopra zero, scrive "Schedina senza vantaggio".
- Se non bastano, propone meno partite e lo dice. Dice anche se ha lasciato fuori delle verdi
  perché fuori fascia: succede spesso, perché una quota con un vantaggio è più alta del solito
  e può finire nella fascia dopo. Alza il rischio di quella partita e riprova.

**A mano**:

- All'inizio la schedina è **automatica**: 3 partite, e segue rischio e filtro.
- **In schedina**, accanto a ogni proposta, sceglie quale usare per quella partita: prende il
  posto dell'altra. Puoi anche usare **togli** o **Aggiungi una partita**.
- **La più debole** è la selezione con il vantaggio più basso. Se un'altra proposta della
  stessa partita è migliore sullo stesso sito, **Scambia** le inverte.
- Dalla prima modifica la schedina è **tua e non cambia da sola**, nemmeno se cambi rischio o
  filtro o premi AGGIORNA ANALISI. "Torna alla scelta automatica" ricomincia da capo.

**Resta com'è** se ricarichi il sito, apri una partita o riavvii Porvabet: la ricorda il
browser, insieme a livello di rischio e filtro (se cambi browser riparte da capo). Una
partita esce dalla schedina quando inizia, e il sito lo scrive.

**Salva come giocata simulata**: nessun soldo, l'importo è finto. La schedina
finisce nel registro e non cambia più, qualunque cosa succeda a quote e analisi. Non si può
nemmeno cancellare. Si salva anche il **bookmaker**. Se salvi un conto provvisorio, dove manca la
quota vale quella tipica (media bookmaker o stimata), e il registro lo segnala: il guadagno è
solo indicativo.

### Il registro

**Registro giocate simulate** (in alto a destra): nessun soldo. In cima ci sono le
**schedine** salvate, con bookmaker, selezioni, quota totale, esito e guadagno o perdita. Basta una
selezione persa e la schedina è persa, anche se le altre partite devono ancora finire. Una
partita rinviata la lascia "in attesa".

Poi ci sono gli **errori di quota**: ogni segnalazione trovata da un'importazione entra da sola,
come giocata da 1 unità alla quota vista in quel momento.

- **CLV**: quanto era alta la quota rispetto alle ultime degli altri bookmaker prima dell'inizio.
  Per averlo **importa di nuovo le quote poco prima della partita**, almeno di altri due
  bookmaker; altrimenti resta "–".
- "Da ricontrollare": quando è stata segnalata, la quota era già vecchia di oltre 60 minuti.
- Quelle segnate "Non c'è più" sono contate a parte: non si potevano giocare. "Solo le confermate"
  è la riga più affidabile.
- Con meno di 30 giocate concluse decide la fortuna.

Sotto ancora le **giocate singole**, con conti separati: ogni selezione con almeno una quota
scritta da te (non importata) finisce lì come una sola giocata da 1 unità, sul bookmaker che pagava di più (è scritto sotto la
quota). Sono divise in **verdi, gialle e grigie**: se i colori
funzionano, alla lunga le verdi vanno meglio delle gialle e le gialle meglio delle grigie.
"Solo secondo il modello" è una riga a parte. Il colore segue le quote degli altri bookmaker fino
all'inizio della partita, quindi può cambiare; "Previsto" è sempre la nostra probabilità.
Inserisci quindi anche le quote senza vantaggio: servono per il confronto. Le quote da controllare
(oltre +15%) restano fuori da ogni totale. Esito e CLV compaiono dopo la partita,
quando `Porvabet.cmd` scarica i risultati.

**Dove funziona il modello**: una riga per famiglia. Guarda prima "Previsto" e "Uscito",
su tutte le quote inserite: se restano lontani dopo un centinaio di casi, lì il modello
sbaglia. Poi il ROI di quelle con vantaggio, visto dal mercato o solo dal modello.

### Dati sui giocatori (BSD, in prova)

Serve solo a decidere se avere, in futuro, i mercati sui giocatori. Il sito non usa questi
dati: se BSD smette di funzionare non cambia nulla.

1. **Chiave gratuita, una volta sola.** Registrati su <https://sports.bzzoiro.com/register/>,
   premi il link nell'email di conferma e copia la chiave (API key) dalla tua pagina. Non
   serve la carta: il piano a pagamento non ci occorre. Un solo account a persona.
2. Fai doppio clic su **`Porvabet.cmd`**: scarica la versione nuova.
3. Fai doppio clic su **`Dati-Giocatori.cmd`**. Se manca la chiave apre `backend\.env` con
   Blocco Note: vai alla riga `BSD_API_KEY=`, incolla la chiave subito dopo il segno `=`,
   salva, torna nella finestra e premi Invio.
4. Lascia aperta la finestra. Se la chiudi, la volta dopo riparte da dove era arrivata.
5. Alla fine si apre il **rapporto** (`rapporto_bsd.txt`, nella cartella di Porvabet): CTRL+A,
   CTRL+C e incollalo nella chat. Non contiene la chiave.

BSD concede 7.500 richieste gratuite al giorno e ogni partita ne costa 3. Le ultime tre
stagioni dei due campionati ci stanno in un giorno. Se BSD ha i giocatori anche di
stagioni più vecchie servono altri giorni: il rapporto dice quanti. Basta riavviare lo stesso
file.

### Spegnere

Le due finestre vanno lasciate aperte. Per spegnere Porvabet, chiudile.

Se un aggiornamento non riesce (internet assente, sito dei dati fermo), lo script
lo dice e apre comunque il sito con quello che ha già. Si ferma solo se il sito non
potrebbe funzionare, e in quel caso spiega cosa fare e resta aperto.

Windows può mostrare "PC protetto da Windows" al primo doppio clic: **Ulteriori
informazioni → Esegui comunque**. È l'avviso standard per i file scaricati.

## Prima installazione su un PC nuovo

1. **Python** — <https://www.python.org/downloads/>. Durante l'installazione
   spunta **"Add python.exe to PATH"**.
2. **Node.js** — <https://nodejs.org/>, versione "LTS".
3. **PostgreSQL** — <https://www.postgresql.org/download/windows/>, versione 16.
   Ti fa scegliere una password per l'utente `postgres`: **segnatela**. Il resto
   lascialo com'è. Poi aggiungi al PATH di Windows la cartella
   `C:\Program Files\PostgreSQL\16\bin`.
4. **Git** — <https://git-scm.com/download/win>, tutte le opzioni come sono.
5. Scarica il progetto: apri PowerShell nella cartella dove vuoi metterlo e scrivi
   `git clone https://github.com/federicoeng96/Porvabet`
6. Entra nella cartella `Porvabet` e fai doppio clic su **`Porvabet.cmd`**.

La prima volta chiede la password di PostgreSQL (mentre la scrivi non si vede
nulla, è normale), apre Blocco Note con le chiavi facoltative e scarica tutte le
stagioni dal 2015/16: una decina di minuti in più.

## Le chiavi (facoltative)

La chiave BSD è spiegata sopra, in "Dati sui giocatori". Per il resto
Porvabet funziona anche senza: risultati, prossime partite e quote medie di
mercato arrivano da football-data.co.uk, che non chiede registrazione. Le chiavi
aggiungono le quote in tempo reale e il calendario completo della giornata.

Apri `backend\.env` con Blocco Note e compila queste righe (le altre
non toccarle):

```
BETFAIR_APP_KEY=<la tua Delayed Application Key>
BETFAIR_USERNAME=<il tuo username Betfair>
BETFAIR_PASSWORD=<la tua password Betfair>
FOOTBALL_DATA_ORG_API_KEY=<la tua chiave gratuita football-data.org>
THE_ODDS_API_KEY=<la tua chiave gratuita the-odds-api.com>
```

Non hai ancora una chiave football-data.org? È gratuita e richiede un
minuto: vai su <https://www.football-data.org>, clicca "Get started",
registrati con la tua email (nessuna carta di credito richiesta), e trovi
la chiave nella tua area account.

Non hai ancora una chiave The Odds API? Anche questa è gratuita e richiede
un minuto: vai su <https://the-odds-api.com/> (**con il trattino** — non
`theoddsapi.com`, un prodotto diverso con un piano gratuito che non copre il
calcio), scorri alla sezione prezzi, scegli il piano **"Starter"
(gratuito)**, registrati con la tua email (nessuna carta di credito
richiesta) e trovi la chiave nella dashboard. Serve solo come riserva:
se Betfair è configurato e raggiungibile, Porvabet lo usa per primo e non
tocca questa chiave; se Betfair non è ancora pronto (es. KYC in corso),
questa fa da fallback con 500 richieste gratuite al mese (v. DATA_SOURCES.md
per il dettaglio). Puoi anche lasciarla vuota per ora: senza, Porvabet
prova solo Betfair. Le quote di queste due fonti sono solo salvate: il sito usa la
media di mercato, quindi puoi farne a meno.

**Non condividere mai questi valori** (chat, email, screenshot, commit) —
restano solo in questo file sul tuo computer, che non viene mai caricato
online da questo progetto.

## Cosa verificare, la prima volta che Betfair funziona davvero

Solo se hai messo le chiavi Betfair. È la parte mai verificata, perché Betfair
blocca la rete da cui il progetto viene sviluppato:

1. Premi AGGIORNA ANALISI e guarda la finestra "motore": non deve comparire
   `Live odds refresh failed`. Le quote Betfair vengono solo salvate: il sito usa la
   media di mercato, non il prezzo di un singolo operatore.
2. Se vuoi anche indagare corner/cartellini (ancora "n/d" per tutti):
   ```powershell
   cd backend
   .venv\Scripts\python.exe scripts\discover_betfair_market_types.py
   ```
   Stampa l'elenco reale dei mercati che Betfair offre per ogni partita
   già scaricata, segnalando quelli che sembrano corner/cartellini — se ne
   trovi, riportameli (il testo esatto stampato) così posso collegarli.
4. Qualunque cosa trovi (quote presenti/assenti, mercati nuovi), dimmelo o
   annotalo in `DATA_SOURCES.md` — sostituendo le note "non verificato dal
   vivo" con quello che hai osservato davvero.

## Problemi comuni

**"PostgreSQL (il database) è spento"** — premi il tasto Windows, scrivi
"Servizi", aprilo, cerca `postgresql-x64-...`, tasto destro → Avvia. Poi riavvia
Porvabet.

**"Porvabet è già aperto"** — ci sono le finestre di un avvio precedente. In quel
caso aggiorna solo i dati. Per aggiornare anche il programma, chiudile e riavvia.

**"Programma non aggiornato: sono stati modificati dei file"** — qualcuno ha
cambiato i file elencati su questo PC. Se non ti servono quelle modifiche, apri
PowerShell nella cartella e scrivi `git checkout -- .`, poi riavvia.

**"Non riesco a scaricare da GitHub"** — controlla internet. Se funziona, può
essere scaduto l'accesso a GitHub: apri PowerShell nella cartella e scrivi
`git pull`, si apre la finestra per rientrare.

**"password authentication failed for user postgres"** — la password di PostgreSQL
non è quella giusta. Riavvia `Porvabet.cmd` e riscrivila.

**La tabella resta vuota dopo AGGIORNA ANALISI** — o non ci sono prossime partite
pubblicate, o manca lo storico: il riquadro in alto lo dice. Riavvia
`Porvabet.cmd`; se il problema resta, copia il messaggio.

**Una finestra si è chiusa per sbaglio** — nessun danno, riavvia `Porvabet.cmd`:
riapre quello che manca.

## macOS e Linux

`./setup.sh` una volta sola, poi `./start.sh`. Scaricano i dati e aggiornano le
tabelle, ma non il programma: per quello serve `git pull`.
