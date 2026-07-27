<script lang="ts">
	import { onMount } from 'svelte';
	import { goto } from '$app/navigation';
	import { page } from '$app/stores';
	import '../app.css';
	import { api, setToken } from '$lib/api';

	let { children } = $props();
	let authReady = $state(false);
	let authRequired = $state(false);
	let menuOpen = $state(false);

	const primaryNav = [
		{ href: '/', label: 'Home', tip: 'Score and next steps' },
		{ href: '/jobs', label: 'Scan', tip: 'Search brokers' },
		{ href: '/listings', label: 'Listings', tip: 'Found exposures' },
		{ href: '/tasks', label: 'Tasks', tip: 'Things that need you' }
	];

	const moreNav = [
		{ href: '/profiles', label: 'Profiles', tip: 'Edit identity data' },
		{ href: '/letters', label: 'Letters', tip: 'CCPA / GDPR text' },
		{ href: '/brokers', label: 'Brokers', tip: 'Enabled sites' },
		{ href: '/history', label: 'History', tip: 'Audit log' },
		{ href: '/settings', label: 'Settings', tip: 'System status' },
		{ href: '/onboarding', label: 'Add person', tip: 'Household wizard' }
	];

	const allNav = [...primaryNav, ...moreNav];

	function isActive(href: string, path: string) {
		if (href === '/') return path === '/';
		return path === href || path.startsWith(href + '/');
	}

	function closeMenu() {
		menuOpen = false;
	}

	function toggleMenu() {
		menuOpen = !menuOpen;
	}

	onMount(async () => {
		try {
			const s = await api.authStatus();
			authRequired = s.auth_required;
			if (s.auth_required && !s.authenticated && $page.url.pathname !== '/login') {
				await goto('/login');
			}
		} catch {
			/* API down */
		} finally {
			authReady = true;
		}
	});

	// Close drawer on navigation
	$effect(() => {
		void $page.url.pathname;
		menuOpen = false;
	});

	async function logout() {
		await api.logout();
		setToken(null);
		closeMenu();
		await goto('/login');
	}
</script>

