const API_BASE = '';
const TOKEN_KEY = 'piiwipe_token';

export function getToken(): string | null {
	if (typeof localStorage === 'undefined') return null;
	return localStorage.getItem(TOKEN_KEY);
}

export function setToken(token: string | null) {
	if (typeof localStorage === 'undefined') return;
	if (token) localStorage.setItem(TOKEN_KEY, token);
	else localStorage.removeItem(TOKEN_KEY);
}

async function request<T>(path: string, init?: RequestInit): Promise<T> {
	const headers: Record<string, string> = {
		'Content-Type': 'application/json',
		...(init?.headers as Record<string, string> | undefined)
	};
	const token = getToken();
	if (token) headers['Authorization'] = `Bearer ${token}`;

	const res = await fetch(`${API_BASE}${path}`, {
		...init,
		headers,
		credentials: 'include'
	});
	if (res.status === 401 && !path.includes('/auth/')) {
		const err = new Error('401: Authentication required') as Error & { status?: number };
		err.status = 401;
		throw err;
	}
	if (!res.ok) {
		let detail = res.statusText;
		try {
			const body = await res.json();
			detail = body.detail ?? JSON.stringify(body);
		} catch {
			/* ignore */
		}
		throw new Error(`${res.status}: ${detail}`);
	}
	if (res.status === 204) return undefined as T;
	return res.json() as Promise<T>;
}

export type DashboardSummary = {
	exposure_score: number;
	profiles_count: number;
	active_listings: number;
	pending_opt_outs: number;
	human_required_open: number;
	brokers_enabled: number;
	brokers_total: number;
	recent_tasks: HumanTask[];
	formula_version: string;
	primary_profile_id: string | null;
	needs_onboarding: boolean;
	jobs_queued: number;
	jobs_running: number;
	automation_enabled: boolean;
	dry_run: boolean;
};

export type Profile = {
	id: string;
	display_name: string;
	is_primary: boolean;
	notes: string | null;
	created_at: string;
	updated_at: string;
	archived_at: string | null;
};

export type Identifier = {
	id: string;
	profile_id: string;
	kind: string;
	value_json: Record<string, unknown>;
	is_current: boolean;
	notes: string | null;
	created_at: string;
};

export type ProfileWithIdentifiers = Profile & { identifiers: Identifier[] };

export type HumanTask = {
	id: string;
	listing_id: string | null;
	job_id: string | null;
	title: string;
	instructions_md: string;
	status: string;
	priority: string;
	evidence_paths_json: string[];
	deep_link_url: string | null;
	resolution_notes: string | null;
	created_at: string;
	resolved_at: string | null;
};

export type Broker = {
	id: string;
	name: string;
	category: string;
	priority: number;
	playbook_version: string;
	status: string;
	legal_basis: string;
	expected_processing_days: number;
	has_captcha: boolean;
	website_url: string | null;
	opt_out_url: string | null;
	/** ISO markets, e.g. US / CA. Empty = all markets. */
	countries: string[];
	notes: string | null;
};

export type Listing = {
	id: string;
	profile_id: string;
	broker_id: string;
	external_url: string | null;
	match_confidence: number;
	status: string;
	first_seen_at: string;
	last_seen_at: string;
	next_recheck_at: string | null;
	notes: string | null;
};

export type Health = {
	status: string;
	version: string;
	database: string;
	playbooks_loaded: number;
	automation_enabled?: boolean;
	dry_run?: boolean;
	auth_required?: boolean;
	encryption_enabled?: boolean;
};

export type OnboardingStatus = {
	complete: boolean;
	profiles_count: number;
	has_primary: boolean;
	suggested_next: string;
};

export type LegalTemplate = {
	id: string;
	name: string;
	description: string;
	legal_basis: string;
};

export type GeneratedLetter = {
	template_id: string;
	template_name: string;
	subject: string;
	body: string;
	context_summary: Record<string, unknown>;
};

export type AuditEvent = {
	id: string;
	ts: string;
	actor: string;
	action: string;
	entity_type: string | null;
	entity_id: string | null;
	detail_json: Record<string, unknown>;
};

