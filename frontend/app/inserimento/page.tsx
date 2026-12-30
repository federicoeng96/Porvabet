"use client";

import Link from "next/link";
import { useState } from "react";
import OddsFields from "../components/OddsFields";
import PriceLine from "../components/PriceLine";
import TableControls from "../components/TableControls";
import WhereToStart, { TooFewPrices } from "../components/WhereToStart";
import { PriceEdge } from "../components/EdgeText";
import { choiceOf } from "../lib/choices";
import { outcomeName, withComma } from "../lib/format";
import { useUpcomingMatches } from "../lib/matches";
import { priceOf, typedPrices, useTypedOdds } from "../lib/odds";
import { useTableState } from "../lib/stored";
import type { MatchDetailOut } from "../lib/types";

function dayOf(match: MatchDetailOut): string {
  return new Date(match.kickoff_utc).toLocaleDateString("it-IT", { weekday: "long", day: "numeric", month: "long" });
}

// Every selection of the day, main and alternatives, as chosen in the table.
export default function QuickEntryPage() {
  const { matches, loading, error } = useUpcomingMatches();
  const { state, change, ready } = useTableState();
  const [typedOdds, changeOdds] = useTypedOdds(matches);
  const [pickedDay, setPickedDay] = useState<string | null>(null);

  const days = [...new Set(matches.map(dayOf))];
  const day = pickedDay ?? days[0];
  const rows = matches
    .filter((match) => dayOf(match) === day)
    .flatMap((match) => {
      const { band, main, alternatives } = choiceOf(
        match,
        state.family,
        state.perMatchRisk[match.id] ?? state.groupRisk
      );
      return main ? [main, ...alternatives].map((selection) => ({ match, band, selection, isMain: selection === main })) : [];
    });
  const priced = rows.filter(({ selection }) => typedPrices(selection, typedOdds).length > 0).length;

  return (
    <div className="container">
      <Link className="link-back" href="/">
        ← Torna alla tabella
      </Link>
      <h1 style={{ fontSize: 20 }}>Inserimento veloce delle quote</h1>
      <p className="muted">
        Apri un sito alla volta: scrivi la quota e premi Invio, si salva e passi alla selezione dopo, sempre sullo
        stesso sito. Con Tab passi al sito accanto. Scrivi <strong>no</strong> se il sito non ha quella selezione;
        un riquadro vuoto si salta. Sono le stesse selezioni della tabella, con le alternative.
      </p>
      <TableControls matches={matches} state={state} change={change} />

      {(loading || !ready) && <p>Caricamento…</p>}
      {error && <p className="odds-error">{error}</p>}
      {ready && !loading && !error && matches.length === 0 && (
        <p>Nessuna partita analizzata: premi AGGIORNA ANALISI nella tabella.</p>
      )}
      {ready && !loading && !error && matches.length > 0 && (
        <>
          <TooFewPrices typed={typedOdds} />
          <div className="entry-bar">
            <label>
              Giorno{" "}
              <select value={day} onChange={(e) => setPickedDay(e.target.value)}>
                {days.map((d) => (
                  <option key={d} value={d}>
                    {d}
                  </option>
                ))}
              </select>
            </label>
            <span>
              Con almeno una quota: {priced} di {rows.length}
            </span>
          </div>
          {rows.length === 0 ? (
            <p>Nessuna selezione in questa fascia: cambia livello di rischio o tipo di mercato.</p>
          ) : (
            <div className="table-scroll">
              <table className="entry-table">
                <thead>
                  <tr>
                    <th>Partita</th>
                    <th>Selezione</th>
                    <th>Quote</th>
                    <th>Vantaggio</th>
                  </tr>
                </thead>
                <tbody className="odds-list">
                  {rows.map(({ match, band, selection, isMain }) => (
                    <tr key={selection.market_outcome_id}>
                      <td className={isMain ? undefined : "muted"}>
                        {match.home_team} – {match.away_team}
                        {isMain && (
                          <span className="odds-source">
                            {new Date(match.kickoff_utc).toLocaleTimeString("it-IT", {
                              hour: "2-digit",
                              minute: "2-digit",
                            })}
                          </span>
                        )}
                      </td>
                      <td>
                        {!isMain && <span className="muted">oppure </span>}
                        {withComma(selection.market_label)} · <strong>{outcomeName(selection.outcome_label)}</strong>
                        <PriceLine selection={selection} price={priceOf(selection, typedOdds)} typed={typedOdds} />
                        <WhereToStart selection={selection} typed={typedOdds} />
                      </td>
                      <td>
                        <OddsFields
                          selection={selection}
                          typed={typedOdds}
                          onChange={changeOdds}
                          band={band}
                        />
                      </td>
                      <td>
                        <PriceEdge price={priceOf(selection, typedOdds)} />
                      </td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
          )}
        </>
      )}
    </div>
  );
}
