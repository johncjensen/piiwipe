<script lang="ts">
	import type { ExposureHistory } from '$lib/api';

	let { history }: { history: ExposureHistory | null } = $props();

	const w = 560;
	const h = 160;
	const pad = 24;

	let path = $derived.by(() => {
		if (!history || history.points.length === 0) return '';
		const pts = history.points;
		const n = pts.length;
		const xs = pts.map((_, i) => pad + (i * (w - pad * 2)) / Math.max(1, n - 1));
		const ys = pts.map((p) => pad + ((100 - p.score) / 100) * (h - pad * 2));
		return pts
			.map((p, i) => `${i === 0 ? 'M' : 'L'} ${xs[i].toFixed(1)} ${ys[i].toFixed(1)}`)
			.join(' ');
	});

	let last = $derived(history?.points?.[history.points.length - 1]);
</script>

{#if !history || history.points.length === 0}
	<p class="muted" style="margin: 0;">No exposure snapshots yet — they’ll appear after scans.</p>
{:else}
	<svg viewBox="0 0 {w} {h}" class="chart" role="img" aria-label="Exposure score over time">
		<line x1={pad} y1={pad} x2={pad} y2={h - pad} class="axis" />
		<line x1={pad} y1={h - pad} x2={w - pad} y2={h - pad} class="axis" />
		<!-- 100 / 50 guides -->
		<line
			x1={pad}
			y1={pad}
			x2={w - pad}
			y2={pad}
			class="guide"
		/>
		<line
			x1={pad}
			y1={pad + (h - pad * 2) / 2}
			x2={w - pad}
			y2={pad + (h - pad * 2) / 2}
			class="guide"
		/>
		<path d={path} class="line" fill="none" />
		{#each history.points as p, i}
			{@const x = pad + (i * (w - pad * 2)) / Math.max(1, history.points.length - 1)}
			{@const y = pad + ((100 - p.score) / 100) * (h - pad * 2)}
			<circle cx={x} cy={y} r="3.5" class="dot" />
		{/each}
		<text x={pad + 4} y={pad + 10} class="label">100</text>
		<text x={pad + 4} y={h - pad - 4} class="label">0</text>
	</svg>
	{#if last}
		<p class="muted" style="margin: 0.5rem 0 0; font-size: 0.85rem;">
			Latest score {last.score} · {last.active_listings} active · {new Date(
				last.captured_at
			).toLocaleString()}
			· {history.points.length} point(s)
		</p>
	{/if}
{/if}

<style>
	.chart {
		width: 100%;
		height: auto;
		display: block;
		background: var(--bg);
		border-radius: 8px;
		border: 1px solid var(--border);
	}
	.axis {
		stroke: var(--border);
		stroke-width: 1;
	}
	.guide {
		stroke: var(--border);
		stroke-width: 1;
		stroke-dasharray: 4 4;
		opacity: 0.6;
	}
	.line {
		stroke: var(--accent);
		stroke-width: 2.5;
		stroke-linejoin: round;
		stroke-linecap: round;
	}
	.dot {
		fill: var(--accent);
	}
	.label {
		fill: var(--text-muted);
		font-size: 10px;
	}
</style>
