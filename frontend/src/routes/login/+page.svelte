<script lang="ts">
	import { goto } from '$app/navigation';
	import { api } from '$lib/api';

	let password = $state('');
	let error = $state<string | null>(null);
	let loading = $state(false);

	async function submit(e: Event) {
		e.preventDefault();
		loading = true;
		error = null;
		try {
			await api.login(password);
			await goto('/');
		} catch (err) {
			error = err instanceof Error ? err.message : String(err);
		} finally {
			loading = false;
		}
	}
</script>

<div class="wrap">
	<form class="card stack" onsubmit={submit}>
		<h1 style="margin: 0;">Piiwipe</h1>
		<p class="muted" style="margin: 0;">Enter the host password to continue.</p>
		{#if error}
			<p class="error">{error}</p>
		{/if}
		<label class="stack" style="gap: 0.35rem;">
			<span class="muted" style="font-size: 0.85rem;">Password</span>
			<input type="password" bind:value={password} autocomplete="current-password" />
		</label>
		<button class="primary" type="submit" disabled={loading || !password}>
			{loading ? 'Signing in…' : 'Sign in'}
		</button>
		<p class="muted" style="margin: 0; font-size: 0.8rem;">
			Password is set via <code>PIIWIPE_AUTH_PASSWORD</code>. Leave empty for open LAN access.
		</p>
	</form>
</div>

<style>
	.wrap {
		min-height: 70vh;
		display: flex;
		align-items: center;
		justify-content: center;
	}
	form {
		width: min(400px, 100%);
	}
</style>
