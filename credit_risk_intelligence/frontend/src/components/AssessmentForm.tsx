import { useEffect, useRef } from 'react';
import { EMPLOYMENT, CONFIG, LABELS, OWNERSHIP, PURPOSES, purposeLabel, type ModelKey, type FieldErrors, type FormValues } from '../contract';

type Props = { storage?: React.ReactNode; model: ModelKey; form: FormValues; fields: FieldErrors; busy: boolean; ready: boolean;
  edit: (key: keyof FormValues, value: string) => void; submit: () => void; reset: () => void; cancel: () => void };
export function AssessmentForm({ storage, model, form, fields, busy, ready, edit, submit, reset, cancel }: Props) {
  const FEATURES = CONFIG[model].features;
  const summary = useRef<HTMLDivElement>(null);
  useEffect(() => { if (Object.keys(fields).length) summary.current?.focus(); }, [fields]);
  const props = (key: keyof FormValues) => ({ id: key, name: key, value: form[key], required: true,
    'aria-invalid': !!fields[key], 'aria-describedby': `${key}-help${fields[key] ? ` ${key}-error` : ''}`,
    onChange: (event: React.ChangeEvent<HTMLInputElement | HTMLSelectElement>) => edit(key, event.target.value) });
  return <section className="card input-card" aria-labelledby="input-heading">
    <div className="section-heading"><span className="step">01</span><div><h2 id="input-heading">Assessment inputs</h2><p>{model === 'F6' ? 'F6 · Final pre-funding review · Six predictors' : 'F4 · Protected reference · Four predictors'}</p></div></div>
    <form noValidate onSubmit={e => { e.preventDefault(); submit(); }}>
      {Object.keys(fields).length > 0 && <div className="field-summary" role="alert" tabIndex={-1} ref={summary}>
        <strong>Check your inputs</strong><ul>{FEATURES.filter(k => fields[k]).map(k => <li key={k}><a href={`#${k}`} onClick={e => { e.preventDefault(); document.getElementById(k)?.focus(); }}>{LABELS[k]}: {fields[k]}</a></li>)}</ul>
      </div>}
      <fieldset className="input-group"><legend><span>01</span> Borrower information</legend><div className="form-grid"><div className="field"><label htmlFor="annual_inc">Annual income <span className="unit">USD*</span></label>
        <input {...props('annual_inc')} type="text" inputMode="decimal" autoComplete="off" spellCheck={false} placeholder="Enter annual income" />
        <p id="annual_inc-help">Self-reported annual income. Use a number without commas or currency symbols. {model === 'F6' ? 'F6 training support: 6,000–1,300,000 provisional USD.' : 'A finite positive value is required.'}</p>
        {fields.annual_inc && <p className="field-error" id="annual_inc-error">{fields.annual_inc}</p>}
      </div>
      <div className="field"><label htmlFor="emp_length">Employment length</label>
        <select {...props('emp_length')}><option value="">Select employment length</option>{EMPLOYMENT.map(x => <option key={x}>{x}</option>)}<option value="unknown">Unknown / not provided</option></select>
        <p id="emp_length-help">Choose the exact band. Unknown is recorded as missing, not zero years or unemployment.</p>
        {fields.emp_length && <p className="field-error" id="emp_length-error">{fields.emp_length}</p>}
      </div>
      <div className="field"><label htmlFor="home_ownership">Home ownership</label>
        <select {...props('home_ownership')}><option value="">Select home ownership</option>{OWNERSHIP.map(x => <option key={x} value={x}>{x === 'MORTGAGE' ? 'Mortgage' : x === 'OWN' ? 'Own' : 'Rent'}</option>)}</select>
        <p id="home_ownership-help">Only the three ownership categories learned by this model are supported.</p>
        {fields.home_ownership && <p className="field-error" id="home_ownership-error">{fields.home_ownership}</p>}
      </div>
      </div></fieldset><fieldset className="input-group"><legend><span>02</span> Loan & financial obligations</legend><div className="form-grid"><div className="field"><label htmlFor="purpose">Loan purpose</label>
        <select {...props('purpose')}><option value="">Select loan purpose</option>{PURPOSES.map(x => <option key={x} value={x}>{purposeLabel(x)}</option>)}</select>
        <p id="purpose-help">Select a supported purpose. Unsupported purposes cannot be remapped to Other.</p>
        {fields.purpose && <p className="field-error" id="purpose-error">{fields.purpose}</p>}
      </div>
      {model === 'F6' && <>
        <div className="field"><label htmlFor="loan_amnt">Final accepted loan amount before funding <span className="unit">USD*</span></label>
          <input {...props('loan_amnt')} type="text" inputMode="decimal" autoComplete="off" placeholder="Enter final accepted amount" />
          <p id="loan_amnt-help">The accepted amount immediately before funding, not automatically the original request or funded amount. F6 training support: 1,000–35,000 provisional USD.</p>
          {fields.loan_amnt && <p className="field-error" id="loan_amnt-error">{fields.loan_amnt}</p>}
        </div>
        <div className="field"><label htmlFor="dti">Existing debt-payment-to-income ratio (DTI) <span className="unit">% points</span></label>
          <input {...props('dti')} type="text" inputMode="decimal" autoComplete="off" placeholder="For example, 18.5 for 18.5%" />
          <p id="dti-help">Existing monthly debt payments divided by self-reported monthly income, excluding mortgage and this requested loan. Use 18.5 for 18.5%, not 0.185 for that ratio. Debt balances are not monthly payments. Historical source/capture equivalence remains qualified. Direct entry only; F6 training support: 0–34.98 percentage points.</p>
          {fields.dti && <p className="field-error" id="dti-error">{fields.dti}</p>}
        </div>
        <div className="income-note support-note"><strong>Research support gate.</strong> Values outside the 2013 training intervals are unsupported inputs, not lending rejections. These are conservative prototype limits, not universal bank rules. Percent units are explicit; a small value is never automatically multiplied by 100.</div>
      </>}
      </div></fieldset><div className="income-note">* Provisional historical USD. Currency and source validity remain subject to verification.</div>
      {storage}
      <button className="primary" type="submit" disabled={busy || !ready}>{busy ? <><span className="spinner" aria-hidden="true" /> Computing assessment…</> : <>Run assessment <span aria-hidden="true">↗</span></>}</button>
      <div className="form-actions"><button type="button" className="text-button" onClick={reset}>Reset inputs</button>{busy && <button type="button" className="text-button" onClick={cancel}>Cancel display</button>}<span>All {model === 'F6' ? 'six' : 'four'} fields required</span></div>
    </form>
  </section>;
}
