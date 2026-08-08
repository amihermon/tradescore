"use client";

import type { PGAFlag } from "@/lib/types";
import { FlagAcknowledge } from "./FlagAcknowledge";

export function PgaFlagsList({
  flags,
  onAcknowledge,
  submittingId,
}: {
  flags: PGAFlag[];
  onAcknowledge: (flagId: string, acknowledged: boolean, overrideReason: string | null) => Promise<void>;
  submittingId: string | null;
}) {
  if (flags.length === 0) {
    return <div className="text-sm text-slate-400 italic">No PGA flags suggested for this line item.</div>;
  }

  return (
    <div className="space-y-3">
      <div className="text-xs font-semibold uppercase text-slate-500">
        Suggested PGA Requirements (pending broker review)
      </div>
      {flags.map((flag) => (
        <div key={flag.id} className="rounded-md border border-amber-200 bg-amber-50/40 p-3">
          <div className="flex items-center justify-between">
            <span className="text-sm font-semibold text-amber-900">{flag.agency}</span>
          </div>
          <p className="mt-1 text-sm text-slate-700">{flag.requirement}</p>
          <p className="mt-1 text-xs text-slate-600">
            Triggered by: <mark>{flag.triggering_language}</mark>
          </p>
          <FlagAcknowledge
            acknowledged={flag.acknowledged}
            overrideReason={flag.override_reason}
            submitting={submittingId === flag.id}
            onSubmit={(ack, reason) => onAcknowledge(flag.id, ack, reason)}
          />
        </div>
      ))}
    </div>
  );
}
