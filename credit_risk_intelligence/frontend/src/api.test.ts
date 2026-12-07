import { webcrypto } from 'node:crypto';
import { describe, expect, it, vi } from 'vitest';
import { ApiClient, verifyAssessment } from './api';
import { FEATURES, ID, makeRequest } from './contract';
import { syntheticForm, syntheticResult } from './test/fixtures';
import schema from './test/contract.fixture.json';

const response = (body: unknown, status = 200) => new Response(JSON.stringify(body), { status, headers: { 'X-Request-ID': syntheticResult().request_id } });
const metadata = () => [response({ ready: true, gates: [] }), response([{ bundle_id: ID.bundle, contract_id: ID.contract, policy_id: ID.policy,
  explainer_id: ID.explainer, threshold: ID.threshold, feature_set: 'F6', algorithm: 'LogisticRegression', serving_approved: true }]),
response({ contract_id: ID.contract, approval_status: 'approved', predictor_keys: FEATURES, schema_sha256: ID.schemaHash, schema })];
describe('atomic response and API compatibility', () => {
  it('accepts the precise probability, class and complete probability SHAP without rounding', () => {
    const value = syntheticResult(); expect(verifyAssessment(value, value.request_id)).toBe(value);
  });
  it.each(['missing', 'nonfinite', 'reconstruction', 'class', 'identity', 'duplicate', 'logodds', 'threshold', 'saved', 'output', 'tolerance'])('fails closed for %s response', mode => {
    const value: any = syntheticResult();
    if (mode === 'missing') delete value.explanation;
    if (mode === 'nonfinite') value.explanation.contributions[0].value = NaN;
    if (mode === 'reconstruction') value.explanation.contributions[0].value += 1e-8;
    if (mode === 'class') value.predicted_class = 0;
    if (mode === 'identity') value.explanation.contract_id = 'different';
    if (mode === 'duplicate') value.explanation.contributions[1].feature = 'annual_inc';
    if (mode === 'logodds') value.explanation.output_scale = 'log_odds';
    if (mode === 'threshold') value.threshold = 0.1689;
    if (mode === 'saved') value.saved = true;
    if (mode === 'output') value.explanation.output_value = 0.5;
    if (mode === 'tolerance') value.explanation.reconstruction_tolerance = 0.1;
    expect(() => verifyAssessment(value, value.request_id)).toThrow();
  });
  it('rejects a mismatched response correlation ID', () => expect(() => verifyAssessment(syntheticResult(), 'different')).toThrow());
  it('accepts class 1 exactly at the fixed threshold', () => {
    const value = syntheticResult(); value.probability = value.threshold; value.explanation.output_value = value.threshold;
    value.explanation.contributions[0].value += value.threshold - syntheticResult().probability;
    expect(verifyAssessment(value, value.request_id).predicted_class).toBe(1);
  });
  it('verifies live metadata and computes the actual schema digest', async () => {
    vi.stubGlobal('crypto', webcrypto);
    const answers = metadata(); const client = new ApiClient(vi.fn(async () => answers.shift()!));
    await expect(client.ready()).resolves.toBeUndefined();
  });
  it('rejects a changed schema even with an unchanged advertised hash', async () => {
    vi.stubGlobal('crypto', webcrypto);
    const answers = metadata(); const changed: any = JSON.parse(await answers[2].text()); changed.schema.properties.annual_inc.exclusiveMinimum = -1;
    answers[2] = response(changed);
    await expect(new ApiClient(vi.fn(async () => answers.shift()!)).ready()).rejects.toHaveProperty('code', 'VERSION_MISMATCH');
  });
  it('sends only the pinned manual request and caller retry UUID', async () => {
    const fetcher = vi.fn(async () => response(syntheticResult()));
    await new ApiClient(fetcher).assess(makeRequest(syntheticForm), '33333333-3333-4333-8333-333333333333');
    const [url, init] = fetcher.mock.calls[0] as unknown as [string, RequestInit];
    expect(url).toBe('http://127.0.0.1:8000/api/v1/assessments');
    expect(init.headers).toHaveProperty('Idempotency-Key', '33333333-3333-4333-8333-333333333333');
    expect(JSON.parse(init.body as string)).toEqual(makeRequest(syntheticForm)); expect(init.credentials).toBe('omit');
  });
  it('distinguishes uncertain transport retries from backend terminal deadlines', async () => {
    const network = new ApiClient(vi.fn(async () => { throw new TypeError('offline'); }));
    await expect(network.assess(makeRequest(syntheticForm), 'key')).rejects.toMatchObject({ code: 'CONNECTION_FAILED', retrySame: true });
    const timeout = new ApiClient(vi.fn(async () => response({ code: 'ASSESSMENT_TIMEOUT', message: 'Deadline exceeded', retryable: true, field_errors: [] }, 504)));
    await expect(timeout.assess(makeRequest(syntheticForm), 'key')).rejects.toHaveProperty('retrySame', false);
  });
  it('times out an abort-aware transport and marks completion as unknown', async () => {
    const fetcher = vi.fn((_url: RequestInfo | URL, options?: RequestInit) => new Promise<Response>((_resolve, reject) => {
      options?.signal?.addEventListener('abort', () => reject(new DOMException('Aborted', 'AbortError')));
    }));
    await expect(new ApiClient(fetcher, 5).assess(makeRequest(syntheticForm), 'key')).rejects.toMatchObject({ code: 'CLIENT_TIMEOUT', retrySame: true });
  });
});
