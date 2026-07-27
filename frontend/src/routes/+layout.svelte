<script lang="ts">
	import { onMount } from 'svelte';
	import { goto } from '$app/navigation';
	import { page } from '$app/stores';
	import '../app.css';
	import { api, setToken } from '$lib/api';

	let { children } = $props();
	let authReady = $state(false);
	let authRequired = $state(false);

	const nav = [
		{ href: '/', label: 'Dashboard', tip: 'Score, chart, and what to do next' },
		{ href: '/profiles', label: 'Profiles', tip: 'Edit names, aliases, addresses' },
		{ href: '/jobs', label: 'Scan / Jobs', tip: 'Search brokers for your data' },
		{ href: '/listings', label: 'Listings', tip: 'Found exposures & opt-out status' },
		{ href: '/tasks', label: 'Tasks', tip: 'CAPTCHA & manual steps only' },
		{ href: '/letters', label: 'Letters', tip: 'CCPA / GDPR text to copy' },
		{ href: '/brokers', label: 'Brokers', tip: 'Enabled people-search sites' },
		{ href: '/history', label: 'History', tip: 'Audit log of actions' },
		{ href: '/settings', label: 'Settings', tip: 'System status & retention' },
		{ href: '/onboarding', label: 'Wizard', tip: 'Add another household member' }
	];

	onMount(async () => {
		try {
			const s = await api.authStatus();
			authRequired = s.auth_required;
			if (s.auth_required && !s.authenticated && $page.url.pathname !== '/login') {
				await goto('/login');
			}
		} catch {
			/* API down — pages will show errors */
		} finally {
			authReady = true;
		}
	});

	async function logout() {
		await api.logout();
		setToken(null);
		await goto('/login');
	}
</script>

{#if !authReady && $page.url.pathname !== '/login'}
	<p class="muted" style="padding: 2rem;">Loading…</p>
{:else if $page.url.pathname === '/login'}
	{@render children()}
{:else}
	<div class="shell">
		<aside class="sidebar">
			<div class="brand">
				<span class="logo">Piiwipe</span>
				<span class="tag muted">local · private</span>
			</div>
			<nav>
				{#each nav as item}
					<a href={item.href} title={item.tip}>{item.label}</a>
				{/each}
			</nav>
			{#if authRequired}
				<button class="logout" onclick={logout} title="End your session">Sign out</button>
			{/if}
			<p class="footer muted">
				Set it and forget it.<br />
				All PII stays on this host.
			</p>
		</aside>
		<main class="content">
			{@render children()}
		</main>
	</div>
{/if}

<style>
	.shell {
		display: grid;
		grid-template-columns: 220px 1fr;
		min-height: 100vh;
	}

	.sidebar {
		border-right: 1px solid var(--border);
		background: #0a0e13;
		padding: 1.5rem 1rem;
		display: flex;
		flex-direction: column;
		gap: 1.5rem;
		position: sticky;
		top: 0;
		height: 100vh;
	}

	.brand {
		display: flex;
		flex-direction: column;
		gap: 0.15rem;
		padding: 0 0.5rem;
	}

	.logo {
		font-weight: 700;
		font-size: 1.25rem;
		letter-spacing: -0.02em;
	}

	.tag {
		font-size: 0.75rem;
	}

	nav {
		display: flex;
		flex-direction: column;
		gap: 0.25rem;
	}

	nav a {
		color: var(--text-muted);
		padding: 0.55rem 0.75rem;
		border-radius: 8px;
		text-decoration: none;
	}

	nav a:hover {
		background: var(--bg-hover);
		color: var(--text);
		text-decoration: none;
	}

	.logout {
		margin: 0 0.5rem;
		font-size: 0.85rem;
	}

	.footer {
		margin-top: auto;
		font-size: 0.75rem;
		padding: 0 0.5rem;
		line-height: 1.4;
	}

	.content {
		padding: 1.75rem 2rem 3rem;
		max-width: 1100px;
	}

	@media (max-width: 768px) {
		.shell {
			grid-template-columns: 1fr;
		}

		.sidebar {
			position: relative;
			height: auto;
			border-right: none;
			border-bottom: 1px solid var(--border);
		}

		nav {
			flex-direction: row;
			flex-wrap: wrap;
		}

		.content {
			padding: 1.25rem;
		}
	}
</style>
