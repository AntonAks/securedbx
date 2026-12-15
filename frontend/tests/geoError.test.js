/**
 * geoRestrictedError — recognises the backend's stable error code.
 *
 * Run with: npx vitest run tests/geoError.test.js
 */

import { describe, it, expect } from 'vitest';
import { geoRestrictedError } from '../src/lib/api.js';

describe('geoRestrictedError', () => {
    it('recognises the geo code', () => {
        expect(geoRestrictedError({ error: 'whatever', code: 'geo_restricted' })).toBe(true);
    });

    it('ignores other codes', () => {
        expect(geoRestrictedError({ error: 'nope', code: 'something_else' })).toBe(false);
    });

    it('ignores bodies with no code', () => {
        expect(geoRestrictedError({ error: 'File not found' })).toBe(false);
    });

    it('handles an empty body', () => {
        expect(geoRestrictedError({})).toBe(false);
    });

    it('handles a missing body', () => {
        expect(geoRestrictedError(undefined)).toBe(false);
    });

    it('does not match on message text', () => {
        expect(geoRestrictedError({ error: 'restricted access by country' })).toBe(false);
    });
});
