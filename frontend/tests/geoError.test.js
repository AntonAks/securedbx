/**
 * countryNotAllowedError — recognises the backend's stable error code.
 *
 * Run with: npx vitest run tests/geoError.test.js
 */

import { describe, it, expect } from 'vitest';
import { countryNotAllowedError } from '../src/lib/api.js';

describe('countryNotAllowedError', () => {
    it('recognises the geo code', () => {
        expect(countryNotAllowedError({ error: 'whatever', code: 'country_not_allowed' })).toBe(true);
    });

    it('ignores other codes', () => {
        expect(countryNotAllowedError({ error: 'nope', code: 'something_else' })).toBe(false);
    });

    it('ignores bodies with no code', () => {
        expect(countryNotAllowedError({ error: 'File not found' })).toBe(false);
    });

    it('handles an empty body', () => {
        expect(countryNotAllowedError({})).toBe(false);
    });

    it('handles a missing body', () => {
        expect(countryNotAllowedError(undefined)).toBe(false);
    });

    it('does not match on message text', () => {
        expect(countryNotAllowedError({ error: 'restricted access by country' })).toBe(false);
    });
});
