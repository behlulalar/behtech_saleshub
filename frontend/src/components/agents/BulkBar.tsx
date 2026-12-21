import { useEffect, useRef, useState } from "react";
import { api } from "../../api";
import { Loader2 } from "../../ui-icons";
import type { AgentFindingItem, FindingType } from "../../types";

/** Gelen kutusu sekmesinde toplu seçim: seçilenleri onayla ya da nedeniyle reddet (her işlem onay ister). */

const APPROVE_EFFECT: Partial<Record<FindingType, string>> = {
  lead_candidate: "Adaylar müşteri listesine eklenir.",
  followup_task:
    "Her biri için görev açılır ve mesaj taslağı müşteri kaydına not düşülür; hiçbir mesaj gönderilmez.",
  market_note: "Notlar Rakipler sekmesine bilgi kartı olarak geçer.",
  message_draft: "Müşteriye bağlı taslaklar kaydına not düşülür; pazarlama taslakları için size görev açılır. Hiçbiri gönderilmez.",
  segment_suggestion: "Hedefler müşteri avcısının listesine eklenir.",
  close_lead: "Müşteriler “Demodan sonra dönmedi” nedeniyle Olumsuz olarak kapatılır.",
};

type Failure = { id: number; title: string; detail: string };

interface Props {
  findings: AgentFindingItem[];
  selected: Set<number>;
  onSelect: (next: Set<number>) => void;
  rejectReasons: { id: string; label: string }[];
  onDone: (doneIds: number[]) => Promise<void> | void;
}

