<script lang="ts">
	let {
		text,
		label = 'What is this?'
	}: {
		text: string;
		label?: string;
	} = $props();
</script>

<span class="tip" title={text} role="img" aria-label={label}>
	<span class="tip-icon" aria-hidden="true">?</span>
	<span class="tip-bubble" role="tooltip">{text}</span>
</span>

<style>
	.tip {
		position: relative;
		display: inline-flex;
		align-items: center;
		vertical-align: middle;
		margin-left: 0.35rem;
		cursor: help;
	}
	.tip-icon {
		width: 1.05rem;
		height: 1.05rem;
		border-radius: 999px;
		border: 1px solid var(--border);
		background: var(--bg);
		color: var(--text-muted);
		font-size: 0.68rem;
		font-weight: 700;
		display: inline-flex;
		align-items: center;
		justify-content: center;
		line-height: 1;
	}
	.tip:hover .tip-icon,
	.tip:focus-within .tip-icon {
		border-color: var(--accent);
		color: var(--accent);
	}
	.tip-bubble {
		display: none;
		position: absolute;
		z-index: 50;
		left: 50%;
		bottom: calc(100% + 8px);
		transform: translateX(-50%);
		width: min(280px, 70vw);
		padding: 0.65rem 0.75rem;
		border-radius: 10px;
		border: 1px solid var(--border);
		background: #0e1520;
		color: var(--text);
		font-size: 0.8rem;
		font-weight: 400;
		line-height: 1.4;
		box-shadow: 0 12px 40px rgba(0, 0, 0, 0.55);
		pointer-events: none;
		text-align: left;
		white-space: normal;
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
	.tip:hover .tip-bubble,
	.tip:focus-within .tip-bubble {
		display: block;
	}
</style>
