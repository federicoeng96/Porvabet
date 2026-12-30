import type { RiskBandOut, SelectionOut } from "./types";

export function formatDateTime(iso: string | null): string {
  if (iso === null) return "mai";
  return new Date(iso).toLocaleString("it-IT", {
    day: "2-digit",
    month: "2-digit",
    year: "numeric",
    hour: "2-digit",
    minute: "2-digit",
  });
}

export function formatDayTime(iso: string): string {
  return new Date(iso).toLocaleString("it-IT", {
    day: "2-digit",
    month: "2-digit",
    hour: "2-digit",
    minute: "2-digit",
  });
}

// "1 riga", "759 righe".
export function countOf(count: number, one: string, many: string): string {
  return `${count.toLocaleString("it-IT")} ${count === 1 ? one : many}`;
}

// "12,50 €" also with "12.5".
export function euros(value: number): string {
  return value.toLocaleString("it-IT", { style: "currency", currency: "EUR" });
}

export function decimal(value: number, digits = 2): string {
  return value.toFixed(digits).replace(".", ",");
}

export function percent(value: number): string {
  return `${decimal(value * 100, 1).replace("-0,0", "0,0")}%`;
}

// "+4,5%", "-0,1%".
export function signedPercent(value: number): string {
  const text = percent(value);
  return value > 0 && text !== "0,0%" ? `+${text}` : text;
}

// "5 minuti fa", "2 ore fa". Minutes up to two hours, where they still matter.
export function ago(minutes: number): string {
  if (minutes < 1) return "adesso";
  if (minutes < 120) return `${countOf(minutes, "minuto", "minuti")} fa`;
  const hours = Math.floor(minutes / 60);
  return hours < 48 ? `${hours} ore fa` : `${Math.floor(hours / 24)} giorni fa`;
}

// "+5%", "+5,4%". Only for a value above zero.
export function plusPercent(value: number): string {
  const text = decimal(value * 100, 1).replace(",0", "");
  return text === "0" ? "sotto lo 0,1%" : `+${text}%`;
}

// "circa 1 volta su 7", or "circa 8 volte su 10" when it comes out more often than not.
export function howOften(probability: number): string {
  if (probability >= 2 / 3) return `circa ${Math.min(9, Math.round(probability * 10))} volte su 10`;
  return `circa 1 volta su ${Math.round(1 / probability).toLocaleString("it-IT")}`;
}

// Names and sentences that come from the server: "Over/Under 2.5 gol", "71.2%".
export function withComma(text: string): string {
  return text.replace(/(\d)\.(\d)/g, "$1,$2");
}

// "Market Average" is the name in the data files.
export function sourceName(bookmaker: string): string {
  return bookmaker === "Market Average" ? "media bookmaker" : bookmaker;
}

export function bandText(band: RiskBandOut): string {
  const from = `quota da ${decimal(band.min_odds)}`;
  return band.max_odds === null ? `${from} in su` : `${from} a ${decimal(band.max_odds)}`;
}

const REASONS: Record<SelectionOut["reason"], string> = {
  VALUE: "una quota vera paga più della quota giusta",
  UNUSUAL: "esito insolito, vantaggio da verificare",
  ORDINARY: "esito nella norma, vantaggio da verificare",
};

export const EMPTY_BAND = "nessuna selezione in questa fascia";

// Why a selection was chosen, unless the market disagrees with the price it was chosen for.
export function reasonText(reason: SelectionOut["reason"], confirmed: boolean): string {
  return reason === "VALUE" && !confirmed
    ? "per il nostro calcolo la quota paga più del giusto, ma il mercato non lo conferma"
    : REASONS[reason];
}

const OUTCOME_NAMES: Record<string, string> = {
  HOME: "1 (casa)",
  DRAW: "X (pareggio)",
  AWAY: "2 (ospite)",
  OVER: "Over",
  UNDER: "Under",
  HOME_DRAW: "1X",
  DRAW_AWAY: "X2",
  HOME_AWAY: "12",
  YES: "Goal (sì)",
  NO: "No goal",
};

export function outcomeName(code: string): string {
  return OUTCOME_NAMES[code] ?? code;
}

export function selectionName(selection: { market_label: string; outcome_label: string }): string {
  return `${withComma(selection.market_label)} · ${outcomeName(selection.outcome_label)}`;
}
