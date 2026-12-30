"use client";

import Link from "next/link";
import { type ChangeEvent, useEffect, useState } from "react";
import ImportPreview, { matchesText, pricesText } from "../components/ImportPreview";
import { addBookmaker, getImportFormat, getImports, previewImport, saveImport } from "../lib/api";
import { countOf, formatDateTime } from "../lib/format";
import type { ImportFormatOut, ImportPreviewOut, ImportSavedOut, PastImportOut } from "../lib/types";

const EXAMPLE = "30/12/2026;20:30;Premier League;Coventry;Brentford;1X2;;1;Sisal;4.50;30/12/2026 15:35";

function Summary({ saved }: { saved: ImportSavedOut }) {
  const created = saved.matches.filter((m) => m.is_new).length;
  return (
    <div className="detail-card import-summary" role="status">
      <strong>Importazione finita: {pricesText(saved.to_save)} salvate.</strong>
      <ul>
        <li>
          Righe scartate: {saved.rejected.length}. Quote che c&apos;erano già: {saved.already_there}.
        </li>
        <li>
          Partite: {saved.matches.length}, di cui {created} create adesso.
        </li>
        <li>
          Analisi aggiornata per {matchesText(saved.analyzed)}.
          {saved.not_analyzed.length > 0 &&
            ` Senza probabilità nostre, per i pochi dati passati: ${saved.not_analyzed.join(", ")}.`}
        </li>
        <li>
          Errori di quota: {countOf(saved.signals.ERROR, "possibile errore", "possibili errori")},{" "}
          {countOf(saved.signals.INTERESTING, "interessante", "interessanti")}, {saved.signals.OUT_OF_GROUP} fuori dal
          gruppo.{" "}
          <Link className="link-back" href="/errori">
            Vai a Errori di quota
          </Link>
        </li>
      </ul>
    </div>
  );
}

export default function ImportPage() {
  const [text, setText] = useState("");
  const [preview, setPreview] = useState<ImportPreviewOut | null>(null); // always of the text shown
  const [saved, setSaved] = useState<ImportSavedOut | null>(null);
  const [busy, setBusy] = useState<"checking" | "saving" | null>(null);
  const [error, setError] = useState<string | null>(null);
  const [format, setFormat] = useState<ImportFormatOut | null>(null);
  const [past, setPast] = useState<PastImportOut[]>([]);

  useEffect(() => {
    getImportFormat().then(setFormat, (e: Error) => setError(e.message));
    getImports().then(setPast, () => undefined);
  }, []);

  function change(next: string) {
    setText(next);
    setPreview(null);
    setSaved(null);
    setError(null);
  }

  async function run(step: "checking" | "saving", action: () => Promise<void>) {
    setBusy(step);
    setError(null);
    try {
      await action();
    } catch (e) {
      setError((e as Error).message);
    } finally {
      setBusy(null);
    }
  }

  const check = (content: string) =>
    run("checking", async () => setPreview(await previewImport(content)));

  async function loadFile(e: ChangeEvent<HTMLInputElement>) {
    const file = e.target.files?.[0];
    e.target.value = ""; // the same file can be chosen again after a correction
    if (!file) return;
    const content = await file.text();
    change(content);
    await check(content);
  }

  const save = () =>
    run("saving", async () => {
      setSaved(await saveImport(text));
      setText("");
      setPreview(null);
      setPast(await getImports().catch(() => past));
    });

  return (
    <div className="container">
      <Link className="link-back" href="/">
        ← Torna alla tabella
      </Link>
      <h1 style={{ fontSize: 20 }}>Importa quote</h1>
      <p className="muted">
        Incolla il testo o carica il file, controlla l&apos;anteprima e poi salva: prima di allora non cambia nulla. Vanno
        bene anche migliaia di righe insieme.
      </p>

      <label htmlFor="import-text">Testo con le quote, una per riga</label>
      <textarea
        id="import-text"
        className="import-text"
        rows={8}
        spellCheck={false}
        placeholder={format ? `${format.columns.join(";")}\n${EXAMPLE}` : undefined}
        value={text}
        onChange={(e) => change(e.target.value)}
      />
      <div className="import-actions">
        <button className="refresh-btn" onClick={() => check(text)} disabled={busy !== null || text.trim() === ""}>
          {busy === "checking" ? "Controllo in corso…" : "Controlla le quote"}
        </button>
        <label>
          oppure carica un file:{" "}
          <input type="file" accept=".csv,.txt,text/csv,text/plain" onChange={loadFile} disabled={busy !== null} />
        </label>
      </div>
      {format && (
        <details className="import-format">
          <summary>Com&apos;è fatto il testo</summary>
          <p>
            Prima riga: <code>{format.columns.join(";")}</code>
          </p>
          <p>
            Esempio: <code>{EXAMPLE}</code>
          </p>
          <p>
            Mercati: <code>{format.markets.join(", ")}</code>. Quelli che finiscono in TOTALI, CASA e OSPITE sono
            Over/Under e vogliono la linea, per esempio 2.5. Date e ore sono quelle italiane.
          </p>
        </details>
      )}

      {error && (
        <p className="odds-error" role="alert">
          {error}
        </p>
      )}

      {preview && (
        <section aria-label="Anteprima">
          <h2 className="section-title">Anteprima: non ancora salvata</h2>
          <p>
            <strong>
              {countOf(preview.recognized, "riga riconosciuta", "righe riconosciute")},{" "}
              {countOf(preview.rejected.length, "scartata", "scartate")}.
            </strong>
            {preview.already_there > 0 && ` Di quelle riconosciute, ${preview.already_there} ci sono già.`}
          </p>
          {preview.to_save > 0 ? (
            <button className="refresh-btn" onClick={save} disabled={busy !== null}>
              {busy === "saving"
                ? "Salvo le quote e aggiorno l'analisi…"
                : `Salva ${countOf(preview.to_save, "quota", "quote")}`}
            </button>
          ) : (
            <p>Non c&apos;è nessuna quota nuova da salvare.</p>
          )}
          <ImportPreview
            data={preview}
            onAddBookmaker={(name) =>
              run("checking", async () => {
                await addBookmaker(name);
                setPreview(await previewImport(text));
              })
            }
          />
        </section>
      )}

      {saved && <Summary saved={saved} />}

      {past.length > 0 && (
        <>
          <h2 className="section-title">Ultime importazioni</h2>
          <p className="muted">
            Ogni quota resta nello storico con la sua ora di lettura. Vale sempre quella letta per ultima.
          </p>
          <div className="table-scroll">
            <table>
              <thead>
                <tr>
                  <th>Quando</th>
                  <th>Quote salvate</th>
                  <th>C&apos;erano già</th>
                  <th>Scartate</th>
                  <th>Partite create</th>
                </tr>
              </thead>
              <tbody>
                {past.map((p) => (
                  <tr key={p.id}>
                    <td>{formatDateTime(p.imported_at)}</td>
                    <td>{p.saved}</td>
                    <td>{p.already_there}</td>
                    <td>{p.rejected}</td>
                    <td>{p.new_matches}</td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        </>
      )}
    </div>
  );
}