export default function BulkBar({
  findings,
  selected,
  onSelect,
  rejectReasons,
  onDone,
}: Props) {
  const [mode, setMode] = useState<"approve" | "reject" | null>(null);
  const [reason, setReason] = useState(rejectReasons[0]?.id ?? "diger");
  const [busy, setBusy] = useState(false);
  const [result, setResult] = useState<{
    action: "approve" | "reject";
    done: number;
    failed: Failure[];
  } | null>(null);
  const [error, setError] = useState("");
  const allRef = useRef<HTMLInputElement>(null);

  const ids = findings.filter((f) => selected.has(f.id)).map((f) => f.id);
  const count = ids.length;
  const all = count > 0 && count === findings.length;

  useEffect(() => {
    if (allRef.current) allRef.current.indeterminate = count > 0 && !all;
  }, [count, all]);

  useEffect(() => {
    if (count === 0) setMode(null);
  }, [count]);

  const types = new Set(
    findings.filter((f) => selected.has(f.id)).map((f) => f.type),
  );
  const effects = [...types].map((t) => APPROVE_EFFECT[t]).filter(Boolean);

  const run = async () => {
    if (!mode || !count) return;
    setBusy(true);
    setError("");
    try {
      const out = await api.bulkDecideFindings(
        mode,
        ids,
        mode === "reject" ? reason : "",
        "Toplu işlem",
      );
      setResult({ action: mode, done: out.done.length, failed: out.failed });
      setMode(null);
      await onDone(out.done);
    } catch (e: unknown) {
      setError(e instanceof Error ? e.message : "İşlem yapılamadı");
    } finally {
      setBusy(false);
    }
  };

  return (
    <div className="space-y-2">
      {findings.length ? (
        <div className="flex min-h-[34px] flex-wrap items-center gap-x-3 gap-y-2 text-sm">
          <label className="inline-flex cursor-pointer items-center gap-2 text-surface-800/75">
            <input
              ref={allRef}
              type="checkbox"
              className="h-4 w-4 accent-surface-900"
              checked={all}
              onChange={() =>
                onSelect(all ? new Set() : new Set(findings.map((f) => f.id)))
              }
            />
            {count ? `${count} seçili` : "Tümünü seç"}
          </label>
          {count ? (
            <div className="ml-auto flex items-center gap-2">
              <button
                type="button"
                onClick={() => {
                  setResult(null);
                  setMode("reject");
                }}
                className="rounded-md border border-surface-200 bg-white px-3 py-1.5 text-surface-900 hover:border-surface-300"
              >
                Reddet ({count})
              </button>
              <button
                type="button"
                onClick={() => {
                  setResult(null);
                  setMode("approve");
                }}
                className="rounded-md bg-surface-900 px-3 py-1.5 font-medium text-white hover:bg-surface-800"
              >
                Onayla ({count})
              </button>
            </div>
          ) : null}
        </div>
      ) : null}

      {mode ? (
        <div
          role="alertdialog"
          aria-label={mode === "approve" ? "Toplu onay" : "Toplu ret"}
          className={`rounded-lg border px-3 py-2.5 text-sm ${
            mode === "approve"
              ? "border-surface-200 bg-surface-50"
              : "border-rose-200 bg-rose-50"
          }`}
        >
          <p className="font-medium text-surface-900">
            {count} öneri {mode === "approve" ? "onaylansın" : "reddedilsin"}{" "}
            mı?
          </p>
          {mode === "approve" ? (
            effects.map((e) => (
              <p key={e} className="mt-0.5 text-xs text-surface-800/70">
                {e}
              </p>
            ))
          ) : (
            <div className="mt-1.5 flex flex-wrap items-center gap-2">
              <label
                htmlFor="bulk-reason"
                className="text-xs text-surface-800/70"
              >
                Neden
              </label>
              <select
                id="bulk-reason"
                value={reason}
                onChange={(e) => setReason(e.target.value)}
                className="rounded-md border border-surface-200 bg-white py-1 pl-2 text-sm"
              >
                {rejectReasons.map((r) => (
                  <option key={r.id} value={r.id}>
                    {r.label}
                  </option>
                ))}
              </select>
              <span className="text-xs text-surface-800/60">
                Reddedilenler bir daha önerilmez.
              </span>
            </div>
          )}
          {error ? <p className="mt-1 text-xs text-rose-700">{error}</p> : null}
          <div className="mt-2 flex justify-end gap-2">
            <button
              type="button"
              onClick={() => setMode(null)}
              disabled={busy}
              className="rounded-md px-2.5 py-1 text-surface-800/75 hover:bg-white"
            >
              Vazgeç
            </button>
            <button
              type="button"
              onClick={() => void run()}
              disabled={busy}
              className={`inline-flex items-center gap-1.5 rounded-md px-2.5 py-1 font-medium text-white disabled:opacity-60 ${
                mode === "approve"
                  ? "bg-surface-900 hover:bg-surface-800"
                  : "bg-rose-700 hover:bg-rose-800"
              }`}
            >
              {busy ? <Loader2 size={13} className="animate-spin" /> : null}
              {mode === "approve" ? "Onayla" : "Reddet"}
            </button>
          </div>
        </div>
      ) : null}

      {result ? (
        <div className="rounded-lg border border-surface-200 bg-white px-3 py-2 text-sm">
          <div className="flex items-start justify-between gap-3">
            <p className="text-surface-900">
              {result.done} öneri{" "}
              {result.action === "approve" ? "onaylandı" : "reddedildi"}.
              {result.failed.length
                ? ` ${result.failed.length} öneri ${result.action === "approve" ? "onaylanamadı" : "reddedilemedi"}; listede duruyor:`
                : ""}
            </p>
            <button
              type="button"
              onClick={() => setResult(null)}
              className="text-xs text-surface-800/60 hover:text-surface-900"
            >
              Kapat
            </button>
          </div>
          {result.failed.length ? (
            <ul className="mt-1 space-y-0.5 text-xs text-surface-800/75">
              {result.failed.map((f) => (
                <li key={f.id}>
                  <span className="font-medium text-surface-900">
                    {f.title || `#${f.id}`}
                  </span>{" "}
                  — {f.detail}
                </li>
              ))}
            </ul>
          ) : null}
        </div>
      ) : null}
    </div>
  );
}
