<script lang="ts">
	import { onMount } from 'svelte';
	import { api, type Listing, type Profile, type Broker, type ListingAction } from '$lib/api';

	let listings = $state<Listing[]>([]);
	let profiles = $state<Profile[]>([]);
	let brokers = $state<Broker[]>([]);
	let error = $state<string | null>(null);
	let busyId = $state<string | null>(null);

	let profileId = $state('');
	let brokerId = $state('manual_optout');
	let url = $state('');
	let createTask = $state(true);
	let saving = $state(false);

	const actions: { id: ListingAction; label: string }[] = [
		{ id: 'mark_submitted', label: 'Submitted' },
		{ id: 'mark_pending', label: 'Pending' },
		{ id: 'mark_removed', label: 'Removed' },
		{ id: 'mark_relisted', label: 'Relisted' },
		{ id: 'mark_ignored', label: 'Not me' },
		{ id: 'needs_human', label: 'Need help' },
		{ id: 'reopen', label: 'Reopen' }
	];

	async function load() {
		error = null;
		try {
			[listings, profiles, brokers] = await Promise.all([
				api.listListings(),
				api.listProfiles(),
				api.listBrokers()
			]);
			if (!profileId && profiles[0]) profileId = profiles[0].id;
			if (brokers.length && !brokers.find((b) => b.id === brokerId)) {
				brokerId = brokers[0].id;
			}
		} catch (e) {
			error = e instanceof Error ? e.message : String(e);
		}
	}

	async function addListing() {
		if (!profileId || !brokerId) return;
		saving = true;
		error = null;
		try {
			await api.createListing({
				profile_id: profileId,
				broker_id: brokerId,
				external_url: url || undefined,
				match_confidence: 0.9,
				create_human_task: createTask
			});
			url = '';
			await load();
		} catch (e) {
			error = e instanceof Error ? e.message : String(e);
		} finally {
			saving = false;
		}
	}

	async function act(id: string, action: ListingAction) {
		busyId = id;
		error = null;
		try {
			await api.listingAction(id, action, undefined, action === 'needs_human');
			await load();
		} catch (e) {
			error = e instanceof Error ? e.message : String(e);
		} finally {
			busyId = null;
		}
	}

	async function queueOptOut(id: string) {
		busyId = id;
		error = null;
		try {
			await api.triggerOptOut(id);
			await load();
		} catch (e) {
			error = e instanceof Error ? e.message : String(e);
		} finally {
			busyId = null;
		}
	}

	function statusBadge(status: string) {
		if (status === 'removed' || status === 'ignored') return 'ok';
		if (status === 'human_required' || status === 'failed' || status === 'relisted') return 'danger';
		if (status === 'opt_out_submitted' || status === 'pending_removal') return 'warn';
		return '';
	}

	onMount(load);
</script>

<header style="margin-bottom: 1.5rem;">
	<h1 style="margin: 0 0 0.25rem;">Listings</h1>
	<p class="muted" style="margin: 0;">
		Track findings and move them through opt-out → pending → removed
	</p>
</header>

{#if error}
	<p class="error">{error}</p>
{/if}

<section class="card stack" style="margin-bottom: 1.25rem;">
	<h2 style="margin: 0; font-size: 1.05rem;">Add listing</h2>
	{#if profiles.length === 0}
		<p class="muted" style="margin: 0;">
			<a href="/onboarding">Complete onboarding</a> before adding listings.
		</p>
	{:else}
		<label class="stack" style="gap: 0.35rem;">
			<span class="muted" style="font-size: 0.85rem;">Profile</span>
			<select bind:value={profileId}>
				{#each profiles as p}
					<option value={p.id}>{p.display_name}</option>
				{/each}
			</select>
		</label>
		<label class="stack" style="gap: 0.35rem;">
			<span class="muted" style="font-size: 0.85rem;">Broker</span>
			<select bind:value={brokerId}>
				{#each brokers as b}
					<option value={b.id}>{b.name}</option>
				{/each}
			</select>
		</label>
		<label class="stack" style="gap: 0.35rem;">
			<span class="muted" style="font-size: 0.85rem;">URL</span>
			<input bind:value={url} placeholder="https://…" />
		</label>
		<label class="row">
			<input type="checkbox" bind:checked={createTask} style="width: auto;" />
			<span>Create human task</span>
		</label>
		<div class="row">
			<button class="primary" onclick={addListing} disabled={saving || !profileId}>
				{saving ? 'Saving…' : 'Save listing'}
			</button>
			<a href="/letters">Generate letter →</a>
		</div>
	{/if}
</section>

<section class="card">
	{#if listings.length === 0}
		<p class="muted" style="margin: 0;">No listings yet.</p>
	{:else}
		<table>
			<thead>
				<tr>
					<th>Broker</th>
					<th>Status</th>
					<th>Confidence</th>
					<th>Recheck</th>
					<th>URL</th>
					<th>Actions</th>
				</tr>
			</thead>
			<tbody>
				{#each listings as li}
					<tr>
						<td>{li.broker_id}</td>
						<td><span class="badge {statusBadge(li.status)}">{li.status}</span></td>
						<td>{Math.round(li.match_confidence * 100)}%</td>
						<td class="muted" style="font-size: 0.8rem;">
							{li.next_recheck_at ? new Date(li.next_recheck_at).toLocaleDateString() : '—'}
						</td>
						<td>
							{#if li.external_url}
								<a href={li.external_url} target="_blank" rel="noreferrer">open</a>
							{:else}
								<span class="muted">—</span>
							{/if}
						</td>
						<td>
							<div class="actions">
								<button
									class="tiny"
									disabled={busyId === li.id}
									onclick={() => queueOptOut(li.id)}
								>
									Auto opt-out
								</button>
								{#each actions as a}
									<button
										class="tiny"
										disabled={busyId === li.id}
										onclick={() => act(li.id, a.id)}
									>
										{a.label}
									</button>
								{/each}
								<a class="tiny-link" href="/letters">Letter</a>
							</div>
						</td>
					</tr>
				{/each}
			</tbody>
		</table>
	{/if}
</section>

<style>
	.actions {
		display: flex;
		flex-wrap: wrap;
		gap: 0.35rem;
		max-width: 280px;
	}
	:global(button.tiny) {
		padding: 0.25rem 0.45rem;
		font-size: 0.72rem;
	}
	.tiny-link {
		font-size: 0.72rem;
		padding: 0.25rem 0.45rem;
		border: 1px solid var(--border);
		border-radius: 8px;
		color: var(--text-muted);
		text-decoration: none;
	}
	.tiny-link:hover {
		color: var(--text);
		text-decoration: none;
	}
</style>
