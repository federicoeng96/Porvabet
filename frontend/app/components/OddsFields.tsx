"use client";

import { useState } from "react";
import { saveOdds } from "../lib/api";
import { decimal, formatDayTime, selectionName } from "../lib/format";
import {
  type ChangeOdds,
  isOutOfBand,
  oddsEntry,
  parseQuote,
  priceOf,
  type Quote,
  sitePrice,
  type TypedOdds,
  typedPrices,
} from "../lib/odds";
import type { BookmakerOut, RiskBandOut, SelectionOut } from "../lib/types";

const textOf = (quote: Quote) => (quote === null ? "" : quote === "NO" ? "no" : decimal(quote));

// Down the list on the same site, then from the top on the next one: it is how prices are
// read, one site open at a time. Tab goes to the next site of the same selection.
function nextField(field: HTMLInputElement): HTMLInputElement | undefined {
  const list = field.closest(".odds-list")?.querySelectorAll<HTMLInputElement>("input[data-site]");
  const fields = [...(list ?? [])];
  const sites = [...new Set(fields.map((f) => f.dataset.site))];
  const inOrder = sites.flatMap((site) => fields.filter((f) => f.dataset.site === site));
  return inOrder[inOrder.indexOf(field) + 1];
}

// Every keystroke updates the page; leaving the field saves the price.
function OddsField({
  selection,
  site,
  typed,
  onChange,
  isBest,
}: {
  selection: SelectionOut;
  site: BookmakerOut;
  typed: TypedOdds;
  onChange: ChangeOdds;
  isBest: boolean;
}) {
  const { quote, saved, savedAt } = oddsEntry(selection, site.id, typed);
  const [text, setText] = useState(textOf(quote));
  const [error, setError] = useState<string | null>(null);
  const invalid = parseQuote(text) === undefined;

  function handleChange(next: string) {
    setText(next);
    setError(null);
    onChange(selection, site.id, { quote: parseQuote(next) ?? null });
  }

  async function save() {
    if (invalid || quote === saved) return;
    try {
      const { entered_at, line } = await saveOdds(selection.market_outcome_id, site.id, quote);
      onChange(selection, site.id, { saved: quote, savedAt: entered_at }, line);
    } catch (e) {
      setError((e as Error).message);
    }
  }

  function handleEnter(field: HTMLInputElement) {
    if (invalid) return; // a typing mistake keeps the cursor here
    const next = nextField(field);
    if (next) {
      next.focus();
      next.select();
    } else {
      field.blur();
    }
  }

  let problem = "";
  if (invalid) problem = "scrivi una quota, per esempio 2,10, oppure no";
  else if (error) problem = `non salvata: ${error}`;
  else if (sitePrice(selection, site, typed)?.checkOdds) problem = "controlla la quota";
  const note = quote === "NO" ? "non c'è" : isBest ? "la migliore" : quote !== null && quote === saved ? "salvata" : "";

  return (
    <label className={isBest ? "odds-field odds-field-best" : "odds-field"}>
      <span className="odds-site">{site.name}</span>
      <input
        className="odds-input"
        data-site={site.id}
        type="text"
        inputMode="decimal"
        enterKeyHint="next"
        aria-label={`Quota ${site.name} per ${selectionName(selection)}`}
        title={savedAt && quote === saved && quote !== null ? `letta il ${formatDayTime(savedAt)}` : undefined}
        placeholder="quota"
        value={text}
        onChange={(e) => handleChange(e.target.value)}
        onBlur={save}
        onKeyDown={(e) => e.key === "Enter" && handleEnter(e.currentTarget)}
      />
      <span className={problem ? "odds-source odds-error" : "odds-source"}>{problem || note}</span>
    </label>
  );
}

// One field for each active site, none of them required. `band` is the risk level the
// selection is shown at: a price outside it is reported, never acted on.
export default function OddsFields({
  selection,
  typed,
  onChange,
  band,
}: {
  selection: SelectionOut;
  typed: TypedOdds;
  onChange: ChangeOdds;
  band?: RiskBandOut;
}) {
  const best = priceOf(selection, typed);
  const compared = typedPrices(selection, typed).length > 1;
  return (
    <div className="odds-fields">
      {typed.sites.map((site) => (
        <OddsField
          key={`${selection.market_outcome_id}:${site.id}`}
          selection={selection}
          site={site}
          typed={typed}
          onChange={onChange}
          isBest={compared && sitePrice(selection, site, typed)?.odds === best.odds}
        />
      ))}
      {band && best.site && isOutOfBand(best.odds, band) && (
        <span
          className="odds-source odds-error"
          title={`La quota ${best.site.name} non è del livello ${band.risk_level}. La selezione resta qui finché non premi AGGIORNA ANALISI.`}
        >
          fuori fascia
        </span>
      )}
    </div>
  );
}
