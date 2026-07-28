<script lang="ts">
	import { onMount } from 'svelte';
	import { api, type Broker } from '$lib/api';

	let brokers = $state<Broker[]>([]);
	let error = $state<string | null>(null);
	let syncing = $state(false);

	async function load() {
		error = null;
		try {
			brokers = await api.listBrokers();
		} catch (e) {
			error = e instanceof Error ? e.message : String(e);
		}
	}

	async function sync() {
		syncing = true;
		error = null;
		try {
			await api.syncBrokers();
			await load();
		} catch (e) {
			error = e instanceof Error ? e.message : String(e);
		} finally {
			syncing = false;
		}
	}

	onMount(load);
</script>

<header class="row" style="justify-content: space-between; margin-bottom: 1.5rem;">
	<div>
		<h1 style="margin: 0 0 0.25rem;">Brokers</h1>
		<p class="muted" style="margin: 0;">
			Synced from YAML playbooks · Markets: US and Canada
		</p>
	</div>
	<button class="primary" onclick={sync} disabled={syncing}>
		{syncing ? 'Syncing…' : 'Sync playbooks'}
	</button>
</header>

{#if error}
	<p class="error">{error}</p>
{/if}

<section class="card">
	{#if brokers.length === 0}
		<p class="muted" style="margin: 0;">No brokers. Click Sync playbooks.</p>
	{:else}
		<div class="table-scroll desktop-only">
			<table>
				<thead>
					<tr>
						<th>Name</th>
						<th>Markets</th>
						<th>Status</th>
						<th>Version</th>
						<th>Legal</th>
						<th>CAPTCHA</th>
						<th>SLA (days)</th>
					</tr>
				</thead>
				<tbody>
					{#each brokers as b}
						<tr>
							<td>
								<strong>{b.name}</strong>
								<div class="muted" style="font-size: 0.8rem;">{b.id}</div>
							</td>
							<td>
								{#if !b.countries?.length}
									<span class="badge">all</span>
								{:else}
									{#each b.countries as c}
										<span class="badge ok">{c}</span>
									{/each}
								{/if}
							</td>
							<td>
								<span class="badge {b.status === 'enabled' ? 'ok' : ''}">{b.status}</span>
							</td>
							<td>{b.playbook_version}</td>
							<td>{b.legal_basis}</td>
							<td>{b.has_captcha ? 'yes' : 'no'}</td>
							<td>{b.expected_processing_days}</td>
						</tr>
					{/each}
				</tbody>
			</table>
		</div>
		<div class="mobile-cards">
			{#each brokers as b}
				<article class="mobile-card">
					<div class="mobile-card-top">
						<div>
							<strong>{b.name}</strong>
							<div class="muted" style="font-size: 0.8rem;">{b.id}</div>
						</div>
						<span class="badge {b.status === 'enabled' ? 'ok' : ''}">{b.status}</span>
					</div>
					<div class="mobile-card-meta">
						<span>{b.countries?.length ? b.countries.join(' · ') : 'all markets'}</span>
						<span>v{b.playbook_version}</span>
						<span>{b.legal_basis}</span>
						<span>{b.has_captcha ? 'CAPTCHA' : 'no CAPTCHA'}</span>
						<span>{b.expected_processing_days}d SLA</span>
					</div>
				</article>
			{/each}
		</div>
	{/if}
</section>
