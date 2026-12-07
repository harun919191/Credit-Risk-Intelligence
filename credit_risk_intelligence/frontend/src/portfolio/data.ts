import { PORTFOLIO_ID } from './identity';

export type Filters = { year: string; month: string; purpose: string; ownership: string };
export const ALL_FILTERS: Filters = { year: 'all', month: 'all', purpose: 'all', ownership: 'all' };
export type Counts = { loans: number; fully_paid: number; charged_off: number; rate: number | null };
export type Group = Counts & { key: string; label: string };
type CsvRow = Record<string, string>;
type Fact = { month: number; year: number; purpose: string; ownership: string; band?: number; loans: number; fully_paid: number; charged_off: number };
export type Dataset = {
  calendar: { key: string; year: string; label: string }[];
  purposes: { key: string; label: string }[]; ownership: { key: string; label: string }[];
  bands: Record<'amount' | 'income' | 'dti', { key: string; label: string }[]>;
  facts: Record<'portfolio' | 'amount' | 'income' | 'dti', Fact[]>;
};
export type Analysis = {
  totals: Counts; measures: (number | null)[]; months: Group[]; years: Group[];
  purposes: Group[]; ownership: Group[]; amount: Group[]; income: Group[]; dti: Group[];
};
export const count = (n: number) => n.toLocaleString('en-US');
export const rate = (n: number | null) => n === null ? 'Not available' : `${(n * 100).toFixed(2)}%`;
const empty = (): Counts => ({ loans: 0, fully_paid: 0, charged_off: 0, rate: null });
const finish = <T extends Counts>(n: T): T => ({ ...n, rate: n.loans === 0 ? null : n.charged_off / n.loans });
const add = (sum: Counts, row: Counts) => { sum.loans += row.loans; sum.fully_paid += row.fully_paid; sum.charged_off += row.charged_off; };

/** RFC-style quoted fields, including quoted commas; malformed encodings fail closed. */
export function parseCsv(text: string, columns: readonly string[], expectedRows: number): CsvRow[] {
  const rows: string[][] = []; let row: string[] = [], field = '', quoted = false, closed = false;
  text = text.replace(/^\uFEFF/, '').replace(/\r\n/g, '\n');
  for (let i = 0; i < text.length; i++) {
    const c = text[i];
    if (quoted) {
      if (c === '"' && text[i + 1] === '"') { field += '"'; i++; }
      else if (c === '"') { quoted = false; closed = true; }
      else field += c;
    } else if (c === '"' && !field && !closed) quoted = true;
    else if (c === ',' || c === '\n') { row.push(field); field = ''; closed = false; if (c === '\n') { rows.push(row); row = []; } }
    else { if (closed || c === '"' || c === '\r') throw new Error('Malformed portfolio CSV.'); field += c; }
  }
  if (quoted) throw new Error('Unclosed portfolio CSV field.');
  if (field || row.length || closed) { row.push(field); rows.push(row); }
  const header = rows.shift();
  if (!header || JSON.stringify(header) !== JSON.stringify(columns) || rows.length !== expectedRows || rows.some(r => r.length !== columns.length)) throw new Error('Portfolio schema or row-count mismatch.');
  return rows.map(values => Object.fromEntries(columns.map((key, i) => [key, values[i]])));
}

function integer(value: string): number {
  if (!/^(0|[1-9]\d*)$/.test(value)) throw new Error('Invalid aggregate numeric representation.');
  const n = Number(value); if (!Number.isSafeInteger(n)) throw new Error('Unsafe aggregate count.'); return n;
}
const unique = (rows: string[]) => { if (new Set(rows).size !== rows.length) throw new Error('Duplicate aggregate grain or dimension key.'); };