export type ListingAction =
	| 'mark_submitted'
	| 'mark_pending'
	| 'mark_removed'
	| 'mark_relisted'
	| 'mark_ignored'
	| 'needs_human'
	| 'mark_failed'
	| 'reopen';

export type Job = {
	id: string;
	type: string;
	status: string;
	profile_id: string | null;
	broker_id: string | null;
	listing_id: string | null;
	priority: number;
	scheduled_for: string;
	started_at: string | null;
	finished_at: string | null;
	attempts: number;
	max_attempts: number;
	last_error: string | null;
	payload_json: Record<string, unknown>;
	created_at: string;
};

export type AuthStatus = {
	auth_required: boolean;
	authenticated: boolean;
	encryption_enabled: boolean;
};

export type SystemStatus = {
	version: string;
	auth_required: boolean;
	encryption_enabled: boolean;
	encryption_fingerprint: string | null;
	automation_enabled: boolean;
	dry_run: boolean;
	scheduler_enabled: boolean;
	evidence_retention_days: number;
	audit_retention_days: number;
	evidence_bytes: number;
	evidence_path: string;
	browser_concurrency: number;
	full_scan_cron: string;
};

export type ExposureHistory = {
	profile_id: string;
	points: Array<{
		captured_at: string;
		score: number;
		active_listings: number;
		pending: number;
		human_required: number;
	}>;
};

export type AddressSuggestion = {
	label: string;
	street: string;
	city: string;
	state: string;
	zip: string;
	country: string;
	lat?: string | null;
	lon?: string | null;
	/** Present when Nominatim knew the house number */
	house_number?: string;
	/** Road name without house number */
	road?: string;
};

export type AddressAutocompleteResponse = {
	query: string;
	enabled: boolean;
	provider: string;
	results: AddressSuggestion[];
};

