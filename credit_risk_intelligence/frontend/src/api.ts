import { FEATURES, CONFIG, type ModelKey, type Assessment, type FieldErrors, type AssessmentRequest, type CaseList, type CaseDetail, CATALOGUE, PURPOSES, validateForm, type HistoryList, type StorageAvailability, type HistoricalRequest } from './contract';

export const API_BASE = 'http://127.0.0.1:8000/api/v1';
export const CLIENT_DEADLINE_MS = 8000;
export class ApiError extends Error {
  constructor(public code: string, message: string, public retrySame = false, public fields: FieldErrors = {}, public requestId?: string) { super(message); }
}
const record = (v: unknown): v is Record<string, any> => !!v && typeof v === 'object' && !Array.isArray(v);
const finite = (v: unknown): v is number => typeof v === 'number' && Number.isFinite(v);
const probability = (v: unknown) => finite(v) && v >= 0 && v <= 1;
const uuid = (v: unknown) => typeof v === 'string' && /^[a-f\d]{8}-(?:[a-f\d]{4}-){3}[a-f\d]{12}$/i.test(v);
const strings = (v: unknown): v is string[] => Array.isArray(v) && v.length > 0 && v.every(x => typeof x === 'string');
const mismatch = () => new ApiError('INCOMPATIBLE_RESPONSE', 'The service returned an incomplete or incompatible assessment. No result can be displayed.');

