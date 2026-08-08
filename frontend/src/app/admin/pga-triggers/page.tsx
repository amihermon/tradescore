"use client";

import { FormEvent, useEffect, useState } from "react";
import { api, ApiError } from "@/lib/api";
import type { PGATrigger, PGATriggerIn } from "@/lib/types";
import { useToast } from "@/components/Toast";

const EMPTY_FORM: PGATriggerIn = {
  agency: "",
  keyword_pattern: "",
  hts_prefix: "",
  requirement: "",
  requirement_detail: "",
  source_url: "",
  is_active: true,
};

export default function PgaTriggersAdminPage() {
  const [triggers, setTriggers] = useState<PGATrigger[] | null>(null);
  const [error, setError] = useState<string | null>(null);
  const [editingId, setEditingId] = useState<string | null>(null);
  const [showForm, setShowForm] = useState(false);
  const [form, setForm] = useState<PGATriggerIn>(EMPTY_FORM);
  const [saving, setSaving] = useState(false);
  const { notify } = useToast();

  async function load() {
    setError(null);
    try {
      const data = await api.get<PGATrigger[]>("/admin/pga-triggers");
      setTriggers(data);
    } catch (err) {
      setError(err instanceof ApiError ? err.message : "Failed to load PGA triggers.");
    }
  }

  useEffect(() => {
    load();
  }, []);

  function openCreate() {
    setForm(EMPTY_FORM);
    setEditingId(null);
    setShowForm(true);
  }

  function openEdit(t: PGATrigger) {
    setForm({
      agency: t.agency,
      keyword_pattern: t.keyword_pattern,
      hts_prefix: t.hts_prefix ?? "",
      requirement: t.requirement,
      requirement_detail: t.requirement_detail,
      source_url: t.source_url ?? "",
      is_active: t.is_active,
    });
    setEditingId(t.id);
    setShowForm(true);
  }

  async function handleSubmit(e: FormEvent) {
    e.preventDefault();
    setSaving(true);
    try {
      const body: PGATriggerIn = {
        ...form,
        hts_prefix: form.hts_prefix || null,
        source_url: form.source_url || null,
      };
      if (editingId) {
        await api.put(`/admin/pga-triggers/${editingId}`, body);
        notify("success", "PGA trigger updated.");
      } else {
        await api.post("/admin/pga-triggers", body);
        notify("success", "PGA trigger created.");
      }
      setShowForm(false);
      await load();
    } catch (err) {
      notify("error", err instanceof ApiError ? err.message : "Failed to save PGA trigger.");
    } finally {
      setSaving(false);
    }
  }

  async function handleDeactivate(t: PGATrigger) {
    if (!confirm(`Deactivate the "${t.requirement}" trigger for ${t.agency}?`)) return;
    try {
      await api.delete(`/admin/pga-triggers/${t.id}`);
      notify("success", "PGA trigger deactivated.");
      await load();
    } catch (err) {
      notify("error", err instanceof ApiError ? err.message : "Failed to deactivate PGA trigger.");
    }
  }

  return (
    <div>
      <div className="flex items-center justify-between mb-4">
        <div>
          <h1 className="text-xl font-semibold text-slate-900">PGA Trigger Rules</h1>
          <p className="text-sm text-slate-500">
            Keyword/HTS-prefix rules that generate suggested PGA flags for broker review. Deleting deactivates a
            rule rather than hard-deleting it, since prior AI suggestions may still reference it for audit purposes.
          </p>
        </div>
        <button
          onClick={openCreate}
          className="rounded-md bg-slate-900 px-4 py-2 text-sm font-medium text-white hover:bg-slate-800"
        >
          Add trigger
        </button>
      </div>

      {error && (
        <div className="rounded-md bg-red-50 px-4 py-3 text-sm text-red-700 border border-red-200 mb-4">{error}</div>
      )}

      {showForm && (
        <form onSubmit={handleSubmit} className="mb-6 rounded-md border border-slate-300 p-4 space-y-3 bg-slate-50">
          <h2 className="text-sm font-semibold text-slate-800">{editingId ? "Edit trigger" : "New trigger"}</h2>
          <div className="grid grid-cols-2 gap-3">
            <Field label="Agency" value={form.agency} onChange={(v) => setForm({ ...form, agency: v })} required />
            <Field label="HTS prefix (optional)" value={form.hts_prefix ?? ""} onChange={(v) => setForm({ ...form, hts_prefix: v })} />
            <Field label="Keyword pattern" value={form.keyword_pattern} onChange={(v) => setForm({ ...form, keyword_pattern: v })} required className="col-span-2" />
            <Field label="Requirement" value={form.requirement} onChange={(v) => setForm({ ...form, requirement: v })} required className="col-span-2" />
            <TextArea label="Requirement detail" value={form.requirement_detail} onChange={(v) => setForm({ ...form, requirement_detail: v })} required className="col-span-2" />
            <Field label="Source URL (optional)" value={form.source_url ?? ""} onChange={(v) => setForm({ ...form, source_url: v })} className="col-span-2" />
            <label className="flex items-center gap-2 text-sm col-span-2">
              <input
                type="checkbox"
                checked={form.is_active}
                onChange={(e) => setForm({ ...form, is_active: e.target.checked })}
              />
              Active
            </label>
          </div>
          <div className="flex gap-2">
            <button
              type="submit"
              disabled={saving}
              className="rounded-md bg-slate-900 px-4 py-2 text-sm font-medium text-white hover:bg-slate-800 disabled:opacity-50"
            >
              {saving ? "Saving…" : "Save"}
            </button>
            <button
              type="button"
              onClick={() => setShowForm(false)}
              className="rounded-md border border-slate-300 px-4 py-2 text-sm font-medium hover:bg-slate-100"
            >
              Cancel
            </button>
          </div>
        </form>
      )}

      {!triggers && !error && <div className="text-sm text-slate-500">Loading PGA triggers…</div>}

      {triggers && (
        <table>
          <thead>
            <tr>
              <th>Agency</th>
              <th>Keyword pattern</th>
              <th>HTS prefix</th>
              <th>Requirement</th>
              <th>Active</th>
              <th></th>
            </tr>
          </thead>
          <tbody>
            {triggers.map((t) => (
              <tr key={t.id}>
                <td className="font-medium">{t.agency}</td>
                <td className="font-mono text-xs">{t.keyword_pattern}</td>
                <td className="font-mono text-xs">{t.hts_prefix ?? "—"}</td>
                <td>
                  <div>{t.requirement}</div>
                  <div className="text-xs text-slate-500">{t.requirement_detail}</div>
                </td>
                <td>
                  <span className={`text-xs font-medium ${t.is_active ? "text-green-700" : "text-slate-400"}`}>
                    {t.is_active ? "Active" : "Inactive"}
                  </span>
                </td>
                <td className="whitespace-nowrap">
                  <button onClick={() => openEdit(t)} className="text-xs font-medium text-blue-700 hover:underline mr-3">
                    Edit
                  </button>
                  {t.is_active && (
                    <button onClick={() => handleDeactivate(t)} className="text-xs font-medium text-red-600 hover:underline">
                      Deactivate
                    </button>
                  )}
                </td>
              </tr>
            ))}
          </tbody>
        </table>
      )}
    </div>
  );
}

function Field({
  label,
  value,
  onChange,
  required,
  className,
}: {
  label: string;
  value: string;
  onChange: (v: string) => void;
  required?: boolean;
  className?: string;
}) {
  return (
    <div className={className}>
      <label className="block text-xs font-medium text-slate-600">{label}</label>
      <input
        value={value}
        required={required}
        onChange={(e) => onChange(e.target.value)}
        className="mt-1 w-full rounded-md border border-slate-300 px-2 py-1.5 text-sm"
      />
    </div>
  );
}

function TextArea({
  label,
  value,
  onChange,
  required,
  className,
}: {
  label: string;
  value: string;
  onChange: (v: string) => void;
  required?: boolean;
  className?: string;
}) {
  return (
    <div className={className}>
      <label className="block text-xs font-medium text-slate-600">{label}</label>
      <textarea
        value={value}
        required={required}
        rows={2}
        onChange={(e) => onChange(e.target.value)}
        className="mt-1 w-full rounded-md border border-slate-300 px-2 py-1.5 text-sm"
      />
    </div>
  );
}
