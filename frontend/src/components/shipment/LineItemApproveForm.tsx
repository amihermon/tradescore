"use client";

import { FormEvent, useMemo, useState } from "react";
import type { LineItem, LineItemApproveRequest } from "@/lib/types";

// The mandatory per-line-item broker sign-off. Mirrors the backend rule in
// POST /shipments/{id}/line-items/{id}/approve: rejecting (approved=false)
// or picking a final_hts_code that isn't one of the AI-suggested codes
// requires override_reason -- enforced here client-side for a fast inline
// error, and again server-side (400) as the real compliance gate.
export function LineItemApproveForm({
  lineItem,
  onSubmit,
  submitting,
}: {
  lineItem: LineItem;
  onSubmit: (body: LineItemApproveRequest) => Promise<void>;
  submitting: boolean;
}) {
  const suggestedCodes = useMemo(
    () => new Set(lineItem.hts_suggestions.map((s) => s.hts_code)),
    [lineItem.hts_suggestions]
  );

  const [decision, setDecision] = useState<"approve" | "reject">(
    lineItem.approved ? "approve" : "approve"
  );
  const [selectedCode, setSelectedCode] = useState<string>(
    lineItem.final_hts_code ?? lineItem.hts_suggestions[0]?.hts_code ?? ""
  );
  const [customCode, setCustomCode] = useState<string>(
    lineItem.final_hts_code && !suggestedCodes.has(lineItem.final_hts_code) ? lineItem.final_hts_code : ""
  );
  const [useCustomCode, setUseCustomCode] = useState<boolean>(
    !!lineItem.final_hts_code && !suggestedCodes.has(lineItem.final_hts_code)
  );
  const [reason, setReason] = useState(lineItem.override_reason ?? "");
  const [error, setError] = useState<string | null>(null);

  const effectiveCode = useCustomCode ? customCode.trim() : selectedCode;
  const isOverrideCode = decision === "approve" && !!effectiveCode && !suggestedCodes.has(effectiveCode);
  const requiresReason = decision === "reject" || isOverrideCode;

  async function handleSubmit(e: FormEvent) {
    e.preventDefault();
    setError(null);

    if (requiresReason && !reason.trim()) {
      setError(
        decision === "reject"
          ? "An override reason is required to reject every AI-suggested classification."
          : "An override reason is required because this code differs from every AI-suggested code."
      );
      return;
    }

    const body: LineItemApproveRequest = {
      approved: decision === "approve",
      final_hts_code: decision === "approve" ? effectiveCode || null : null,
      override_reason: requiresReason ? reason.trim() : null,
    };
    await onSubmit(body);
  }

  return (
    <form onSubmit={handleSubmit} className="rounded-md border border-slate-300 p-3 space-y-3 bg-slate-50">
      <div className="text-xs font-semibold uppercase text-slate-500">Broker Decision</div>

      <div className="flex gap-4 text-sm">
        <label className="flex items-center gap-1.5">
          <input
            type="radio"
            name={`decision-${lineItem.id}`}
            checked={decision === "approve"}
            onChange={() => setDecision("approve")}
          />
          Approve classification
        </label>
        <label className="flex items-center gap-1.5">
          <input
            type="radio"
            name={`decision-${lineItem.id}`}
            checked={decision === "reject"}
            onChange={() => setDecision("reject")}
          />
          Reject all suggestions
        </label>
      </div>

      {decision === "approve" && (
        <div className="space-y-2">
          <label className="block text-xs font-medium text-slate-600">Final HTS code</label>
          {lineItem.hts_suggestions.length > 0 && !useCustomCode && (
            <select
              value={selectedCode}
              onChange={(e) => setSelectedCode(e.target.value)}
              className="w-full rounded-md border border-slate-300 px-2 py-1.5 text-sm font-mono"
            >
              {lineItem.hts_suggestions.map((s) => (
                <option key={s.id} value={s.hts_code}>
                  {s.hts_code} (rank {s.rank}, {Math.round(s.confidence * 100)}% suggested confidence)
                </option>
              ))}
            </select>
          )}
          <label className="flex items-center gap-1.5 text-xs text-slate-600">
            <input
              type="checkbox"
              checked={useCustomCode}
              onChange={(e) => setUseCustomCode(e.target.checked)}
            />
            Use a different code than the AI suggestions
          </label>
          {useCustomCode && (
            <input
              value={customCode}
              onChange={(e) => setCustomCode(e.target.value)}
              placeholder="e.g. 8471.30.0100"
              className="w-full rounded-md border border-slate-300 px-2 py-1.5 text-sm font-mono"
            />
          )}
        </div>
      )}

      {requiresReason && (
        <div>
          <label className="block text-xs font-medium text-slate-600">
            Override reason (required)
          </label>
          <textarea
            value={reason}
            onChange={(e) => setReason(e.target.value)}
            rows={2}
            className="mt-1 w-full rounded-md border border-slate-300 px-2 py-1.5 text-xs"
            placeholder="Explain why the broker is rejecting or changing the AI-suggested classification…"
          />
        </div>
      )}

      {error && <div className="text-xs text-red-600">{error}</div>}

      <div className="flex items-center justify-between">
        <div className="text-xs text-slate-500">
          {lineItem.approved ? (
            <span className="text-green-700 font-medium">Currently approved{lineItem.final_hts_code ? ` — ${lineItem.final_hts_code}` : ""}</span>
          ) : (
            <span>Not yet approved</span>
          )}
        </div>
        <button
          type="submit"
          disabled={submitting}
          className="rounded-md bg-slate-900 px-4 py-1.5 text-sm font-medium text-white hover:bg-slate-800 disabled:opacity-50"
        >
          {submitting ? "Saving…" : decision === "approve" ? "Approve line item" : "Submit rejection"}
        </button>
      </div>
    </form>
  );
}
