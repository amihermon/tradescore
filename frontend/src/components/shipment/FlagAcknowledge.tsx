"use client";

import { FormEvent, useState } from "react";

// Shared acknowledge/override control for both PGA flags and AD/CVD flags.
// Backend rule (mirrored here for a good UX, but still enforced server-side):
// dismissing (acknowledged=false) requires an override_reason.
export function FlagAcknowledge({
  acknowledged,
  overrideReason,
  onSubmit,
  submitting,
}: {
  acknowledged: boolean;
  overrideReason: string | null;
  onSubmit: (acknowledged: boolean, overrideReason: string | null) => Promise<void>;
  submitting: boolean;
}) {
  const [reason, setReason] = useState(overrideReason ?? "");
  const [error, setError] = useState<string | null>(null);
  const [mode, setMode] = useState<"acknowledge" | "dismiss" | null>(null);

  async function handleAcknowledge() {
    setError(null);
    setMode("acknowledge");
    try {
      await onSubmit(true, null);
    } finally {
      setMode(null);
    }
  }

  async function handleDismiss(e: FormEvent) {
    e.preventDefault();
    if (!reason.trim()) {
      setError("An override reason is required to dismiss this suggested flag.");
      return;
    }
    setError(null);
    setMode("dismiss");
    try {
      await onSubmit(false, reason.trim());
    } finally {
      setMode(null);
    }
  }

  if (acknowledged) {
    return (
      <div className="text-xs text-green-700 font-medium">
        Acknowledged{overrideReason ? ` — override reason: “${overrideReason}”` : ""}
      </div>
    );
  }

  return (
    <form className="mt-2 space-y-2" onSubmit={handleDismiss}>
      <div className="flex gap-2">
        <button
          type="button"
          disabled={submitting}
          onClick={handleAcknowledge}
          className="rounded-md bg-slate-900 px-3 py-1.5 text-xs font-medium text-white hover:bg-slate-800 disabled:opacity-50"
        >
          {mode === "acknowledge" && submitting ? "Acknowledging…" : "Acknowledge"}
        </button>
      </div>
      <div>
        <label className="block text-xs font-medium text-slate-600">
          Override reason (required to dismiss instead of acknowledging)
        </label>
        <textarea
          value={reason}
          onChange={(e) => setReason(e.target.value)}
          rows={2}
          className="mt-1 w-full rounded-md border border-slate-300 px-2 py-1 text-xs"
          placeholder="e.g. This item is not subject to this agency's requirement because…"
        />
        {error && <div className="mt-1 text-xs text-red-600">{error}</div>}
        <button
          type="submit"
          disabled={submitting}
          className="mt-1 rounded-md border border-red-300 bg-red-50 px-3 py-1.5 text-xs font-medium text-red-700 hover:bg-red-100 disabled:opacity-50"
        >
          {mode === "dismiss" && submitting ? "Dismissing…" : "Dismiss with reason"}
        </button>
      </div>
    </form>
  );
}
