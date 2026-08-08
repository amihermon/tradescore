"use client";

import { useCallback, useEffect, useState } from "react";
import { useParams, useRouter } from "next/navigation";
import { api, ApiError } from "@/lib/api";
import type {
  FlagAcknowledgeRequest,
  LineItemApproveRequest,
  ShipmentEntry,
} from "@/lib/types";
import { StatusBadge } from "@/components/Badge";
import { HtsSuggestions } from "@/components/shipment/HtsSuggestions";
import { PgaFlagsList } from "@/components/shipment/PgaFlagsList";
import { AdcvdFlagsList } from "@/components/shipment/AdcvdFlagsList";
import { LineItemApproveForm } from "@/components/shipment/LineItemApproveForm";
import { RiskPanel } from "@/components/shipment/RiskPanel";
import { ExportPanel } from "@/components/shipment/ExportPanel";
import { useToast } from "@/components/Toast";

export default function ShipmentDetailPage() {
  const { id } = useParams<{ id: string }>();
  const router = useRouter();
  const { notify } = useToast();

  const [shipment, setShipment] = useState<ShipmentEntry | null>(null);
  const [error, setError] = useState<string | null>(null);
  const [busyId, setBusyId] = useState<string | null>(null);

  const load = useCallback(async () => {
    try {
      const data = await api.get<ShipmentEntry>(`/shipments/${id}`);
      setShipment(data);
    } catch (err) {
      setError(err instanceof ApiError ? err.message : "Failed to load shipment.");
    }
  }, [id]);

  useEffect(() => {
    load();
  }, [load]);

  async function handleApprove(lineItemId: string, body: LineItemApproveRequest) {
    setBusyId(lineItemId);
    try {
      const updated = await api.post<ShipmentEntry>(`/shipments/${id}/line-items/${lineItemId}/approve`, body);
      setShipment(updated);
      notify("success", "Line item decision saved.");
    } catch (err) {
      notify("error", err instanceof ApiError ? err.message : "Failed to save line item decision.");
    } finally {
      setBusyId(null);
    }
  }

  async function handlePgaAck(flagId: string, acknowledged: boolean, overrideReason: string | null) {
    setBusyId(flagId);
    try {
      const body: FlagAcknowledgeRequest = { acknowledged, override_reason: overrideReason };
      const updated = await api.post<ShipmentEntry>(`/shipments/${id}/pga-flags/${flagId}/acknowledge`, body);
      setShipment(updated);
      notify("success", "PGA flag updated.");
    } catch (err) {
      notify("error", err instanceof ApiError ? err.message : "Failed to update PGA flag.");
    } finally {
      setBusyId(null);
    }
  }

  async function handleAdcvdAck(flagId: string, acknowledged: boolean, overrideReason: string | null) {
    setBusyId(flagId);
    try {
      const body: FlagAcknowledgeRequest = { acknowledged, override_reason: overrideReason };
      const updated = await api.post<ShipmentEntry>(`/shipments/${id}/adcvd-flags/${flagId}/acknowledge`, body);
      setShipment(updated);
      notify("success", "AD/CVD flag updated.");
    } catch (err) {
      notify("error", err instanceof ApiError ? err.message : "Failed to update AD/CVD flag.");
    } finally {
      setBusyId(null);
    }
  }

  if (error) {
    return <div className="rounded-md bg-red-50 px-4 py-3 text-sm text-red-700 border border-red-200">{error}</div>;
  }

  if (!shipment) {
    return <div className="text-sm text-slate-500">Loading shipment…</div>;
  }

  return (
    <div className="space-y-6">
      <div>
        <button onClick={() => router.push("/queue")} className="text-xs text-slate-500 hover:underline">
          ← Back to queue
        </button>
        <div className="flex items-center justify-between mt-1">
          <div>
            <h1 className="text-xl font-semibold text-slate-900">
              {shipment.importer_of_record ?? "Unnamed Shipment"}
            </h1>
            <div className="mt-1 flex items-center gap-3 text-sm text-slate-500">
              <StatusBadge status={shipment.review_status} />
              <span>
                {shipment.total_value != null
                  ? shipment.total_value.toLocaleString(undefined, { style: "currency", currency: shipment.currency || "USD" })
                  : "—"}
              </span>
              <span>Seller: {shipment.seller ?? "—"}</span>
              <span>Buyer: {shipment.buyer ?? "—"}</span>
              <span>Incoterms: {shipment.incoterms ?? "—"}</span>
            </div>
          </div>
        </div>
      </div>

      <div className="grid grid-cols-1 gap-4 md:grid-cols-2">
        <RiskPanel riskRating={shipment.risk_rating} riskExplanation={shipment.risk_explanation} />
        <ExportPanel shipmentId={shipment.id} reviewStatus={shipment.review_status} />
      </div>

      <div>
        <h2 className="text-sm font-semibold uppercase text-slate-500 mb-2">
          Line Items ({shipment.line_items.length})
        </h2>
        <div className="space-y-4">
          {shipment.line_items
            .slice()
            .sort((a, b) => a.line_number - b.line_number)
            .map((li) => (
              <div key={li.id} className="rounded-lg border border-slate-200 p-4">
                <div className="flex items-start justify-between gap-4">
                  <div>
                    <div className="text-xs text-slate-400">Line {li.line_number}</div>
                    <div className="font-medium text-slate-900">{li.description}</div>
                    <div className="mt-1 text-sm text-slate-500 space-x-3">
                      <span>
                        Qty: {li.quantity ?? "—"} {li.unit_of_measure ?? ""}
                      </span>
                      <span>Unit price: {li.unit_price != null ? `$${li.unit_price}` : "—"}</span>
                      <span>Origin: {li.country_of_origin ?? "—"}</span>
                    </div>
                  </div>
                </div>

                <div className="mt-4 grid grid-cols-1 gap-4 lg:grid-cols-3">
                  <HtsSuggestions suggestions={li.hts_suggestions} />
                  <PgaFlagsList
                    flags={li.pga_flags}
                    onAcknowledge={handlePgaAck}
                    submittingId={busyId}
                  />
                  <AdcvdFlagsList
                    flags={li.adcvd_flags}
                    onAcknowledge={handleAdcvdAck}
                    submittingId={busyId}
                  />
                </div>

                <div className="mt-4">
                  <LineItemApproveForm
                    lineItem={li}
                    submitting={busyId === li.id}
                    onSubmit={(body) => handleApprove(li.id, body)}
                  />
                </div>
              </div>
            ))}
        </div>
      </div>
    </div>
  );
}
