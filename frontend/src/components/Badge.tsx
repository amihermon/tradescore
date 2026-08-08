import type { ReviewStatus, RiskRating } from "@/lib/types";
import { REVIEW_STATUS_LABELS } from "@/lib/types";

const STATUS_STYLES: Record<ReviewStatus, string> = {
  new: "bg-slate-100 text-slate-700",
  extracted: "bg-slate-100 text-slate-700",
  ai_classified: "bg-blue-50 text-blue-700",
  pga_flagged: "bg-amber-50 text-amber-800",
  pending_broker_review: "bg-amber-100 text-amber-900",
  approved: "bg-green-50 text-green-700",
  exported_to_filing_platform: "bg-indigo-50 text-indigo-700",
};

export function StatusBadge({ status }: { status: ReviewStatus }) {
  return (
    <span
      className={`inline-flex items-center rounded-full px-2 py-0.5 text-xs font-medium whitespace-nowrap ${STATUS_STYLES[status] ?? "bg-slate-100 text-slate-700"}`}
    >
      {REVIEW_STATUS_LABELS[status] ?? status}
    </span>
  );
}

const RISK_STYLES: Record<RiskRating, string> = {
  low: "bg-green-100 text-green-800 border border-green-300",
  medium: "bg-amber-100 text-amber-900 border border-amber-300",
  high: "bg-red-100 text-red-800 border border-red-300",
};

export function RiskBadge({ risk }: { risk: RiskRating | null }) {
  if (!risk) {
    return <span className="inline-flex items-center rounded-full px-2 py-0.5 text-xs font-medium bg-slate-100 text-slate-500">Unrated</span>;
  }
  return (
    <span className={`inline-flex items-center rounded-full px-2 py-0.5 text-xs font-semibold uppercase ${RISK_STYLES[risk]}`}>
      {risk}
    </span>
  );
}
