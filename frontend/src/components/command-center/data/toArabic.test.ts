import { describe, expect, it } from 'vitest';
import { toArabic } from './useCommandCenter';

describe('toArabic', () => {
  it('uses the Arabic text at every level and keeps English where none was sent', () => {
    const input = {
      alerts: [{ id: 'a1', title: 'Low stock', titleAr: 'مخزون منخفض', source: 'Monitor', sourceAr: '' }],
      count: 0,
      note: null,
    };
    expect(toArabic(input)).toEqual({
      alerts: [{ id: 'a1', title: 'مخزون منخفض', titleAr: 'مخزون منخفض', source: 'Monitor', sourceAr: '' }],
      count: 0,
      note: null,
    });
  });
});
