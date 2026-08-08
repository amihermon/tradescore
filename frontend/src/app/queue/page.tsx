"use client";

import { useEffect, useMemo, useState } from "react";
import { useRouter } from "next/navigation";
import { api, ApiError } from "@/lib/api";
import { REVIEW_STATUSES, REVIEW_STATUS_LABELS, ShipmentQueueRow, ReviewStatus } from "@/lib/types";
import { RiskBadge, StatusBadge } from "@/components/Badge";

type SortKey = "importer_of_record" | "total_value" | "risk_rating" | "line_item_count" | "created_at";

export default function QueuePage() {
  const [rows, setRows] = useState<ShipmentQueueRow[] | null>(null);
  const [error, setError] = useState<string | null>(null);
  const [statusFilter, setStatusFilter] = useState<ReviewStatus | "">("");
  const [sortKey, setSortKey] = useState<SortKey>("created_at");
  const [sortDir, setSortDir] = useState<"asc" | "desc">("desc");
  const router = useRouter();

  useEffect(() => {
    let cancelled = false;
    setRows(null);
    setError(null);
    const qs = statusFilter ? `?status_filter=${statusFilter}` : "";
    api
      .get<ShipmentQueueRow[]>(`/shipments${qs}`)
      .then((data) => {
        if (!cancelled) setRows(data);
      })
      .catch((err) => {
        if (!cancelled) setError(err instanceof ApiError ? err.message : "Failed to load shipments.");
      });
    return () => {
      cancelled = true;
    };
  }, [statusFilter]);

  const sortedRows = useMemo(() => {
    if (!rows) return [];
    const copy = [...rows];
    copy.sort((a, b) => {
      let av: string | number = 0;
      let bv: string | number = 0;
      switch (sortKey) {
        case "importer_of_record":
          av = a.importer_of_record ?? "";
          bv = b.importer_of_record ?? "";
          break;
        case "total_value":
          av = a.total_value ?? 0;
          bv = b.total_value ?? 0;
          break;
        case "risk_rating": {
          const order = { low: 0, medium: 1, high: 2 };
          av = a.risk_rating ? order[a.risk_rating] : -1;
          bv = b.risk_rating ? order[b.risk_rating] : -1;
          break;
        }
        case "line_item_count":
          av = a.line_item_count;
          bv = b.line_item_count;
          break;
        case "created_at":
          av = a.created_at;
          bv = b.created_at;
          break;
      }
      if (av < bv) return sortDir === "asc" ? -1 : 1;
      if (av > bv) return sortDir === "asc" ? 1 : -1;
      return 0;
    });
    return copy;
  }, [rows, sortKey, sortDir]);

  function toggleSort(key: SortKey) {
    if (key === sortKey) {
      setSortDir((d) => (d === "asc" ? "desc" : "asc"));
    } else {
      setSortKey(key);
      setSortDir("asc");
    }
  }

  function sortIndicator(key: SortKey) {
    if (key !== sortKey) return "";
    return sortDir === "asc" ? " ▲" : " ▼";
  }

  return (
    <div>
      <div className="flex items-center justify-between mb-4">
        <div>
          <h1 className="text-xl font-semibold text-slate-900">Shipment Queue</h1>
          <p className="text-sm text-slate-500">
            Classifications, PGA flags, and AD/CVD flags shown here are AI-suggested and pending broker review.
          </p>
        </div>
        <select
          value={statusFilter}
          onChange={(e) => setStatusFilter(e.target.value as ReviewStatus | "")}
          className="rounded-md border border-slate-300 px-3 py-2 text-sm"
        >
          <option value="">All statuses</option>
          {REVIEW_STATUSES.map((s) => (
            <option key={s} value={s}>
              {REVIEW_STATUS_LABELS[s]}
            </option>
          ))}
        </select>
      </div>

      {error && (
        <div className="rounded-md bg-red-50 px-4 py-3 text-sm text-red-700 border border-red-200 mb-4">{error}</div>
      )}

      {!rows && !error && <div className="text-sm text-slate-500">Loading shipments…</div>}

      {rows && rows.length === 0 && (
        <div className="text-sm text-slate-500 border border-dashed border-slate-300 rounded-md p-8 text-center">
          No shipments match this filter.
        </div>
      )}

      {rows && rows.length > 0 && (
        <table>
          <thead>
            <tr>
              <th className="cursor-pointer" onClick={() => toggleSort("importer_of_record")}>
                Importer of Record{sortIndicator("importer_of_record")}
              </th>
              <th>Status</th>
              <th className="cursor-pointer" onClick={() => toggleSort("total_value")}>
                Total Value{sortIndicator("total_value")}
              </th>
              <th className="cursor-pointer" onClick={() => toggleSort("risk_rating")}>
                Risk{sortIndicator("risk_rating")}
              </th>
              <th className="cursor-pointer" onClick={() => toggleSort("line_item_count")}>
                Line Items{sortIndicator("line_item_count")}
              </th>
              <th className="cursor-pointer" onClick={() => toggleSort("created_at")}>
                Created{sortIndicator("created_at")}
              </th>
            </tr>
          </thead>
          <tbody>
            {sortedRows.map((row) => (
              <tr
                key={row.id}
                className="cursor-pointer"
                onClick={() => router.push(`/shipments/${row.id}`)}
              >
                <td className="font-medium text-slate-800">{row.importer_of_record ?? "—"}</td>
                <td>
                  <StatusBadge status={row.review_status} />
                </td>
                <td>
                  {row.total_value != null
                    ? row.total_value.toLocaleString(undefined, { style: "currency", currency: "USD" })
                    : "—"}
                </td>
                <td>
                  <RiskBadge risk={row.risk_rating} />
                </td>
                <td>{row.line_item_count}</td>
                <td>{new Date(row.created_at).toLocaleString()}</td>
              </tr>
            ))}
          </tbody>
        </table>
      )}
    </div>
  );
}
