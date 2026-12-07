import { describe, expect, it } from 'vitest';
import { EMPTY_FORM, CONFIG, makeRequest as requestFor, validateForm as validateFor, type FormValues } from './contract';
const FEATURES = CONFIG.F4.features;
const makeRequest = (form: FormValues) => requestFor(form, 'F4');
const validateForm = (form: FormValues) => validateFor(form, 'F4');
import { syntheticForm } from './test/fixtures';

describe('strict manual F4 form', () => {
  it('requires all four explicit selections and maps Unknown to null only', () => {
    expect(Object.keys(validateForm(EMPTY_FORM))).toEqual(FEATURES);
    const request = makeRequest(syntheticForm);
    expect(request.predictors).toEqual({ annual_inc: 50000, emp_length: null, home_ownership: 'RENT', purpose: 'debt_consolidation' });
    expect(Object.keys(request.predictors)).toEqual(FEATURES);
    expect(makeRequest({ ...syntheticForm, emp_length: '< 1 year' }).predictors.emp_length).toBe('< 1 year');
  });
  it.each(['', ' ', '0', '-1', 'NaN', 'Infinity', '1e309', '0x10', '50,000', '$50000', 'true', 'null', '050000', '50000 '])('rejects income representation %j', annual_inc => {
    expect(validateForm({ ...syntheticForm, annual_inc }).annual_inc).toBeTruthy();
  });
  it('accepts positive finite JSON numbers without inventing a maximum', () => {
    for (const annual_inc of ['0.01', '50000.25', '1e8', '1e+100']) expect(validateForm({ ...syntheticForm, annual_inc })).toEqual({});
  });
  it('rejects unsupported categories and never passes extra fields to the model', () => {
    expect(validateForm({ ...syntheticForm, emp_length: 'n/a', home_ownership: 'OTHER', purpose: 'unlisted' })).toHaveProperty('emp_length');
    expect(Object.keys(validateForm({ ...syntheticForm, emp_length: '__MISSING__', home_ownership: 'rent', purpose: 'OTHER' }))).toHaveLength(3);
    expect(makeRequest({ ...syntheticForm, loan_status: 'Charged Off', issue_d: '2015' } as any).predictors).toEqual(makeRequest(syntheticForm).predictors);
  });
});
