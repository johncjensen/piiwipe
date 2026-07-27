<script lang="ts">
	import { onMount } from 'svelte';
	import Tip from '$lib/components/Tip.svelte';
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

<header class="page-header row" style="justify-content: space-between; margin-bottom: 1.25rem;">
	<div>
		<h1>Human tasks</h1>
		<p class="page-sub">
			Only when automation can’t finish — CAPTCHA, multi-step forms, or review.
			<Tip
				text="Mark done after you complete the site steps. Then update the listing status (I submitted / It’s gone)."
			/>
		</p>
	</div>
	<button onclick={load} title="Reload open tasks">Refresh</button>
</header>

{#if error}
	<p class="error">{error}</p>
{/if}

{#if tasks.length === 0}
	<div class="card empty-state">
		<div class="emoji">☕</div>
		<p style="margin: 0 0 0.35rem;"><strong>Inbox zero</strong></p>
		<p class="muted" style="margin: 0; font-size: 0.9rem;">
			Nothing needs you. Keep scanning from <a href="/jobs">Jobs</a> or track
			<a href="/listings">Listings</a>.
		</p>
	</div>
{:else}
	<section class="help-callout" style="margin-bottom: 1rem;">
		<strong>How to clear a task</strong>
		<ol>
			<li>Open the deep link (broker page).</li>
			<li>Complete CAPTCHA / opt-out form in your browser.</li>
			<li>Click <strong>I finished this</strong>.</li>
			<li>
				On <a href="/listings">Listings</a>, mark <strong>I submitted</strong> or
				<strong>It’s gone</strong>.
			</li>
		</ol>
	</section>
	<div class="stack">
		{#each tasks as task}
			<article class="card stack">
				<div class="row" style="justify-content: space-between;">
					<strong>{task.title}</strong>
					<span class="badge warn" title="Priority for your attention">{task.priority}</span>
				</div>
				{#if task.instructions_md}
					<pre class="instructions muted">{task.instructions_md}</pre>
				{/if}
				{#if task.deep_link_url}
					<a
						class="btn-link primary"
						href={task.deep_link_url}
						target="_blank"
						rel="noreferrer"
						style="align-self: flex-start;"
					>
						Open broker page ↗
					</a>
				{/if}
				<div class="row">
					<button
						class="primary"
						disabled={busyId === task.id}
						title="You completed the steps on the broker site"
						onclick={() => resolve(task.id, 'done')}
					>
						I finished this
					</button>
					<button
						disabled={busyId === task.id}
						title="Not relevant or duplicate — hide without completing"
						onclick={() => resolve(task.id, 'dismissed')}
					>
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
	.btn-link {
		display: inline-block;
		padding: 0.55rem 1rem;
		border-radius: 8px;
		border: 1px solid var(--border);
		background: var(--bg-elevated);
		color: var(--text);
		text-decoration: none;
	}
	.btn-link.primary {
		background: var(--accent-dim);
		border-color: var(--accent);
		color: #fff;
	}
	.btn-link:hover {
		text-decoration: none;
		filter: brightness(1.05);
	}
</style>