export function assemble(tables: Record<string, CsvRow[]>): Dataset {
  const calendar = tables.DimCalendar.map(r => ({ key: r.MonthKey, year: r.Year, label: `${r.Month} ${r.Year}` }));
  if (calendar.length !== 24 || calendar.some((r, i) => r.key !== String(201301 + (i % 12) + (i >= 12 ? 100 : 0)) || r.year !== r.key.slice(0, 4))) throw new Error('Development calendar mismatch.');
  const purposes = tables.DimPurpose.map(r => ({ key: r.Purpose, label: r.PurposeLabel }));
  const ownership = tables.DimOwnership.map(r => ({ key: r.Ownership, label: r.OwnershipLabel }));
  for (const rows of [calendar, purposes, ownership]) unique(rows.map(r => r.key));
  const bands = Object.fromEntries(['amount', 'income', 'dti'].map(name => {
    const table = tables['Dim' + ({ amount: 'Amount', income: 'Income', dti: 'DTI' } as const)[name as 'amount']];
    const values = [...table].sort((a, b) => integer(a.SortOrder) - integer(b.SortOrder)).map(r => ({ key: r.BandKey, label: r.Band }));
    unique(values.map(r => r.key)); if (!values.some(r => r.key === '0' && r.label === 'Missing')) throw new Error('Missing band not represented.');
    return [name, values];
  })) as Dataset['bands'];
  const facts = {} as Dataset['facts'];
  for (const [name, table, band] of [['portfolio', 'FactPortfolio', ''], ['amount', 'FactAmount', 'AmountBand'], ['income', 'FactIncome', 'IncomeBand'], ['dti', 'FactDTI', 'DTIBand']] as const) {
    const rows = tables[table].map(r => {
      if (!calendar.some(x => x.key === r.MonthKey) || !purposes.some(x => x.key === r.Purpose) || !ownership.some(x => x.key === r.Ownership) || (band && !bands[name as 'amount'].some(x => x.key === r[band]))) throw new Error('Unsupported aggregate dimension member.');
      const result = { month: integer(r.MonthKey), year: integer(r.MonthKey.slice(0, 4)), purpose: r.Purpose, ownership: r.Ownership,
        ...(band ? { band: integer(r[band]) } : {}), loans: integer(r.LoanCount), fully_paid: integer(r.FullyPaidCount), charged_off: integer(r.ChargedOffCount) };
      if (result.loans !== result.fully_paid + result.charged_off || !result.loans || result.loans > 48202) throw new Error('Aggregate outcome reconciliation failed.');
      return result;
    });
    unique(rows.map(r => `${r.month}|${r.purpose}|${r.ownership}|${r.band ?? ''}`));
    const sum = rows.reduce((s, r) => { add(s, { ...r, rate: null }); return s; }, empty());
    if (sum.loans !== 48202 || sum.fully_paid !== 41843 || sum.charged_off !== 6359) throw new Error('Portfolio population mismatch.');
    facts[name] = rows;
  }
  // Every financial fact must reduce to the exact base fact at the shared grain.
  const base = new Map(facts.portfolio.map(r => [`${r.month}|${r.purpose}|${r.ownership}`, r]));
  for (const name of ['amount', 'income', 'dti'] as const) {
    const reduced = new Map<string, Counts>();
    for (const row of facts[name]) { const key = `${row.month}|${row.purpose}|${row.ownership}`; const sum = reduced.get(key) ?? empty(); add(sum, { ...row, rate: null }); reduced.set(key, sum); }
    if (reduced.size !== base.size) throw new Error('Financial/base grain mismatch.');
    for (const [key, row] of reduced) { const target = base.get(key); if (!target || ['loans', 'fully_paid', 'charged_off'].some(k => row[k as keyof Counts] !== target[k as 'loans'])) throw new Error('Financial fact disagrees with base population.'); }
  }
  const result = { calendar, purposes, ownership, bands, facts };
  function freeze(value: unknown) { if (typeof value === 'object' && value !== null) { Object.values(value).forEach(freeze); Object.freeze(value); } }
  freeze(result); return result;
}

export async function loadPortfolio(signal?: AbortSignal): Promise<Dataset> {
  const entries = await Promise.all(Object.entries(PORTFOLIO_ID.tables).map(async ([name, spec]) => {
    const response = await fetch(`/portfolio/${spec.file}`, { signal, cache: 'no-store' });
    if (!response.ok) throw new Error('A required local portfolio asset is unavailable.');
    const bytes = await response.arrayBuffer();
    const digest = [...new Uint8Array(await crypto.subtle.digest('SHA-256', bytes))].map(v => v.toString(16).padStart(2, '0')).join('');
    if (bytes.byteLength !== spec.bytes || digest !== spec.sha256) throw new Error('Portfolio asset integrity mismatch. No unverified analytics can be shown.');
    const text = new TextDecoder('utf-8', { fatal: true }).decode(bytes);
    return [name, parseCsv(text, spec.columns, spec.rows)] as const;
  }));
  return assemble(Object.fromEntries(entries));
}

export function calculate(data: Dataset, filters: Filters): Analysis {
  const match = (r: Fact) => (filters.year === 'all' || String(r.year) === filters.year) && (filters.month === 'all' || String(r.month) === filters.month) && (filters.purpose === 'all' || r.purpose === filters.purpose) && (filters.ownership === 'all' || r.ownership === filters.ownership);
  const selected = Object.fromEntries(Object.entries(data.facts).map(([k, rows]) => [k, rows.filter(match)])) as Dataset['facts'];
  const sum = (rows: Fact[]) => finish(rows.reduce((s, r) => { add(s, { ...r, rate: null }); return s; }, empty()));
  const totals = sum(selected.portfolio);
  const group = (rows: Fact[], members: { key: string; label: string }[], field: 'month' | 'year' | 'purpose' | 'ownership' | 'band'): Group[] => {
    const lookup = new Map(members.map(m => [m.key, { ...m, ...empty() }]));
    for (const row of rows) { const target = lookup.get(String(row[field])); if (target) add(target, { ...row, rate: null }); }
    return [...lookup.values()].map(finish);
  };
  const months = data.calendar.filter(m => (filters.year === 'all' || m.year === filters.year) && (filters.month === 'all' || m.key === filters.month));
  const years = [...new Set(months.map(m => m.year))].map(key => ({ key, label: key }));
  const measures: (number | null)[] = [totals.loans, totals.fully_paid, totals.charged_off, totals.rate];
  for (const name of ['amount', 'income', 'dti'] as const) { const n = sum(selected[name]); measures.push(n.loans, n.charged_off, n.rate); }
  return { totals, measures, months: group(selected.portfolio, months, 'month'), years: group(selected.portfolio, years, 'year'),
    purposes: group(selected.portfolio, data.purposes.filter(r => filters.purpose === 'all' || r.key === filters.purpose), 'purpose'),
    ownership: group(selected.portfolio, data.ownership.filter(r => filters.ownership === 'all' || r.key === filters.ownership), 'ownership'),
    amount: group(selected.amount, data.bands.amount, 'band'), income: group(selected.income, data.bands.income, 'band'), dti: group(selected.dti, data.bands.dti, 'band') };
}
