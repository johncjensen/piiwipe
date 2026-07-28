<script lang="ts">
	import { onMount } from 'svelte';
	import { goto } from '$app/navigation';
	import { api, type OnboardingStatus } from '$lib/api';
	import AddressAutocomplete from '$lib/components/AddressAutocomplete.svelte';
	import { formatPhoneInput, phoneForStorage, toE164 } from '$lib/phone';

	let step = $state(0);
	let error = $state<string | null>(null);
	let saving = $state(false);
	let status = $state<OnboardingStatus | null>(null);

	let displayName = $state('');
	let fullName = $state('');
	let email = $state('');
	let phone = $state('');
	let aliasText = $state('');
	let street = $state('');
	let city = $state('');
	let stateCode = $state('');
	let zip = $state('');
	let country = $state('US');
	let notes = $state('');

	const steps = ['Welcome', 'Identity', 'Contact', 'Address', 'Review'];

	function onPhoneInput(e: Event) {
		const el = e.currentTarget as HTMLInputElement;
		phone = formatPhoneInput(el.value);
		// Keep caret near end after reformat (good enough for progressive mask)
		requestAnimationFrame(() => {
			el.value = phone;
			el.setSelectionRange(phone.length, phone.length);
		});
	}

	onMount(async () => {
		try {
			status = await api.onboardingStatus();
			if (status.complete) {
				// Still allow re-running wizard to add another person later via Profiles
			}
		} catch (e) {
			error = e instanceof Error ? e.message : String(e);
		}
	});

	function next() {
		error = null;
		if (step === 1 && !displayName.trim()) {
			error = 'Display name is required.';
			return;
		}
		if (step < steps.length - 1) step += 1;
	}

	function back() {
		error = null;
		if (step > 0) step -= 1;
	}

	async function finish() {
		saving = true;
		error = null;
		try {
			const aliases = aliasText
				.split(',')
				.map((s) => s.trim())
				.filter(Boolean);
			const addresses = [];
			if (street || city || stateCode || zip) {
				addresses.push({
					street,
					city,
					state: stateCode,
					zip,
					country: country || 'US',
					is_current: true
				});
			}
			const phoneStored = phone.trim() ? phoneForStorage(phone) : undefined;
			await api.completeOnboarding({
				display_name: displayName.trim(),
				full_name: (fullName || displayName).trim(),
				email: email.trim() || undefined,
				phone: phoneStored,
				aliases,
				addresses,
				notes: notes.trim() || undefined,
				is_primary: true
			});
			await goto('/');
		} catch (e) {
			error = e instanceof Error ? e.message : String(e);
		} finally {
			saving = false;
		}
	}
</script>

<header style="margin-bottom: 1.5rem;">
	<h1 style="margin: 0 0 0.25rem;">Onboarding</h1>
	<p class="muted" style="margin: 0;">
		Enter your info once — it never leaves this Unraid host.
	</p>
</header>

