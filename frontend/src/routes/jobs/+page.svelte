<script lang="ts">
	import { onMount } from 'svelte';
	import Tip from '$lib/components/Tip.svelte';
	import { api, type Broker, type Job, type Profile } from '$lib/api';
	import { JOB_ACTION_HELP, JOB_STATUS_HELP } from '$lib/help';

	let jobs = $state<Job[]>([]);
	let profiles = $state<Profile[]>([]);
	let brokers = $state<Broker[]>([]);
	let error = $state<string | null>(null);
	let notice = $state<string | null>(null);
	let busy = $state(false);
	let profileId = $state('');
	let brokerId = $state('example_com');

	async function load() {
		error = null;
		try {
			[jobs, profiles, brokers] = await Promise.all([
				api.listJobs(80),
				api.listProfiles(),
				api.listBrokers()
			]);
			if (!profileId && profiles[0]) profileId = profiles[0].id;
			if (brokers.length && !brokers.find((b) => b.id === brokerId)) {
				brokerId = brokers.find((b) => b.status === 'enabled')?.id || brokers[0].id;
			}
		} catch (e) {
			error = e instanceof Error ? e.message : String(e);
		}
	}

	async function runScan() {
		busy = true;
		error = null;
		notice = null;
		try {
			await api.triggerScan(profileId || undefined);
			notice =
				'Full scan queued — one search job per enabled broker. Watch this table and Listings.';
			await load();
		} catch (e) {
			error = e instanceof Error ? e.message : String(e);
		} finally {
			busy = false;
		}
	}

	async function runSearch() {
		if (!profileId || !brokerId) return;
		busy = true;
		error = null;
		notice = null;
		try {
			await api.triggerSearch(profileId, brokerId);
			notice = `Search queued for ${brokerId}. New finds appear under Listings.`;
			await load();
		} catch (e) {
			error = e instanceof Error ? e.message : String(e);
		} finally {
			busy = false;
		}
	}

	async function runHealth() {
		busy = true;
		error = null;
		notice = null;
		try {
			await api.triggerHealth(brokerId || undefined);
			notice = 'Health check queued — only tests if the site loads, not if you are listed.';
			await load();
		} catch (e) {
			error = e instanceof Error ? e.message : String(e);
		} finally {
			busy = false;
		}
	}

	function statusClass(status: string) {
		if (status === 'succeeded') return 'ok';
		if (status === 'failed' || status === 'needs_human') return 'danger';
		if (status === 'running' || status === 'queued') return 'warn';
		return '';
	}

	onMount(() => {
		load();
		const t = setInterval(load, 5000);
		return () => clearInterval(t);
	});
</script>

<header class="page-header row" style="justify-content: space-between; margin-bottom: 1.25rem;">
	<div>
		<h1>Automation jobs</h1>
		<p class="page-sub">
			Queue work for the background worker. It polls every few seconds — this table auto-refreshes.
		</p>
	</div>
	<button onclick={load} disabled={busy} title="Refresh job list now">Refresh</button>
</header>

