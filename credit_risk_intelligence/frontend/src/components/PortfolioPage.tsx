import { useEffect, useMemo, useState } from 'react';
import { ALL_FILTERS, calculate, count, loadPortfolio, rate, type Counts, type Dataset, type Filters, type Group } from '../portfolio/data';
import { PORTFOLIO_ID } from '../portfolio/identity';
import '../portfolio/portfolio.css';

function ExactTable({ rows, caption }: { rows: Group[]; caption: string }) {
  return <details className="portfolio-exact"><summary>Exact counts and rates</summary><p className="small-note">On narrow screens, focus this table and use Left/Right arrow keys or swipe to read every column.</p><div className="table-scroll" role="region" aria-label={caption} tabIndex={0}><table className="contributions"><caption>{caption}</caption><thead><tr><th scope="col">Group</th><th scope="col">Loans (N)</th><th scope="col">Fully Paid</th><th scope="col">Charged Off</th><th scope="col">Rate</th></tr></thead><tbody>{rows.map(r => <tr key={r.key}><th scope="row">{r.label}</th><td>{count(r.loans)}</td><td>{count(r.fully_paid)}</td><td>{count(r.charged_off)}</td><td>{rate(r.rate)}</td></tr>)}</tbody></table></div></details>;
}

function Bars({ rows, metric = 'loans', title }: { rows: Group[]; metric?: 'loans' | 'rate'; title: string }) {
  const max = metric === 'rate' ? 1 : Math.max(...rows.map(r => r.loans), 1);
  return <div role="group" className={`portfolio-bars ${metric === 'rate' ? 'portfolio-rate-bars' : ''}`} aria-label={title}>{rows.map(row => {
    const v = row[metric];
    return <div key={row.key} className="portfolio-bar-row" data-group={row.key} data-loans={row.loans} data-charged-off={row.charged_off} data-rate={row.rate ?? 'blank'}>
      <span className="portfolio-bar-label">{row.label}</span><span className="portfolio-bar-track" aria-hidden="true"><i style={{ width: `${(v ?? 0) / max * 100}%` }}/></span>
      <span className="portfolio-bar-value">{metric === 'rate' ? rate(row.rate) : count(row.loans)}<small>{metric === 'rate' ? `${count(row.charged_off)} / ${count(row.loans)} loans` : `Charged Off ${count(row.charged_off)} · ${rate(row.rate)}`}</small></span>
    </div>;
  })}<p className="small-note">{metric === 'rate' ? 'Common scale: 0–100%. Rate = Charged Off ÷ loans in that group; an empty group has no rate.' : `Bars start at zero. Largest visible count: ${count(Math.max(...rows.map(r => r.loans), 0))}. Rates use each band’s own denominator.`}</p></div>;
}

function Monthly({ rows }: { rows: Group[] }) {
  const width = 900, height = 240, left = 52, right = 20, top = 20, bottom = 48;
  const max = Math.max(...rows.map(r => r.loans), 1);
  const x = (i: number) => left + (i + .5) / Math.max(rows.length, 1) * (width - left - right);
  const y = (n: number) => height - bottom - n / max * (height - top - bottom);
  const ticks = [...new Set([0, Math.round(max / 2), max])];
  return <><div className="portfolio-trend" role="region" aria-label="Monthly origination chart" tabIndex={0}><svg role="img" aria-label="Monthly origination volume; exact values in the expandable table below" viewBox={`0 0 ${width} ${height}`}>
    {ticks.map((n, i) => <g key={i}><line x1={left} x2={width - right} y1={y(n)} y2={y(n)} className="portfolio-gridline"/><text x={left - 10} y={y(n) + 4} textAnchor="end">{count(n)}</text></g>)}
    <polyline fill="none" stroke="#087d7d" strokeWidth="3" points={rows.map((r, i) => `${x(i)},${y(r.loans)}`).join(' ')}/>
    {rows.map((r, i) => <g key={r.key}><circle cx={x(i)} cy={y(r.loans)} r="4" fill="#087d7d"><title>{r.label}: {count(r.loans)} loans; {count(r.charged_off)} Charged Off; {rate(r.rate)}</title></circle>{(i % Math.max(1, Math.ceil(rows.length / 8)) === 0 || i === rows.length - 1) && <text x={x(i)} y={height - 22} textAnchor="middle">{r.label.replace('20', "’")}</text>}</g>)}
  </svg></div><p className="small-note">Monthly counts, zero-based vertical scale. On narrow screens, focus the chart and use arrow keys or swipe to see the full period. Only months within the selected period are plotted; other filters apply to every point. No unobserved years or confidence intervals.</p><ExactTable rows={rows} caption="Monthly origination counts and observed outcomes"/></>;
}

