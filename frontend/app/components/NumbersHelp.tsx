import Popover from "./Popover";

// The "?" that explains the line of PriceLine and the words of EdgeText.
export default function NumbersHelp() {
  return (
    <Popover label="?" name="Cosa vogliono dire i numeri" className="help-btn">
      <div className="popover-title">Cosa vogliono dire i numeri</div>
      <p>
        <strong>Probabilità</strong>: quante volte su 100 ci aspettiamo che esca. 80,7% vuol dire circa 81 volte su
        100.
      </p>
      <p>
        <strong>Quota giusta</strong>: quella che paga esattamente quanto vale la probabilità.
      </p>
      <p>
        <strong>Quota tipica</strong>: quanto pagano di solito i bookmaker. Non è la quota di un sito preciso. &quot;Media
        bookmaker&quot; viene da quote vere; &quot;stimata&quot; è un nostro calcolo, quando quelle vere mancano.
      </p>
      <p>
        <strong>Vantaggio</strong>: compare quando scrivi almeno una quota e dice quanto paga più del giusto la
        migliore.{" "}
        <span className="edge-green">Vantaggio +5%</span>: paga il 5% in più.{" "}
        <span className="edge-yellow">Quasi giusta</span>: paga il giusto o poco meno, fino al 3%.{" "}
        <span className="edge-grey">Nessun vantaggio</span>: paga ancora meno, e il vantaggio è del bookmaker.
      </p>
      <p>
        Il &quot;giusto&quot; qui è quello del mercato, non del nostro modello: la media di almeno altri 2 bookmaker con
        tutti gli esiti, senza il loro margine, oppure la media dei bookmaker.{" "}
        <span className="edge-grey">Solo secondo il modello, da confrontare con altri siti</span>: il vantaggio lo vede
        solo il modello. Non è una conferma: cerca la stessa quota su altri siti.
      </p>
      <p>
        <strong>Il modello è lontano dal mercato</strong>: le due probabilità distano più di 5 punti. Di solito
        sbaglia il modello, e la selezione non entra in &quot;Crea la schedina migliore&quot;.
      </p>
      <p>
        <strong>Parti da…</strong>: il bookmaker che di solito paga di più quel tipo di mercato, secondo le quote che
        hai scritto finora. È un consiglio su dove guardare prima, non una quota vera.
      </p>
      <p>
        <strong>La migliore delle 3</strong>: quella con il vantaggio più alto, tra le proposte con la quota scritta.
      </p>
      <p>
        <strong>Vantaggio della schedina</strong>: lo stesso conto su tutta la schedina, giocata su un solo
        bookmaker: quello che paga di più tra chi ha tutte le quote. Una selezione gialla o grigia
        lo abbassa, ma il totale può restare sopra zero.
      </p>
      <p className="muted">
        Il vantaggio vale solo se la probabilità è giusta, e una singola giocata può sempre andare male.
        &quot;Non verificato&quot;: mancano quote di altri bookmaker con cui controllarla.
      </p>
    </Popover>
  );
}