{#if error}
	<p class="error">{error}</p>
{/if}
{#if notice}
	<p class="badge ok" style="margin-bottom: 1rem;">{notice}</p>
{/if}

<section class="help-callout" style="margin-bottom: 1.25rem;">
	<strong>Which button should I use?</strong>
	<ul>
		<li>
			<strong>{JOB_ACTION_HELP.search.label}</strong> — {JOB_ACTION_HELP.search.tip}
		</li>
		<li>
			<strong>{JOB_ACTION_HELP.full_scan.label}</strong> — {JOB_ACTION_HELP.full_scan.tip}
		</li>
		<li>
			<strong>{JOB_ACTION_HELP.health.label}</strong> — {JOB_ACTION_HELP.health.tip}
		</li>
	</ul>
</section>

<section class="card stack" style="margin-bottom: 1.25rem;">
	<h2 style="margin: 0; font-size: 1.05rem;">Trigger</h2>
	<label class="stack" style="gap: 0.35rem;">
		<span class="muted" style="font-size: 0.85rem;">
			Profile
			<Tip text="Who to search for. Full scan can run for all household profiles (e.g. you + a Canadian partner). Each profile only hits brokers for their address markets (US / CA)." />
		</span>
		<select bind:value={profileId}>
			<option value="">All profiles (full scan only)</option>
			{#each profiles as p}
				<option value={p.id}>{p.display_name}</option>
			{/each}
		</select>
	</label>
	<label class="stack" style="gap: 0.35rem;">
		<span class="muted" style="font-size: 0.85rem;">
			Broker
			<Tip text="Site to search or health-check. Prefer real brokers over example_com for real finds." />
		</span>
		<select bind:value={brokerId}>
			{#each brokers as b}
				<option value={b.id}>{b.name} ({b.status})</option>
			{/each}
		</select>
	</label>
	<div class="action-bar">
		<button
			class="primary"
			onclick={runSearch}
			disabled={busy || !profileId}
			title={JOB_ACTION_HELP.search.tip}
		>
			{JOB_ACTION_HELP.search.label}
		</button>
		<button onclick={runScan} disabled={busy} title={JOB_ACTION_HELP.full_scan.tip}>
			{JOB_ACTION_HELP.full_scan.label}
		</button>
		<button onclick={runHealth} disabled={busy} title={JOB_ACTION_HELP.health.tip}>
			{JOB_ACTION_HELP.health.label}
		</button>
	</div>
	<p class="muted" style="margin: 0; font-size: 0.85rem;">
		Set <code>PIIWIPE_DRY_RUN=false</code> on Unraid for real browser searches. Results show under
		<a href="/listings">Listings</a>; CAPTCHA work under <a href="/tasks">Tasks</a>.
	</p>
</section>

<section class="card">
	{#if jobs.length === 0}
		<div class="empty-state">
			<div class="emoji">⚙️</div>
			<p style="margin: 0;">No jobs yet — start a search above.</p>
		</div>
	{:else}
		<div class="table-scroll desktop-only">
			<table>
				<thead>
					<tr>
						<th>Type</th>
						<th>Status <Tip text="Tap ? or hover a status for a short explanation." /></th>
						<th>Broker</th>
						<th>Tries</th>
						<th>Error / note</th>
						<th>When</th>
					</tr>
				</thead>
				<tbody>
					{#each jobs as j}
						<tr>
							<td><code>{j.type}</code></td>
							<td>
								<span
									class="badge {statusClass(j.status)}"
									title={JOB_STATUS_HELP[j.status] || j.status}
								>
									{j.status}
								</span>
							</td>
							<td class="muted">{j.broker_id || '—'}</td>
							<td>{j.attempts}/{j.max_attempts}</td>
							<td class="muted" style="font-size: 0.8rem; max-width: 220px;">
								{j.last_error || '—'}
							</td>
							<td class="muted" style="font-size: 0.8rem; white-space: nowrap;">
								{new Date(j.created_at).toLocaleString()}
							</td>
						</tr>
					{/each}
				</tbody>
			</table>
		</div>
		<div class="mobile-cards">
			{#each jobs as j}
				<article class="mobile-card">
					<div class="mobile-card-top">
						<code>{j.type}</code>
						<span
							class="badge {statusClass(j.status)}"
							title={JOB_STATUS_HELP[j.status] || j.status}
						>
							{j.status}
						</span>
					</div>
					<div class="mobile-card-meta">
						<span>{j.broker_id || 'all brokers'}</span>
						<span>{j.attempts}/{j.max_attempts} tries</span>
						<span>{new Date(j.created_at).toLocaleString()}</span>
					</div>
					{#if j.last_error}
						<p class="muted" style="margin: 0; font-size: 0.82rem;">{j.last_error}</p>
					{/if}
				</article>
			{/each}
		</div>
	{/if}
</section>
