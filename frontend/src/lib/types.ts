// Mirrors backend/app/schemas/shipment.py, auth.py, and the
// ReviewStatus / RiskRating enums in backend/app/models/shipment.py.
// All classification / PGA / AD-CVD data below is a *suggestion* pending
// broker review -- never a determination -- per the platform's compliance
// framing. Keep that language intact anywhere these types are rendered.

export type ReviewStatus =
  | "new"
  | "extracted"
  | "ai_classified"
  | "pga_flagged"
  | "pending_broker_review"
  | "approved"
  | "exported_to_filing_platform";

export const REVIEW_STATUSES: ReviewStatus[] = [
  "new",
  "extracted",
  "ai_classified",
  "pga_flagged",
  "pending_broker_review",
  "approved",
  "exported_to_filing_platform",
];

export const REVIEW_STATUS_LABELS: Record<ReviewStatus, string> = {
  new: "New",
  extracted: "Extracted",
  ai_classified: "AI Classified (suggested)",
  pga_flagged: "PGA Flagged (suggested)",
  pending_broker_review: "Pending Broker Review",
  approved: "Approved",
  exported_to_filing_platform: "Exported to Filing Platform",
};

export type RiskRating = "low" | "medium" | "high";

export type UserRole = "admin" | "broker" | "analyst" | "client_readonly";

export interface HTSSuggestion {
  id: string;
  rank: number;
  hts_code: string;
  confidence: number; // 0..1, model confidence -- not a legal determination
  rationale: string;
  citation_source_type: string;
  citation_source_id: string;
  citation_excerpt: string;
}

export interface PGAFlag {
  id: string;
  agency: string;
  requirement: string;
  triggering_language: string;
  acknowledged: boolean;
  override_reason: string | null;
}

export interface ADCVDFlag {
  id: string;
  case_number: string;
  order_title: string;
  scope_citation: string;
  confidence: number;
  acknowledged: boolean;
  override_reason: string | null;
}

export interface LineItem {
  id: string;
  line_number: number;
  description: string;
  quantity: number | null;
  unit_of_measure: string | null;
  unit_price: number | null;
  country_of_origin: string | null;
  approved: boolean;
  override_reason: string | null;
  final_hts_code: string | null;
  hts_suggestions: HTSSuggestion[];
  pga_flags: PGAFlag[];
  adcvd_flags: ADCVDFlag[];
}

export interface ShipmentEntry {
  id: string;
  importer_of_record: string | null;
  seller: string | null;
  buyer: string | null;
  incoterms: string | null;
  total_value: number | null;
  currency: string;
  review_status: ReviewStatus;
  risk_rating: RiskRating | null;
  risk_explanation: string | null;
  created_at: string;
  line_items: LineItem[];
}

export interface ShipmentQueueRow {
  id: string;
  importer_of_record: string | null;
  total_value: number | null;
  review_status: ReviewStatus;
  risk_rating: RiskRating | null;
  line_item_count: number;
  created_at: string;
}

export interface LineItemApproveRequest {
  approved: boolean;
  final_hts_code?: string | null;
  override_reason?: string | null;
}

export interface FlagAcknowledgeRequest {
  acknowledged: boolean;
  override_reason?: string | null;
}

export interface AuditLogEntryOut {
  id: string;
  user_id: string | null;
  action: string;
  entity_type: string;
  entity_id: string;
  payload: Record<string, unknown>;
  reason: string | null;
  destination_platform: string | null;
  created_at: string;
}

export interface PGATrigger {
  id: string;
  agency: string;
  keyword_pattern: string;
  hts_prefix: string | null;
  requirement: string;
  requirement_detail: string;
  source_url: string | null;
  is_active: boolean;
}

export type PGATriggerIn = Omit<PGATrigger, "id">;

export interface ClientShipmentSummary {
  shipment_id: string;
  status_message: string;
  risk_rating: RiskRating | null;
  risk_explanation: string | null;
  note: string;
}

export interface TokenResponse {
  access_token: string;
  token_type: string;
}
