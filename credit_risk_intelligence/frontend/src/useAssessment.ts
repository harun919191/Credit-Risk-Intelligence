import { useEffect, useRef, useState } from 'react';
import { api, ApiError } from './api';
import { EMPTY_FORM, makeRequest, validateForm, type Assessment, type FieldErrors, type FormValues, type AssessmentRequest, type ModelKey, type Mode, type CaseList, type CaseDetail, historicalRequest } from './contract';

export function useAssessment(initialMode: Mode = 'manual') {
  const [model, setModel] = useState<ModelKey>('F6');
  const [mode, setMode] = useState<Mode>(initialMode);
  const [catalogue, setCatalogue] = useState<CaseList | null>(null);
  const [selectedCase, setSelectedCase] = useState('');
  const [detail, setDetail] = useState<CaseDetail | null>(null);
  const [casesLoading, setCasesLoading] = useState(false);
  const [caseError, setCaseError] = useState('');
  const caseToken = useRef(0);
  const [form, setForm] = useState<FormValues>({ ...EMPTY_FORM });
  const [fields, setFields] = useState<FieldErrors>({});
  const [ready, setReady] = useState<'checking' | 'ready' | 'unavailable'>('checking');
  const [serviceError, setServiceError] = useState<string>('');
  const [busy, setBusy] = useState(false);
  const [result, setResult] = useState<Assessment | null>(null);
  const [error, setError] = useState<ApiError | null>(null);
  const [notice, setNotice] = useState('');
  const [saveRequested, setSaveRequested] = useState(false);
  const token = useRef(0), controller = useRef<AbortController | null>(null);
  const pending = useRef<{ key: string; body: AssessmentRequest; model: ModelKey } | null>(null);
  const metadataToken = useRef(0);
  const checkService = async () => {
    const current = ++metadataToken.current;
    setReady('checking'); setServiceError('');
    try { await api.ready(model); if (current === metadataToken.current) setReady('ready'); }
    catch (e) { if (current === metadataToken.current) { setReady('unavailable'); setServiceError(e instanceof Error ? e.message : 'Service unavailable.'); } }
  };
  useEffect(() => { void checkService(); return () => { ++metadataToken.current; ++token.current; controller.current?.abort(); }; }, [model]);
  function invalidate(message = '') {
    ++token.current; controller.current?.abort(); controller.current = null;
    pending.current = null; setBusy(false); setResult(null); setError(null); setFields({}); setNotice(message);
  }
  async function loadCases() {
    const current = ++caseToken.current;
    setCasesLoading(true); setCaseError(''); setCatalogue(null); setDetail(null); setSelectedCase('');
    invalidate('Catalogue refreshed. Select a case.');
    try { const c = await api.cases(); if (current === caseToken.current) setCatalogue(c); }
    catch (e) { if (current === caseToken.current) setCaseError(e instanceof Error ? e.message : 'Catalogue unavailable.'); }
    finally { if (current === caseToken.current) setCasesLoading(false); }
  }
  useEffect(() => { if (mode === 'historical' && model === 'F6') void loadCases(); return () => { ++caseToken.current; }; }, [mode, model]);
  async function selectCase(id: string) {
    invalidate('Case changed. Any previous assessment has been cleared.');
    const current = ++caseToken.current;
    setSelectedCase(id); setDetail(null); setCaseError(''); setCasesLoading(!!id);
    if (!id) return;
    try {
      if (!catalogue?.cases.some(c => c.case_id === id)) throw new Error('Unavailable demonstration case.');
      const d = await api.caseDetail(id);
      if (current === caseToken.current) setDetail(d);
    } catch (e) { if (current === caseToken.current) setCaseError(e instanceof Error ? e.message : 'Case unavailable.'); }
    finally { if (current === caseToken.current) setCasesLoading(false); }
  }
  function changeMode(value: Mode) {
    if (value === 'historical' && model !== 'F6') return;
    ++caseToken.current; invalidate('Mode changed. Any previous assessment has been cleared.');
    setMode(value); setSaveRequested(false); setSelectedCase(''); setDetail(null); setCaseError('');
  }
  function edit(key: keyof FormValues, value: string) {
    invalidate(result || busy || error ? 'Inputs changed. Any previous assessment has been cleared.' : '');
    setForm(f => ({ ...f, [key]: value }));
  }
  async function execute(snapshot: { key: string; body: AssessmentRequest; model: ModelKey }) {
    const current = ++token.current;
    controller.current?.abort(); const aborter = new AbortController(); controller.current = aborter;
    setBusy(true); setResult(null); setError(null); setFields({}); setNotice('');
    try {
      await api.ready(snapshot.model, aborter.signal);
      const answer = await api.assess(snapshot.body, snapshot.key, aborter.signal, snapshot.model);
      if (current === token.current) {
        setResult(answer); setReady('ready');
        if (answer.storage_status?.state !== 'unconfirmed') pending.current = null;
        if (answer.saved) setSaveRequested(false);
      }
    } catch (e) {
      if (current !== token.current) return;
      const failure = e instanceof ApiError ? e : new ApiError('ASSESSMENT_UNAVAILABLE', 'The assessment could not be completed. No result was returned.');
      setError(failure); setFields(failure.fields);
      if (!failure.retrySame) pending.current = null;
      if (failure.code === 'VERSION_MISMATCH') setReady('unavailable');
    } finally { if (current === token.current) { setBusy(false); controller.current = null; } }
  }
  function submit() {
    if (busy) return;
    if (mode === 'historical') {
      invalidate();
      if (!detail || casesLoading || model !== 'F6') { setCaseError('Select an available approved case before assessing.'); return; }
      const body: AssessmentRequest = historicalRequest(detail);
      if (saveRequested) body.storage = { save: true, data_scope: 'approved_historical' };
      const snapshot = { key: crypto.randomUUID(), body, model };
      pending.current = snapshot; void execute(snapshot); return;
    }
    invalidate(); const invalid = validateForm(form, model); setFields(invalid);
    if (Object.keys(invalid).length) return;
    const body: AssessmentRequest = makeRequest(form, model);
    if (saveRequested) body.storage = { save: true, data_scope: 'fictional_manual' };
    const snapshot = { key: crypto.randomUUID(), body, model };
    pending.current = snapshot; void execute(snapshot);
  }
  function retry() { if (!busy && pending.current && error?.retrySame) void execute(pending.current); }
  function retryStorage() { if (!busy && pending.current && result?.storage_status?.state === 'unconfirmed') void execute(pending.current); }
  function reset() { invalidate('Form reset. Existing saved history is unaffected.'); setSaveRequested(false); setForm({ ...EMPTY_FORM }); }
  return { clearResult: () => invalidate('Returned to inputs. Run a new assessment to receive a fresh result.'), saveRequested, changeSave: (value: boolean) => { invalidate('Storage choice changed. Run a new assessment.'); setSaveRequested(value); }, retryStorage, mode, changeMode, catalogue, selectedCase, detail, casesLoading, caseError, loadCases, selectCase, model, changeModel: (value: ModelKey) => { ++caseToken.current; setSaveRequested(false); setMode('manual'); setSelectedCase(''); setDetail(null); setCaseError(''); invalidate('Model changed. Enter a new manual assessment.'); setForm({ ...EMPTY_FORM }); setModel(value); }, form, fields, ready, serviceError, busy, result, error, notice, edit, submit, retry, reset, checkService,
    cancel: () => invalidate('Display cancelled. The backend may still be computing; no late result will be displayed.') };
}
