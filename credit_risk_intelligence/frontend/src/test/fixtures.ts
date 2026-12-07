// Synthetic software fixtures only. No historical demonstration records.
import type { Assessment } from '../contract';
import f6 from './f6-result.fixture.json';
import f4 from './f4-result.fixture.json';
export const syntheticForm = { annual_inc: '50000', emp_length: 'unknown', home_ownership: 'RENT', purpose: 'debt_consolidation', loan_amnt: '12000', dti: '18.5' };
export function syntheticResult(): Assessment { return JSON.parse(JSON.stringify(f6)) as Assessment; }
export function f4Result(): Assessment { return JSON.parse(JSON.stringify(f4)) as Assessment; }
