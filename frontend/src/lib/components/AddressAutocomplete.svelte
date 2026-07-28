<script lang="ts">
	import { api, type AddressSuggestion } from '$lib/api';

	type Props = {
		street: string;
		city: string;
		/** US state or Canadian province code */
		region: string;
		zip: string;
		country?: string;
		onselect?: (s: AddressSuggestion) => void;
	};

	let {
		street = $bindable(''),
		city = $bindable(''),
		region = $bindable(''),
		zip = $bindable(''),
		country = $bindable('US'),
		onselect
	}: Props = $props();

	let suggestions = $state<AddressSuggestion[]>([]);
	let menuOpen = $state(false);
	let loading = $state(false);
	let geocodeEnabled = $state(true);
	let activeIndex = $state(-1);
	let timer: ReturnType<typeof setTimeout> | null = null;
	let blurTimer: ReturnType<typeof setTimeout> | null = null;
	let searchQuery = $state('');

	const isCanada = $derived((country || 'US').toUpperCase() === 'CA');
	const regionLabel = $derived(isCanada ? 'Province' : 'State');
	const postalLabel = $derived(isCanada ? 'Postal code' : 'ZIP');
	const regionPlaceholder = $derived(isCanada ? 'ON' : 'TX');
	const postalPlaceholder = $derived(isCanada ? 'M5V 2T6' : '78701');
	const regionMaxLen = $derived(2);

	function scheduleSearch(q: string) {
		searchQuery = q;
		if (timer) clearTimeout(timer);
		if (q.trim().length < 3) {
			suggestions = [];
			menuOpen = false;
			return;
		}
		timer = setTimeout(() => void runSearch(q), 350);
	}

	async function runSearch(q: string) {
		loading = true;
		try {
			// Bias autocomplete to the selected country; fall back to both US+CA
			const cc = (country || 'US').toLowerCase();
			const countries = cc === 'ca' || cc === 'us' ? cc : 'us,ca';
			const res = await api.addressAutocomplete(q, 6, countries);
			geocodeEnabled = res.enabled;
			// Ignore stale responses
			if (q !== searchQuery) return;
			suggestions = res.results;
			menuOpen = res.results.length > 0;
			activeIndex = -1;
		} catch {
			suggestions = [];
			menuOpen = false;
		} finally {
			loading = false;
		}
	}

	function onStreetInput(e: Event) {
		const v = (e.currentTarget as HTMLInputElement).value;
		street = v;
		scheduleSearch(v);
	}

	/** Leading house number from free-typed street (e.g. "1751 Gibb rd" → "1751"). */
	function typedHouseNumber(raw: string): string | null {
		const m = raw.trim().match(/^(\d+[A-Za-z]?)\b/);
		return m ? m[1] : null;
	}

	function streetHasHouseNumber(raw: string): boolean {
		return /^\d+[A-Za-z]?\b/.test(raw.trim());
	}

	function pick(s: AddressSuggestion) {
		// Nominatim often returns road-only hits for rural CA addresses. Keep the
		// house number the user already typed (e.g. 1751) when the suggestion lacks one.
		const suggestionStreet = (s.street || '').trim();
		const roadOnly = (s.road || '').trim();
		const fromSuggestion = suggestionStreet || roadOnly;
		if (fromSuggestion) {
			if (streetHasHouseNumber(fromSuggestion)) {
				street = fromSuggestion;
			} else {
				const house = (s.house_number || '').trim() || typedHouseNumber(street);
				street = house ? `${house} ${fromSuggestion}`.trim() : fromSuggestion;
			}
		}
		city = s.city || city;
		region = (s.state || region).slice(0, 2).toUpperCase();
		zip = s.zip || zip;
		country = (s.country || country || 'US').toUpperCase();
		suggestions = [];
		menuOpen = false;
		activeIndex = -1;
		onselect?.(s);
	}

	function onCountryChange() {
		// Re-run search with new country bias if user already typed a street
		if (street.trim().length >= 3) {
			scheduleSearch(street);
		}
	}

	function onKeydown(e: KeyboardEvent) {
		if (!menuOpen || suggestions.length === 0) return;
		if (e.key === 'ArrowDown') {
			e.preventDefault();
			activeIndex = (activeIndex + 1) % suggestions.length;
		} else if (e.key === 'ArrowUp') {
			e.preventDefault();
			activeIndex = (activeIndex - 1 + suggestions.length) % suggestions.length;
		} else if (e.key === 'Enter' && activeIndex >= 0) {
			e.preventDefault();
			pick(suggestions[activeIndex]);
		} else if (e.key === 'Escape') {
			menuOpen = false;
		}
	}

	function onBlur() {
		blurTimer = setTimeout(() => {
			menuOpen = false;
		}, 150);
	}

	function onFocus() {
		if (blurTimer) clearTimeout(blurTimer);
		if (suggestions.length) menuOpen = true;
	}
