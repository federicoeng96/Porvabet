"use client";

import { useState } from "react";
import { hasAdvantage, type TypedOdds } from "../lib/odds";
import { type BestChoice, playOf, type Slip, type SlipItem } from "../lib/slip";

// Identifies a slip and its prices: the message below is about that slip only.
function signature(items: SlipItem[], typed: TypedOdds): string {
  const { site, prices } = playOf(items, typed);
  return JSON.stringify([site?.id, items.map(({ selection }, i) => [selection.market_outcome_id, prices[i].odds])]);
}

function messagesFor({ items, greenOutOfBand, greenFar }: BestChoice, typed: TypedOdds, wanted: number): string[] {
  const found = items.length;
  const leftOut =
    greenOutOfBand === 0
      ? ""
      : greenOutOfBand === 1
        ? "Una selezione verde è fuori dalla fascia di rischio: non l'ho usata."
        : `${greenOutOfBand} selezioni verdi sono fuori dalla fascia di rischio: non le ho usate.`;
  const far =
    greenFar === 0
      ? ""
      : `${greenFar === 1 ? "Una selezione verde non è entrata" : `${greenFar} selezioni verdi non sono entrate`}: lì il modello è lontano dal mercato.`;
  if (found === 0) {
    return [
      "Nessuna partita adatta, la schedina resta com'era. Serve una quota verde o gialla, controllata su almeno altri 2 bookmaker e dentro la fascia di rischio scelta.",
      leftOut,
      far,
    ].filter(Boolean);
  }
  const { site, prices, totals } = playOf(items, typed);
  const yellow = prices.filter((price) => price.grade === "YELLOW").length;
  return [
    found < wanted
      ? `Ho trovato solo ${found} ${found === 1 ? "partita adatta" : "partite adatte"} su ${wanted}: ti propongo una schedina più corta.`
      : "",
    `Da giocare su ${site?.name}.`,
    hasAdvantage(totals.value) ? "" : "Schedina senza vantaggio.",
    yellow === 0
      ? "Tutte le selezioni hanno un vantaggio."
      : `${yellow} ${yellow === 1 ? "selezione" : "selezioni"} su ${found} ${yellow === 1 ? "è gialla" : "sono gialle"}.`,
    found < wanted || yellow > 0 ? leftOut : "",
    found < wanted || yellow > 0 ? far : "",
  ].filter(Boolean);
}

// The button that fills the slip with the best prices of one site, and says what it found.
export default function BestSlip({
  slip,
  typed,
  size,
  findBest,
}: {
  slip: Slip;
  typed: TypedOdds;
  size: number;
  findBest: () => BestChoice;
}) {
  const [result, setResult] = useState<{ about: string; messages: string[] } | null>(null);

  function create() {
    const best = findBest();
    if (best.items.length > 0) slip.replace(best.items);
    setResult({
      about: signature(best.items.length > 0 ? best.items : slip.items, typed),
      messages: messagesFor(best, typed, size),
    });
  }

  return (
    <div className="best-slip">
      <button type="button" className="refresh-btn" onClick={create} disabled={size === 0}>
        CREA LA SCHEDINA MIGLIORE
      </button>
      <div role="status">
        {result?.about === signature(slip.items, typed) && result.messages.map((text) => <p key={text}>{text}</p>)}
      </div>
    </div>
  );
}
