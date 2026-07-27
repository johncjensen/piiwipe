<script lang="ts">
	import { onMount } from 'svelte';
	import { api, type SystemStatus } from '$lib/api';

	let sys = $state<SystemStatus | null>(null);
	let error = $state<string | null>(null);
	let msg = $state<string | null>(null);
	let busy = $state(false);

	async function load() {
		error = null;
		try {
			sys = await api.systemStatus();
		} catch (e) {
			error = e instanceof Error ? e.message : String(e);
		}
	}

	async function purge() {
		busy = true;
		msg = null;
		error = null;
		try {
			const r = await api.runRetention();
			msg = `Purged ${r.evidence_dirs} evidence day-dir(s), ${r.audit_rows} audit row(s).`;
			await load();
		} catch (e) {
			error = e instanceof Error ? e.message : String(e);
		} finally {
			busy = false;
		}
	}

	function fmtBytes(n: number) {
		if (n < 1024) return `${n} B`;
		if (n < 1024 * 1024) return `${(n / 1024).toFixed(1)} KB`;
		return `${(n / (1024 * 1024)).toFixed(1)} MB`;
	}

	onMount(load);
</script>

<header style="margin-bottom: 1.5rem;">
	<h1 style="margin: 0 0 0.25rem;">Settings</h1>
	<p class="muted" style="margin: 0;">Host status — secrets are env-only, not stored in the UI</p>
</header>

{#if error}
	<p class="error">{error}</p>
{/if}
{#if msg}
	<p class="badge ok">{msg}</p>
{/if}

{#if sys}
	<section class="card stack" style="margin-bottom: 1.25rem;">
		<h2 style="margin: 0; font-size: 1.05rem;">System</h2>
		<table>
			<tbody>
				<tr><th>Version</th><td>{sys.version}</td></tr>
				<tr>
					<th>Auth</th>
					<td>
						{#if sys.auth_required}
							<span class="badge ok">password required</span>
						{:else}
							<span class="badge warn">open (LAN)</span>
						{/if}
					</td>
				</tr>
				<tr>
					<th>Encryption</th>
					<td>
						{#if sys.encryption_enabled}
							<span class="badge ok">Fernet on</span>
							<span class="muted" style="font-size: 0.8rem; font-family: var(--mono);">
								{sys.encryption_fingerprint}
							</span>
						{:else}
							<span class="badge">off</span>
						{/if}
					</td>
				</tr>
				<tr>
					<th>Automation</th>
					<td>
						{sys.automation_enabled ? 'on' : 'off'}
						{#if sys.dry_run}<span class="badge warn">dry-run</span>{/if}
						· scheduler {sys.scheduler_enabled ? 'on' : 'off'}
						· concurrency {sys.browser_concurrency}
					</td>
				</tr>
				<tr><th>Daily scan</th><td>{sys.full_scan_cron} (server local time)</td></tr>
				<tr>
					<th>Evidence</th>
					<td>
						{fmtBytes(sys.evidence_bytes)} · retain {sys.evidence_retention_days}d
						<div class="muted" style="font-size: 0.8rem;">{sys.evidence_path}</div>
					</td>
				</tr>
				<tr><th>Audit retain</th><td>{sys.audit_retention_days} days</td></tr>
			</tbody>
		</table>
		<button onclick={purge} disabled={busy}>
			{busy ? 'Running…' : 'Run retention purge now'}
		</button>
	</section>

	<section class="card stack">
		<h2 style="margin: 0; font-size: 1.05rem;">Configure via environment</h2>
		<pre class="env">PIIWIPE_AUTH_PASSWORD=
PIIWIPE_ENCRYPTION_KEY=   # Fernet.generate_key()
PIIWIPE_EVIDENCE_RETENTION_DAYS=90
PIIWIPE_NOTIFY_NTFY_URL=
PIIWIPE_CAPSOLVER_API_KEY=
PIIWIPE_DRY_RUN=false</pre>
	</section>
{/if}

<style>
	th {
		width: 8rem;
		text-align: left;
		color: var(--text-muted);
		font-weight: 600;
		font-size: 0.85rem;
	}
	.env {
		margin: 0;
		font-family: var(--mono);
		font-size: 0.8rem;
		white-space: pre-wrap;
		background: var(--bg);
		padding: 1rem;
		border-radius: 8px;
		border: 1px solid var(--border);
	}
</style>
