<script lang="ts">
	import { onMount } from 'svelte';
	import { api, type Broker, type Job, type Profile } from '$lib/api';

	let jobs = $state<Job[]>([]);
	let profiles = $state<Profile[]>([]);
	let brokers = $state<Broker[]>([]);
	let error = $state<string | null>(null);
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
		try {
			await api.triggerScan(profileId || undefined);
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
		try {
			await api.triggerSearch(profileId, brokerId);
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
		try {
			await api.triggerHealth(brokerId || undefined);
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

<header class="row" style="justify-content: space-between; margin-bottom: 1.5rem;">
	<div>
		<h1 style="margin: 0 0 0.25rem;">Automation jobs</h1>
		<p class="muted" style="margin: 0;">
			Queue scans, opt-outs, and health checks — worker polls every few seconds
		</p>
	</div>
	<button onclick={load} disabled={busy}>Refresh</button>
</header>

{#if error}
	<p class="error">{error}</p>
{/if}

<section class="card stack" style="margin-bottom: 1.25rem;">
	<h2 style="margin: 0; font-size: 1.05rem;">Trigger</h2>
	<label class="stack" style="gap: 0.35rem;">
		<span class="muted" style="font-size: 0.85rem;">Profile</span>
		<select bind:value={profileId}>
			<option value="">All profiles (full scan)</option>
			{#each profiles as p}
				<option value={p.id}>{p.display_name}</option>
			{/each}
		</select>
	</label>
	<label class="stack" style="gap: 0.35rem;">
		<span class="muted" style="font-size: 0.85rem;">Broker</span>
		<select bind:value={brokerId}>
			{#each brokers as b}
				<option value={b.id}>{b.name} ({b.status})</option>
			{/each}
		</select>
	</label>
	<div class="row">
		<button class="primary" onclick={runScan} disabled={busy}>Full scan</button>
		<button onclick={runSearch} disabled={busy || !profileId}>Search broker</button>
		<button onclick={runHealth} disabled={busy}>Health check</button>
	</div>
	<p class="muted" style="margin: 0; font-size: 0.85rem;">
		Demo: use <code>example_com</code> with dry-run or live Playwright. Real people-search
		playbooks are added as YAML under <code>playbooks/brokers/</code>.
	</p>
</section>

<section class="card">
	{#if jobs.length === 0}
		<p class="muted" style="margin: 0;">No jobs yet.</p>
	{:else}
		<table>
			<thead>
				<tr>
					<th>Type</th>
					<th>Status</th>
					<th>Broker</th>
					<th>Attempts</th>
					<th>Error</th>
					<th>When</th>
				</tr>
			</thead>
			<tbody>
				{#each jobs as j}
					<tr>
						<td><code>{j.type}</code></td>
						<td><span class="badge {statusClass(j.status)}">{j.status}</span></td>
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
	{/if}
</section>
