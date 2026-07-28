/** Shared UX copy — tooltips and status explanations */

export const LISTING_STATUS_HELP: Record<string, string> = {
	found: 'A possible listing was discovered. Confirm it is you, then start opt-out.',
	opt_out_submitted: 'You (or automation) submitted a removal request. Waiting on the broker.',
	pending_removal: 'Removal is in progress. Recheck later to confirm it is gone.',
	removed: 'No longer listed (or marked gone). We may recheck later for re-listings.',
	relisted: 'Showed up again after removal. Queue another opt-out.',
	human_required: 'Automation could not finish — open Tasks and complete the steps.',
	failed: 'Last attempt failed. Retry opt-out or use a legal letter.',
	ignored: 'Marked as not you. Excluded from exposure score.'
};

export const LISTING_ACTION_HELP: Record<
	string,
	{ label: string; tip: string; primary?: boolean }
> = {
	auto_opt_out: {
		label: 'Start opt-out',
		tip: 'Queue automation against this broker’s removal playbook. May create a human task if CAPTCHA blocks it.',
		primary: true
	},
	mark_submitted: {
		label: 'I submitted',
		tip: 'You completed the removal form or emailed them. Schedules a recheck.'
	},
	mark_pending: {
		label: 'Waiting on them',
		tip: 'Broker is processing. Use when they acknowledged but listing is still up.'
	},
	mark_removed: {
		label: 'It’s gone',
		tip: 'Listing no longer appears. Good for exposure score.'
	},
	mark_relisted: {
		label: 'It’s back',
		tip: 'Found again after removal. Triggers follow-up workflow.'
	},
	mark_ignored: {
		label: 'Not me',
		tip: 'Wrong person / false match. Stops counting toward your score.'
	},
	needs_human: {
		label: 'Need help task',
		tip: 'Create a task for yourself with a link to finish manually.'
	},
	reopen: {
		label: 'Reopen',
		tip: 'Reset status to “found” if you need to start over.'
	},
	letter: {
		label: 'Legal letter',
		tip: 'Generate a CCPA / PIPEDA / GDPR / generic letter using this listing’s URL. Prefer PIPEDA for Canadian residents and brokers.'
	}
};

export const JOB_ACTION_HELP = {
	full_scan: {
		label: 'Scan all brokers',
		tip: 'Queues searches for enabled brokers that match each profile’s address markets (US and/or Canada). Use “All profiles” for a household sweep (e.g. you + partner).'
	},
	search: {
		label: 'Search one broker',
		tip: 'Look for your profile on a single site. Best for testing or focusing on one broker.'
	},
	health: {
		label: 'Health check',
		tip: 'Can we load this broker’s site? Does not search for you. Use if jobs keep failing.'
	}
};

export const JOB_STATUS_HELP: Record<string, string> = {
	queued: 'Waiting for the worker (runs every few seconds).',
	running: 'Automation is active right now.',
	succeeded: 'Finished without a hard error. Check Listings for new finds.',
	failed: 'Errored out. Open the error column or retry.',
	needs_human: 'Stopped for CAPTCHA or manual steps — see Tasks.',
	cancelled: 'You or the system cancelled this job.'
};

export function formatIdentifier(kind: string, value: Record<string, unknown>): string {
	if (!value || value._error) return '(encrypted / unavailable)';
	if (kind === 'address') {
		const parts = [
			value.street,
			value.city,
			value.state || value.province,
			value.zip || value.postal,
			value.country
		].filter(Boolean);
		return parts.join(', ') || JSON.stringify(value);
	}
	return String(value.value ?? value.e164 ?? JSON.stringify(value));
}

export function profileCompleteness(identifiers: { kind: string; is_current?: boolean }[]): {
	score: number;
	missing: string[];
	tips: string[];
} {
	const kinds = new Set(identifiers.map((i) => i.kind));
	const checks: { key: string; label: string; weight: number }[] = [
		{ key: 'full_name', label: 'Legal name', weight: 25 },
		{ key: 'email', label: 'Email', weight: 20 },
		{ key: 'phone', label: 'Phone', weight: 15 },
		{ key: 'address', label: 'Address', weight: 20 },
		{ key: 'alias', label: 'Alias / former name', weight: 10 }
	];
	let score = 0;
	const missing: string[] = [];
	for (const c of checks) {
		if (kinds.has(c.key)) score += c.weight;
		else missing.push(c.label);
	}
	// bonus for past address or multiple aliases
	const aliasCount = identifiers.filter((i) => i.kind === 'alias').length;
	const pastAddr = identifiers.some((i) => i.kind === 'address' && i.is_current === false);
	if (aliasCount >= 1) score = Math.min(100, score + 5);
	if (pastAddr) score = Math.min(100, score + 5);

	const tips: string[] = [];
	if (missing.includes('Alias / former name')) {
		tips.push('Add maiden names or nicknames brokers might use — helps discovery.');
	}
	if (missing.includes('Address') || !pastAddr) {
		tips.push('Former cities/addresses improve opt-out forms and legal letters.');
	}
	if (missing.includes('Phone')) {
		tips.push('Phone helps match phone-directory style brokers.');
	}
	if (score >= 90) tips.push('Profile looks solid for scanning.');

	return { score, missing, tips };
}
