<script lang="ts">
	let {
		text,
		label = 'What is this?'
	}: {
		text: string;
		label?: string;
	} = $props();

	let open = $state(false);

	function toggle(e: Event) {
		e.preventDefault();
		e.stopPropagation();
		open = !open;
	}

	function onKey(e: KeyboardEvent) {
		if (e.key === 'Enter' || e.key === ' ') {
			e.preventDefault();
			open = !open;
		} else if (e.key === 'Escape') {
			open = false;
		}
	}

	function onDocPointer(e: PointerEvent) {
		const t = e.target as Node | null;
		if (t && rootEl && !rootEl.contains(t)) open = false;
	}

	let rootEl: HTMLElement | null = $state(null);

	$effect(() => {
		if (!open) return;
		const handler = (e: PointerEvent) => onDocPointer(e);
		document.addEventListener('pointerdown', handler, true);
		return () => document.removeEventListener('pointerdown', handler, true);
	});
</script>

<span class="tip" class:open bind:this={rootEl}>
	<button
		type="button"
		class="tip-btn"
		aria-label={label}
		aria-expanded={open}
		title={text}
		onclick={toggle}
		onkeydown={onKey}
	>
		?
	</button>
	{#if open}
		<span class="tip-bubble" role="tooltip">{text}</span>
	{/if}
</span>

<style>
	.tip {
		position: relative;
		display: inline-flex;
		align-items: center;
		vertical-align: middle;
		margin-left: 0.35rem;
	}
	.tip-btn {
		width: 1.35rem;
		height: 1.35rem;
		min-height: 1.35rem;
		padding: 0;
		border-radius: 999px;
		border: 1px solid var(--border);
		background: var(--bg);
		color: var(--text-muted);
		font-size: 0.7rem;
		font-weight: 700;
		display: inline-flex;
		align-items: center;
		justify-content: center;
		line-height: 1;
		cursor: help;
	}
	.tip.open .tip-btn,
	.tip-btn:hover,
	.tip-btn:focus-visible {
		border-color: var(--accent);
		color: var(--accent);
	}
	.tip-bubble {
		position: absolute;
		z-index: 80;
		left: 50%;
		bottom: calc(100% + 8px);
		transform: translateX(-50%);
		width: min(280px, calc(100vw - 2rem));
		padding: 0.65rem 0.75rem;
		border-radius: 10px;
		border: 1px solid var(--border);
		background: #0e1520;
		color: var(--text);
		font-size: 0.8rem;
		font-weight: 400;
		line-height: 1.4;
		box-shadow: 0 12px 40px rgba(0, 0, 0, 0.55);
		text-align: left;
		white-space: normal;
		pointer-events: none;
	}
	.tip-bubble::after {
		content: '';
		position: absolute;
		top: 100%;
		left: 50%;
		transform: translateX(-50%);
		border: 6px solid transparent;
		border-top-color: #0e1520;
	}
	@media (max-width: 768px) {
		.tip-btn {
			width: 1.75rem;
			height: 1.75rem;
			min-height: 1.75rem;
			font-size: 0.8rem;
		}
		.tip-bubble {
			/* Prefer left-align so it doesn't clip off the right edge */
			left: 0;
			transform: none;
			width: min(280px, calc(100vw - 3rem));
		}
		.tip-bubble::after {
			left: 0.75rem;
			transform: none;
		}
	}
</style>
