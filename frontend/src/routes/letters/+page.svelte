<script lang="ts">
	import { onMount } from 'svelte';
	import {
		api,
		type Broker,
		type GeneratedLetter,
		type LegalTemplate,
		type Listing,
		type Profile
	} from '$lib/api';

	let templates = $state<LegalTemplate[]>([]);
	let profiles = $state<Profile[]>([]);
	let brokers = $state<Broker[]>([]);
	let listings = $state<Listing[]>([]);
	let error = $state<string | null>(null);
	let letter = $state<GeneratedLetter | null>(null);
	let generating = $state(false);
	let copied = $state(false);

	let templateId = $state('ccpa');
	let profileId = $state('');
	let brokerId = $state('');
	let listingId = $state('');
	let extraNotes = $state('');

	async function load() {
		error = null;
		try {
			[templates, profiles, brokers, listings] = await Promise.all([
				api.listLegalTemplates(),
				api.listProfiles(),
				api.listBrokers(),
				api.listListings()
			]);
			if (!profileId && profiles[0]) profileId = profiles[0].id;
			if (templates[0] && !templates.find((t) => t.id === templateId)) {
				templateId = templates[0].id;
			}
		} catch (e) {
			error = e instanceof Error ? e.message : String(e);
		}
	}

	async function generate() {
		if (!profileId || !templateId) return;
		generating = true;
		error = null;
		copied = false;
		try {
			letter = await api.generateLetter({
				template_id: templateId,
				profile_id: profileId,
				broker_id: brokerId || undefined,
				listing_id: listingId || undefined,
				extra_notes: extraNotes || undefined
			});
		} catch (e) {
			error = e instanceof Error ? e.message : String(e);
		} finally {
			generating = false;
		}
	}

	async function copyBody() {
		if (!letter) return;
		await navigator.clipboard.writeText(letter.body);
		copied = true;
	}

	function download() {
		if (!letter) return;
		const blob = new Blob([letter.body], { type: 'text/plain;charset=utf-8' });
		const url = URL.createObjectURL(blob);
		const a = document.createElement('a');
		a.href = url;
		a.download = `piiwipe-${letter.template_id}-${Date.now()}.txt`;
		a.click();
		URL.revokeObjectURL(url);
	}

	onMount(load);
</script>

<header style="margin-bottom: 1.5rem;">
	<h1 style="margin: 0 0 0.25rem;">Legal letters</h1>
	<p class="muted" style="margin: 0;">
		Generate CCPA / GDPR / generic removal requests from your local profile data
	</p>
</header>

{#if error}
	<p class="error">{error}</p>
{/if}

{#if profiles.length === 0}
	<div class="card">
		<p style="margin: 0;">
			Create a profile first — <a href="/onboarding">start onboarding</a>.
		</p>
	</div>
{:else}
	<section class="card stack" style="margin-bottom: 1.25rem;">
		<label class="stack" style="gap: 0.35rem;">
			<span class="muted" style="font-size: 0.85rem;">Template</span>
			<select bind:value={templateId}>
				{#each templates as t}
					<option value={t.id}>{t.name}</option>
				{/each}
			</select>
		</label>
		<label class="stack" style="gap: 0.35rem;">
			<span class="muted" style="font-size: 0.85rem;">Profile</span>
			<select bind:value={profileId}>
				{#each profiles as p}
					<option value={p.id}>{p.display_name}</option>
				{/each}
			</select>
		</label>
		<label class="stack" style="gap: 0.35rem;">
			<span class="muted" style="font-size: 0.85rem;">Broker (optional)</span>
			<select bind:value={brokerId}>
				<option value="">—</option>
				{#each brokers as b}
					<option value={b.id}>{b.name}</option>
				{/each}
			</select>
		</label>
		<label class="stack" style="gap: 0.35rem;">
			<span class="muted" style="font-size: 0.85rem;">Listing (optional — fills URL)</span>
			<select bind:value={listingId}>
				<option value="">—</option>
				{#each listings.filter((l) => l.profile_id === profileId) as li}
					<option value={li.id}>{li.broker_id} · {li.status}</option>
				{/each}
			</select>
		</label>
		<label class="stack" style="gap: 0.35rem;">
			<span class="muted" style="font-size: 0.85rem;">Extra notes</span>
			<textarea bind:value={extraNotes} rows="2" placeholder="Ticket #, previous correspondence…"
			></textarea>
		</label>
		<button class="primary" onclick={generate} disabled={generating}>
			{generating ? 'Generating…' : 'Generate letter'}
		</button>
	</section>

	{#if letter}
		<section class="card stack">
			<div class="row" style="justify-content: space-between;">
				<div>
					<strong>{letter.template_name}</strong>
					<div class="muted" style="font-size: 0.85rem;">{letter.subject}</div>
				</div>
				<div class="row">
					<button onclick={copyBody}>{copied ? 'Copied' : 'Copy'}</button>
					<button onclick={download}>Download .txt</button>
				</div>
			</div>
			<pre class="letter">{letter.body}</pre>
		</section>
	{/if}
{/if}

<style>
	.letter {
		white-space: pre-wrap;
		font-family: var(--mono);
		font-size: 0.85rem;
		line-height: 1.45;
		margin: 0;
		padding: 1rem;
		background: var(--bg);
		border: 1px solid var(--border);
		border-radius: 8px;
		max-height: 70vh;
		overflow: auto;
	}
</style>
