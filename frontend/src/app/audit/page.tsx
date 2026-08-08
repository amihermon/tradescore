"use client";

import { FormEvent, useEffect, useMemo, useState } from "react";
import { API_BASE_URL, api, ApiError, downloadResponse, getStoredToken } from "@/lib/api";
import type { AuditLogEntryOut } from "@/lib/types";

type SortKey = "created_at" | "action" | "entity_type" | "entity_id" | "destination_platform";

export default function AuditPage() {
  const [entries, setEntries] = useState<AuditLogEntryOut[] | null>(null);
  const [error, setError] = useState<string | null>(null);
  const [loading, setLoading] = useState(false);
  const [downloading, setDownloading] = useState(false);

  const [entityType, setEntityType] = useState("");
  const [entityId, setEntityId] = useState("");
  const [action, setAction] = useState("");
  const [since, setSince] = useState("");
  const [until, setUntil] = useState("");
  const [search, setSearch] = useState("");

  const [sortKey, setSortKey] = useState<SortKey>("created_at");
  const [sortDir, setSortDir] = useState<"asc" | "desc">("desc");

  async function runSearch(e?: FormEvent) {
    e?.preventDefault();
    setLoading(true);
    setError(null);
    try {
      const params = new URLSearchParams();
      if (entityType) params.set("entity_type", entityType);
      if (entityId) params.set("entity_id", entityId);
      if (action) params.set("action", action);
      if (since) params.set("since", new Date(since).toISOString());
      if (until) params.set("until", new Date(until).toISOString());
      const qs = params.toString();
      const data = await api.get<AuditLogEntryOut[]>(`/audit${qs ? `?${qs}` : ""}`);
      setEntries(data);
    } catch (err) {
      setError(err instanceof ApiError ? err.message : "Failed to load audit log.");
    } finally {
      setLoading(false);
    }
  }

  useEffect(() => {
    runSearch();
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, []);

  async function handleExportCsv() {
    setDownloading(true);
    try {
      const token = getStoredToken();
      const res = await fetch(`${API_BASE_URL}/audit/export.csv`, {
        headers: token ? { Authorization: `Bearer ${token}` } : undefined,
      });
      if (!res.ok) throw new Error("Export failed");
      await downloadResponse(res, "audit_log.csv");
    } catch {
      setError("Failed to export audit log CSV.");
    } finally {
      setDownloading(false);
    }
  }

  const filteredSorted = useMemo(() => {
    if (!entries) return [];
    let rows = entries;
    if (search.trim()) {
      const q = search.trim().toLowerCase();
      rows = rows.filter(
        (r) =>
          r.action.toLowerCase().includes(q) ||
          r.entity_type.toLowerCase().includes(q) ||
          r.entity_id.toLowerCase().includes(q) ||
          (r.reason ?? "").toLowerCase().includes(q) ||
          (r.destination_platform ?? "").toLowerCase().includes(q)
      );
    }
    const copy = [...rows];
    copy.sort((a, b) => {
      const av = (a[sortKey] ?? "") as string;
      const bv = (b[sortKey] ?? "") as string;
      if (av < bv) return sortDir === "asc" ? -1 : 1;
      if (av > bv) return sortDir === "asc" ? 1 : -1;
      return 0;
    });
    return copy;
  }, [entries, search, sortKey, sortDir]);

  function toggleSort(key: SortKey) {
    if (key === sortKey) {
      setSortDir((d) => (d === "asc" ? "desc" : "asc"));
    } else {
      setSortKey(key);
      setSortDir("desc");
    }
  }

  return (
    <div>
      <div className="flex items-center justify-between mb-4">
        <div>
          <h1 className="text-xl font-semibold text-slate-900">Audit / History</h1>
          <p className="text-sm text-slate-500">
            Every override, acknowledgement, approval, and export is recorded here as evidence of reasonable care.
          </p>
        </div>
        <button
          onClick={handleExportCsv}
          disabled={downloading}
          className="rounded-md border border-slate-300 bg-white px-3 py-2 text-sm font-medium hover:bg-slate-100 disabled:opacity-50"
        >
          {downloading ? "Exporting…" : "Export CSV"}
        </button>
      </div>

      <form onSubmit={runSearch} className="mb-4 grid grid-cols-2 gap-3 md:grid-cols-5 items-end">
        <div>
          <label className="block text-xs font-medium text-slate-600">Entity type</label>
          <input value={entityType} onChange={(e) => setEntityType(e.target.value)} placeholder="line_item"
                 className="mt-1 w-full rounded-md border border-slate-300 px-2 py-1.5 text-sm" />
        </div>
        <div>
          <label className="block text-xs font-medium text-slate-600">Entity ID</label>
          <input value={entityId} onChange={(e) => setEntityId(e.target.value)}
                 className="mt-1 w-full rounded-md border border-slate-300 px-2 py-1.5 text-sm" />
        </div>
        <div>
          <label className="block text-xs font-medium text-slate-600">Action</label>
          <input value={action} onChange={(e) => setAction(e.target.value)} placeholder="line_item.override"
                 className="mt-1 w-full rounded-md border border-slate-300 px-2 py-1.5 text-sm" />
        </div>
        <div>
          <label className="block text-xs font-medium text-slate-600">Since</label>
          <input type="datetime-local" value={since} onChange={(e) => setSince(e.target.value)}
                 className="mt-1 w-full rounded-md border border-slate-300 px-2 py-1.5 text-sm" />
        </div>
        <div>
          <label className="block text-xs font-medium text-slate-600">Until</label>
          <input type="datetime-local" value={until} onChange={(e) => setUntil(e.target.value)}
                 className="mt-1 w-full rounded-md border border-slate-300 px-2 py-1.5 text-sm" />
        </div>
        <div className="col-span-2 md:col-span-3">
          <label className="block text-xs font-medium text-slate-600">Search results (client-side)</label>
          <input value={search} onChange={(e) => setSearch(e.target.value)} placeholder="Filter loaded results…"
                 className="mt-1 w-full rounded-md border border-slate-300 px-2 py-1.5 text-sm" />
        </div>
        <div className="col-span-2 md:col-span-2 flex justify-end">
          <button type="submit" disabled={loading}
                  className="rounded-md bg-slate-900 px-4 py-2 text-sm font-medium text-white hover:bg-slate-800 disabled:opacity-50">
            {loading ? "Searching…" : "Search"}
          </button>
        </div>
      </form>

      {error && (
        <div className="rounded-md bg-red-50 px-4 py-3 text-sm text-red-700 border border-red-200 mb-4">{error}</div>
      )}

      {!entries && !error && <div className="text-sm text-slate-500">Loading audit log…</div>}

      {entries && filteredSorted.length === 0 && (
        <div className="text-sm text-slate-500 border border-dashed border-slate-300 rounded-md p-8 text-center">
          No audit entries match this filter.
        </div>
      )}

      {entries && filteredSorted.length > 0 && (
        <table>
          <thead>
            <tr>
              <th className="cursor-pointer" onClick={() => toggleSort("created_at")}>Timestamp</th>
              <th className="cursor-pointer" onClick={() => toggleSort("action")}>Action</th>
              <th className="cursor-pointer" onClick={() => toggleSort("entity_type")}>Entity Type</th>
              <th className="cursor-pointer" onClick={() => toggleSort("entity_id")}>Entity ID</th>
              <th>Reason</th>
              <th className="cursor-pointer" onClick={() => toggleSort("destination_platform")}>Destination</th>
            </tr>
          </thead>
          <tbody>
            {filteredSorted.map((row) => (
              <tr key={row.id}>
                <td className="whitespace-nowrap">{new Date(row.created_at).toLocaleString()}</td>
                <td className="font-mono text-xs">{row.action}</td>
                <td>{row.entity_type}</td>
                <td className="font-mono text-xs">{row.entity_id}</td>
                <td className="max-w-xs">{row.reason ?? "—"}</td>
                <td>{row.destination_platform ?? "—"}</td>
              </tr>
            ))}
          </tbody>
        </table>
      )}
    </div>
  );
}
