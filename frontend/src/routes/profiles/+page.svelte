<script lang="ts">
	import { onMount } from 'svelte';
	import Tip from '$lib/components/Tip.svelte';
	import AddressAutocomplete from '$lib/components/AddressAutocomplete.svelte';
	import { api, type Profile, type ProfileWithIdentifiers } from '$lib/api';
	import { formatIdentifier, profileCompleteness } from '$lib/help';
	import { formatPhoneInput, phoneForStorage } from '$lib/phone';

	let profiles = $state<Profile[]>([]);
	let selected = $state<ProfileWithIdentifiers | null>(null);
	let error = $state<string | null>(null);
	let notice = $state<string | null>(null);
	let loading = $state(true);
	let saving = $state(false);

	// Edit fields
	let displayName = $state('');
	let notes = $state('');
	let isPrimary = $state(false);

	// Add identifier form
	let addKind = $state('alias');
	let addValue = $state('');
	let addStreet = $state('');
	let addCity = $state('');
	let addRegion = $state('');
	let addZip = $state('');
	let addCountry = $state('US');
	let addIsCurrent = $state(true);

	const kindOptions = [
		{ id: 'alias', label: 'Alias / former name' },
		{ id: 'email', label: 'Email' },
		{ id: 'phone', label: 'Phone' },
		{ id: 'address', label: 'Address' },
		{ id: 'full_name', label: 'Legal full name' },
		{ id: 'dob', label: 'Date of birth' },
		{ id: 'relative_name', label: 'Relative name' },
		{ id: 'username', label: 'Username' }
	];

	let completeness = $derived(
		selected ? profileCompleteness(selected.identifiers) : { score: 0, missing: [], tips: [] }
	);

	async function load() {
		error = null;
		loading = true;
		try {
			profiles = await api.listProfiles();
			if (selected) {
				selected = await api.getProfile(selected.id);
				syncEditFields(selected);
			} else if (profiles[0]) {
				await openProfile(profiles[0].id);
			}
		} catch (e) {
			error = e instanceof Error ? e.message : String(e);
		} finally {
			loading = false;
		}
	}

	function syncEditFields(p: ProfileWithIdentifiers) {
		displayName = p.display_name;
		notes = p.notes || '';
		isPrimary = p.is_primary;
	}

	async function openProfile(id: string) {
		error = null;
		notice = null;
		selected = await api.getProfile(id);
		syncEditFields(selected);
	}

	async function saveProfileMeta() {
		if (!selected || !displayName.trim()) return;
		saving = true;
		error = null;
		notice = null;
		try {
			selected = await api.updateProfile(selected.id, {
				display_name: displayName.trim(),
				notes: notes.trim() || null,
				is_primary: isPrimary
			});
			await loadProfilesOnly();
			notice = 'Profile details saved.';
		} catch (e) {
			error = e instanceof Error ? e.message : String(e);
		} finally {
			saving = false;
		}
	}

	async function loadProfilesOnly() {
		profiles = await api.listProfiles();
	}

	function onPhoneAdd(e: Event) {
		const el = e.currentTarget as HTMLInputElement;
		addValue = formatPhoneInput(el.value);
		requestAnimationFrame(() => {
			el.value = addValue;
			el.setSelectionRange(addValue.length, addValue.length);
		});
	}

	async function addIdent() {
		if (!selected) return;
		saving = true;
		error = null;
		notice = null;
		try {
			let value_json: Record<string, unknown> = {};
			if (addKind === 'address') {
				if (!addStreet && !addCity) {
					error = 'Enter at least street or city for an address.';
					saving = false;
					return;
				}
				value_json = {
					street: addStreet,
					city: addCity,
					state: addRegion,
					zip: addZip,
					country: addCountry || 'US'
				};
			} else if (addKind === 'phone') {
				const stored = phoneForStorage(addValue);
				if (!stored) {
					error = 'Enter a phone number.';
					saving = false;
					return;
				}
				value_json = { value: stored, e164: stored.startsWith('+') ? stored : undefined };
			} else {
				if (!addValue.trim()) {
					error = 'Enter a value.';
					saving = false;
					return;
				}
				value_json = { value: addValue.trim() };
			}

			await api.addIdentifier(selected.id, {
				kind: addKind,
				value_json,
				is_current: addKind === 'address' ? addIsCurrent : true
			});
			addValue = '';
			addStreet = '';
			addCity = '';
			addRegion = '';
			addZip = '';
			addIsCurrent = true;
			selected = await api.getProfile(selected.id);
			notice = 'Added to profile. Re-run a scan so new aliases can match.';
		} catch (e) {
			error = e instanceof Error ? e.message : String(e);
		} finally {
			saving = false;
		}
	}

	async function removeIdent(id: string) {
		if (!selected) return;
		if (!confirm('Remove this from your profile?')) return;
		saving = true;
		error = null;
		try {
			await api.deleteIdentifier(selected.id, id);
			selected = await api.getProfile(selected.id);
			notice = 'Removed.';
		} catch (e) {
			error = e instanceof Error ? e.message : String(e);
		} finally {
			saving = false;
		}
	}

	onMount(load);
