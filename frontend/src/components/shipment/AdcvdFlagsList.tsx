"use client";

import type { ADCVDFlag } from "@/lib/types";
import { FlagAcknowledge } from "./FlagAcknowledge";

export function AdcvdFlagsList({
  flags,
  onAcknowledge,
  submittingId,
}: {
  flags: ADCVDFlag[];
  onAcknowledge: (flagId: string, acknowledged: boolean, overrideReason: string | null) => Promise<void>;
  submittingId: string | null;
}) {
  if (flags.length === 0) {
    return <div className="text-sm text-slate-400 italic">No AD/CVD exposure suggested for this line item.</div>;
  }

  return (
    <div className="space-y-3">
      <div className="text-xs font-semibold uppercase text-slate-500">
        Suggested AD/CVD Exposure (pending broker review)
      </div>
      {flags.map((flag) => (
        <div key={flag.id} className="rounded-md border border-red-200 bg-red-50/40 p-3">
          <div className="flex items-center justify-between">
            <span className="text-sm font-semibold text-red-900">{flag.case_number}</span>
            <span className="text-xs text-slate-500 tabular-nums">
              {Math.round(flag.confidence * 100)}% confidence
            </span>
          </div>
          <p className="mt-1 text-sm text-slate-700">{flag.order_title}</p>
          <blockquote className="mt-1 border-l-2 border-slate-300 pl-3 text-xs italic text-slate-600">
            “{flag.scope_citation}”
          </blockquote>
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