</script>

<div class="addr stack">
	<label class="stack country-wrap">
		<span class="muted label">Country</span>
		<select bind:value={country} onchange={onCountryChange} autocomplete="country">
			<option value="US">United States</option>
			<option value="CA">Canada</option>
		</select>
	</label>

	<label class="stack street-wrap">
		<span class="muted label">
			Street address
			{#if loading}<span class="hint"> · searching…</span>{/if}
		</span>
		<input
			value={street}
			oninput={onStreetInput}
			onkeydown={onKeydown}
			onblur={onBlur}
			onfocus={onFocus}
			type="text"
			autocomplete="off"
			placeholder={isCanada ? 'Start typing a Canadian address…' : 'Start typing your address…'}
			aria-autocomplete="list"
			aria-expanded={menuOpen}
			aria-controls="address-suggest-list"
			role="combobox"
		/>
		{#if menuOpen && suggestions.length}
			<ul class="dropdown" role="listbox" id="address-suggest-list">
				{#each suggestions as s, i}
					<li>
						<button
							type="button"
							class="opt"
							class:active={i === activeIndex}
							role="option"
							aria-selected={i === activeIndex}
							onmousedown={(e) => {
								e.preventDefault();
								pick(s);
							}}
						>
							{s.label}
						</button>
					</li>
				{/each}
			</ul>
		{/if}
	</label>

	<div class="row">
		<label class="stack city">
			<span class="muted label">City</span>
			<input bind:value={city} autocomplete="address-level2" />
		</label>
		<label class="stack region">
			<span class="muted label">{regionLabel}</span>
			<input
				bind:value={region}
				maxlength={regionMaxLen}
				placeholder={regionPlaceholder}
				autocomplete="address-level1"
			/>
		</label>
		<label class="stack zip">
			<span class="muted label">{postalLabel}</span>
			<input
				bind:value={zip}
				autocomplete="postal-code"
				placeholder={postalPlaceholder}
				maxlength={isCanada ? 7 : 10}
			/>
		</label>
	</div>

	<p class="muted foot">
		{#if geocodeEnabled}
			Suggestions from OpenStreetMap Nominatim (free). Biased to
			{isCanada ? 'Canada' : 'the United States'}; only the text you type is queried — optional;
			you can still enter an address manually.
		{:else}
			Address autocomplete is disabled on this host.
		{/if}
	</p>
</div>

<style>
	.country-wrap {
		gap: 0.35rem;
		max-width: 16rem;
	}
	.street-wrap {
		gap: 0.35rem;
		position: relative;
	}
	.label {
		font-size: 0.85rem;
	}
	.city {
		gap: 0.35rem;
		flex: 2;
	}
	.region,
	.zip {
		gap: 0.35rem;
		flex: 1;
	}
	.hint {
		color: var(--accent);
		font-weight: 500;
	}
	.foot {
		margin: 0;
		font-size: 0.8rem;
	}
	.dropdown {
		position: absolute;
		z-index: 20;
		left: 0;
		right: 0;
		top: calc(100% + 4px);
		margin: 0;
		padding: 0.35rem;
		list-style: none;
		background: var(--bg-elevated);
		border: 1px solid var(--border);
		border-radius: 10px;
		box-shadow: 0 12px 40px rgba(0, 0, 0, 0.45);
		max-height: 240px;
		overflow: auto;
	}
	.opt {
		width: 100%;
		text-align: left;
		border: none;
		background: transparent;
		padding: 0.55rem 0.65rem;
		border-radius: 8px;
		font-size: 0.88rem;
		line-height: 1.35;
		color: var(--text);
	}
	.opt:hover,
	.opt.active {
		background: var(--bg-hover);
	}
</style>