</script>

<header class="page-header" style="margin-bottom: 1.25rem;">
	<h1>Profiles</h1>
	<p class="page-sub">
		Edit who you are hunting for — names, aliases, phones, and US/Canadian addresses. Full scans
		match each profile’s address countries to the right brokers (US, CA, or both). More
		<em>real</em> aliases and former cities usually find more listings.
		<Tip
			text="Add current and former addresses with the correct country. A Canadian partner with past CA cities + a current US home gets both market scans. Use PIPEDA letters for Canadian brokers."
		/>
	</p>
</header>

{#if error}
	<p class="error">{error}</p>
{/if}
{#if notice}
	<p class="badge ok" style="margin-bottom: 1rem;">{notice}</p>
{/if}

{#if loading && !selected}
	<p class="muted">Loading…</p>
{:else}
	<div class="layout">
		<aside class="card stack side">
			<h2 class="h">Your profiles</h2>
			{#if profiles.length === 0}
				<p class="muted" style="margin: 0;">
					No profiles yet. Use <a href="/onboarding">Onboarding</a> for the full wizard.
				</p>
			{:else}
				<ul class="plist">
					{#each profiles as p}
						<li>
							<button
								class="plist-btn"
								class:active={selected?.id === p.id}
								onclick={() => openProfile(p.id)}
							>
								<span>{p.display_name}</span>
								{#if p.is_primary}<span class="badge ok">primary</span>{/if}
							</button>
						</li>
					{/each}
				</ul>
			{/if}
			<a class="muted" href="/onboarding" style="font-size: 0.85rem;">+ Add another person (wizard)</a>
		</aside>

		{#if selected}
			<div class="stack main">
				<section class="card stack">
					<div class="row" style="justify-content: space-between;">
						<h2 class="h">Edit profile</h2>
						<span class="muted" style="font-size: 0.8rem; font-family: var(--mono);"
							>{selected.id.slice(0, 8)}…</span
						>
					</div>

					<div class="completeness-wrap">
						<div class="row" style="justify-content: space-between;">
							<span class="muted" style="font-size: 0.85rem;">
								Profile strength
								<Tip
									text="Higher strength usually means better search matches and better legal letters. 100 is not required."
								/>
							</span>
							<strong>{completeness.score}%</strong>
						</div>
						<div class="completeness" aria-hidden="true">
							<span style="width: {completeness.score}%"></span>
						</div>
						{#if completeness.tips[0]}
							<p class="muted tip-line">{completeness.tips[0]}</p>
						{/if}
					</div>

					<label class="stack field">
						<span class="muted lab">Display name</span>
						<input bind:value={displayName} />
					</label>
					<label class="row field-check">
						<input type="checkbox" bind:checked={isPrimary} style="width: auto;" />
						<span>Primary profile (used as default on Jobs / Dashboard)</span>
					</label>
					<label class="stack field">
						<span class="muted lab">Notes</span>
						<textarea bind:value={notes} rows="2" placeholder="Private notes — never leave this host"></textarea>
					</label>
					<button class="primary" onclick={saveProfileMeta} disabled={saving || !displayName.trim()}>
						{saving ? 'Saving…' : 'Save profile details'}
					</button>
				</section>

				<section class="card stack">
					<h2 class="h">
						Identifiers
						<Tip
							text="These power searches, form fills, and letters. Add maiden names and past addresses that are really yours."
						/>
					</h2>

					{#if selected.identifiers.length === 0}
						<p class="muted">No identifiers yet — add some below.</p>
					{:else}
						<table>
							<thead>
								<tr>
									<th>Type</th>
									<th>Value</th>
									<th></th>
								</tr>
							</thead>
							<tbody>
								{#each selected.identifiers as ident}
									<tr>
										<td>
											<span class="badge">{ident.kind}</span>
											{#if ident.kind === 'address' && !ident.is_current}
												<span class="badge warn">past</span>
											{/if}
										</td>
										<td class="val">{formatIdentifier(ident.kind, ident.value_json)}</td>
										<td>
											<button
												class="tiny danger-outline"
												disabled={saving}
												onclick={() => removeIdent(ident.id)}
												title="Remove this identifier"
											>
												Remove
											</button>
										</td>
									</tr>
								{/each}
							</tbody>
						</table>
					{/if}
				</section>

				<section class="card stack">
					<h2 class="h">Add identifier</h2>
					<label class="stack field">
						<span class="muted lab">Type</span>
						<select bind:value={addKind}>
							{#each kindOptions as k}
								<option value={k.id}>{k.label}</option>
							{/each}
						</select>
					</label>

					{#if addKind === 'address'}
						<AddressAutocomplete
							bind:street={addStreet}
							bind:city={addCity}
							bind:region={addRegion}
							bind:zip={addZip}
							bind:country={addCountry}
						/>
						<label class="row field-check">
							<input type="checkbox" bind:checked={addIsCurrent} style="width: auto;" />
							<span>This is my current address (uncheck for former home)</span>
						</label>
					{:else if addKind === 'phone'}
						<label class="stack field">
							<span class="muted lab">Phone (US / Canada +1)</span>
							<input value={addValue} oninput={onPhoneAdd} type="tel" placeholder="(416) 555-0100" />
						</label>
					{:else}
						<label class="stack field">
							<span class="muted lab">Value</span>
							<input
								bind:value={addValue}
								placeholder={addKind === 'email' ? 'you@example.com' : 'e.g. maiden name'}
							/>
						</label>
					{/if}

					<button class="primary" onclick={addIdent} disabled={saving}>
						{saving ? 'Adding…' : 'Add to profile'}
					</button>
					<p class="muted" style="margin: 0; font-size: 0.85rem;">
						After adding aliases, run <a href="/jobs">Search one broker</a> or a full scan so new names
						can match.
					</p>
				</section>
			</div>
		{/if}
	</div>
{/if}

<style>
	.layout {
		display: grid;
		grid-template-columns: 240px 1fr;
		gap: 1.25rem;
		align-items: start;
	}
	.side {
		position: sticky;
		top: 1rem;
	}
	.h {
		margin: 0;
		font-size: 1.05rem;
	}
	.plist {
		list-style: none;
		margin: 0;
		padding: 0;
		display: flex;
		flex-direction: column;
		gap: 0.35rem;
	}
	.plist-btn {
		width: 100%;
		text-align: left;
		display: flex;
		justify-content: space-between;
		align-items: center;
		gap: 0.5rem;
	}
	.plist-btn.active {
		border-color: var(--accent);
		background: color-mix(in srgb, var(--accent) 12%, var(--bg-elevated));
	}
	.field {
		gap: 0.35rem;
	}
	.lab {
		font-size: 0.85rem;
	}
	.field-check {
		gap: 0.5rem;
		font-size: 0.9rem;
	}
	.val {
		font-size: 0.9rem;
		word-break: break-word;
	}
	.completeness-wrap {
		display: flex;
		flex-direction: column;
		gap: 0.4rem;
	}
	.tip-line {
		margin: 0;
		font-size: 0.85rem;
	}
	@media (max-width: 800px) {
		.layout {
			grid-template-columns: 1fr;
		}
		.side {
			position: relative;
			top: 0;
		}
		table {
			font-size: 0.88rem;
		}
	}
</style>
