/**
 * Centralized API configuration
 * Replaces sed-based /prod ↔ /dev patching
 */

export const API_BASE = import.meta.env.VITE_API_BASE || '/prod';
export const RECAPTCHA_SITE_KEY = '6LdulTIsAAAAAJdhvyMU6B1og7GE7d5DySrQUQiv';
export const MAX_FILE_SIZE = 500 * 1024 * 1024; // 500 MB

/**
 * True when an error body carries the backend's geo-restriction code.
 * Matches on the stable code, never on message text: the server never names
 * the allowed countries, and the wording is localised in the views.
 * @param {{error?: string, code?: string}} errorData
 * @returns {boolean}
 */
export function countryNotAllowedError(errorData) {
    return errorData?.code === 'country_not_allowed';
}
