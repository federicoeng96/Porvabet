"use client";

import Link from "next/link";
import { useEffect, useState } from "react";
import AlertPopover from "./components/AlertPopover";
import BetSlip from "./components/BetSlip";
import DataStatus from "./components/DataStatus";
import FamilyFilter from "./components/FamilyFilter";
import MinOdds from "./components/MinOdds";
import OddsField from "./components/OddsField";
import RiskPill from "./components/RiskPill";
import ValueCell from "./components/ValueCell";
import { analyzeMatchesBatch, getMatchDetail, listFixtures } from "./lib/api";
import { choiceOf } from "./lib/choices";
import { bandText, EMPTY_BAND, outcomeName, percent, REASONS, sourceName } from "./lib/format";
import { useTypedOdds } from "./lib/odds";
import { slipOf } from "./lib/slip";
import { useTableState } from "./lib/stored";
import type { MatchDetailOut } from "./lib/types";

export default function HomePage() {
  const [matches, setMatches] = useState<MatchDetailOut[]>([]);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);
  const { state, change, ready } = useTableState();
  const { family, groupRisk, perMatchRisk } = state;
  const [refreshing, setRefreshing] = useState(false);
  const [typedOdds, changeOdds] = useTypedOdds();
  const [openAlertFor, setOpenAlertFor] = useState<number | null>(null);

  async function loadAll() {
    setLoading(true);
    setError(null);
    try {
      const fixtures = await listFixtures();
      const analyzed = fixtures.filter((f) => f.has_current_analysis);
      const details = await Promise.all(analyzed.map((f) => getMatchDetail(f.id)));
      details.sort((a, b) => a.kickoff_utc.localeCompare(b.kickoff_utc));
      // Pre-match only: a match under way is no longer something to bet on.
      setMatches(details.filter((d) => new Date(d.kickoff_utc).getTime() > Date.now()));
    } catch (e) {
      setError(
        `Il motore di Porvabet non risponde (${(e as Error).message}). Chiudi il sito e riavvialo ` +
          "con un doppio clic su Porvabet.cmd."
      );
    } finally {
      setLoading(false);
    }
  }

  useEffect(() => {
    loadAll();
  }, []);

  function effectiveRisk(matchId: number): number {
    return perMatchRisk[matchId] ?? groupRisk;
  }

  function handleGroupRiskChange(value: number) {
    change({ groupRisk: value, perMatchRisk: {} });
  }

  function handleMatchRiskChange(matchId: number, value: number) {
    if (value < 1 || value > 10) return;
    slip.keep();
    change({ perMatchRisk: { ...perMatchRisk, [matchId]: value } });
  }

  async function handleRefreshAll() {
    setRefreshing(true);
    try {
      const fixtures = await listFixtures();
      // One batch request instead of N parallel /analyze calls (ROADMAP.md item 10).
      await analyzeMatchesBatch(fixtures.map((f) => f.id));
      await loadAll();
    } finally {
      setRefreshing(false);
    }
  }

  const available = matches.flatMap((match) => {
    const riskLevel = effectiveRisk(match.id);
    const selection = choiceOf(match, family, riskLevel).main;
    return selection ? [{ match, riskLevel, selection }] : [];
  });
  const slip = slipOf(matches, available, state, change);

  const groupBand = matches[0]?.bands[groupRisk - 1];

  return (
    <div className="container">
      <div className="header">
        <h1>Porvabet — Analisi pre-match</h1>
        <div className="header-actions">
          <Link className="link-back" href="/registro">
            Registro giocate simulate
          </Link>
          <button className="refresh-btn" onClick={handleRefreshAll} disabled={refreshing}>
            {refreshing ? "Aggiornamento in corso…" : "AGGIORNA ANALISI"}
          </button>
        </div>
      </div>

      <DataStatus />

      <div className="controls" style={{ marginBottom: 16 }}>
        <label htmlFor="group-risk">
          RISCHIO GRUPPO: {groupRisk}
          {groupBand && ` (${bandText(groupBand)})`}
        </label>
        <input
          id="group-risk"
          className="risk-slider"
          type="range"
          min={1}
          max={10}
          value={groupRisk}
          onChange={(e) => handleGroupRiskChange(Number(e.target.value))}
        />
        <FamilyFilter value={family} onChange={(next) => change({ family: next })} />
      </div>

      {(loading || !ready) && <p>Caricamento…</p>}
      {error && <p style={{ color: "#ef4444" }}>{error}</p>}

      {ready && !loading && !error && matches.length === 0 && (
        <p>Nessuna partita analizzata: premi AGGIORNA ANALISI.</p>
      )}
      {ready && !loading && !error && matches.length > 0 && (
        <div className="layout">
          <div className="table-scroll">
            <table>
              <thead>
                <tr>
                  <th>Data/Ora</th>
                  <th>Partita</th>
                  <th>Risk</th>
                  <th>Selezione</th>
                  <th>Probabilità</th>
                  <th>Quota equa</th>
                  <th>Quota</th>
                  <th>Quota ePlay24</th>
                  <th>Value</th>
                  <th>🚨</th>
                </tr>
              </thead>
              <tbody>
                {matches.map((m) => {
                  const level = effectiveRisk(m.id);
                  const { band, main: sel, alternatives } = choiceOf(m, family, level);
                  return (
                    <tr key={m.id}>
                      <td>
                        <Link className="link-back" href={`/match/${m.id}`}>
                          {new Date(m.kickoff_utc).toLocaleString("it-IT", {
                            day: "2-digit",
                            month: "2-digit",
                            hour: "2-digit",
                            minute: "2-digit",
                          })}
                        </Link>
                      </td>
                      <td>
                        <Link className="link-back" href={`/match/${m.id}`}>
                          {m.home_team} – {m.away_team}
                        </Link>
                      </td>
                      <td onClick={(e) => e.stopPropagation()}>
                        <input
                          type="number"
                          min={1}
                          max={10}
                          className="risk-input-small"
                          value={level}
                          onChange={(e) => handleMatchRiskChange(m.id, Number(e.target.value))}
                        />
                        <div style={{ marginTop: 4 }}>
                          <RiskPill level={level} />
                        </div>
                      </td>
                      {sel === null ? (
                        <td className="muted" colSpan={7}>
                          {EMPTY_BAND}
                        </td>
                      ) : (
                        <>
                          <td>
                            {sel.market_label}
                            <br />
                            <strong>{outcomeName(sel.outcome_label)}</strong>
                            <MinOdds selection={sel} typed={typedOdds} />
                            <span className="reason">Perché: {REASONS[sel.reason]}</span>
                            {alternatives.map((alt) => (
                              <span className="alternative" key={alt.market_outcome_id}>
                                oppure {alt.market_label} · {outcomeName(alt.outcome_label)} ·{" "}
                                {percent(alt.probability)} · quota {alt.bookmaker_odds.toFixed(2)}
                                <MinOdds selection={alt} typed={typedOdds} />
                              </span>
                            ))}
                          </td>
                          <td>{percent(sel.probability)}</td>
                          <td>{sel.fair_odds.toFixed(2)}</td>
                          <td>
                            <span className="odds-cell">
                              {sel.bookmaker_odds.toFixed(2)}
                              <span className="odds-source">{sourceName(sel.bookmaker_name)}</span>
                            </span>
                          </td>
                          <td>
                            <OddsField
                              key={sel.market_outcome_id}
                              selection={sel}
                              typed={typedOdds}
                              onChange={changeOdds}
                              band={band}
                            />
                          </td>
                          <td>
                            <ValueCell selection={sel} typed={typedOdds} />
                          </td>
                          <td style={{ position: "relative" }} onClick={(e) => e.stopPropagation()}>
                            {sel.alert && sel.alert.level !== "NONE" && (
                              <>
                                <button
                                  className="alert-btn"
                                  onClick={() => setOpenAlertFor(openAlertFor === m.id ? null : m.id)}
                                >
                                  🚨
                                </button>
                                {openAlertFor === m.id && (
                                  <AlertPopover selection={sel} onClose={() => setOpenAlertFor(null)} />
                                )}
                              </>
                            )}
                          </td>
                        </>
                      )}
                    </tr>
                  );
                })}
              </tbody>
            </table>
          </div>

          <BetSlip
            slip={slip}
            typed={typedOdds}
            stake={state.stake}
            onStake={(text) => change({ stake: text })}
          />
        </div>
      )}
    </div>
  );
}
