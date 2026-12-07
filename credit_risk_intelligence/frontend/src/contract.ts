// This compatibility boundary is pinned to the existing, explicitly authorised backend.
const F4_ID = Object.freeze({
  bundle: 'lr-f4-academic-prototype-v1', contract: 'f4-academic-prototype-v1',
  policy: 'lr-f4-oof2013-review10-v1', explainer: 'exact-f4-probability-v1',
  background: 'development-2013-128-seed20261017-v1',
  schemaHash: '547411f8a7157cec6ff845ff862f061df30024f127a3b6f969919dd2de824e24',
  threshold: 0.1689259366005255, tolerance: 1e-10,
});
export const FEATURES = ['annual_inc', 'emp_length', 'home_ownership', 'purpose', 'loan_amnt', 'dti'] as const;
export type Feature = typeof FEATURES[number];
export const LABELS: Record<Feature, string> = {
  annual_inc: 'Annual income', emp_length: 'Employment length', home_ownership: 'Home ownership', purpose: 'Loan purpose', loan_amnt: 'Final accepted loan amount before funding', dti: 'Existing debt-payment-to-income ratio (DTI)',
};
export const EMPLOYMENT = ['< 1 year', '1 year', '2 years', '3 years', '4 years', '5 years', '6 years', '7 years', '8 years', '9 years', '10+ years'];
export const OWNERSHIP = ['MORTGAGE', 'OWN', 'RENT'];
export const PURPOSES = ['car', 'credit_card', 'debt_consolidation', 'home_improvement', 'house', 'major_purchase', 'medical', 'moving', 'other', 'renewable_energy', 'small_business', 'vacation', 'wedding'];
export const purposeLabel = (code: string) => code.replaceAll('_', ' ').replace(/^./, c => c.toUpperCase());
export type FormValues = Record<Feature, string>;
export const EMPTY_FORM: FormValues = { annual_inc: '', emp_length: '', home_ownership: '', purpose: '', loan_amnt: '', dti: '' };
export type Predictors = { annual_inc: number; emp_length: string | null; home_ownership: string; purpose: string; loan_amnt?: number; dti?: number };
export type FieldErrors = Partial<Record<Feature, string>>;
export type StorageOptions = { save: true; data_scope: 'fictional_manual' | 'approved_historical' };
export type StorageStatus = { policy_id: 'academic-history-24h-v1'; requested: boolean; state: 'not_requested' | 'disabled' | 'unavailable' | 'unconfirmed' | 'saved'; created_at?: string; expires_at?: string };
export type ManualRequest = { storage?: StorageOptions; mode: 'manual'; bundle_id: string; contract_id: string; predictors: Predictors; policy_id?: string; explainer_id?: string; background_id?: string; currency?: 'USD'; dti_unit?: 'percentage_points' };
export type Assessment = {
  request_id: string; assessment_id: string; mode: 'manual' | 'historical'; case_id?: string; catalogue_id?: string; catalogue_sha256?: string; bundle_id: string; contract_id: string; policy_id: string;
  probability: number; predicted_class: 0 | 1; threshold: number; saved: boolean; storage_status?: StorageStatus; warnings: string[]; limitations: string[];
  input_context?: { currency: 'USD'; dti_unit: 'percentage_points'; decision_point: 'final_pre_funding'; support_policy_id: string };
  explanation: { explainer_id: string; background_id: string; output_scale: 'final_probability';
    base_value: number; output_value: number; contributions: { feature: Feature; value: number }[];
    reconstruction_tolerance: number; contract_id: string; contract_sha256: string };
};
export type ModelKey = 'F6' | 'F4';
export const CONFIG = {
  F6: { bundle: 'lr-f6-academic-prototype-v1', contract: 'f6-prefunding-academic-v1', policy: 'lr-f6-oof2013-review10-experimental-v1',
    explainer: 'exact-f6-probability-v1', background: 'development-2013-f6-128-seed20261017-v1',
    schemaHash: 'dcd75b1a8781db39702c6331650a518437cd227c18c6c8719c6c773135a2e00a', threshold: 0.17784334219737416, tolerance: 1e-10,
    features: FEATURES as readonly Feature[], support: 'f6-train2013-envelope-v1' },
  F4: { ...F4_ID, features: FEATURES.slice(0, 4) as readonly Feature[], support: '' },
} as const;
export const ID = CONFIG.F6;
export const RANGES = { annual_inc: [6000, 1300000], loan_amnt: [1000, 35000], dti: [0, 34.98] } as const;
export function validateForm(form: FormValues, model: ModelKey = 'F6'): FieldErrors {
  const errors: FieldErrors = {};
  const numeric = model === 'F6' ? ['annual_inc', 'loan_amnt', 'dti'] as const : ['annual_inc'] as const;
  for (const key of numeric) {
    const value = Number(form[key]);
    if (!/^(?:0|[1-9]\d*)(?:\.\d+)?(?:[eE][+-]?\d+)?$/.test(form[key]) || !Number.isFinite(value) || (key === 'dti' ? value < 0 : value <= 0)) {
      errors[key] = key === 'dti' ? 'Enter a finite nonnegative number in percentage points (18.5 means 18.5%).' : 'Enter a finite positive number without commas or currency symbols.';
    } else if (model === 'F6') {
      const [low, high] = RANGES[key];
      if (value < low || value > high) errors[key] = `Unsupported F6 input: use the provisional 2013 training-support interval ${low.toLocaleString('en-US')}–${high.toLocaleString('en-US')}. This is not a lending decision.`;
    }
  }
  if (!EMPLOYMENT.includes(form.emp_length) && form.emp_length !== 'unknown') errors.emp_length = 'Select an exact employment band or Unknown.';
  if (!OWNERSHIP.includes(form.home_ownership)) errors.home_ownership = 'Select Mortgage, Own or Rent.';
  if (!PURPOSES.includes(form.purpose)) errors.purpose = 'Select a supported loan purpose.';
  return errors;
}
export function makeRequest(form: FormValues, model: ModelKey = 'F6'): ManualRequest {
  if (Object.keys(validateForm(form, model)).length) throw new Error('Invalid manual input');
  const cfg = CONFIG[model];
  const predictors: Predictors = { annual_inc: Number(form.annual_inc), emp_length: form.emp_length === 'unknown' ? null : form.emp_length, home_ownership: form.home_ownership, purpose: form.purpose };
  if (model === 'F4') return { mode: 'manual', bundle_id: cfg.bundle, contract_id: cfg.contract, predictors };
  return { mode: 'manual', bundle_id: cfg.bundle, contract_id: cfg.contract, policy_id: cfg.policy, explainer_id: cfg.explainer, background_id: cfg.background,
    currency: 'USD', dti_unit: 'percentage_points', predictors: { ...predictors, loan_amnt: Number(form.loan_amnt), dti: Number(form.dti) } };
}

