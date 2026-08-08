"use client";

import { useEffect, useState } from "react";
import { useParams, useRouter } from "next/navigation";
import { api, ApiError } from "@/lib/api";
import type { ClientShipmentSummary } from "@/lib/types";
import { RiskBadge } from "@/components/Badge";

// Client-safe summary: GET /client-portal/shipments/{id}/summary. No HTS
// codes, no confidence scores, no internal jargon -- just a status message,
// risk rating, plain-language risk explanation, and a reassurance note.
export default function ClientShipmentSummaryPage() {
  const { id } = useParams<{ id: string }>();
  const router = useRouter();
  const [summary, setSummary] = useState<ClientShipmentSummary | null>(null);
  const [error, setError] = useState<string | null>(null);

  useEffect(() => {
    api
      .get<ClientShipmentSummary>(`/client-portal/shipments/${id}/summary`)
      .then(setSummary)
      .catch((err) => setError(err instanceof ApiError ? err.message : "Failed to load this shipment's status."));
  }, [id]);

  return (
    <div className="max-w-2xl">
      <button onClick={() => router.push("/client")} className="text-xs text-slate-500 hover:underline">
        ← Back to your shipments
      </button>

      {error && (
        <div className="mt-4 rounded-md bg-red-50 px-4 py-3 text-sm text-red-700 border border-red-200">{error}</div>
      )}

      {!summary && !error && <div className="mt-4 text-sm text-slate-500">Loading status…</div>}

      {summary && (
        <div className="mt-4 rounded-lg border border-slate-200 p-6">
          <div className="flex items-center justify-between">
            <h1 className="text-lg font-semibold text-slate-900">Shipment Status</h1>
            <RiskBadge risk={summary.risk_rating} />
          </div>
          <p className="mt-3 text-base text-slate-800">{summary.status_message}</p>
          {summary.risk_explanation && (
            <p className="mt-3 text-sm text-slate-600">{summary.risk_explanation}</p>
          )}
          <div className="mt-6 rounded-md bg-slate-50 border border-slate-200 p-3 text-xs text-slate-500">
            {summary.note}
          </div>
        </div>
      )}
    </div>
  );
}
