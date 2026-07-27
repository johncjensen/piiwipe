<script lang="ts">
	import { onMount } from 'svelte';
	import Tip from '$lib/components/Tip.svelte';
	import { api, type Listing, type Profile, type Broker, type ListingAction } from '$lib/api';
	import { LISTING_ACTION_HELP, LISTING_STATUS_HELP } from '$lib/help';

	let listings = $state<Listing[]>([]);
	let profiles = $state<Profile[]>([]);
	let brokers = $state<Broker[]>([]);
	let error = $state<string | null>(null);
	let notice = $state<string | null>(null);
	let busyId = $state<string | null>(null);
	let menuFor = $state<string | null>(null);

	let profileId = $state('');
	let brokerId = $state('manual_optout');
	let url = $state('');
	let createTask = $state(true);
	let saving = $state(false);
	let filter = $state<'all' | 'active' | 'done'>('all');

	const statusActions: ListingAction[] = [
		'mark_submitted',
		'mark_pending',
		'mark_removed',
		'mark_relisted',
		'mark_ignored',
		'reopen'
	];

	let filtered = $derived.by(() => {
		if (filter === 'all') return listings;
		if (filter === 'done') {
			return listings.filter((l) => l.status === 'removed' || l.status === 'ignored');
		}
		return listings.filter((l) => l.status !== 'removed' && l.status !== 'ignored');
	});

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
		notice = null;
		try {
			await api.createListing({
				profile_id: profileId,
				broker_id: brokerId,
				external_url: url || undefined,
				match_confidence: 0.9,
				create_human_task: createTask
			});
			url = '';
			notice = 'Listing saved. Use Start opt-out or mark status after you act.';
			await load();
		} catch (e) {
			error = e instanceof Error ? e.message : String(e);
		} finally {
			saving = false;
		}
	}

	async function act(id: string, action: ListingAction) {
		busyId = id;
		menuFor = null;
		error = null;
		notice = null;
		try {
			await api.listingAction(id, action, undefined, action === 'needs_human');
			notice = `Updated: ${LISTING_ACTION_HELP[action]?.label || action}`;
			await load();
		} catch (e) {
			error = e instanceof Error ? e.message : String(e);
		} finally {
			busyId = null;
		}
	}

	async function queueOptOut(id: string) {
		busyId = id;
		menuFor = null;
		error = null;
		notice = null;
		try {
			await api.triggerOptOut(id);
			notice = 'Opt-out job queued — watch Jobs & Tasks. CAPTCHA often needs you.';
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

	function profileName(id: string) {
		return profiles.find((p) => p.id === id)?.display_name || id.slice(0, 8);
	}

	function toggleMenu(id: string) {
		menuFor = menuFor === id ? null : id;
	}

	onMount(() => {
		load();
		const close = () => {
			menuFor = null;
		};
		// close menus on navigate/scroll optional
		return close;
	});
</script>

<header class="page-header" style="margin-bottom: 1.25rem;">
	<h1>Listings</h1>
	<p class="page-sub">
		Every place we found (or you added) your data. Workflow:
		<strong>confirm it’s you → start opt-out → mark submitted → mark gone</strong>.
	</p>
</header>

<section class="help-callout" style="margin-bottom: 1.25rem;">
	<strong>What each primary action means</strong>
	<ul>
		<li>
			<strong>Start opt-out</strong> — queues automation (may open a Task if CAPTCHA blocks it).
		</li>
		<li><strong>I submitted</strong> — you finished the form/email yourself.</li>
		<li><strong>It’s gone</strong> — listing no longer live; improves your exposure score.</li>
		<li><strong>Not me</strong> — false match; ignored for scoring.</li>
	</ul>
</section>

{#if error}
	<p class="error">{error}</p>
{/if}
{#if notice}
	<p class="badge ok" style="margin-bottom: 1rem;">{notice}</p>
{/if}

<section class="card stack" style="margin-bottom: 1.25rem;">
	<h2 style="margin: 0; font-size: 1.05rem;">
		Add listing manually
		<Tip text="Use when you found a URL yourself outside of a scan." />
	</h2>
	{#if profiles.length === 0}
		<p class="muted" style="margin: 0;">
			<a href="/onboarding">Complete onboarding</a> first.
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
			<span>Also create a reminder task</span>
		</label>
		<button class="primary" onclick={addListing} disabled={saving || !profileId}>
			{saving ? 'Saving…' : 'Save listing'}
		</button>
	{/if}
</section>

<div class="row filters" style="margin-bottom: 0.75rem;">
	<button class:primary={filter === 'active'} class="tiny" onclick={() => (filter = 'active')}
		>Active</button
	>
	<button class:primary={filter === 'done'} class="tiny" onclick={() => (filter = 'done')}
		>Done</button
	>
	<button class:primary={filter === 'all'} class="tiny" onclick={() => (filter = 'all')}
		>All</button
	>
	<button class="tiny ghost" onclick={load}>Refresh</button>
</div>

<section class="card">
	{#if filtered.length === 0}
		<div class="empty-state">
			<div class="emoji">🕵️</div>
			<p style="margin: 0 0 0.5rem;">No listings in this filter.</p>
			<p class="muted" style="margin: 0; font-size: 0.9rem;">
				Run a <a href="/jobs">search or full scan</a> to discover exposures.
			</p>
		</div>
	{:else}
		<!-- Desktop table -->
		<div class="table-scroll desktop-only">
			<table>
				<thead>
					<tr>
						<th>Broker</th>
						<th>Status <Tip text="Hover or tap ? for what statuses mean." /></th>
						<th>Match</th>
						<th>Profile</th>
						<th>Link</th>
						<th>Actions</th>
					</tr>
				</thead>
				<tbody>
					{#each filtered as li}
						<tr>
							<td><strong>{li.broker_id}</strong></td>
							<td>
								<span
									class="badge {statusBadge(li.status)}"
									title={LISTING_STATUS_HELP[li.status] || li.status}
								>
									{li.status}
								</span>
							</td>
							<td>{Math.round(li.match_confidence * 100)}%</td>
							<td class="muted" style="font-size: 0.85rem;">{profileName(li.profile_id)}</td>
							<td>
								{#if li.external_url}
									<a href={li.external_url} target="_blank" rel="noreferrer">Open</a>
								{:else}
									<span class="muted">—</span>
								{/if}
							</td>
							<td>
								<div class="action-bar">
									<button
										class="tiny action-primary"
										disabled={busyId === li.id}
										title={LISTING_ACTION_HELP.auto_opt_out.tip}
										onclick={() => queueOptOut(li.id)}
									>
										{LISTING_ACTION_HELP.auto_opt_out.label}
									</button>
									<button
										class="tiny"
										disabled={busyId === li.id}
										title={LISTING_ACTION_HELP.mark_submitted.tip}
										onclick={() => act(li.id, 'mark_submitted')}
									>
										I submitted
									</button>
									<button
										class="tiny"
										disabled={busyId === li.id}
										title={LISTING_ACTION_HELP.mark_removed.tip}
										onclick={() => act(li.id, 'mark_removed')}
									>
										It’s gone
									</button>
									<div class="more-wrap">
										<button
											class="tiny"
											type="button"
											aria-expanded={menuFor === li.id}
											onclick={() => toggleMenu(li.id)}
										>
											More ▾
										</button>
										{#if menuFor === li.id}
											<div class="more-menu">
												{#each statusActions as a}
													{#if a !== 'mark_submitted' && a !== 'mark_removed'}
														<button
															type="button"
															disabled={busyId === li.id}
															onclick={() => act(li.id, a)}
														>
															{LISTING_ACTION_HELP[a]?.label || a}
														</button>
													{/if}
												{/each}
												<a href="/letters">Legal letter</a>
											</div>
										{/if}
									</div>
								</div>
							</td>
						</tr>
					{/each}
				</tbody>
			</table>
		</div>

		<!-- Mobile cards -->
		<div class="mobile-cards">
			{#each filtered as li}
				<article class="mobile-card">
					<div class="mobile-card-top">
						<strong>{li.broker_id}</strong>
						<span
							class="badge {statusBadge(li.status)}"
							title={LISTING_STATUS_HELP[li.status] || li.status}
						>
							{li.status}
						</span>
					</div>
					<div class="mobile-card-meta">
						<span>{Math.round(li.match_confidence * 100)}% match</span>
						<span>{profileName(li.profile_id)}</span>
					</div>
					{#if li.external_url}
						<a href={li.external_url} target="_blank" rel="noreferrer">Open listing ↗</a>
					{/if}
					<div class="action-bar">
						<button
							class="action-primary"
							disabled={busyId === li.id}
							onclick={() => queueOptOut(li.id)}
						>
							Start opt-out
						</button>
						<button disabled={busyId === li.id} onclick={() => act(li.id, 'mark_submitted')}>
							I submitted
						</button>
						<button disabled={busyId === li.id} onclick={() => act(li.id, 'mark_removed')}>
							It’s gone
						</button>
					</div>
					<div class="action-bar secondary">
						<button disabled={busyId === li.id} onclick={() => act(li.id, 'mark_ignored')}>
							Not me
						</button>
						<button disabled={busyId === li.id} onclick={() => act(li.id, 'mark_pending')}>
							Waiting
						</button>
						<a class="link-btn" href="/letters">Letter</a>
					</div>
				</article>
			{/each}
		</div>
	{/if}
</section>

<style>
	.filters {
		gap: 0.5rem;
	}
	.more-wrap {
		position: relative;
	}
	.more-menu {
		position: absolute;
		right: 0;
		top: calc(100% + 4px);
		z-index: 30;
		min-width: 160px;
		display: flex;
		flex-direction: column;
		gap: 0.15rem;
		padding: 0.4rem;
		background: #0e1520;
		border: 1px solid var(--border);
		border-radius: 10px;
		box-shadow: 0 12px 32px rgba(0, 0, 0, 0.5);
	}
	.more-menu button,
	.more-menu a {
		text-align: left;
		width: 100%;
		padding: 0.55rem 0.65rem;
		border: none;
		background: transparent;
		border-radius: 8px;
		color: var(--text);
		text-decoration: none;
		font-size: 0.85rem;
		min-height: 40px;
	}
	.more-menu button:hover,
	.more-menu a:hover {
		background: var(--bg-hover);
	}
	.secondary {
		opacity: 0.95;
	}
	.link-btn {
		display: inline-flex;
		align-items: center;
		justify-content: center;
		min-height: 40px;
		padding: 0.45rem 0.7rem;
		border: 1px solid var(--border);
		border-radius: 8px;
		color: var(--text-muted);
		text-decoration: none;
		font-size: 0.8rem;
	}
	.link-btn:hover {
		color: var(--text);
		text-decoration: none;
	}
</style>
