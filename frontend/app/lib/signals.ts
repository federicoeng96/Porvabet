import { ago, decimal, formatDayTime, selectionName, signedPercent } from "./format";
import type { PriceSignalOut, SignalGrade } from "./types";

export const OLD_AFTER_MINUTES = 60;

export const SIGNAL_GRADES: { grade: SignalGrade; name: string; meaning: string }[] = [
  { grade: "ERROR", name: "Possibile errore", meaning: "Vantaggio sopra il 5% con entrambi i metodi" },
  { grade: "INTERESTING", name: "Interessante", meaning: "Vantaggio sopra lo zero con entrambi i metodi" },
  {
    grade: "OUT_OF_GROUP",
    name: "Fuori dal gruppo",
    meaning: "Paga almeno l'8% in più della media degli altri, ma il vantaggio non è sicuro",
  },
];

export const gradeName = (grade: SignalGrade) => SIGNAL_GRADES.find((g) => g.grade === grade)?.name ?? grade;

export const minutesSince = (iso: string, now: number) => Math.max(0, Math.floor((now - Date.parse(iso)) / 60_000));

export const isOld = (iso: string, now: number) => minutesSince(iso, now) > OLD_AFTER_MINUTES;

// "da 5,02 a 5,26", or one number when they are equal.
function range(low: string, high: string): string {
  return low === high ? low : `da ${low} a ${high}`;
}

export function fairText({ fair_odds }: PriceSignalOut): string | null {
  return fair_odds && range(decimal(fair_odds[0]), decimal(fair_odds[1]));
}

export function advantageText({ advantage }: Pick<PriceSignalOut, "advantage">): string | null {
  return advantage && range(signedPercent(advantage[0]), signedPercent(advantage[1]));
}

export function ageText(iso: string, now: number): string {
  return `letta ${ago(minutesSince(iso, now))} (${formatDayTime(iso)})`;
}

// "Il nostro modello è d'accordo: per noi la quota giusta è 4,60 (vantaggio +3%)."
export function modelText({ our_probability, odds }: PriceSignalOut): string {
  if (our_probability === null) return "Il nostro modello non calcola questo mercato.";
  const value = our_probability * odds - 1;
  const fair = `per noi la quota giusta è ${decimal(1 / our_probability)}, vantaggio ${signedPercent(value)}`;
  return value > 0 ? `Il nostro modello è d'accordo: ${fair}.` : `Il nostro modello non è d'accordo: ${fair}.`;
}

// One line each, to be read next to the sites.
export function listText(signals: PriceSignalOut[], now: number): string {
  const lines = signals.map((s) =>
    [
      gradeName(s.grade),
      `${s.home_team} – ${s.away_team} (${formatDayTime(s.kickoff_utc)})`,
      selectionName(s),
      `${s.bookmaker} ${decimal(s.odds)}`,
      s.fair_odds ? `prezzo equo ${fairText(s)}` : "prezzo equo non calcolabile",
      ...(s.advantage ? [`vantaggio ${advantageText(s)}`] : []),
      ageText(s.read_at, now),
      ...(isOld(s.read_at, now) ? ["da ricontrollare"] : []),
    ].join(" | ")
  );
  return [`Errori di quota, ${formatDayTime(new Date(now).toISOString())}`, ...lines].join("\n");
}
