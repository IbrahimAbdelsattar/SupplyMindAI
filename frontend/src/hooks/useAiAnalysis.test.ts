import { describe, expect, it } from 'vitest';
import { partialField } from './useAiAnalysis';

describe('partialField', () => {
  it('shows a field as it is being written', () => {
    expect(partialField('```json\n{"summary": "Stock is', 'summary')).toBe('Stock is');
    expect(partialField('{"summary": "Done.", "risks": [', 'summary')).toBe('Done.');
    expect(partialField('{"sum', 'summary')).toBe('');
  });

  it('copes with escapes cut in half', () => {
    expect(partialField('{"summary": "a \\"quoted\\" word\\', 'summary')).toBe('a "quoted" word');
    expect(partialField('{"summary": "\\u0645\\u06', 'summary')).toBe('م');
    expect(partialField('{"summary": "line\nbreak', 'summary')).toBe('line\nbreak');
  });
});
