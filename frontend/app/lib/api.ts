import type {
  BatchRefreshResultOut,
  DataStatusOut,
  Eplay24OddsOut,
  MatchDetailOut,
  MatchSummaryOut,
  RefreshResultOut,
  RegisterOut,
  SavedSlipOut,
  SavedSlipsOut,
} from "./types";

const API_URL = process.env.NEXT_PUBLIC_API_URL ?? "http://localhost:8000";

async function getJson<T>(path: string, init?: RequestInit): Promise<T> {
  const res = await fetch(`${API_URL}${path}`, { cache: "no-store", ...init });
  if (!res.ok) {
    // Errors meant for the user arrive as {"detail": "..."}.
    const body = await res.json().catch(() => null);
    throw new Error(typeof body?.detail === "string" ? body.detail : `errore ${res.status} su ${path}`);
  }
  return res.json() as Promise<T>;
}

export function getDataStatus(): Promise<DataStatusOut> {
  return getJson("/data-status");
}

// Every match not played yet, analyzed or not (see has_current_analysis).
export function listFixtures(): Promise<MatchSummaryOut[]> {
  return getJson(`/matches/fixtures`);
}

export function getMatchDetail(matchId: number): Promise<MatchDetailOut> {
  return getJson(`/matches/${matchId}`);
}

export function analyzeMatch(matchId: number): Promise<RefreshResultOut> {
  return getJson(`/matches/${matchId}/analyze`, { method: "POST" });
}

export function analyzeMatchesBatch(matchIds: number[]): Promise<BatchRefreshResultOut> {
  return getJson(`/matches/analyze-batch`, {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({ match_ids: matchIds }),
  });
}

// `odds: null` removes the price.
export function saveEplay24Odds(marketOutcomeId: number, odds: number | null): Promise<Eplay24OddsOut> {
  return getJson("/eplay24/odds", {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({ market_outcome_id: marketOutcomeId, odds }),
  });
}

export function getRegister(): Promise<RegisterOut> {
  return getJson("/eplay24/register");
}

export interface SlipLegIn {
  market_outcome_id: number;
  eplay24_odds: number | null;
  probability: number;
}

export function saveSlip(stake: number, legs: SlipLegIn[]): Promise<SavedSlipOut> {
  return getJson("/eplay24/slips", {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({ stake, legs }),
  });
}

export function getSavedSlips(): Promise<SavedSlipsOut> {
  return getJson("/eplay24/slips");
}
