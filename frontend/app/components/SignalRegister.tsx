import { decimal, formatDateTime, formatDayTime, percent, selectionName, signedPercent } from "../lib/format";
import { advantageText, gradeName, isOld, SIGNAL_GRADES } from "../lib/signals";
import type { SignalRegisterOut, SignalRowOut } from "../lib/types";
import { SummaryRow } from "./RegisterSummary";

const STATUS = { CONFIRMED: "confermata", GONE: "non c'era più" };

function closingText({ started, clv, closing_at }: SignalRowOut): string {
  if (!started) return "dopo l'inizio";
  if (clv === null || closing_at === null) return "–";
  return `${signedPercent(clv)} (quote del ${formatDayTime(closing_at)})`;
}

function modelAgrees({ our_probability, odds }: SignalRowOut): string {
  if (our_probability === null) return "non lo calcola";
  return our_probability * odds > 1 ? "d'accordo" : "non d'accordo";
}

export default function SignalRegister({ data }: { data: SignalRegisterOut }) {
  return (
    <>
      <p className="muted">
        Ogni segnalazione trovata da un&apos;importazione entra qui da sola, come giocata simulata da 1 unità alla quota
        vista in quel momento. Il CLV dice se la quota era alta rispetto alle ultime degli altri bookmaker prima
        dell&apos;inizio: per averlo serve <strong>un&apos;altra importazione prima della partita</strong>, con almeno due
        altri bookmaker.
      </p>
      {data.rows.length === 0 ? (
        <p>Ancora nessuna segnalazione: importa le quote di almeno 3 bookmaker.</p>
      ) : (
        <>
          <div className="table-scroll">
            <table style={{ marginBottom: 12 }}>
              <thead>
                <tr>
                  <th></th>
                  <th>Segnalate</th>
                  <th>Concluse</th>
                  <th>Previsto</th>
                  <th>Uscito</th>
                  <th>Profitto (unità)</th>
                  <th>ROI</th>
                  <th>CLV</th>
                </tr>
              </thead>
              <tbody>
                {SIGNAL_GRADES.map(({ grade, name }) => (
                  <SummaryRow key={grade} label={name} summary={data.grades[grade]} />
                ))}
                <SummaryRow label="Tutte" summary={data.everything} />
                <SummaryRow label="Solo le confermate" summary={data.confirmed} />
                <SummaryRow label="Non c'erano più (fuori dai totali)" className="muted" summary={data.gone} />
              </tbody>
            </table>
          </div>
          <p className="muted">
            Previsto è la probabilità secondo gli altri bookmaker. In &quot;Tutte&quot; una quota segnalata con due nomi
            conta una volta sola.
          </p>
          <div className="table-scroll" style={{ marginBottom: 20 }}>
            <table>
              <thead>
                <tr>
                  <th>Partita</th>
                  <th>Selezione</th>
                  <th>Quota</th>
                  <th>Segnalata</th>
                  <th>Vantaggio</th>
                  <th>Il nostro modello</th>
                  <th>Esito</th>
                  <th>CLV</th>
                </tr>
              </thead>
              <tbody>
                {data.rows.map((r, i) => (
                  <tr key={i}>
                    <td>
                      {r.home_team} – {r.away_team}
                      <span className="odds-source">{formatDateTime(r.kickoff_utc)}</span>
                    </td>
                    <td>{selectionName(r)}</td>
                    <td>
                      {decimal(r.odds)}
                      <span className="odds-source">{r.bookmaker}</span>
                    </td>
                    <td>
                      {gradeName(r.grade)}
                      <span className="odds-source">
                        {formatDayTime(r.found_at)}
                        {r.status && `, ${STATUS[r.status]}`}
                        {r.status === null && isOld(r.read_at, Date.parse(r.found_at)) && ", da ricontrollare"}
                      </span>
                    </td>
                    <td>{advantageText(r) ?? "non calcolabile"}</td>
                    <td>
                      {modelAgrees(r)}
                      {r.our_probability !== null && (
                        <span className="odds-source">probabilità {percent(r.our_probability)}</span>
                      )}
                    </td>
                    <td>{r.won === null ? "in attesa" : r.won ? "vinta" : "persa"}</td>
                    <td>{closingText(r)}</td>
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