export const api = {
	health: () => request<Health>('/api/health'),
	authStatus: () => request<AuthStatus>('/api/auth/status'),
	login: async (password: string) => {
		const res = await request<{ token: string }>('/api/auth/login', {
			method: 'POST',
			body: JSON.stringify({ password })
		});
		setToken(res.token);
		return res;
	},
	logout: async () => {
		try {
			await request('/api/auth/logout', { method: 'POST' });
		} finally {
			setToken(null);
		}
	},
	dashboard: () => request<DashboardSummary>('/api/dashboard/summary'),
	exposureHistory: (days = 90, profile_id?: string) => {
		const q = new URLSearchParams({ days: String(days) });
		if (profile_id) q.set('profile_id', profile_id);
		return request<ExposureHistory>(`/api/dashboard/exposure?${q}`);
	},
	listProfiles: () => request<Profile[]>('/api/profiles'),
	getProfile: (id: string) => request<ProfileWithIdentifiers>(`/api/profiles/${id}`),
	createProfile: (body: {
		display_name: string;
		is_primary?: boolean;
		notes?: string;
		identifiers?: Array<{
			kind: string;
			value_json: Record<string, unknown>;
			is_current?: boolean;
		}>;
	}) =>
		request<ProfileWithIdentifiers>('/api/profiles', {
			method: 'POST',
			body: JSON.stringify(body)
		}),
	updateProfile: (
		id: string,
		body: {
			display_name?: string;
			is_primary?: boolean;
			notes?: string | null;
			archived?: boolean;
		}
	) =>
		request<ProfileWithIdentifiers>(`/api/profiles/${id}`, {
			method: 'PATCH',
			body: JSON.stringify(body)
		}),
	addIdentifier: (
		profileId: string,
		body: {
			kind: string;
			value_json: Record<string, unknown>;
			is_current?: boolean;
			notes?: string | null;
		}
	) =>
		request<Identifier>(`/api/profiles/${profileId}/identifiers`, {
			method: 'POST',
			body: JSON.stringify(body)
		}),
	updateIdentifier: (
		profileId: string,
		identifierId: string,
		body: {
			kind: string;
			value_json: Record<string, unknown>;
			is_current?: boolean;
			notes?: string | null;
		}
	) =>
		request<Identifier>(`/api/profiles/${profileId}/identifiers/${identifierId}`, {
			method: 'PATCH',
			body: JSON.stringify(body)
		}),
	deleteIdentifier: (profileId: string, identifierId: string) =>
		request<void>(`/api/profiles/${profileId}/identifiers/${identifierId}`, {
			method: 'DELETE'
		}),
	listTasks: (openOnly = true) =>
		request<HumanTask[]>(`/api/tasks${openOnly ? '?open_only=true' : ''}`),
	resolveTask: (id: string, status: 'done' | 'dismissed', resolution_notes?: string) =>
		request<HumanTask>(`/api/tasks/${id}/resolve`, {
			method: 'POST',
			body: JSON.stringify({ status, resolution_notes })
		}),
	listBrokers: () => request<Broker[]>('/api/brokers'),
	syncBrokers: () => request<{ synced: number }>('/api/brokers/sync', { method: 'POST' }),
	listListings: () => request<Listing[]>('/api/listings'),
	createListing: (body: {
		profile_id: string;
		broker_id: string;
		external_url?: string;
		match_confidence?: number;
		create_human_task?: boolean;
		notes?: string;
	}) =>
		request<Listing>('/api/listings', {
			method: 'POST',
			body: JSON.stringify(body)
		}),
	listingAction: (id: string, action: ListingAction, notes?: string, create_human_task?: boolean) =>
		request<Listing>(`/api/listings/${id}/actions`, {
			method: 'POST',
			body: JSON.stringify({ action, notes, create_human_task })
		}),
	onboardingStatus: () => request<OnboardingStatus>('/api/onboarding/status'),
	completeOnboarding: (body: {
		display_name: string;
		full_name?: string;
		email?: string;
		phone?: string;
		aliases?: string[];
		addresses?: Array<{
			street?: string;
			city?: string;
			state?: string;
			zip?: string;
			country?: string;
			is_current?: boolean;
		}>;
		dob?: string;
		notes?: string;
		is_primary?: boolean;
	}) =>
		request<ProfileWithIdentifiers>('/api/onboarding/complete', {
			method: 'POST',
			body: JSON.stringify(body)
		}),
	listLegalTemplates: () => request<LegalTemplate[]>('/api/legal/templates'),
	generateLetter: (body: {
		template_id: string;
		profile_id: string;
		broker_id?: string;
		listing_id?: string;
		extra_notes?: string;
	}) =>
		request<GeneratedLetter>('/api/legal/generate', {
			method: 'POST',
			body: JSON.stringify(body)
		}),
	listAudit: (limit = 100) => request<AuditEvent[]>(`/api/audit?limit=${limit}`),
	listJobs: (limit = 50) => request<Job[]>(`/api/jobs?limit=${limit}`),
	triggerScan: (profile_id?: string) =>
		request<Job>('/api/jobs/scan', {
			method: 'POST',
			body: JSON.stringify({ profile_id: profile_id ?? null })
		}),
	triggerSearch: (profile_id: string, broker_id: string) =>
		request<Job>('/api/jobs/search', {
			method: 'POST',
			body: JSON.stringify({ profile_id, broker_id })
		}),
	triggerOptOut: (listing_id: string) =>
		request<Job>('/api/jobs/opt-out', {
			method: 'POST',
			body: JSON.stringify({ listing_id })
		}),
	triggerHealth: (broker_id?: string) =>
		request<Job[]>('/api/jobs/health', {
			method: 'POST',
			body: JSON.stringify({ broker_id: broker_id ?? null })
		}),
	cancelJob: (id: string) => request<Job>(`/api/jobs/${id}/cancel`, { method: 'POST' }),
	systemStatus: () => request<SystemStatus>('/api/settings/system'),
	runRetention: () =>
		request<{ evidence_dirs: number; audit_rows: number }>('/api/settings/retention/run', {
			method: 'POST'
		}),
	addressAutocomplete: (q: string, limit = 5, countries?: string) => {
		const params = new URLSearchParams({
			q,
			limit: String(limit)
		});
		if (countries) params.set('countries', countries);
		return request<AddressAutocompleteResponse>(`/api/geo/autocomplete?${params}`);
	}
};
