import { API_BASE, ApiError, CLIENT_DEADLINE_MS } from './api';
import { CONFIG, FEATURES, type Feature } from './contract';
export const GLOBAL = { id: 'f6-global-development2013-v1', hash: '0c0999ed4093af05d207ee2fd98af5574933ba4d7029129c06bec680cc62239a', registry: 'c8d450809ae072871469028cdcd9ae11438bbfa1e6e18f611336dab6955541eb', pipeline: 'c8008e97417caa5047028417f18be2b206afc207fd1f4fda44ba9907fcc9a35d', background: 'ca794fa6f44469d0c2b988b92f2fe71570b39213c00d984fab8b8d9097c53230' } as const;
export type GlobalFeature = { feature: Feature; mean_abs_pp: number; mean_signed_pp: number; std_pp: number; min_pp: number; p05_pp: number; p25_pp: number; median_pp: number; p75_pp: number; p95_pp: number; max_pp: number; negative_count: number; zero_count: number; positive_count: number };
export type GlobalSummary = { analysis_id: string; bundle_id: string; contract_id: string; contract_sha256: string; explainer_id: string; background_id: string; model_registry_sha256: string; pipeline_sha256: string; background_sha256: string; output_scale: 'final_probability'; contribution_unit: 'probability_percentage_points'; ordered_features: Feature[]; base_value: number; sample_mean_probability: number; reconstruction_tolerance: number; max_reconstruction_error: number;
  sample: { population: string; population_n: number; n: number; year: number; seed: number; selection: string; in_sample: true; membership_sha256: string; predictor_sha256: string; demonstration_catalogue_used_for_selection: false; labels_used: false };
  method: { name: string; coalitions: number; background_n: number; link: string; quantile_method: string; std_ddof: number; calibration: string; protocol_sha256: string }; features: GlobalFeature[]; limitations: string[] };
const record = (v: any) => !!v && typeof v === 'object' && !Array.isArray(v);
const finite = (v: unknown): v is number => typeof v === 'number' && Number.isFinite(v);
const fail = () => new ApiError('GLOBAL_ASSET_MISMATCH', 'The global summary is incomplete, changed or incompatible. No global results can be displayed.');
export function validateGlobal(v: any): GlobalSummary {
  const id = CONFIG.F6;
  if (!record(v) || v.analysis_id !== GLOBAL.id || v.bundle_id !== id.bundle || v.contract_id !== id.contract || v.contract_sha256 !== id.schemaHash ||
    v.explainer_id !== id.explainer || v.background_id !== id.background || v.model_registry_sha256 !== GLOBAL.registry || v.pipeline_sha256 !== GLOBAL.pipeline || v.background_sha256 !== GLOBAL.background ||
    v.output_scale !== 'final_probability' || v.contribution_unit !== 'probability_percentage_points' || JSON.stringify(v.ordered_features) !== JSON.stringify(FEATURES) ||
    !finite(v.base_value) || v.base_value < 0 || v.base_value > 1 || !finite(v.sample_mean_probability) || v.sample_mean_probability < 0 || v.sample_mean_probability > 1 ||
    v.reconstruction_tolerance !== id.tolerance || !finite(v.max_reconstruction_error) || v.max_reconstruction_error < 0 || v.max_reconstruction_error > id.tolerance ||
    !record(v.sample) || v.sample.n !== 512 || v.sample.population_n !== 18406 || v.sample.year !== 2013 || v.sample.seed !== 20261018 || v.sample.in_sample !== true || v.sample.labels_used !== false || v.sample.demonstration_catalogue_used_for_selection !== false ||
    !record(v.method) || v.method.background_n !== 128 || v.method.coalitions !== 64 || v.method.link !== 'identity probability' || v.method.calibration !== 'none' || v.method.quantile_method !== 'numpy linear' ||
    !Array.isArray(v.limitations) || v.limitations.length < 4 || !v.limitations.every((x: unknown) => typeof x === 'string') || !Array.isArray(v.features) || v.features.length !== 6) throw fail();
  for (let i = 0; i < FEATURES.length; i++) {
    const row = v.features[i];
    const numeric = ['mean_abs_pp','mean_signed_pp','std_pp','min_pp','p05_pp','p25_pp','median_pp','p75_pp','p95_pp','max_pp'];
    if (!record(row) || row.feature !== FEATURES[i] || !numeric.every(k => finite(row[k])) || row.mean_abs_pp < 0 || row.std_pp < 0 || Math.abs(row.mean_signed_pp) > row.mean_abs_pp + 1e-12 ||
      !['negative_count','zero_count','positive_count'].every(k => Number.isInteger(row[k]) && row[k] >= 0) || row.negative_count + row.zero_count + row.positive_count !== 512) throw fail();
    const q = ['min_pp','p05_pp','p25_pp','median_pp','p75_pp','p95_pp','max_pp'].map(k => row[k]);
    if (q.some((x, j) => j > 0 && x < q[j-1])) throw fail();
  }
  if (Math.abs(v.base_value + v.features.reduce((sum: number, r: GlobalFeature) => sum + r.mean_signed_pp,0)/100 - v.sample_mean_probability) > id.tolerance) throw fail();
  return v;
}
export class GlobalClient {
  constructor(private fetcher: typeof fetch = (input, init) => fetch(input, init), private timeoutMs = CLIENT_DEADLINE_MS) {}
  async load(parent?: AbortSignal): Promise<GlobalSummary> {
    const controller = new AbortController(); const abort = () => controller.abort();
    if (parent?.aborted) controller.abort(); parent?.addEventListener('abort',abort,{ once:true });
    let timedOut = false; const timer = setTimeout(() => {timedOut = true;controller.abort();},this.timeoutMs);
    try {
      const response = await this.fetcher(`${API_BASE}/models/${CONFIG.F6.bundle}/global-explanation`,{ signal:controller.signal,cache:'no-store',credentials:'omit',redirect:'error' });
      const text = await response.text();
      if (!response.ok) throw new ApiError('GLOBAL_EXPLANATION_UNAVAILABLE','The verified global explanation is unavailable. Assessments remain separate; check the backend and retry.');
      const digest = await crypto.subtle.digest('SHA-256',new TextEncoder().encode(text));
      const hex = [...new Uint8Array(digest)].map(b => b.toString(16).padStart(2,'0')).join('');
      if (hex !== GLOBAL.hash) throw fail();
      return validateGlobal(JSON.parse(text));
    } catch (error) {
      if (parent?.aborted) throw new DOMException('Cancelled','AbortError');
      if (error instanceof ApiError) throw error;
      if (timedOut) throw new ApiError('GLOBAL_TIMEOUT','The global summary response timed out. No partial results are shown.');
      throw new ApiError('GLOBAL_CONNECTION_FAILED','The local backend could not provide a verified global summary. Check port 8000 and retry.');
    } finally {clearTimeout(timer);parent?.removeEventListener('abort',abort);}
  }
}
export const globalApi = new GlobalClient();
