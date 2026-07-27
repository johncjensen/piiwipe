<script lang="ts">
	import { onMount } from 'svelte';
	import { api, type AuditEvent } from '$lib/api';

	let events = $state<AuditEvent[]>([]);
	let error = $state<string | null>(null);

	async function load() {
		error = null;
		try {
			events = await api.listAudit(150);
		} catch (e) {
			error = e instanceof Error ? e.message : String(e);
		}
	}

	onMount(load);
</script>

<header class="row" style="justify-content: space-between; margin-bottom: 1.5rem;">
	<div>
		<h1 style="margin: 0 0 0.25rem;">Audit history</h1>
		<p class="muted" style="margin: 0;">What Piiwipe and you have done on this host</p>
	</div>
	<button onclick={load}>Refresh</button>
</header>

{#if error}
	<p class="error">{error}</p>
{/if}

<section class="card">
	{#if events.length === 0}
		<p class="muted" style="margin: 0;">No events yet.</p>
	{:else}
		<table>
			<thead>
				<tr>
					<th>When</th>
					<th>Actor</th>
					<th>Action</th>
					<th>Entity</th>
					<th>Detail</th>
				</tr>
			</thead>
			<tbody>
				{#each events as ev}
					<tr>
						<td class="muted" style="white-space: nowrap; font-size: 0.85rem;">
							{new Date(ev.ts).toLocaleString()}
						</td>
						<td><span class="badge">{ev.actor}</span></td>
						<td><code>{ev.action}</code></td>
						<td class="muted" style="font-size: 0.85rem;">
							{ev.entity_type ?? '—'}
							{#if ev.entity_id}
								<div style="font-family: var(--mono); font-size: 0.75rem;">
									{ev.entity_id.slice(0, 8)}…
								</div>
							{/if}
						</td>
						<td class="muted" style="font-size: 0.8rem; font-family: var(--mono);">
							{Object.keys(ev.detail_json || {}).length
								? JSON.stringify(ev.detail_json)
								: '—'}
						</td>
					</tr>
				{/each}
			</tbody>
		</table>
	{/if}
</section>
