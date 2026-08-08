"use client";

import { useState } from "react";
import { API_BASE_URL, downloadResponse, getStoredToken } from "@/lib/api";
import { useToast } from "@/components/Toast";
import type { ReviewStatus } from "@/lib/types";

const PLATFORMS: { id: string; label: string }[] = [
  { id: "cargowise", label: "CargoWise" },
  { id: "descartes", label: "Descartes" },
  { id: "webhook", label: "Webhook" },
];

// The only path by which an approved shipment leaves this platform toward a
// broker's filing system (see backend/app/api/integration.py). Deliberately
// gated on review_status === "approved" -- every line item must already
// carry a recorded broker approval. There is no auto-file / one-click
// export-without-review action anywhere in this UI.
export function ExportPanel({ shipmentId, reviewStatus }: { shipmentId: string; reviewStatus: ReviewStatus }) {
  const [pending, setPending] = useState<string | null>(null);
  const { notify } = useToast();
  const isApproved = reviewStatus === "approved" || reviewStatus === "exported_to_filing_platform";

  async function handleExport(platform: string) {
    setPending(platform);
    try {
      const token = getStoredToken();
      const res = await fetch(
        `${API_BASE_URL}/integration/shipments/${shipmentId}/export?platform=${encodeURIComponent(platform)}`,
        {
          method: "POST",
          headers: token ? { Authorization: `Bearer ${token}` } : undefined,
        }
      );

      if (!res.ok) {
        let detail = res.statusText;
        try {
          const body = await res.json();
          detail = body.detail ?? detail;
        } catch {
          // ignore
        }
        notify("error", `Export to ${platform} failed: ${detail}`);
        return;
      }

      const contentType = res.headers.get("content-type") || "";
      if (contentType.includes("application/json")) {
        const data = await res.json();
        notify(
          data.delivered ? "success" : "error",
          data.delivered
            ? `Delivered to ${data.destination_platform}.`
            : `Export to ${data.destination_platform ?? platform} did not deliver: ${data.detail ?? ""}`
        );
      } else {
        await downloadResponse(res, `${platform}_export`);
        notify("success", `${platform} export file downloaded.`);
      }
    } catch (err) {
      notify("error", `Export to ${platform} failed unexpectedly.`);
    } finally {
      setPending(null);
    }
  }

  return (
    <div className="rounded-md border border-slate-200 p-4">
      <h3 className="text-sm font-semibold text-slate-800">Export to Filing Platform</h3>
      {!isApproved && (
        <p className="mt-1 text-xs text-amber-700">
          Export is disabled until every line item on this shipment has been broker-approved (current status:{" "}
          {reviewStatus}).
        </p>
      )}
      <div className="mt-3 flex flex-wrap gap-2">
        {PLATFORMS.map((p) => (
          <button
            key={p.id}
            type="button"
            disabled={!isApproved || pending === p.id}
            title={
              !isApproved
                ? "Every line item must be broker-approved before this shipment can be exported."
                : `Export this shipment to ${p.label}`
            }
            onClick={() => handleExport(p.id)}
            className="rounded-md border border-slate-300 bg-white px-3 py-1.5 text-sm font-medium text-slate-800 hover:bg-slate-100 disabled:cursor-not-allowed disabled:opacity-40"
          >
            {pending === p.id ? "Exporting…" : `Export to ${p.label}`}
          </button>
        ))}
      </div>
    </div>
  );
}