function Kpis({ totals }: { totals: Counts }) {
  return <div className="overview-kpis portfolio-kpis">{[
    ['loans', 'Historical loans', count(totals.loans), 'Selected resolved loans'],
    ['fully_paid', 'Fully Paid', count(totals.fully_paid), 'Recorded outcome'],
    ['charged_off', 'Charged Off', count(totals.charged_off), 'Recorded outcome'],
    ['rate', 'Historical charge-off rate', rate(totals.rate), `${count(totals.charged_off)} ÷ ${count(totals.loans)} selected loans`],
  ].map(([key, label, value, note]) => <article className="card overview-kpi" key={key}><p>{label}</p><strong className={value === 'Not available' ? 'portfolio-no-rate' : undefined} data-testid={`portfolio-${key}`}>{value}</strong><small>{note}</small></article>)}</div>;
}

export function PortfolioPage() {
  const [data, setData] = useState<Dataset | null>(null), [filters, setFilters] = useState<Filters>({ ...ALL_FILTERS });
  const [error, setError] = useState(''), [loading, setLoading] = useState(true), [revision, setRevision] = useState(0);
  useEffect(() => {
    const controller = new AbortController(); let active = true;
    const timeout = setTimeout(() => controller.abort(), 10000);
    setData(null); setError(''); setLoading(true);
    loadPortfolio(controller.signal).then(value => { if (active) setData(value); }).catch(e => { if (active) setError(e instanceof Error && e.name !== 'AbortError' ? e.message : 'Portfolio loading timed out or was cancelled. Retry the verified assets.'); }).finally(() => { if (active) setLoading(false); });
    return () => { active = false; clearTimeout(timeout); controller.abort(); };
  }, [revision]);
  const analysis = useMemo(() => data ? calculate(data, filters) : null, [data, filters]);
  const change = (key: keyof Filters, value: string) => setFilters(v => ({ ...v, [key]: value }));
  const scope = data ? [filters.year === 'all' ? '2013–2014' : filters.year, filters.month === 'all' ? 'All months' : data.calendar.find(m => m.key === filters.month)?.label, filters.purpose === 'all' ? 'All purposes' : data.purposes.find(p => p.key === filters.purpose)?.label, filters.ownership === 'all' ? 'All ownership groups' : data.ownership.find(o => o.key === filters.ownership)?.label].join(' · ') : '';
  return <div className="portfolio-page">
    <div className="page-heading"><div><p className="eyebrow">Observed historical outcomes</p><h1>Portfolio Analytics</h1><p>Explore the verified 2013–2014 development population. These are recorded loan outcomes, separate from model estimates and saved assessments.</p></div></div>
    <div className="scope-banner"><p><strong>Selected population only.</strong> Resolved Individual, 36-month historical loans. Full scope: 48,202 loans (18,406 in 2013; 29,796 in 2014). This is descriptive development evidence, not independent validation or a current banking portfolio.</p></div>
    <p role="status" className="portfolio-load-status">{loading ? 'Verifying ten fixed M4 aggregate assets…' : data ? 'Ten local aggregate assets verified · No model inference or live database queries' : 'Portfolio analytics unavailable'}</p>
    <button className="text-button" disabled={loading} onClick={() => setRevision(v => v + 1)}>Reload verified portfolio</button>
    {error && <section className="card failed-card" role="alert"><h2>No portfolio results can be shown</h2><p>{error}</p><p>No stale or unverified aggregate is displayed. Other application sections have their own availability checks.</p></section>}
    {data && analysis && <div data-testid="portfolio-dashboard">
      <p className="portfolio-selection" role="status" aria-live="polite">{scope} · {count(analysis.totals.loans)} selected loans</p>
      <Kpis totals={analysis.totals}/>
      <section className="card portfolio-filters" aria-labelledby="portfolio-filter-heading"><h2 id="portfolio-filter-heading">Filter historical loans</h2><div className="portfolio-filter-grid">
        <div><label htmlFor="portfolio-year">Origination year</label><select id="portfolio-year" value={filters.year} onChange={e => change('year', e.target.value)}><option value="all">All years (2013–2014)</option><option>2013</option><option>2014</option></select></div>
        <div><label htmlFor="portfolio-month">Origination month</label><select id="portfolio-month" value={filters.month} onChange={e => change('month', e.target.value)}><option value="all">All dated months</option>{data.calendar.map(m => <option key={m.key} value={m.key}>{m.label}</option>)}</select></div>
        <div><label htmlFor="portfolio-purpose">Loan purpose</label><select id="portfolio-purpose" value={filters.purpose} onChange={e => change('purpose', e.target.value)}><option value="all">All purposes</option>{data.purposes.map(p => <option key={p.key} value={p.key}>{p.label}</option>)}</select></div>
        <div><label htmlFor="portfolio-ownership">Home ownership</label><select id="portfolio-ownership" value={filters.ownership} onChange={e => change('ownership', e.target.value)}><option value="all">All ownership groups</option>{data.ownership.map(o => <option key={o.key} value={o.key}>{o.label}</option>)}</select></div>
        <button className="secondary" onClick={() => setFilters({ ...ALL_FILTERS })}>Reset filters</button>
      </div><p className="small-note">All four filters intersect and update every chart. Month includes its year. Selecting a month outside the selected year gives an empty context. Financial bands are display groups, not additional filters.</p></section>
      {analysis.totals.loans === 0 && <div className="portfolio-empty" role="status"><strong>No loans match these filters.</strong> Counts are zero and rates are not available. Reset filters or choose a compatible period and group.</div>}
      <div className="portfolio-grid">
        <section className="card portfolio-chart" aria-labelledby="outcome-title"><h2 id="outcome-title">Loan outcomes</h2><p>Recorded Fully Paid and Charged Off outcomes, within the same selected population.</p><div className="portfolio-outcomes">{[['Fully Paid', analysis.totals.fully_paid, 'paid'], ['Charged Off', analysis.totals.charged_off, 'off']].map(([label, n, key]) => <div key={key} className={String(key)}><span>{label}</span><strong>{count(Number(n))}</strong><span className="portfolio-outcome-track" aria-hidden="true"><i style={{ width: `${analysis.totals.loans ? Number(n) / analysis.totals.loans * 100 : 0}%` }}/></span></div>)}</div><p className="small-note">The two outcomes sum to N = {count(analysis.totals.loans)}. No outcome filter changes the rate denominator.</p></section>
        <section className="card portfolio-chart" aria-labelledby="year-title"><h2 id="year-title">Origination by year</h2><p>Selected resolved-loan counts. Already observed development cohorts, not new model validation.</p><Bars rows={analysis.years} title="Yearly origination counts"/><ExactTable rows={analysis.years} caption="Yearly origination counts and outcomes"/></section>
        <section className="card portfolio-chart portfolio-wide" aria-labelledby="monthly-title"><h2 id="monthly-title">Origination by month</h2><p>Monthly volume within the selected historical period and groups.</p><Monthly rows={analysis.months}/></section>
        <section className="card portfolio-chart" aria-labelledby="purpose-title"><h2 id="purpose-title">Charge-off rate by loan purpose</h2><p>Each rate uses that purpose’s selected loan count. Read small denominators with care.</p><Bars rows={analysis.purposes} metric="rate" title="Observed charge-off rates by purpose"/><ExactTable rows={analysis.purposes} caption="Purpose counts and observed charge-off rates"/></section>
        <section className="card portfolio-chart" aria-labelledby="ownership-title"><h2 id="ownership-title">Charge-off rate by home ownership</h2><p>Category comparisons describe associations in this selected history, not effects of ownership.</p><Bars rows={analysis.ownership} metric="rate" title="Observed charge-off rates by ownership"/><ExactTable rows={analysis.ownership} caption="Ownership counts and observed charge-off rates"/></section>
      </div>
      <div className="portfolio-distributions">{([
        ['amount', 'Loan amount distribution', 'Stored historical amount · provisional USD. Requested/final amount timing remains qualified.'],
        ['income', 'Annual income distribution', 'Self-reported annual income · provisional USD per year.'],
        ['dti', 'Existing DTI distribution', 'Historical percentage points, not fractions. Debt-payment/income definition and capture equivalence remain qualified.'],
      ] as const).map(([key, title, description]) => <section className="card portfolio-chart" aria-labelledby={`${key}-distribution-title`} key={key} data-testid={`portfolio-${key}-distribution`}><h2 id={`${key}-distribution-title`}>{title}</h2><p>{description}</p><Bars rows={analysis[key]} title={title}/><p className="small-note">Band counts sum to {count(analysis.totals.loans)} selected loans. Missing is explicit; zero missing does not mean a zero-valued financial input. These fixed bands are descriptive, not eligibility or review-policy limits.</p><ExactTable rows={analysis[key]} caption={`${title}: complete band counts and rates`}/></section>)}</div>
      <section className="card portfolio-method" aria-labelledby="portfolio-method-title"><h2 id="portfolio-method-title">How to read this dashboard</h2><p>Historical charge-off rate = recorded Charged Off ÷ all selected resolved loans. It is an observed outcome proportion, not a predicted or calibrated probability. Empty groups have no rate.</p>
        <details className="technical"><summary>Population, metric and band definitions</summary><p>Source: the fixed, separately verified M4 Power BI extract <code>{PORTFOLIO_ID.source_extract}</code>. Year, dated month, purpose and ownership filters apply to every independent fact. Fully Paid + Charged Off = total in the same context. Rates are recomputed from counts, never averaged.</p><p>Amount bands: &lt;5,000; 5,000–&lt;10,000; 10,000–&lt;15,000; 15,000–&lt;20,000; 20,000–&lt;25,000; ≥25,000 provisional USD. Income: &lt;25,000; 25,000–&lt;50,000; 50,000–&lt;75,000; 75,000–&lt;100,000; 100,000–&lt;150,000; ≥150,000 provisional USD/year. DTI: 0–&lt;10; 10–&lt;15; 15–&lt;20; 20–&lt;25; 25–&lt;30; ≥30 percentage points. Each also has Missing.</p><p>DTI follows the historical eligible existing monthly debt payments / self-reported monthly income convention, excluding mortgage and the requested loan, subject to source verification. Zero is observed zero. No runtime inference support gate, imputation, capping or fraction rescaling is applied here.</p><p>The three financial facts overlap the base population. They are never joined together or added. Joint amount/income/DTI intersections, exact means or per-loan drill-through are unsupported by this minimised extract and are not offered. Chart marks do not filter another fact.</p></details>
        <details className="technical"><summary>Provenance and interpretation limits</summary><p>The ten local CSVs must match their pinned M4 SHA-256 hashes before anything is shown. Their individual facts contain 786, 2,930, 3,014 and 3,133 aggregate cells. No raw loans, original identifiers, model scores or saved assessment records enter this page.</p><p>2014 is already observed development evidence. This selected historical subset does not represent all applicants, rejected applicants or current bank customers. Source acquisition/version/licence, historical capture timing and provisional USD/DTI equivalence remain unresolved. Small cells are minimised, not guaranteed anonymous. No causal effect, fairness conclusion, statistical confidence interval or production validity is established.</p><dl><dt>Asset identity</dt><dd>{PORTFOLIO_ID.asset_id}</dd><dt>Verified native M4 PBIX SHA-256</dt><dd>{PORTFOLIO_ID.pbix_sha256}</dd><dt>Source manifest SHA-256</dt><dd>{PORTFOLIO_ID.source_manifest_sha256}</dd></dl><p>The native <code>powerbi_m4_2026-10-18/HistoricalPortfolio_M4_v1.pbix</code> remains a separate verified deliverable. This React page uses the same sealed aggregates; it does not embed Power BI or alter its dataset.</p></details>
      </section>
    </div>}
  </div>;
}
