"use client";

import Link from "next/link";
import { useEffect, useState } from "react";
import { getBookmakers, getComparison } from "../lib/api";
import { PRICE_FAMILIES } from "../lib/choices";
import { decimal } from "../lib/format";
import type { BookmakerOut, ComparisonOut, SitePricesOut } from "../lib/types";

const countText = (count: number) => `${count} ${count === 1 ? "quota" : "quote"}`;

function SiteCell({ prices, isBest }: { prices: SitePricesOut | undefined; isBest: boolean }) {
  const count = prices?.count ?? 0;
  const odds = prices?.typical_odds ?? null;
  return (
    <td>
      {odds === null ? (
        <span className="muted">pochi dati</span>
      ) : (
        <strong className={isBest ? "edge-green" : undefined}>{decimal(odds)}</strong>
      )}
      <span className="odds-source">{countText(count)}</span>
    </td>
  );
}

export default function ComparisonPage() {
  const [data, setData] = useState<{ sites: BookmakerOut[]; comparison: ComparisonOut } | null>(null);
  const [error, setError] = useState<string | null>(null);

  useEffect(() => {
    Promise.all([getBookmakers(), getComparison()]).then(
      ([all, comparison]) => setData({ sites: all.filter((site) => site.active), comparison }),
      (e: Error) => setError(e.message)
    );
  }, []);

  return (
    <div className="container">
      <Link className="link-back" href="/">
        ← Torna alla tabella
      </Link>
      <h1 style={{ fontSize: 20 }}>Confronto tra bookmaker</h1>
      {error && <p className="odds-error">Confronto non disponibile: {error}</p>}
      {data && (
        <>
          <p className="muted">
            Quanto paga di solito ogni bookmaker, a parità di quota giusta. Viene solo dalle quote che hai scritto
            tu, partite finite comprese. Sotto le {data.comparison.min_prices} quote leggi &quot;pochi dati&quot;. Le
            quote da controllare (oltre +15%) non contano.
          </p>
          <div className="table-scroll">
            <table className="comparison-table">
              <thead>
                <tr>
                  <th>Tipo di mercato</th>
                  <th>Se la quota giusta è</th>
                  {data.sites.map((site) => (
                    <th key={site.id}>{site.name} paga</th>
                  ))}
                  <th>Chi paga meglio</th>
                </tr>
              </thead>
              <tbody>
                {PRICE_FAMILIES.map(({ family, name }) => {
                  const row = data.comparison.families.find((f) => f.family === family);
                  const best = row?.best ?? [];
                  const names = best.map((id) => data.sites.find((site) => site.id === id)?.name);
                  return (
                    <tr key={family}>
                      <td>{name}</td>
                      <td>{row?.fair_odds ? decimal(row.fair_odds) : "–"}</td>
                      {data.sites.map((site) => (
                        <SiteCell
                          key={site.id}
                          prices={row?.sites.find((s) => s.bookmaker_id === site.id)}
                          isBest={best.includes(site.id)}
                        />
                      ))}
                      <td>
                        {names.length > 0 ? <strong>{names.join(" e ")}</strong> : <span className="muted">pochi dati</span>}
                      </td>
                    </tr>
                  );
                })}
              </tbody>
            </table>
          </div>
          <p className="muted">
            Per dire chi paga meglio servono due bookmaker con almeno {data.comparison.min_prices} quote. Il confronto
            è più giusto se scrivi le quote delle stesse selezioni su tutti: un nostro errore di probabilità pesa
            allora allo stesso modo per ognuno.
          </p>
        </>
      )}
    </div>
  );
}
