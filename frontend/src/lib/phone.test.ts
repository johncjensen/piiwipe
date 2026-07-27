// Lightweight assertions run via node --experimental-strip-types if needed.
// Primary coverage is manual + build-time typecheck.
import { formatPhoneInput, phoneForStorage, toE164 } from './phone';

function assert(cond: boolean, msg: string) {
	if (!cond) throw new Error(msg);
}

assert(formatPhoneInput('4') === '(4', 'partial area');
assert(formatPhoneInput('415') === '(415)', 'area closed');
assert(formatPhoneInput('415555') === '(415) 555', 'prefix');
assert(formatPhoneInput('4155552671') === '(415) 555-2671', 'full');
assert(formatPhoneInput('14155552671') === '+1 (415) 555-2671', 'with country');
assert(toE164('(415) 555-2671') === '+14155552671', 'e164');
assert(phoneForStorage('(415) 555-2671') === '+14155552671', 'storage');
console.log('phone tests ok');
