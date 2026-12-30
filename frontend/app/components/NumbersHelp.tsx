import Popover from "./Popover";

// The "?" that explains the line of PriceLine and the colours of CostText.
export default function NumbersHelp() {
  return (
    <Popover label="?" name="Cosa vogliono dire i numeri" className="help-btn">
      <div className="popover-title">Cosa vogliono dire i numeri</div>
      <p>
        <strong>Probabilità</strong>: quante volte su 100 ci aspettiamo che esca. 80,7% vuol dire circa 81 volte su
        100.
      </p>
      <p>
        <strong>Quota giusta</strong>: la quota alla pari, con cui alla lunga non vinci e non perdi. Se ePlay24 paga
        di più in media ci guadagni, se paga di meno in media ci perdi.
      </p>
      <p>
        <strong>Quota tipica</strong>: quanto pagano di solito i bookmaker. Non è la quota di ePlay24. &quot;Media
        bookmaker&quot; viene da quote vere; &quot;stimata&quot; è un nostro calcolo, quando quelle vere mancano.
      </p>
      <p>
        <strong>I colori</strong> compaiono quando scrivi la quota di ePlay24 e dicono quanto guadagni o perdi in
        media ogni 100 € giocati: <span className="cost-green">verde</span> guadagni,{" "}
        <span className="cost-yellow">giallo</span> perdi poco, <span className="cost-red">rosso</span> perdi di più.
      </p>
      <p className="muted">
        &quot;In media&quot; vuol dire dopo tantissime giocate, e solo se la nostra probabilità è giusta. &quot;Non
        verificato&quot;: mancano quote di altri bookmaker con cui controllarla.
      </p>
    </Popover>
  );
}
