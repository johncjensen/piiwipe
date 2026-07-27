<script lang="ts">
	import { onMount } from 'svelte';
	import { goto } from '$app/navigation';
	import ExposureChart from '$lib/components/ExposureChart.svelte';
	import Tip from '$lib/components/Tip.svelte';
	import { api, type DashboardSummary, type ExposureHistory, type Health } from '$lib/api';

	let summary = $state<DashboardSummary | null>(null);
	let health = $state<Health | null>(null);
	let history = $state<ExposureHistory | null>(null);
	let error = $state<string | null>(null);
	let loading = $state(true);

	async function load() {
		loading = true;
		error = null;
		try {
			[summary, health] = await Promise.all([api.dashboard(), api.health()]);
			if (summary && summary.profiles_count > 0) {
				history = await api.exposureHistory(90, summary.primary_profile_id ?? undefined);
			} else {
				history = null;
			}
		} catch (e) {
			const msg = e instanceof Error ? e.message : String(e);
			if (msg.startsWith('401')) {
				await goto('/login');
				return;
			}
			error = msg;
		} finally {
			loading = false;
		}
	}

	onMount(load);

	function scoreClass(score: number) {
		if (score >= 85) return 'ok';
		if (score >= 60) return 'warn';
		return 'danger';
	}
</script>

<header class="row" style="justify-content: space-between; margin-bottom: 1.5rem;">
	<div>
		<h1 style="margin: 0 0 0.25rem;">Dashboard</h1>
		<p class="muted" style="margin: 0;">
			Your privacy HQ — score, open work, and what to do next
		</p>
	</div>
	<button onclick={load} disabled={loading} title="Reload stats from the API">Refresh</button>
</header>