<ol class="steps">
	{#each steps as label, i}
		<li class:active={i === step} class:done={i < step}>{i + 1}. {label}</li>
	{/each}
</ol>

{#if error}
	<p class="error">{error}</p>
{/if}

<section class="card stack" style="max-width: 560px;">
	{#if step === 0}
		<p style="margin: 0;">
			Piiwipe tracks people-search listings for <strong>you and your household</strong> in the
			<strong>United States and Canada</strong>, generates opt-out letters (CCPA / PIPEDA / GDPR),
			and automates removals with Playwright when playbooks allow.
		</p>
		<ul class="muted" style="margin: 0; padding-left: 1.2rem;">
			<li>All data stays in local SQLite under <code>/data</code></li>
			<li>No third-party privacy SaaS</li>
			<li>Add each person as a profile — full scans run per address market (US / CA)</li>
			<li>You only get notified when something needs a human</li>
		</ul>
		{#if status?.complete}
			<p class="muted" style="margin: 0;">
				You already have {status.profiles_count} profile(s). You can still add another person here,
				or manage them under Profiles.
			</p>
		{/if}
	{:else if step === 1}
		<label class="stack" style="gap: 0.35rem;">
			<span class="muted" style="font-size: 0.85rem;">Display name *</span>
			<input bind:value={displayName} placeholder="How you want to see this profile" />
		</label>
		<label class="stack" style="gap: 0.35rem;">
			<span class="muted" style="font-size: 0.85rem;">Legal full name</span>
			<input bind:value={fullName} placeholder="Defaults to display name" />
		</label>
		<label class="stack" style="gap: 0.35rem;">
			<span class="muted" style="font-size: 0.85rem;">Aliases / former names (comma-separated)</span>
			<input bind:value={aliasText} placeholder="J. Smith, Jane S." />
		</label>
	{:else if step === 2}
		<label class="stack" style="gap: 0.35rem;">
			<span class="muted" style="font-size: 0.85rem;">Email</span>
			<input bind:value={email} type="email" placeholder="you@example.com" />
		</label>
		<label class="stack" style="gap: 0.35rem;">
			<span class="muted" style="font-size: 0.85rem;">Phone (US / Canada +1)</span>
			<input
				value={phone}
				oninput={onPhoneInput}
				type="tel"
				inputmode="tel"
				autocomplete="tel"
				placeholder="(555) 555-0100"
			/>
		</label>
		<p class="muted" style="margin: 0; font-size: 0.85rem;">
			NANP formatting for US and Canadian numbers: <code>(416) 555-0100</code>
			{#if toE164(phone)}
				· saves as <code>{toE164(phone)}</code>
			{/if}
			— never sent off-host automatically.
		</p>
	{:else if step === 3}
		<AddressAutocomplete
			bind:street
			bind:city
			bind:region={stateCode}
			bind:zip
			bind:country
		/>
		<label class="stack" style="gap: 0.35rem;">
			<span class="muted" style="font-size: 0.85rem;">Notes (optional)</span>
			<textarea bind:value={notes} rows="3" placeholder="Past cities, relatives, etc."></textarea>
		</label>
	{:else}
		<p style="margin: 0;">Review before saving:</p>
		<table>
			<tbody>
				<tr><th>Display</th><td>{displayName}</td></tr>
				<tr><th>Full name</th><td>{fullName || displayName}</td></tr>
				<tr><th>Email</th><td>{email || '—'}</td></tr>
				<tr><th>Phone</th><td>{phone || '—'}</td></tr>
				<tr><th>Aliases</th><td>{aliasText || '—'}</td></tr>
				<tr>
					<th>Address</th>
					<td>
						{#if street || city}
							{street}, {city}, {stateCode} {zip}
							{#if country}
								· {country}
							{/if}
						{:else}
							—
						{/if}
					</td>
				</tr>
			</tbody>
		</table>
		<p class="muted" style="margin: 0; font-size: 0.85rem;">
			Next: add other household members under Profiles (e.g. a Canadian partner with a CA address),
			sync brokers, run a full scan from Jobs, generate CCPA or PIPEDA letters as needed, and clear
			human tasks when automation needs you.
		</p>
	{/if}

	<div class="row" style="justify-content: space-between; margin-top: 0.5rem;">
		<button onclick={back} disabled={step === 0 || saving}>Back</button>
		{#if step < steps.length - 1}
			<button class="primary" onclick={next}>Continue</button>
		{:else}
			<button class="primary" onclick={finish} disabled={saving || !displayName.trim()}>
				{saving ? 'Saving…' : 'Save profile & finish'}
			</button>
		{/if}
	</div>
</section>

<style>
	.steps {
		display: flex;
		flex-wrap: wrap;
		gap: 0.5rem 1rem;
		list-style: none;
		padding: 0;
		margin: 0 0 1.25rem;
		font-size: 0.85rem;
		color: var(--text-muted);
	}
	.steps .active {
		color: var(--accent);
		font-weight: 600;
	}
	.steps .done {
		color: var(--success);
	}
	th {
		width: 7rem;
	}
</style>