export const CATALOGUE = { id: 'f6-development2013-demo-v1', hash: 'ba9ecf5c476bbc4a231167396e16a8bdaf57c843b202cf0505e909fe37814637' } as const;
export type Mode = 'manual' | 'historical';
export type HistoricalRequest = Omit<ManualRequest, 'mode' | 'predictors'> & { mode: 'historical'; case_id: string; catalogue_id: string; catalogue_sha256: string };
export type AssessmentRequest = ManualRequest | HistoricalRequest;
export type CaseSummary = { case_id: string; display_name: string; purpose: string };
export type CaseList = { catalogue_id: string; catalogue_sha256: string; bundle_id: string; contract_id: string; cases: CaseSummary[] };
export type CaseDetail = Omit<CaseSummary, 'purpose'> & Omit<CaseList, 'cases'> & { predictors: Predictors; currency: 'USD'; dti_unit: 'percentage_points'; scope: string };
export function historicalRequest(detail: CaseDetail): HistoricalRequest {
  return { mode: 'historical', bundle_id: ID.bundle, contract_id: ID.contract, policy_id: ID.policy, explainer_id: ID.explainer, background_id: ID.background,
    currency: 'USD', dti_unit: 'percentage_points', catalogue_id: detail.catalogue_id, catalogue_sha256: detail.catalogue_sha256, case_id: detail.case_id };
}

export type HistoryItem = Pick<Assessment,'assessment_id'|'mode'|'bundle_id'|'contract_id'|'probability'|'predicted_class'|'threshold'|'saved'|'case_id'> & { storage_status: StorageStatus };
export type HistoryList = { items: HistoryItem[]; total: number; limit: number; offset: number; policy_id: string; inputs_retained: false };
export type StorageAvailability = { enabled: boolean; available: boolean; backend: 'postgresql'; policy_id: string; retention_hours: number; inputs_retained: false; capacity: number };
