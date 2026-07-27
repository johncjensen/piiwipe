<script lang="ts">
	import { onMount } from 'svelte';
	import { api, type Profile, type ProfileWithIdentifiers } from '$lib/api';

	let profiles = $state<Profile[]>([]);
	let selected = $state<ProfileWithIdentifiers | null>(null);
	let error = $state<string | null>(null);
	let name = $state('');
	let email = $state('');
	let creating = $state(false);

	async function load() {
		error = null;
		try {
			profiles = await api.listProfiles();
		} catch (e) {
			error = e instanceof Error ? e.message : String(e);
		}
	}

	async function openProfile(id: string) {
		selected = await api.getProfile(id);
	}

	async function createProfile() {
		if (!name.trim()) return;
		creating = true;
		error = null;
		try {
			const identifiers = [];
			identifiers.push({ kind: 'full_name', value_json: { value: name.trim() } });
			if (email.trim()) {
				identifiers.push({ kind: 'email', value_json: { value: email.trim() } });
			}
			const created = await api.createProfile({
				display_name: name.trim(),
				is_primary: profiles.length === 0,
				identifiers
			});
			name = '';
			email = '';
			await load();
			selected = created;
		} catch (e) {
			error = e instanceof Error ? e.message : String(e);
		} finally {
			creating = false;
		}
	}

	onMount(load);
</script>

<header style="margin-bottom: 1.5rem;">
	<h1 style="margin: 0 0 0.25rem;">Profiles</h1>
	<p class="muted" style="margin: 0;">Household identities — stored only on this host</p>
</header>

{#if error}
	<p class="error">{error}</p>
{/if}

<div class="grid" style="grid-template-columns: 1fr 1fr; gap: 1.25rem;">
	<section class="card stack">
		<h2 style="margin: 0; font-size: 1.05rem;">Create profile</h2>
		<label class="stack" style="gap: 0.35rem;">
			<span class="muted" style="font-size: 0.85rem;">Display name</span>
			<input bind:value={name} placeholder="Primary name" />
		</label>
		<label class="stack" style="gap: 0.35rem;">
			<span class="muted" style="font-size: 0.85rem;">Email (optional)</span>
			<input bind:value={email} type="email" placeholder="you@example.com" />
		</label>
		<button class="primary" onclick={createProfile} disabled={creating || !name.trim()}>
			{creating ? 'Saving…' : 'Save profile'}
		</button>
	</section>

	<section class="card stack">
		<h2 style="margin: 0; font-size: 1.05rem;">Your profiles</h2>
		{#if profiles.length === 0}
			<p class="muted" style="margin: 0;">No profiles yet. Create one to get started.</p>
		{:else}
			<ul class="stack" style="list-style: none; margin: 0; padding: 0;">
				{#each profiles as p}
					<li>
						<button
							style="width: 100%; text-align: left;"
							onclick={() => openProfile(p.id)}
						>
							<strong>{p.display_name}</strong>
							{#if p.is_primary}<span class="badge ok">primary</span>{/if}
						</button>
					</li>
				{/each}
			</ul>
		{/if}
	</section>
</div>

{#if selected}
	<section class="card stack" style="margin-top: 1.25rem;">
		<h2 style="margin: 0; font-size: 1.05rem;">{selected.display_name}</h2>
		<p class="muted" style="margin: 0; font-family: var(--mono); font-size: 0.8rem;">{selected.id}</p>
		<table>
			<thead>
				<tr>
					<th>Kind</th>
					<th>Value</th>
					<th>Current</th>
				</tr>
			</thead>
			<tbody>
				{#each selected.identifiers as ident}
					<tr>
						<td>{ident.kind}</td>
						<td><code>{JSON.stringify(ident.value_json)}</code></td>
						<td>{ident.is_current ? 'yes' : 'no'}</td>
					</tr>
				{/each}
			</tbody>
		</table>
	</section>
{/if}

<style>
	@media (max-width: 768px) {
		.grid {
			grid-template-columns: 1fr !important;
		}
	}
</style>
