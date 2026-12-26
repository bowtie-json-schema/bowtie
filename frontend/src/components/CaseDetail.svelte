<script lang="ts">
  import { report } from "../stores/report.svelte";
  import { mapLanguage } from "../data/mapLanguage";
  import JsonPanel from "./JsonPanel.svelte";
  import ErrorText from "./ErrorText.svelte";
  import Breadcrumbs from "./Breadcrumbs.svelte";
  import {
    resultFor,
    stateToWorst,
    testCounts,
    type Worst,
  } from "../lib/reportModel";

  const data = $derived(report.data!);
  const seq = $derived(report.selectedSeq!);
  const c = $derived(data.cases.get(seq)!);
  const t = $derived(Math.min(report.selectedTest, c.tests.length - 1));
  const implIds = $derived(report.scopedImplIds);

  const nDisagree = $derived(report.nDisagree(seq));
  const registryCount = $derived(c.registry ? Object.keys(c.registry).length : 0);

  const implName = (id: string) => data.runMetadata.implementations.get(id)!.name;
  const implLang = (id: string) => data.runMetadata.implementations.get(id)!.language;

  const counts = $derived(testCounts(data, implIds, seq, t));

  const groups = $derived.by(() => {
    const defs: { state: Worst; label: string }[] = [
      { state: "fail", label: "failed" },
      { state: "err", label: "errored" },
      { state: "skip", label: "skipped" },
    ];
    return defs
      .map(({ state, label }) => ({
        state,
        label,
        members: implIds.filter(
          (id) => stateToWorst(resultFor(data, id, seq, t).state) === state,
        ),
      }))
      .filter((g) => g.members.length > 0);
  });

  function diagMessage(id: string): string {
    const r = resultFor(data, id, seq, t);
    if (r.message) return r.message;
    if (r.state === "failed") {
      return c.tests[t].valid ? "unexpectedly invalid" : "unexpectedly valid";
    }
    return "";
  }

  function toggleDiag(id: string) {
    report.openDiag = report.openDiag === id ? null : id;
  }
</script>

<Breadcrumbs />

<h1 class="page">{c.description}</h1>

<div class="case-meta">
  <span class="tag"><b>{c.tests.length}</b> tests</span>
  <span class="tag"><b style="color:var(--fail)">{nDisagree}</b> of {implIds.length} impls disagree</span>
  {#if c.comment}<span class="tag">has comment</span>{/if}
</div>

<div class="split">
  <JsonPanel label="Schema" value={c.schema} hint="the whole case" />
  <JsonPanel label="Instance" value={c.tests[t].instance} hint="test {t + 1} of {c.tests.length}" />
</div>

{#if registryCount > 0}
  <details class="registry-details">
    <summary class="label registry-summary">
      Registry · {registryCount} {registryCount === 1 ? "schema" : "schemas"}
    </summary>
    <div class="registry-panel">
      <JsonPanel
        label="Registry"
        value={c.registry}
        hint="{registryCount} referenced {registryCount === 1 ? 'schema' : 'schemas'}"
      />
    </div>
  </details>
{/if}

<span class="label sec-label">Tests · pick one to inspect</span>
<div class="tlist">
  {#each c.tests as test, ti (ti)}
    {@const n = testCounts(data, implIds, seq, ti)}
    <button class="tline {ti === t ? 'sel' : ''}" onclick={() => report.selectTest(ti)}>
      <span class="d">{test.description}</span>
      <span class="exp">expect {test.valid ? "valid" : "invalid"}</span>
      <span class="tally">
        <span class={n.ok ? "t-ok" : "t-ok mut"}>{n.ok} ✓</span>
        <span class={n.fail ? "t-fail" : "t-fail mut"}>{n.fail} ✗</span>
        <span class={n.err ? "t-err" : "t-err mut"}>{n.err} !</span>
        <span class={n.skip ? "t-skip" : "t-skip mut"}>{n.skip} –</span>
      </span>
    </button>
  {/each}
</div>

<div class="dis">
  <div class="dhead">
    <span class="for">Results for <b>“{c.tests[t].description}”</b></span>
    <span class="dsum">
      <span class="d-ok">{counts.ok} ✓</span>
      {#if counts.fail}<span class="d-fail">{counts.fail} ✗</span>{/if}
      {#if counts.err}<span class="d-err">{counts.err} !</span>{/if}
      {#if counts.skip}<span class="d-skip">{counts.skip} –</span>{/if}
    </span>
  </div>

  {#if groups.length === 0}
    <div class="passed-line">
      <span class="tick">✓</span> Every in-scope implementation gets this test right.
    </div>
  {:else}
    {#each groups as g (g.state)}
      <div class="ogroup">
        <div class="oh">
          <span class="badge {g.state}">{g.label} · {g.members.length}</span>
        </div>
        <div class="chips-impl">
          {#each g.members as id (id)}
            <button
              class="ichip {report.openDiag === id ? 'open' : ''}"
              onclick={() => toggleDiag(id)}
            >
              {implName(id)}<span class="il">{mapLanguage(implLang(id))}</span>
            </button>
          {/each}
        </div>
        {#if g.members.includes(report.openDiag ?? "")}
          {@const msg = diagMessage(report.openDiag!)}
          <div class="diag">
            <span class="who">{implName(report.openDiag!)} · {mapLanguage(implLang(report.openDiag!))}</span>
            {#if msg}<ErrorText text={msg} />{:else}(no message reported){/if}
          </div>
        {/if}
      </div>
    {/each}
    <div class="passed-line">
      <span class="tick">✓</span>
      {counts.ok} of {implIds.length} implementations agree on this test.
    </div>
  {/if}
</div>

<style>
  .registry-details {
    margin-top: 12px;
  }

  .registry-summary {
    cursor: pointer;
    display: inline-block;
    padding: 2px 4px;
    margin-left: -4px;
    border-radius: 4px;
    transition: color 120ms ease;
  }

  .registry-summary:hover {
    color: var(--text);
  }

  .registry-panel {
    margin-top: 8px;
  }
</style>
