<script lang="ts">
	import { onMount } from 'svelte';
	import { api, type HumanTask } from '$lib/api';

	let tasks = $state<HumanTask[]>([]);
	let error = $state<string | null>(null);
	let busyId = $state<string | null>(null);

	async function load() {
		error = null;
		try {
			tasks = await api.listTasks(true);
		} catch (e) {
			error = e instanceof Error ? e.message : String(e);
		}
	}

	async function resolve(id: string, status: 'done' | 'dismissed') {
		busyId = id;
		try {
			await api.resolveTask(id, status);
			await load();
		} catch (e) {
			error = e instanceof Error ? e.message : String(e);
		} finally {
			busyId = null;
		}
	}

	onMount(load);
</script>

<header class="row" style="justify-content: space-between; margin-bottom: 1.5rem;">
	<div>
		<h1 style="margin: 0 0 0.25rem;">Human tasks</h1>
		<p class="muted" style="margin: 0;">Only interrupt when automation cannot finish</p>
	</div>
	<button onclick={load}>Refresh</button>
</header>

{#if error}
	<p class="error">{error}</p>
{/if}

{#if tasks.length === 0}
	<div class="card">
		<p style="margin: 0;">No open tasks. ☕</p>
	</div>
{:else}
	<div class="stack">
		{#each tasks as task}
			<article class="card stack">
				<div class="row" style="justify-content: space-between;">
					<strong>{task.title}</strong>
					<span class="badge warn">{task.priority}</span>
				</div>
				{#if task.instructions_md}
					<pre class="instructions muted">{task.instructions_md}</pre>
				{/if}
				{#if task.deep_link_url}
					<a href={task.deep_link_url} target="_blank" rel="noreferrer">{task.deep_link_url}</a>
				{/if}
				<div class="row">
					<button
						class="primary"
						disabled={busyId === task.id}
						onclick={() => resolve(task.id, 'done')}
					>
						Mark done
					</button>
					<button disabled={busyId === task.id} onclick={() => resolve(task.id, 'dismissed')}>
						Dismiss
					</button>
					<span class="muted" style="font-size: 0.8rem;">
						{new Date(task.created_at).toLocaleString()}
					</span>
				</div>
			</article>
		{/each}
	</div>
{/if}

<style>
	.instructions {
		white-space: pre-wrap;
		font-family: var(--font);
		margin: 0;
		font-size: 0.95rem;
	}
</style>
