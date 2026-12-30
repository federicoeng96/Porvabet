import { countOf, formatDateTime, withComma } from "../lib/format";
import type { ImportPreviewOut } from "../lib/types";

const SHOWN_REJECTED = 100;

export const pricesText = (count: number) => countOf(count, "quota", "quote");
export const matchesText = (count: number) => countOf(count, "partita", "partite");

// What was understood of the text: every line is either recognized or listed with the reason
// why it is not.
export default function ImportPreview({
  data,
  onAddBookmaker,
}: {
  data: ImportPreviewOut;
  onAddBookmaker?: (name: string) => void;
}) {
  const { rejected, matches, bookmakers, markets } = data;
  const off = bookmakers.filter((site) => !site.active);
  const moved = matches.filter((m) => m.kickoff_in_text !== null);
  return (
    <>
      {rejected.length > 0 && (
        <>
          <h3>Righe scartate: {rejected.length}</h3>
          {onAddBookmaker &&
            data.unknown_bookmakers.map((name) => (
              <p key={name}>
                {name} non è tra i tuoi bookmaker.{" "}
                <button type="button" className="pick-btn" onClick={() => onAddBookmaker(name)}>
                  Aggiungi {name} e ricontrolla
                </button>
              </p>
            ))}
          <div className="table-scroll">
            <table>
              <thead>
                <tr>
                  <th>Riga</th>
                  <th>Perché</th>
                  <th>Testo</th>
                </tr>
              </thead>
              <tbody>
                {rejected.slice(0, SHOWN_REJECTED).map((r) => (
                  <tr key={r.line}>
                    <td>{r.line}</td>
                    <td className="odds-error">{r.reason}</td>
                    <td className="muted import-line">{r.text}</td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
          {rejected.length > SHOWN_REJECTED && <p className="muted">Qui sopra le prime {SHOWN_REJECTED}.</p>}
        </>
      )}

      {off.length > 0 && (
        <p className="odds-error">
          {off.map((site) => site.name).join(", ")}: nelle Impostazioni è spento. Le quote si salvano, ma il sito non le
          usa finché non lo accendi.
        </p>
      )}
      {moved.map((m) => (
        <p key={`${m.home_team}-${m.away_team}`} className="odds-error">
          {m.home_team} – {m.away_team}: il testo dice {formatDateTime(m.kickoff_in_text)}, Porvabet{" "}
          {formatDateTime(m.kickoff_utc)}. Resta l&apos;orario di Porvabet.
        </p>
      ))}

      {matches.length > 0 && (
        <>
          <h3>Quote riconosciute: {data.recognized.toLocaleString("it-IT")}</h3>
          <p>
            <strong>Bookmaker:</strong> {bookmakers.map((site) => `${site.name} ${site.prices}`).join(" · ")}
            <br />
            <strong>Mercati:</strong> {markets.map((market) => `${withComma(market.name)} ${market.prices}`).join(" · ")}
          </p>
          <div className="table-scroll">
            <table>
              <thead>
                <tr>
                  <th>Partita</th>
                  <th>Inizio</th>
                  <th>Quote</th>
                  <th>Bookmaker</th>
                  <th></th>
                </tr>
              </thead>
              <tbody>
                {matches.map((m) => (
                  <tr key={`${m.home_team}-${m.away_team}`}>
                    <td>
                      {m.home_team} – {m.away_team}
                    </td>
                    <td>{formatDateTime(m.kickoff_utc)}</td>
                    <td>{m.prices}</td>
                    <td>{m.bookmakers}</td>
                    <td>{m.is_new && <span className="badge">nuova</span>}</td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        </>
      )}
    </>
  );
}
