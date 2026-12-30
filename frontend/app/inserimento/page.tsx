"use client";

import Link from "next/link";
import { useRef, useState } from "react";
import MinOdds from "../components/MinOdds";
import OddsField from "../components/OddsField";
import TableControls from "../components/TableControls";
import ValueCell from "../components/ValueCell";
import { choiceOf } from "../lib/choices";
import { outcomeName, percent } from "../lib/format";
import { useUpcomingMatches } from "../lib/matches";
import { oddsEntry, reachesMinimum, useTypedOdds } from "../lib/odds";
import { useTableState } from "../lib/stored";
import type { MatchDetailOut } from "../lib/types";

function dayOf(match: MatchDetailOut): string {
  return new Date(match.kickoff_utc).toLocaleDateString("it-IT", { weekday: "long", day: "numeric", month: "long" });
}

// Every selection of the day, main and alternatives, as chosen in the table.
export default function QuickEntryPage() {
  const { matches, loading, error } = useUpcomingMatches();
  const { state, change, ready } = useTableState();
  const [typedOdds, changeOdds] = useTypedOdds();
  const [pickedDay, setPickedDay] = useState<string | null>(null);
  const list = useRef<HTMLTableSectionElement>(null);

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
  const saved = rows.filter(({ selection }) => oddsEntry(selection, typedOdds).savedOdds !== null).length;
  const reached = rows.filter(({ selection }) => reachesMinimum(selection, typedOdds)).length;

  function goToNext(field: HTMLInputElement) {
    const fields = [...(list.current?.querySelectorAll<HTMLInputElement>("input.odds-input") ?? [])];
    const next = fields[fields.indexOf(field) + 1];
    if (!next) {
      field.blur();
      return;
    }
    next.focus();
    next.select();
  }

  return (
    <div className="container">
      <Link className="link-back" href="/">
        ← Torna alla tabella
      </Link>
      <h1 style={{ fontSize: 20 }}>Inserimento veloce delle quote ePlay24</h1>
      <p className="muted">
        Scrivi la quota e premi Invio: si salva e passi alla successiva. Se una non c&apos;è, premi Invio e vai
        avanti. Sono le stesse selezioni della tabella, con le alternative.
      </p>
      <TableControls matches={matches} state={state} change={change} />

      {(loading || !ready) && <p>Caricamento…</p>}
      {error && <p className="odds-error">{error}</p>}
      {ready && !loading && !error && matches.length === 0 && (
        <p>Nessuna partita analizzata: premi AGGIORNA ANALISI nella tabella.</p>
      )}
      {ready && !loading && !error && matches.length > 0 && (
        <>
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
              Inserite {saved} di {rows.length}
              {saved > 0 && ` · ${reached} ${reached === 1 ? "raggiunge" : "raggiungono"} la quota minima`}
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
                    <th>Probabilità</th>
                    <th>Quota minima</th>
                    <th>Quota ePlay24</th>
                    <th>Value</th>
                  </tr>
                </thead>
                <tbody ref={list}>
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
                        {selection.market_label} · <strong>{outcomeName(selection.outcome_label)}</strong>
                      </td>
                      <td>{percent(selection.probability)}</td>
                      <td>
                        <MinOdds selection={selection} typed={typedOdds} />
                      </td>
                      <td>
                        <OddsField
                          selection={selection}
                          typed={typedOdds}
                          onChange={changeOdds}
                          band={band}
                          onEnter={goToNext}
                        />
                      </td>
                      <td>
                        <ValueCell selection={selection} typed={typedOdds} />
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
