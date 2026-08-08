"use client";

import { useEffect, useState } from "react";
import { useRouter } from "next/navigation";
import { api, ApiError } from "@/lib/api";
import type { ShipmentQueueRow } from "@/lib/types";
import { RiskBadge, StatusBadge } from "@/components/Badge";

// Read-only, non-technical view for CLIENT_READONLY users. No HTS codes,
// no confidence scores -- just their own shipments and plain-language status.
export default function ClientPortalPage() {
  const [rows, setRows] = useState<ShipmentQueueRow[] | null>(null);
  const [error, setError] = useState<string | null>(null);
  const router = useRouter();

  useEffect(() => {
    api
      .get<ShipmentQueueRow[]>("/client-portal/shipments")
      .then(setRows)
      .catch((err) => setError(err instanceof ApiError ? err.message : "Failed to load your shipments."));
  }, []);

  return (
    <div>
      <h1 className="text-xl font-semibold text-slate-900">Your Shipments</h1>
      <p className="text-sm text-slate-500 mb-4">
        A plain-language view of your shipments&apos; status. Your broker reviews and approves every detail before
        anything is filed.
      </p>

      {error && (
        <div className="rounded-md bg-red-50 px-4 py-3 text-sm text-red-700 border border-red-200 mb-4">{error}</div>
      )}

      {!rows && !error && <div className="text-sm text-slate-500">Loading your shipments…</div>}

      {rows && rows.length === 0 && (
        <div className="text-sm text-slate-500 border border-dashed border-slate-300 rounded-md p-8 text-center">
          No shipments on file yet.
        </div>
      )}

      {rows && rows.length > 0 && (
        <div className="space-y-3">
          {rows.map((row) => (
            <button
              key={row.id}
              onClick={() => router.push(`/client/${row.id}`)}
              className="w-full text-left rounded-lg border border-slate-200 p-4 hover:bg-slate-50 flex items-center justify-between"
            >
              <div>
                <div className="font-medium text-slate-900">Shipment for {row.importer_of_record ?? "you"}</div>
                <div className="text-xs text-slate-500 mt-1">Received {new Date(row.created_at).toLocaleDateString()}</div>
              </div>
              <div className="flex items-center gap-3">
                <RiskBadge risk={row.risk_rating} />
                <StatusBadge status={row.review_status} />
              </div>
            </button>
          ))}
        </div>
      )}
    </div>
  );
}
