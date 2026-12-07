import { LABELS, FEATURES, purposeLabel, type CaseList, type CaseDetail } from '../contract';

type Props = { storage?: React.ReactNode; catalogue: CaseList | null; selectedCase: string; detail: CaseDetail | null; casesLoading: boolean; caseError: string; busy: boolean; ready: boolean;
  selectCase: (id: string) => void; loadCases: () => void; submit: () => void; cancel: () => void };
export function HistoricalCases(p: Props) {
  return <section className="card form-card" aria-labelledby="historical-heading">
    <div className="section-heading"><span className="step">01</span><div><h2 id="historical-heading">Historical case</h2><p>Fixed 2013 DEVELOPMENT demonstration</p></div></div>
    <p className="small-note">Thirteen label-blind cases illustrate supported purposes and ownership groups. They are not a statistically representative sample or a performance evaluation. No observed outcome is provided.</p>
    <div className="field"><label htmlFor="historical-case">Demonstration case</label><select id="historical-case" value={p.selectedCase} onChange={e => p.selectCase(e.target.value)} aria-describedby="case-help">
      <option value="">Select an approved case</option>{p.catalogue?.cases.map(c => <option key={c.case_id} value={c.case_id}>{c.display_name} · {purposeLabel(c.purpose)}</option>)}
    </select><p id="case-help" className="field-help">Changing the case clears the result. Values below are read-only; use Manual Assessment for synthetic entries.</p></div>
    {p.casesLoading && <p role="status">Loading verified catalogue or case…</p>}
    {p.caseError && <div role="alert" className="connection-error">{p.caseError} No historical assessment is available.</div>}
    <button className="text-button" onClick={() => p.loadCases()}>Reload catalogue</button>
    {p.detail && <div className="historical-detail"><h3>{p.detail.display_name} · Read-only inputs</h3><dl>{FEATURES.map(f => <div key={f}><dt>{LABELS[f]}</dt><dd>{p.detail!.predictors[f] === null ? 'Unknown (historical missing)' : String(p.detail!.predictors[f])}{f === 'dti' ? ' percentage points' : ['annual_inc','loan_amnt'].includes(f) ? ' USD (provisional historical)' : ''}</dd></div>)}</dl>
      <p className="small-note">Loan amount is interpreted provisionally as final accepted before funding. DTI uses the historical debt-payment ratio, excluding mortgage and the requested loan. Historical timing and source equivalence remain qualified.</p>
      <details className="technical"><summary>Demonstration identity</summary><dl><dt>Case</dt><dd>{p.detail.case_id}</dd><dt>Catalogue</dt><dd>{p.detail.catalogue_id}</dd><dt>Catalogue SHA-256</dt><dd>{p.detail.catalogue_sha256}</dd></dl></details>
    </div>}
    {p.storage}
    <div className="form-actions"><button className="primary" onClick={p.submit} disabled={!p.ready || !p.detail || p.casesLoading || p.busy}>{p.busy ? 'Computing historical assessment…' : 'Run historical assessment'}</button>{p.busy && <button className="secondary" onClick={p.cancel}>Cancel display</button>}</div>
    <p className="small-note">Uses the same F6 preprocessing, probability, experimental threshold and complete six-source explanation as manual input. Optional local storage requires explicit opt-in above; check the returned storage status.</p>
  </section>;
}
