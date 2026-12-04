/**
 * Country codes and localised names, derived from Intl.DisplayNames.
 *
 * No bundled data file: the runtime already ships ICU region data. Enumerating
 * AA-ZZ and keeping the codes that resolve to a name yields the valid set.
 */

// Must stay in sync with ISO_3166_1_ALPHA_2 in backend/shared/constants.py:
// offering a country the backend rejects turns upload into a 400.
//
// Every entry would otherwise be a dead selection. ZZ is CloudFront's
// unknown-country sentinel; UK is not an ISO code (Britain is GB); the
// deprecated and reserved codes never come back as a viewer country, so
// picking "Soviet Union" or "Canary Islands" would make the secret unopenable.
const NOT_COUNTRIES = new Set([
    'ZZ', 'QO', 'EU', 'UN', 'EZ', 'XA', 'XB',
    'UK',
    'AN', 'BU', 'CS', 'DD', 'DY', 'FX', 'HV', 'NH', 'RH', 'SU', 'TP', 'VD', 'YD', 'YU', 'ZR',
    'AC', 'CP', 'CQ', 'DG', 'EA', 'IC', 'TA',
]);

const cache = new Map();

/**
 * All selectable countries, sorted by localised name.
 * @param {string} locale - BCP-47 locale, e.g. "uk" or "en"
 * @returns {Array<{code: string, name: string}>}
 */
export function listCountries(locale) {
    if (cache.has(locale)) return cache.get(locale);

    const displayNames = new Intl.DisplayNames([locale], { type: 'region' });
    const countries = [];

    for (let a = 65; a <= 90; a++) {
        for (let b = 65; b <= 90; b++) {
            const code = String.fromCharCode(a) + String.fromCharCode(b);
            if (NOT_COUNTRIES.has(code)) continue;
            let name;
            try {
                name = displayNames.of(code);
            } catch {
                continue;
            }
            // Unknown codes come back unchanged
            if (name && name !== code) countries.push({ code, name });
        }
    }

    countries.sort((x, y) => x.name.localeCompare(y.name, locale));
    cache.set(locale, countries);
    return countries;
}
