/**
 * TypeScript contract types aligned with `docs/openapi.json` and `backend/app/schemas/`.
 * Never compute classification verdicts in the browser; always treat backend values as authoritative.
 */

export type Classification = 'CONFIRMED' | 'UNCLEAR'
export type RequirementKind =
  | 'feature'
  | 'deliverable'
  | 'technology'
  | 'content'
  | 'budget'
  | 'payment'
  | 'timeline'
  | 'support'
  | 'other'
export type Responsibility = 'client' | 'freelancer' | 'unspecified'
export type SourceKind =
  'CLIENT_QUOTE' | 'CLIENT_RESPONSE' | 'AI_SUGGESTION' | 'HUMAN_EDIT' | 'SYSTEM_DERIVED'
export type Priority = 'critical' | 'high' | 'medium'
export type Impact = 'scope' | 'timeline' | 'cost' | 'quality' | 'legal'
export type DecisionStatus = 'RESOLVED' | 'UNCLEAR' | 'MISSING' | 'NOT_APPLICABLE'
export type ProjectType = 'website' | 'branding' | 'web_app'
export type ReviewStatus = 'PENDING' | 'APPROVED' | 'REJECTED' | 'NEEDS_REVISION'
export type ReadinessState =
  'NOT_READY_TO_QUOTE' | 'READY_FOR_PRELIMINARY_ESTIMATION' | 'READY_FOR_CONFIRMED_SCOPING'

export interface HealthResponse {
  status: 'ok'
  service: string
  version: string
  environment: string
}

export interface Evidence {
  source_id: string
  quote: string
  start: number
  end: number
  exact: boolean
  context: string
}

export interface Finding {
  rule_id: string
  rule_name: string
  trigger: string
  explanation: string
  resulting_status: Classification
  resolution: string
}

export interface Decision {
  id: string
  name: string
  explanation: string
  priority: Priority
  impacts: Impact[]
  trigger: string
  resolution_condition: string
  status: DecisionStatus
  evidence: Evidence[]
  question: string
}

export interface Question {
  id: string
  rank: number
  text: string
  why: string
  priority: Priority
  impacts: Impact[]
  decision_id: string | null
  contradiction_id: string | null
  item_id: string | null
}

export interface SourceText {
  id: string
  type: 'CLIENT_QUOTE' | 'CLIENT_RESPONSE'
  text: string
  verification: 'PASTED_REQUEST' | 'FREELANCER_REPORTED'
  decision_id: string | null
  contradiction_id: string | null
  item_id: string | null
  added_at: string
}

export interface Review {
  status: ReviewStatus
  note: string | null
  reviewed_at: string | null
}

export interface Item {
  id: string
  title: string
  description: string
  evidence: Evidence[]
  status: 'supported' | 'needs_review'
  validation_notes: string[]
  classification: Classification
  kind: RequirementKind
  excluded: boolean
  responsibility: Responsibility
  topic: string | null
  source_type: SourceKind
  wording_source: SourceKind
  findings: Finding[]
  rules_passed: string[]
  related_decision_ids: string[]
  review: Review
  revision: number
}

export interface ContradictionStatement {
  source_id: string
  quote: string
  start: number
  end: number
}

export interface ContradictionView {
  id: string
  subject: string
  rule_id: 'CON-01'
  statements: ContradictionStatement[]
  explanation: string
  question: string
}

export interface DecisionDebt {
  critical: number
  high: number
  medium: number
  resolved: number
  total: number
}

export interface Readiness {
  state: ReadinessState
  summary: string
  reasons: string[]
  blocking_decision_ids: string[]
  blocking_contradiction_ids: string[]
  remaining_uncertainties: string[]
  next_step: string
}

export interface Deliverable {
  item_id: string
  title: string
  status: 'CONFIRMED' | 'TO_BE_CONFIRMED'
  review_status: ReviewStatus
  evidence: Evidence[]
}

export interface AnalysisWarning {
  code: 'possible_prompt_injection'
  message: string
  evidence: Evidence
}

export interface AuditEvent {
  at: string
  actor: 'freelancer' | 'system'
  type: string
  detail: string
  item_id: string | null
}

export interface ProjectTypeInfo {
  value: ProjectType | null
  source: 'user_selected' | 'inferred' | 'unknown'
}

export interface TokenUsage {
  input_tokens: number
  output_tokens: number
  total_tokens: number
}

export interface Meta {
  engine_version: string
  proposal_source: string
  used_fallback: boolean
  model: string | null
  prompt_version: string | null
  prompt_sha256: string | null
  usage: TokenUsage
  rejected_proposals: number
  duration_ms: number
  offset_unit: 'utf-16'
}

export interface Analysis {
  analysis_id: string
  created_at: string
  expires_at: string
  project_type: ProjectTypeInfo
  sources: SourceText[]
  items: Item[]
  contradictions: ContradictionView[]
  decisions: Decision[]
  decision_debt: DecisionDebt
  questions: Question[]
  readiness: Readiness
  deliverables: Deliverable[]
  warnings: AnalysisWarning[]
  audit_log: AuditEvent[]
  meta: Meta
}

export interface BriefEntry {
  item_id: string
  title: string
  topic: string | null
  kind: RequirementKind
  responsibility: Responsibility
  source_type: SourceKind
  evidence: Evidence[]
}

export interface OpenEntry extends BriefEntry {
  reason: 'awaiting_review' | 'unclear' | 'needs_revision'
  notes: string[]
}

export interface Brief {
  analysis_id: string
  is_final: boolean
  readiness: Readiness
  confirmed: BriefEntry[]
  excluded: BriefEntry[]
  to_be_confirmed: OpenEntry[]
  contradictions: ContradictionView[]
  open_questions: Question[]
  markdown: string
}

export interface AnswerResult {
  settled: boolean
  reason: string
  analysis: Analysis
}

export interface SampleBrief {
  id: string
  title: string
  project_type: ProjectType
  brief: string
}

export interface RuleDefinition {
  id: string
  name: string
  priority: string
  impacts: string[]
  explanation: string
  question: string
  resolution_condition: string
  trigger_text: string
  answer_kind: string
  conflicts: string[]
}

export interface ProjectChecklist {
  project_type: ProjectType
  rule_count: number
  rules: RuleDefinition[]
}

export interface FirewallRuleInfo {
  id: string
  name: string
  resolution: string
}

export interface RulesCatalogueResponse {
  project_types: ProjectChecklist[]
  firewall_rules: FirewallRuleInfo[]
}
