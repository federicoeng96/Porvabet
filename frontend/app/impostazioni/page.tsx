"use client";

import Link from "next/link";
import { type FormEvent, useEffect, useState } from "react";
import { addBookmaker, deleteBookmaker, getBookmakers, setBookmakerActive } from "../lib/api";
import type { BookmakerOut } from "../lib/types";

export default function SettingsPage() {
  const [sites, setSites] = useState<BookmakerOut[] | null>(null);
  const [name, setName] = useState("");
  const [error, setError] = useState<string | null>(null);

  // Whatever happens, the list shown is the one of the server.
  async function run(action: () => Promise<unknown>) {
    setError(null);
    try {
      await action();
    } catch (e) {
      setError((e as Error).message);
    }
    setSites(await getBookmakers().catch(() => null));
  }

  useEffect(() => {
    getBookmakers().then(setSites, (e: Error) => setError(e.message));
  }, []);

  function handleAdd(e: FormEvent) {
    e.preventDefault();
    run(async () => {
      await addBookmaker(name);
      setName("");
    });
  }

  return (
    <div className="container">
      <Link className="link-back" href="/">
        ← Torna alla tabella
      </Link>
      <h1 style={{ fontSize: 20 }}>Impostazioni</h1>
      <h2 className="section-title">Bookmaker</h2>
      <p className="muted">
        Ogni bookmaker acceso ha un riquadro accanto a ogni proposta. Le quote le scrivi o le importi tu: Porvabet non
        legge i siti. Se ne spegni uno il riquadro sparisce, ma le sue quote restano salvate.
      </p>
      {error && (
        <p className="odds-error" role="alert">
          {error}
        </p>
      )}
      <ul className="site-list">
        {sites?.map((site) => (
          <li key={site.id}>
            <label>
              <input
                type="checkbox"
                checked={site.active}
                onChange={(e) => {
                  const active = e.target.checked;
                  setSites(sites.map((s) => (s.id === site.id ? { ...s, active } : s)));
                  run(() => setBookmakerActive(site.id, active));
                }}
              />{" "}
              {site.name}
            </label>
            {site.used ? (
              <span className="muted">ha quote salvate</span>
            ) : (
              <button
                type="button"
                className="link-btn"
                aria-label={`Elimina ${site.name}`}
                onClick={() => run(() => deleteBookmaker(site.id))}
              >
                elimina
              </button>
            )}
          </li>
        ))}
      </ul>
      <form className="site-add" onSubmit={handleAdd}>
        <input
          type="text"
          aria-label="Nome del nuovo bookmaker"
          placeholder="Nome del bookmaker"
          maxLength={40}
          value={name}
          onChange={(e) => setName(e.target.value)}
        />
        <button className="refresh-btn" disabled={name.trim() === ""}>
          Aggiungi
        </button>
      </form>
    </div>
  );
}