// Guard the complete atomic response before any result reaches the UI.
export function verifyAssessment(v: unknown, headerId: string | null, model: ModelKey = 'F6', expected?: AssessmentRequest, historyRead = false): Assessment {
  const ID = CONFIG[model]; const features = ID.features;
  if (!record(v) || !uuid(v.request_id) || !uuid(v.assessment_id) || headerId !== v.request_id || v.mode !== (expected?.mode ?? 'manual') ||
      v.bundle_id !== ID.bundle || v.contract_id !== ID.contract || v.policy_id !== ID.policy || v.threshold !== ID.threshold ||
      !probability(v.probability) || ![0, 1].includes(v.predicted_class) || v.predicted_class !== Number(v.probability >= v.threshold) ||
      (typeof v.saved !== 'boolean' || (v.saved && !expected?.storage?.save && !historyRead)) || !strings(v.warnings) || !strings(v.limitations)) throw mismatch();
  if (expected?.mode === 'historical') {
    if (model !== 'F6' || v.case_id !== expected.case_id || v.catalogue_id !== CATALOGUE.id || v.catalogue_sha256 !== CATALOGUE.hash) throw mismatch();
  } else if ('case_id' in v || 'catalogue_id' in v || 'catalogue_sha256' in v) throw mismatch();
  const allowed=['request_id','assessment_id','mode','bundle_id','contract_id','policy_id','probability','predicted_class','threshold','explanation','saved','warnings','limitations','input_context','case_id','catalogue_id','catalogue_sha256','storage_status'];
  if (Object.keys(v).some(k=>!allowed.includes(k))) throw mismatch();
  if (v.saved || v.storage_status) {
    const s=v.storage_status;
    if (!record(s) || s.policy_id!=='academic-history-24h-v1' || typeof s.requested!=='boolean' || !['not_requested','disabled','unavailable','unconfirmed','saved'].includes(s.state) ||
      (expected && s.requested!==!!expected.storage?.save) || (v.saved !== (s.state==='saved'))) throw mismatch();
    if(v.saved) {
      const created=Date.parse(s.created_at),expires=Date.parse(s.expires_at);
      if(!s.requested || !Number.isFinite(created) || !Number.isFinite(expires) || expires<=created || expires-created>86400000) throw mismatch();
    }
  }
  const e = v.explanation;
  if (!record(e) || e.explainer_id !== ID.explainer || e.background_id !== ID.background || e.output_scale !== 'final_probability' ||
      e.contract_id !== ID.contract || e.contract_sha256 !== ID.schemaHash || e.reconstruction_tolerance !== ID.tolerance ||
      !probability(e.base_value) || e.output_value !== v.probability || !Array.isArray(e.contributions) || e.contributions.length !== features.length ||
      !features.every((feature, i) => record(e.contributions[i]) && e.contributions[i].feature === feature && finite(e.contributions[i].value))) throw mismatch();
  const reconstructed = e.base_value + e.contributions.reduce((sum: number, c: { value: number }) => sum + c.value, 0);
  if (!finite(reconstructed) || Math.abs(reconstructed - v.probability) > ID.tolerance) throw mismatch();
  if (model === 'F6' && (!record(v.input_context) || v.input_context.currency !== 'USD' || v.input_context.dti_unit !== 'percentage_points' || v.input_context.decision_point !== 'final_pre_funding' || v.input_context.support_policy_id !== ID.support)) throw mismatch();
  return v as Assessment;
}
function canonical(v: any): string {
  if (Array.isArray(v)) return '[' + v.map(canonical).join(',') + ']';
  if (record(v)) return '{' + Object.keys(v).sort().map(k => JSON.stringify(k) + ':' + canonical(v[k])).join(',') + '}';
  return JSON.stringify(v);
}
async function schemaDigest(schema: unknown) {
  const bytes = new TextEncoder().encode(canonical(schema));
  const hash = await crypto.subtle.digest('SHA-256', bytes);
  return [...new Uint8Array(hash)].map(b => b.toString(16).padStart(2, '0')).join('');
}
export class ApiClient {
  constructor(private fetcher: typeof fetch = (input, init) => fetch(input, init), private timeoutMs = CLIENT_DEADLINE_MS) {}
  private async json(path: string, options: RequestInit = {}, parent?: AbortSignal) {
    const controller = new AbortController();
    const abort = () => controller.abort();
    if (parent?.aborted) controller.abort();
    parent?.addEventListener('abort', abort, { once: true });
    let timedOut = false;
    const timer = setTimeout(() => { timedOut = true; controller.abort(); }, this.timeoutMs);
    try {
      const response = await this.fetcher(API_BASE + path, { ...options, signal: controller.signal, credentials: 'omit', cache: 'no-store', redirect: 'error' });
      const body: unknown = await response.json();
      if (!response.ok) {
        if (path === '/health/ready' && record(body) && body.ready === false)
          throw new ApiError('MODEL_UNAVAILABLE', 'The backend reports that its model or explanation assets are unavailable. No assessment can run.');
        if (!record(body) || typeof body.code !== 'string' || typeof body.message !== 'string' || typeof body.retryable !== 'boolean') throw mismatch();
        const fields: FieldErrors = {};
        if (Array.isArray(body.field_errors)) for (const field of body.field_errors) {
          if (record(field) && typeof field.path === 'string' && typeof field.message === 'string') {
            const key = FEATURES.find(k => field.path === `predictors.${k}` || field.path === k);
            if (key) fields[key] = field.message;
          }
        }
        // Backend 504/failed-key responses require a NEW submission, even when retryable=true.
        const retrySame = body.retryable && !['ASSESSMENT_TIMEOUT', 'ASSESSMENT_FAILED', 'PROCESSING_FAILED', 'WORKER_UNAVAILABLE'].includes(body.code) && response.status !== 504;
        throw new ApiError(body.code, body.message.slice(0, 400), retrySame, fields, uuid(body.request_id) ? body.request_id : undefined);
      }
      return { body, headerId: response.headers.get('X-Request-ID') };
    } catch (error) {
      if (error instanceof ApiError) throw error;
      if (parent?.aborted) throw new DOMException('Cancelled', 'AbortError');
      if (timedOut) throw new ApiError('CLIENT_TIMEOUT', 'The response deadline expired. Completion is unknown; retry the same submission to check safely.', true);
      throw new ApiError('CONNECTION_FAILED', 'The local service could not be reached or its response could not be read. Check that the backend is running on port 8000.', true);
    } finally { clearTimeout(timer); parent?.removeEventListener('abort', abort); }
  }
  async ready(model: ModelKey = 'F6', signal?: AbortSignal): Promise<void> {
    const ID = CONFIG[model];
    const [health, models, contract] = await Promise.all([
      this.json('/health/ready', {}, signal), this.json('/models', {}, signal), this.json(`/contracts/${ID.contract}`, {}, signal),
    ]);
    const h = health.body, m = models.body, c = contract.body;
    if (!record(h) || h.ready !== true || !Array.isArray(h.gates) || h.gates.length || !Array.isArray(m) ||
        !m.some(x => record(x) && x.bundle_id === ID.bundle && x.contract_id === ID.contract && x.policy_id === ID.policy &&
          x.threshold === ID.threshold && x.explainer_id === ID.explainer && x.feature_set === model && x.algorithm === 'LogisticRegression' && x.serving_approved === true) ||
        !record(c) || c.contract_id !== ID.contract || c.approval_status !== 'approved' || c.schema_sha256 !== ID.schemaHash ||
        JSON.stringify(c.predictor_keys) !== JSON.stringify(ID.features) || await schemaDigest(c.schema) !== ID.schemaHash)
      throw new ApiError('VERSION_MISMATCH', 'The backend model or input contract does not match this interface. Assessment is disabled; check the registered versions.');
  }
  async cases(signal?: AbortSignal): Promise<CaseList> {
    const { body: v } = await this.json('/cases', {}, signal);
    if (!record(v) || Object.keys(v).sort().join(',') !== 'bundle_id,cases,catalogue_id,catalogue_sha256,contract_id' || v.catalogue_id !== CATALOGUE.id || v.catalogue_sha256 !== CATALOGUE.hash || v.bundle_id !== CONFIG.F6.bundle || v.contract_id !== CONFIG.F6.contract ||
      !Array.isArray(v.cases) || v.cases.length !== 13 || new Set(v.cases.map((c: any) => c.case_id)).size !== 13 ||
      !v.cases.every((c: any, i: number) => record(c) && Object.keys(c).sort().join(',') === 'case_id,display_name,purpose' && uuid(c.case_id) && c.display_name === `Demonstration ${String(i+1).padStart(2,'0')}` && PURPOSES.includes(c.purpose))) throw mismatch();
    return v as CaseList;
  }
  async caseDetail(caseId: string, signal?: AbortSignal): Promise<CaseDetail> {
    if (!uuid(caseId)) throw mismatch();
    const { body: v } = await this.json(`/cases/${encodeURIComponent(caseId)}`, {}, signal);
    if (!record(v) || Object.keys(v).sort().join(',') !== 'bundle_id,case_id,catalogue_id,catalogue_sha256,contract_id,currency,display_name,dti_unit,predictors,scope' || v.case_id !== caseId || v.catalogue_id !== CATALOGUE.id || v.catalogue_sha256 !== CATALOGUE.hash || v.bundle_id !== CONFIG.F6.bundle || v.contract_id !== CONFIG.F6.contract ||
      typeof v.display_name !== 'string' || typeof v.scope !== 'string' || v.currency !== 'USD' || v.dti_unit !== 'percentage_points' || !record(v.predictors)) throw mismatch();
    const p = v.predictors;
    if (Object.keys(p).sort().join(',') !== [...FEATURES].sort().join(',') || !['annual_inc','loan_amnt','dti'].every(k => finite(p[k])) || !(p.emp_length === null || typeof p.emp_length === 'string')) throw mismatch();
    if (Object.keys(validateForm({ annual_inc: String(p.annual_inc), emp_length: p.emp_length === null ? 'unknown' : p.emp_length, home_ownership: p.home_ownership, purpose: p.purpose, loan_amnt: String(p.loan_amnt), dti: String(p.dti) })).length) throw mismatch();
    return v as CaseDetail;
  }
  async storage(signal?: AbortSignal): Promise<StorageAvailability> {
    const { body:v } = await this.json('/storage',{},signal);
    if(!record(v)||typeof v.enabled!=='boolean'||typeof v.available!=='boolean'||v.backend!=='postgresql'||v.policy_id!=='academic-history-24h-v1'||v.retention_hours!==24||v.inputs_retained!==false||v.capacity!==500) throw mismatch();
    return v as StorageAvailability;
  }
  async history(offset=0,signal?:AbortSignal): Promise<HistoryList> {
    const { body:v } = await this.json(`/assessments?limit=20&offset=${offset}`,{},signal);
    if(!record(v)||!Array.isArray(v.items)||v.items.length>20||!Number.isInteger(v.total)||v.total<0||v.total>500||v.items.length>v.total||new Set(v.items.map((r:any)=>r?.assessment_id)).size!==v.items.length||v.limit!==20||v.offset!==offset||v.policy_id!=='academic-history-24h-v1'||v.inputs_retained!==false) throw mismatch();
    for(const row of v.items) {
      if(!record(row)||Object.keys(row).some(k=>!['assessment_id','mode','bundle_id','contract_id','probability','predicted_class','threshold','saved','storage_status','case_id'].includes(k)))throw mismatch();
      const model=record(row)&&row.bundle_id===CONFIG.F6.bundle?'F6':'F4';const c=CONFIG[model];
      if(!record(row)||!uuid(row.assessment_id)||row.bundle_id!==c.bundle||row.contract_id!==c.contract||row.saved!==true||!['manual','historical'].includes(row.mode)||!probability(row.probability)||row.threshold!==c.threshold||row.predicted_class!==Number(row.probability>=row.threshold)||
        !record(row.storage_status)||row.storage_status.policy_id!=='academic-history-24h-v1'||row.storage_status.state!=='saved'||row.storage_status.requested!==true||!Number.isFinite(Date.parse(row.storage_status.created_at))||!Number.isFinite(Date.parse(row.storage_status.expires_at))) throw mismatch();
      if(row.mode==='historical'&&(model!=='F6'||!uuid(row.case_id)))throw mismatch();
      if(row.mode==='manual'&&'case_id' in row)throw mismatch();
      const created=Date.parse(row.storage_status.created_at),expires=Date.parse(row.storage_status.expires_at);
      if(expires<=created||expires-created>86400000)throw mismatch();
    }
    return v as HistoryList;
  }
  async savedAssessment(id:string,signal?:AbortSignal):Promise<Assessment> {
    if(!uuid(id))throw mismatch();const {body:v,headerId}=await this.json(`/assessments/${id}`,{},signal);
    if(!record(v)||v.assessment_id!==id||v.saved!==true)throw mismatch();const model=v.bundle_id===CONFIG.F6.bundle?'F6':'F4';
    let context:HistoricalRequest|undefined;
    if(v.mode==='historical') {
      if(!uuid(v.case_id))throw mismatch();
      context={mode:'historical',bundle_id:CONFIG.F6.bundle,contract_id:CONFIG.F6.contract,case_id:v.case_id,catalogue_id:CATALOGUE.id,catalogue_sha256:CATALOGUE.hash,storage:{save:true,data_scope:'approved_historical'}};
    }
    return verifyAssessment(v,headerId,model,context,true);
  }
  async deleteAssessment(id:string,signal?:AbortSignal):Promise<void> {
    if(!uuid(id))throw mismatch();const {body:v}=await this.json(`/assessments/${id}`,{method:'DELETE',headers:{'Delete-Confirmation':id}},signal);
    if(!record(v)||v.assessment_id!==id||v.deleted!==true||v.retry_suppressed_until_original_expiry!==true)throw mismatch();
  }
  async maintainHistory(signal?:AbortSignal):Promise<number> {
    const {body:v}=await this.json('/history/maintenance',{method:'POST',headers:{'X-History-Action':'purge-expired'}},signal);
    if(!record(v)||v.completed!==true||v.policy_id!=='academic-history-24h-v1'||!Number.isInteger(v.deleted_assessments)||v.deleted_assessments<0)throw mismatch();return v.deleted_assessments;
  }
  async assess(payload: AssessmentRequest, key: string, signal?: AbortSignal, model: ModelKey = 'F6'): Promise<Assessment> {
    const { body, headerId } = await this.json('/assessments', {
      method: 'POST', headers: { 'Content-Type': 'application/json', 'Idempotency-Key': key }, body: JSON.stringify(payload),
    }, signal);
    return verifyAssessment(body, headerId, model, payload);
  }
}
export const api = new ApiClient();