{#if !authReady && $page.url.pathname !== '/login'}
	<p class="muted" style="padding: 2rem;">Loading…</p>
{:else if $page.url.pathname === '/login'}
	{@render children()}
{:else}
	<div class="shell" class:menu-open={menuOpen}>
		{#if menuOpen}
			<button type="button" class="scrim" aria-label="Close menu" onclick={closeMenu}></button>
		{/if}

		<aside class="sidebar" id="app-sidebar">
			<div class="brand-row">
				<div class="brand">
					<span class="logo">Piiwipe</span>
					<span class="tag muted">local · private</span>
				</div>
				<button type="button" class="icon-btn mobile-only" onclick={closeMenu} aria-label="Close menu">
					✕
				</button>
			</div>
			<nav class="side-nav">
				{#each allNav as item}
					<a
						href={item.href}
						title={item.tip}
						class:active={isActive(item.href, $page.url.pathname)}
						onclick={closeMenu}
					>
						{item.label}
					</a>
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

		<div class="main-col">
			<header class="mobile-top mobile-only">
				<button
					type="button"
					class="icon-btn"
					aria-label="Open menu"
					aria-expanded={menuOpen}
					aria-controls="app-sidebar"
					onclick={toggleMenu}
				>
					☰
				</button>
				<span class="mobile-title">Piiwipe</span>
				<span class="mobile-top-spacer"></span>
			</header>

			<main class="content">
				{@render children()}
			</main>
		</div>

		<nav class="bottom-nav mobile-only" aria-label="Primary">
			{#each primaryNav as item}
				<a
					href={item.href}
					class:active={isActive(item.href, $page.url.pathname)}
					title={item.tip}
				>
					<span class="bn-label">{item.label}</span>
				</a>
			{/each}
			<button type="button" class="bn-more" class:active={menuOpen} onclick={toggleMenu}>
				More
			</button>
		</nav>
	</div>
{/if}

<style>
	.shell {
		display: grid;
		grid-template-columns: 220px 1fr;
		min-height: 100vh;
		min-height: 100dvh;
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
		height: 100dvh;
		z-index: 40;
	}

	.brand-row {
		display: flex;
		align-items: flex-start;
		justify-content: space-between;
		gap: 0.5rem;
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

	.side-nav {
		display: flex;
		flex-direction: column;
		gap: 0.25rem;
	}

	.side-nav a {
		color: var(--text-muted);
		padding: 0.55rem 0.75rem;
		border-radius: 8px;
		text-decoration: none;
	}

	.side-nav a:hover {
		background: var(--bg-hover);
		color: var(--text);
		text-decoration: none;
	}

	.side-nav a.active {
		background: color-mix(in srgb, var(--accent) 16%, transparent);
		color: var(--text);
		border: 1px solid color-mix(in srgb, var(--accent) 35%, var(--border));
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

	.main-col {
		display: flex;
		flex-direction: column;
		min-width: 0;
	}

	.content {
		padding: 1.75rem 2rem 3rem;
		max-width: 1100px;
		width: 100%;
	}

	.icon-btn {
		min-width: 44px;
		min-height: 44px;
		padding: 0.4rem 0.65rem;
		font-size: 1.15rem;
		line-height: 1;
		display: inline-flex;
		align-items: center;
		justify-content: center;
	}

	.mobile-top,
	.bottom-nav,
	.scrim {
		display: none;
	}

	@media (max-width: 768px) {
		.shell {
			grid-template-columns: 1fr;
			padding-bottom: calc(64px + env(safe-area-inset-bottom, 0px));
		}

		.scrim {
			display: block;
			position: fixed;
			inset: 0;
			background: rgba(0, 0, 0, 0.55);
			border: none;
			z-index: 35;
			padding: 0;
			min-height: 0;
		}

		.sidebar {
			position: fixed;
			left: 0;
			top: 0;
			bottom: 0;
			width: min(280px, 86vw);
			height: 100dvh;
			transform: translateX(-105%);
			transition: transform 0.2s ease;
			border-right: 1px solid var(--border);
			box-shadow: none;
			padding-top: max(1rem, env(safe-area-inset-top, 0px));
			padding-bottom: max(1rem, env(safe-area-inset-bottom, 0px));
		}

		.menu-open .sidebar {
			transform: translateX(0);
			box-shadow: 12px 0 40px rgba(0, 0, 0, 0.45);
		}

		.mobile-top {
			display: flex;
			align-items: center;
			gap: 0.5rem;
			position: sticky;
			top: 0;
			z-index: 20;
			background: #0a0e13ee;
			backdrop-filter: blur(8px);
			border-bottom: 1px solid var(--border);
			padding: 0.35rem 0.65rem;
			padding-top: max(0.35rem, env(safe-area-inset-top, 0px));
		}

		.mobile-title {
			font-weight: 700;
			letter-spacing: -0.02em;
		}

		.mobile-top-spacer {
			margin-left: auto;
			width: 44px;
		}

		.content {
			padding: 1rem 1rem 1.5rem;
		}

		.bottom-nav {
			display: flex;
			position: fixed;
			left: 0;
			right: 0;
			bottom: 0;
			z-index: 30;
			background: #0a0e13f2;
			backdrop-filter: blur(10px);
			border-top: 1px solid var(--border);
			padding: 0.25rem 0.35rem;
			padding-bottom: max(0.25rem, env(safe-area-inset-bottom, 0px));
			justify-content: space-around;
			align-items: stretch;
			gap: 0.15rem;
		}

		.bottom-nav a,
		.bn-more {
			flex: 1;
			min-height: 48px;
			display: flex;
			align-items: center;
			justify-content: center;
			text-decoration: none;
			color: var(--text-muted);
			font-size: 0.72rem;
			font-weight: 600;
			border-radius: 10px;
			border: none;
			background: transparent;
			padding: 0.35rem 0.2rem;
		}

		.bottom-nav a.active,
		.bn-more.active {
			color: var(--text);
			background: color-mix(in srgb, var(--accent) 18%, transparent);
		}

		.bottom-nav a:hover,
		.bn-more:hover {
			text-decoration: none;
			color: var(--text);
		}

		/* desktop sticky sidebar height on mobile overridden */
		.footer {
			display: none;
		}
	}

	@media (min-width: 769px) {
		.mobile-only {
			display: none !important;
		}
	}
</style>