{#if error}
	<p class="error">{error}</p>
	<p class="muted">
		Is the API running on port 8000? Try
		<code>uvicorn app.main:app --app-dir backend --reload</code>
	</p>
{:else if loading && !summary}
	<p class="muted">Loading…</p>
{:else if summary}
	{#if summary.needs_onboarding || summary.profiles_count === 0}
		<section class="card callout stack" style="margin-bottom: 1.25rem;">
			<strong>Welcome to Piiwipe</strong>
			<p class="muted" style="margin: 0;">
				Start by creating your primary profile. Data stays on this host only.
			</p>
			<div class="row">
				<a class="btn-link primary" href="/onboarding">Start onboarding</a>
				<a class="btn-link" href="/profiles">Profiles</a>
			</div>
		</section>
	{:else}
		<section class="help-callout" style="margin-bottom: 1.25rem;">
			<strong>Suggested next step</strong>
			{#if summary.human_required_open > 0}
				<ol>
					<li>
						Open <a href="/tasks">Tasks</a> — finish CAPTCHA / forms for
						{summary.human_required_open} item(s).
					</li>
					<li>
						On <a href="/listings">Listings</a>, mark <strong>I submitted</strong> or
						<strong>It’s gone</strong> when done.
					</li>
				</ol>
			{:else if summary.active_listings > 0}
				<ol>
					<li>
						Open <a href="/listings">Listings</a> — for each hit, click
						<strong>Start opt-out</strong> or complete the site form.
					</li>
					<li>Mark status so your score and rechecks stay accurate.</li>
				</ol>
			{:else}
				<ol>
					<li>
						<a href="/jobs">Jobs → Search one broker</a> or <strong>Scan all brokers</strong> to
						find exposures.
					</li>
					<li>
						Enrich your identity on <a href="/profiles">Profiles</a> (aliases, former addresses).
					</li>
				</ol>
			{/if}
		</section>
	{/if}

	<div class="grid stats" style="margin-bottom: 1.25rem;">
		<div class="card">
			<div class="stat-label">
				Exposure score
				<Tip
					text="100 is clean. Drops when active listings, pending opt-outs, or open human tasks exist. Transparent formula v1."
				/>
			</div>
			<div
				class="score"
				class:ok={summary.exposure_score >= 85}
				class:mid={summary.exposure_score >= 60 && summary.exposure_score < 85}
				class:low={summary.exposure_score < 60}
			>
				{summary.exposure_score}
			</div>
			<span class="badge {scoreClass(summary.exposure_score)}"
				>formula {summary.formula_version}</span
			>
		</div>
		<div class="card">
			<div class="stat-label">
				Active listings
				<Tip text="Listings not removed/ignored — places that may still show your data." />
			</div>
			<div class="stat-value">{summary.active_listings}</div>
		</div>
		<div class="card">
			<div class="stat-label">
				Pending opt-outs
				<Tip text="Submitted or waiting on the broker to process removal." />
			</div>
			<div class="stat-value">{summary.pending_opt_outs}</div>
		</div>
		<div class="card">
			<div class="stat-label">
				Needs you
				<Tip text="Open human tasks — CAPTCHA, forms, or review. Clear these first." />
			</div>
			<div class="stat-value">{summary.human_required_open}</div>
		</div>
		<div class="card">
			<div class="stat-label">Profiles</div>
			<div class="stat-value">{summary.profiles_count}</div>
		</div>
		<div class="card">
			<div class="stat-label">Brokers on</div>
			<div class="stat-value">
				{summary.brokers_enabled}<span class="muted" style="font-size: 1rem;">
					/ {summary.brokers_total}</span
				>
			</div>
		</div>
		<div class="card">
			<div class="stat-label">Jobs queued</div>
			<div class="stat-value">{summary.jobs_queued ?? 0}</div>
			{#if summary.dry_run}
				<span class="badge warn">dry-run</span>
			{:else if summary.automation_enabled}
				<span class="badge ok">automation on</span>
			{:else}
				<span class="badge">automation off</span>
			{/if}
		</div>
	</div>

	<section class="card stack" style="margin-bottom: 1.25rem;">
		<div class="row" style="justify-content: space-between;">
			<h2 style="margin: 0; font-size: 1.1rem;">Exposure over time</h2>
			<span class="muted" style="font-size: 0.85rem;">score 0–100</span>
		</div>
		<ExposureChart {history} />
	</section>

	<section class="card stack" style="margin-bottom: 1.25rem;">
		<div class="row" style="justify-content: space-between;">
			<h2 style="margin: 0; font-size: 1.1rem;">Open human tasks</h2>
			<a href="/tasks">View all</a>
		</div>
		{#if summary.recent_tasks.length === 0}
			<p class="muted" style="margin: 0;">Nothing needs you right now. That’s the goal.</p>
		{:else}
			<table>
				<thead>
					<tr>
						<th>Title</th>
						<th>Priority</th>
						<th>Created</th>
					</tr>
				</thead>
				<tbody>
					{#each summary.recent_tasks as task}
						<tr>
							<td>
								<a href="/tasks">{task.title}</a>
								{#if task.deep_link_url}
									<div class="muted" style="font-size: 0.8rem;">{task.deep_link_url}</div>
								{/if}
							</td>
							<td><span class="badge">{task.priority}</span></td>
							<td class="muted">{new Date(task.created_at).toLocaleString()}</td>
						</tr>
					{/each}
				</tbody>
			</table>
		{/if}
	</section>

	<section class="card">
		<h2 style="margin: 0 0 0.75rem; font-size: 1.05rem;">Quick links</h2>
		<div class="row">
			<a href="/onboarding">Onboarding</a>
			<a href="/listings">Listings</a>
			<a href="/jobs">Automation jobs</a>
			<a href="/letters">Legal letters</a>
			<a href="/history">Audit history</a>
			<a href="/brokers">Brokers</a>
			<a href="/settings">Settings</a>
		</div>
	</section>

	{#if health}
		<p class="muted" style="margin-top: 1.5rem; font-size: 0.85rem;">
			API {health.version} · {health.playbooks_loaded} playbook(s) · db {health.database}
		</p>
	{/if}
{/if}

<style>
	.score.ok {
		color: var(--success);
	}
	.score.mid {
		color: var(--warning);
	}
	.score.low {
		color: var(--danger);
	}
	.callout {
		border-color: color-mix(in srgb, var(--accent) 40%, var(--border));
		background: color-mix(in srgb, var(--accent) 8%, var(--bg-elevated));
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
		background: var(--bg-hover);
	}
	.btn-link.primary:hover {
		background: var(--accent);
	}
</style>
