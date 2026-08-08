"use client";

import { useState } from "react";
import type { HTSSuggestion } from "@/lib/types";

// Renders the AI-suggested HTS codes for a line item. Everything here is
// framed as "suggested" -- confidence is a model score, not a legal
// determination, and every code is backed by a citation excerpt so it reads
// as "sourced from X" rather than a bare AI claim.
export function HtsSuggestions({ suggestions }: { suggestions: HTSSuggestion[] }) {
  if (suggestions.length === 0) {
    return <div className="text-sm text-slate-400 italic">No HTS suggestions yet.</div>;
  }

  const sorted = [...suggestions].sort((a, b) => a.rank - b.rank);

  return (
    <div className="space-y-2">
      <div className="text-xs font-semibold uppercase text-slate-500">Suggested HTS Codes (pending broker review)</div>
      {sorted.map((s) => (
        <SuggestionRow key={s.id} suggestion={s} />
      ))}
    </div>
  );
}

function SuggestionRow({ suggestion }: { suggestion: HTSSuggestion }) {
  const [expanded, setExpanded] = useState(false);
  const pct = Math.round(suggestion.confidence * 100);

  return (
    <div className="rounded-md border border-slate-200 p-3">
      <div className="flex items-center justify-between gap-3">
        <div className="flex items-center gap-2">
          <span className="text-xs font-semibold text-slate-400">#{suggestion.rank}</span>
          <span className="font-mono text-sm font-semibold text-slate-900">{suggestion.hts_code}</span>
        </div>
        <div className="flex items-center gap-2 w-40">
          <div className="flex-1 h-2 rounded-full bg-slate-100 overflow-hidden">
            <div
              className="h-full bg-blue-500"
              style={{ width: `${pct}%` }}
              aria-label={`Model confidence ${pct}%`}
            />
          </div>
          <span className="text-xs text-slate-500 tabular-nums w-9 text-right">{pct}%</span>
        </div>
      </div>
      <p className="mt-2 text-sm text-slate-600">{suggestion.rationale}</p>
      <button
        type="button"
        onClick={() => setExpanded((v) => !v)}
        className="mt-2 text-xs font-medium text-blue-700 hover:underline"
      >
        {expanded ? "Hide source" : "Show source"}
      </button>
      {expanded && (
        <blockquote className="mt-2 border-l-2 border-slate-300 pl-3 text-xs text-slate-600 italic">
          “{suggestion.citation_excerpt}”
          <div className="mt-1 not-italic text-[11px] text-slate-400">
            Source: {suggestion.citation_source_type} · {suggestion.citation_source_id}
          </div>
        </blockquote>
      )}
    </div>
  );
}
