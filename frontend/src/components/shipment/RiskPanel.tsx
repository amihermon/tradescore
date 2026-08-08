import type { RiskRating } from "@/lib/types";
import { RiskBadge } from "@/components/Badge";

export function RiskPanel({
  riskRating,
  riskExplanation,
}: {
  riskRating: RiskRating | null;
  riskExplanation: string | null;
}) {
  return (
    <div className="rounded-md border border-slate-200 p-4">
      <div className="flex items-center justify-between">
        <h3 className="text-sm font-semibold text-slate-800">Risk Summary</h3>
        <RiskBadge risk={riskRating} />
      </div>
      <p className="mt-2 text-sm text-slate-600">
        {riskExplanation ?? "No risk explanation available yet for this shipment."}
      </p>
    </div>
  );
}
