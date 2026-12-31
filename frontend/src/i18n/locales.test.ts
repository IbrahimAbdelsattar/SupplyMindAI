import { describe, expect, it } from 'vitest';

type Tree = { [key: string]: unknown };

const files = import.meta.glob<{ default: Tree }>('../../locales/*/*.json', { eager: true });

const flatten = (node: Tree, prefix = ''): [string, unknown][] =>
  Object.entries(node).flatMap(([key, value]) =>
    value && typeof value === 'object' && !Array.isArray(value)
      ? flatten(value as Tree, `${prefix}${key}.`)
      : [[prefix + key, value] as [string, unknown]],
  );

/** Languages have different plural forms, so compare keys without the suffix. */
const base = (key: string) => key.replace(/_(zero|one|two|few|many|other)$/, '');
const keys = (path: string) => new Set(flatten(files[path].default).map(([key]) => base(key)));

const english = Object.keys(files).filter((path) => path.includes('/en/'));

describe('translations', () => {
  it.each(english)('%s has every key in Arabic', (path) => {
    const arabic = keys(path.replace('/en/', '/ar/'));
    expect([...keys(path)].filter((key) => !arabic.has(key))).toEqual([]);
  });

  it('uses {{double}} braces for placeholders', () => {
    const single = Object.entries(files).flatMap(([path, file]) =>
      flatten(file.default)
        .filter(([, value]) => typeof value === 'string' && /(^|[^{]){\w+}(?!})/.test(value))
        .map(([key]) => `${path}: ${key}`),
    );
    expect(single).toEqual([]);
  });
});
