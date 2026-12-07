import { useEffect, useRef, useState } from 'react';

import { CONFIG, LABELS, type ModelKey, type Assessment } from '../contract';

export const percent = (v: number, digits = 2) => (v * 100).toFixed(digits) + '%';

export const points = (v: number) => `${v > 0 ? '+' : v < 0 ? '−' : ''}${Math.abs(v * 100).toFixed(4)} pp`;



export function Results({ value, model, caseLabel }: { value: Assessment; model: ModelKey; caseLabel?: string }) {

  const ID = CONFIG[model], FEATURES = ID.features;

  const [tab,setTab]=useState('overview');
  const tabs=[['overview','Overview'],['explanation','Explanation'],['details','Model Details']];
  const prefix='result-'+value.assessment_id;
  const heading = useRef<HTMLHeadingElement>(null);

  useEffect(() => { setTab('overview'); heading.current?.focus({preventScroll:true}); window.scrollTo(0,0); }, [value.assessment_id]);

  const explanation = value.explanation;

  const max = Math.max(...explanation.contributions.map(c => Math.abs(c.value)), 1e-12);

  const change = explanation.contributions.reduce((sum, c) => sum + c.value, 0);

  const error = Math.abs(explanation.base_value + change - value.probability);

  return <section className="card results-card" aria-labelledby="result-heading" data-testid="assessment-result">

    <div className="section-heading"><span className="step">02</span><div><h2 id="result-heading" tabIndex={-1} ref={heading}>Assessment result</h2><p>{model} {value.mode === 'historical' ? 'historical case' : 'manual'} assessment · Complete explanation verified</p></div><span className="pill saved">{value.saved ? 'Saved locally' : value.storage_status?.state === 'unconfirmed' ? 'Storage unconfirmed' : 'Not saved'}</span></div>

    <div className="review-note" role="status">{value.warnings.join(' ')}{value.storage_status?.expires_at && <p>Expires: {new Date(value.storage_status.expires_at).toLocaleString()} · Manual input values not stored.</p>}</div>

    {value.mode === 'historical' && <div className="review-note" data-testid="historical-result-context">Historical Case · {caseLabel ?? 'Approved demonstration'}<br />Demonstration UUID: {value.case_id}<br />Fixed 2013 DEVELOPMENT catalogue: {value.catalogue_id}. No observed outcome shown.</div>}

    <div className="score-grid"><div className="score"><p className="eyebrow">Estimated charge-off probability</p><div className="score-number">{percent(value.probability)}</div><p>Historical Charged Off outcome</p><span className="pill neutral">Uncalibrated estimate</span></div>

      <div className="policy"><p className="eyebrow">{model === 'F6' ? 'Experimental human-review flag' : 'Human-review classification'}</p><strong className={value.predicted_class === 1 ? 'review-label' : 'clear-label'}>{value.predicted_class === 1 ? 'Flagged for human review' : 'Not flagged at this threshold'}</strong><div className="threshold"><span>{model === 'F6' ? 'Experimental threshold' : 'Review threshold'}</span><b>{percent(value.threshold)}</b></div><p>Class {value.predicted_class} · Probability ≥ threshold is flagged.<br />This is not a lending decision.</p></div></div>

    <div className="review-note">Human review support only. A flag does not mean rejection; an unflagged result does not mean approval.</div>

    <div className="result-tabs" role="tablist" aria-label="Assessment result views">{tabs.map(([id,label],i)=><button key={id} type="button" role="tab" id={`${prefix}-tab-${id}`} aria-selected={tab===id} aria-controls={`${prefix}-panel-${id}`} tabIndex={tab===id?0:-1} onClick={()=>setTab(id)} onKeyDown={e=>{let n=i;if(e.key==='ArrowRight')n=(i+1)%3;else if(e.key==='ArrowLeft')n=(i+2)%3;else if(e.key==='Home')n=0;else if(e.key==='End')n=2;else return;e.preventDefault();setTab(tabs[n][0]);document.getElementById(`${prefix}-tab-${tabs[n][0]}`)?.focus();}}>{label}</button>)}</div>
    <div role="tabpanel" id={`${prefix}-panel-overview`} aria-labelledby={`${prefix}-tab-overview`} hidden={tab!=='overview'} tabIndex={0} className="result-panel">
      <h3>One estimate. A complete explanation.</h3><p>The {model} model returned an uncalibrated historical charge-off estimate of <strong>{percent(value.probability)}</strong>. The experimental review flag compares this same probability with its fixed <strong>{percent(value.threshold)}</strong> threshold.</p><div className="result-summary-grid"><article><span>Explanation status</span><strong>Complete & verified</strong><p>All {FEATURES.length} source contributions were computed and checked before this result was shown.</p></article><article><span>Storage status</span><strong>{value.saved?'Saved locally':'saved=false'}</strong><p>{value.saved?'Output-only retention; expiry shown above. No saved manual predictors.':'This display does not confirm a saved record. Check warnings for any unconfirmed storage.'}</p></article></div><p>Open Explanation for the probability-scale Shapley breakdown, or Model Details for exact values and provenance.</p>
    </div>
    <div role="tabpanel" id={`${prefix}-panel-explanation`} aria-labelledby={`${prefix}-tab-explanation`} hidden={tab!=='explanation'} tabIndex={0} className="result-panel">
    <div className="explanation-heading"><div><p className="eyebrow">Understanding this estimate</p><h3>How the {model === 'F6' ? 'six' : 'four'} inputs contributed</h3></div><span className="pill neutral">Probability scale</span></div>

    <p className="explain-copy"><strong>Why this estimate?</strong> Positive contributions raise the estimate; negative contributions lower it. The baseline is the model’s average probability over a fixed background of 128 development records from 2013. Each contribution moves that baseline up or down to this estimate. {model === 'F6' && 'This is a final pre-funding research scenario; historical amount timing and DTI/source equivalence remain unverified.'}</p>

    <div className="equation" role="group" aria-label="Probability reconstruction"><div><span>Baseline</span><strong>{percent(explanation.base_value, 4)}</strong></div><span aria-hidden="true">+</span><div><span>Combined contributions</span><strong>{points(change)}</strong></div><span aria-hidden="true">=</span><div><span>This estimate</span><strong>{percent(value.probability, 4)}</strong></div></div>

    <div className="chart-legend"><span><i className="decrease-dot" /> Decreases estimate</span><span><i className="increase-dot" /> Increases estimate</span></div>

    <div className="shap-chart" aria-hidden="true">{explanation.contributions.map(c => <div className="shap-row" key={c.feature}><span>{LABELS[c.feature]}</span><div className="bar-track"><div className={`bar ${c.value < 0 ? 'negative' : 'positive'}`} style={{ width: `${Math.abs(c.value) / max * 48}%` }} /></div><strong>{points(c.value)}</strong></div>)}</div>

    <p className="mobile-table-hint small-note">Every input and its contribution is shown below. Values use percentage points (pp).</p><div className="table-scroll contribution-table" role="region" aria-label="Individual source-feature contribution table" tabIndex={0}><table className="contributions"><caption>All source-feature contributions · pp = percentage points</caption><thead><tr><th scope="col">Source feature</th><th scope="col">Effect</th><th scope="col">Contribution</th></tr></thead><tbody>{FEATURES.map(f => {

      const c = explanation.contributions.find(x => x.feature === f)!;

      return <tr key={f}><th scope="row">{LABELS[f]}</th><td>{c.value > 0 ? 'Increases' : c.value < 0 ? 'Decreases' : 'No change'}</td><td className="numeric">{points(c.value)}</td></tr>;

    })}</tbody></table></div>

    <p className="small-note">Exact {model === 'F6' ? 'six' : 'four'}-feature Shapley values for this finite background. These are model associations, not causal effects or a fairness guarantee. Display rounding does not change the underlying values.</p>

    </div><div role="tabpanel" id={`${prefix}-panel-details`} aria-labelledby={`${prefix}-tab-details`} hidden={tab!=='details'} tabIndex={0} className="result-panel">
    <details className="technical"><summary>Assessment identity & exact values</summary>

      <dl><dt>Mode</dt><dd>{value.mode}</dd>{value.case_id && <><dt>Demonstration case</dt><dd>{value.case_id}</dd><dt>Catalogue / SHA-256</dt><dd>{value.catalogue_id} / {value.catalogue_sha256}</dd></>}<dt>Assessment</dt><dd>{value.assessment_id}</dd><dt>Request</dt><dd>{value.request_id}</dd><dt>Bundle</dt><dd>{value.bundle_id}</dd><dt>Contract</dt><dd>{value.contract_id}</dd><dt>Policy</dt><dd>{value.policy_id}</dd><dt>Explainer</dt><dd>{explanation.explainer_id}</dd><dt>Background</dt><dd>{explanation.background_id}</dd><dt>Contract SHA-256</dt><dd>{explanation.contract_sha256}</dd><dt>Probability / threshold</dt><dd>{value.probability} / {value.threshold}</dd><dt>Base probability</dt><dd>{explanation.base_value}</dd>{explanation.contributions.map(c => <div className="detail-pair" key={c.feature}><dt>{c.feature} (probability units)</dt><dd>{c.value}</dd></div>)}<dt>Reconstruction error / tolerance</dt><dd>{error.toExponential(3)} / {ID.tolerance}</dd>{value.input_context && <><dt>Decision context</dt><dd>{value.input_context.decision_point} · {value.input_context.currency} provisional · {value.input_context.dti_unit}</dd><dt>Support policy</dt><dd>{value.input_context.support_policy_id}</dd></>}<dt>Persistence</dt><dd>{value.saved ? 'saved=true · Verified local PostgreSQL commit' : 'saved=false · Temporary display only'}</dd></dl>

    </details>

    <details className="technical"><summary>Model and service limitations</summary><ul>{[...value.limitations, ...value.warnings].map(t => <li key={t}>{t}</li>)}</ul></details>

    </div>
  </section>;
}
