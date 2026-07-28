/**
 * Progressive NANP (+1) phone formatting for US and Canadian numbers.
 * Digits only under the hood; displays as (415) 555-2671 or +1 (416) 555-2671.
 */

export function digitsOnly(value: string): string {
	return value.replace(/\D/g, '');
}

/**
 * Format as the user types. Keeps a leading country code 1 as +1.
 */
export function formatPhoneInput(raw: string): string {
	let digits = digitsOnly(raw);
	if (!digits) return '';

	// Allow pasting +1 / 1-prefixed numbers
	let country = false;
	if (digits.startsWith('1') && digits.length > 10) {
		country = true;
		digits = digits.slice(1);
	} else if (digits.startsWith('1') && digits.length === 11) {
		country = true;
		digits = digits.slice(1);
	}

	digits = digits.slice(0, 10);
	const a = digits.slice(0, 3);
	const b = digits.slice(3, 6);
	const c = digits.slice(6, 10);

	let out = '';
	if (digits.length === 0) out = '';
	else if (digits.length < 3) out = `(${a}`;
	else if (digits.length === 3) out = `(${a}`;
	else if (digits.length < 6) out = `(${a}) ${b}`;
	else if (digits.length === 6) out = `(${a}) ${b}`;
	else out = `(${a}) ${b}-${c}`;

	// Close paren after area code once we have 3+ digits and continue typing
	if (digits.length >= 3 && digits.length < 4) {
		out = `(${a})`;
	}

	if (country) {
		return out ? `+1 ${out}` : '+1';
	}
	return out;
}

/** E.164 for US/CA (+1) numbers when we have 10 national digits. */
export function toE164(formatted: string): string | null {
	let digits = digitsOnly(formatted);
	if (digits.startsWith('1') && digits.length === 11) {
		return `+${digits}`;
	}
	if (digits.length === 10) {
		return `+1${digits}`;
	}
	return null;
}

/** Value stored on the profile: prefer E.164, else formatted text. */
export function phoneForStorage(formatted: string): string {
	const e164 = toE164(formatted);
	return e164 ?? formatted.trim();
}
