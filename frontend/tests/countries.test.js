/**
 * countries — the code list is derived from Intl.DisplayNames, not a data file.
 *
 * Run with: npx vitest run tests/countries.test.js
 */

import { describe, it, expect } from 'vitest';
import { listCountries } from '../src/lib/countries.js';

describe('listCountries', () => {
    it('includes common countries', () => {
        const codes = listCountries('en').map((c) => c.code);
        for (const code of ['UA', 'PL', 'DE', 'US', 'GB', 'NL']) {
            expect(codes).toContain(code);
        }
    });

    it('excludes non-countries and dead codes', () => {
        const codes = listCountries('en').map((c) => c.code);
        for (const code of ['ZZ', 'QO', 'EU', 'UN', 'UK', 'SU', 'YU', 'IC', 'EA']) {
            expect(codes).not.toContain(code);
        }
    });

    it('includes Kosovo, which CloudFront reports but ISO does not define', () => {
        expect(listCountries('en').map((c) => c.code)).toContain('XK');
    });

    it('matches the backend code set size', () => {
        expect(listCountries('en').length).toBe(250);
    });

    it('localises names', () => {
        const ua = listCountries('uk').find((c) => c.code === 'UA');
        expect(ua.name).toBe('Україна');
    });

    it('sorts by localised name', () => {
        const names = listCountries('en').map((c) => c.name);
        expect(names).toEqual([...names].sort((a, b) => a.localeCompare(b, 'en')));
    });

    it('caches per locale', () => {
        expect(listCountries('en')).toBe(listCountries('en'));
    });
});
