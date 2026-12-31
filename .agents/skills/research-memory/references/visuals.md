# Pixel Notebook figures

Start with the question the picture answers. Put the clearest figure first for the library card. Follow it with a sentence explaining what to notice and cite the source section, table or experiment. Label reconstructions and hypothetical examples. Keep captions understandable without color.

Use Mermaid for relationships, SVG for spatial explanations, Vega-Lite for measured comparisons and fenced math for KaTeX. Keep labels under five words when possible. Split crowded graphs. Use blue #2447b0 for structure, pale blue #cfe4ff for context, and sky #2e86c8 for exceptions. Use a 320-unit viewBox and 15–17 unit labels for custom illustrations. Use only self-contained images with a title, no scripts or external resources.

## Transformer example

Adapt the mask to the paper. This illustrative four-token causal mask shows which keys each query can attend to.

```svg
<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 320 194" width="320">
<title>Causal attention allows each query to attend to its own and earlier keys</title>
<g fill="#2447b0" font-family="monospace" font-size="15">
<text x="100" y="19">Key position</text>
<text x="9" y="47">Query</text>
<text x="105" y="47" xml:space="preserve">1   2   3   4</text>
<path fill="#cfe4ff" d="M92 54h144v128H92z"/>
<path d="M92 54h36v32h36v32h36v32h36v32H92z"/>
<path stroke="#f5f9ff" stroke-width="3" d="M128 54v128M164 54v128M200 54v128M92 86h144M92 118h144M92 150h144"/>
<text x="65" y="75">1<tspan x="65" dy="32">2</tspan><tspan x="65" dy="32">3</tspan><tspan x="65" dy="32">4</tspan></text>
</g></svg>
```

## Group-relative training

```mermaid
flowchart TD
  P[One prompt] --> G[Sample a group]
  G --> R[Score each rollout]
  R --> A[Compute relative advantages]
  A --> U[Update policy]
  U --> G
```

## Inference serving

```mermaid
flowchart TD
  Request --> Tokenize --> Prefill --> Decode
  Decode --> Stop{Finished?}
  Stop -->|No| Decode
  Stop -->|Yes| Response
```

## Agent loop

```mermaid
flowchart TD
  Question --> A{Choose action}
  A -->|Inspect| T[Sandboxed tool]
  T --> O[Observation] --> A
  A -->|Submit| E[Review evidence]
```

## Measured results

Use inline values from a named source. Keep denominators visible and bar baselines at zero. This example uses the selected QASPER study's execution counts. Avoid inferring task accuracy from those counts.

```vega-lite
{"data":{"values":[{"model":"Base","runs":18},{"model":"SFT v5","runs":39}]},"mark":"bar","height":90,"encoding":{"y":{"field":"model","type":"nominal","title":null},"x":{"field":"runs","type":"quantitative","scale":{"domain":[0,40]},"title":"Error-free runs out of 40"}}}
```

## Check figures

From the repository root run `python scripts/mcp/check_figures.py path/to/note.md` with Playwright and Chromium installed. Pass this guide to check the examples. The checker loads the site's rendering libraries from jsDelivr. Inspect both screenshots for intersecting labels, crossed edges, tiny text and incorrect connections. Fix and repeat. Keep private screenshots local. If unavailable, report that the render is unchecked. Never publish during a check.

## Interactive systems

When a choice changes a process, put one fenced `system` JSON block immediately before its static Mermaid or SVG figure. Use two to six routes with short labels. Each route needs choice (32 characters), input, action and output (48 each) and why (350). Set loop to true only when the output feeds back into the next iteration. The first path appears on the library card. Keep the adjacent static figure for other readers.

```system
{"routes":[
  {"choice":"Summarize","input":"Paper passage","action":"Keep the headline","output":"Short claim","why":"The baseline can be lost."},
  {"choice":"Verify","input":"Paper passage","action":"Check conditions","output":"Claim with evidence","why":"Return to the passage if the baseline is missing.","loop":true}
]}
```

For a measured split, add `"usermeta":{"flow":{"unit":"groups","cover":true}}` to an inline Vega-Lite bar chart with two data.values rows containing label and integer n. Use only mutually exclusive, exhaustive counts. For two models measured on the same denominator, also specify total, result and other inside flow. The first model is selectable, the second is the default. The animation illustrates the totals in a synthetic order. Never use it to claim a measured time series. Check both paths, reduced motion and the static chart in the built preview.

## Editable interactive labs

These are starting points. Adapt the labels, values, ranges, stages, comparisons, explanations and examples to the specific source and reader. Choose only the figures that clarify the topic. Put a fenced `lab` JSON object in the note's detail field. Include a plain-language takeaway and static alternative for readers outside the site. Label simulations and illustrative numbers. For measured points cite the originating table or run, keep exact steps, units and denominators, and omit unknown values. Do not paste these example values into a results section.

Use the supported calculations below. No executable expressions, external data or HTML in JSON. If the mechanism differs, use an accurate Mermaid, SVG or Vega-Lite alternative or extend the renderer with tests before using a new calculation. Keep the title specific. After editing, check extreme slider values and the phone layout.

### Parameter playground

Multiply two to five integer factors and divide by a positive divisor. Customize each name, min (default 1), max (up to one million) and initial value. This example estimates just the tensor payload.

```lab
{"kind":"parameters","title":"Illustration · activation memory","factors":[{"name":"Batch","max":32,"value":8},{"name":"Tokens","max":8192,"value":2048},{"name":"Hidden width","max":8192,"value":4096},{"name":"Bytes per value","max":4,"value":2}],"divisor":1048576,"unit":"MiB"}
```

### Tensor multiplication

Supply compatible rectangular matrices with two to four rows and columns, values from −99 to 99. Move through output cells in row-major order to trace the input row and column.

```lab
{"kind":"tensor","title":"Illustration · a row meets a column","a":[[1,2,3],[4,5,6]],"b":[[1,0],[0,1],[2,1]]}
```

### Bottleneck simulator

Integer arrivals (0–200 requests/s), workers (1–16), rate (1–100 requests/s per worker), seconds (1–60). A deterministic rate model with an initially empty queue. It cannot predict tail latency.

```lab
{"kind":"queue","title":"Simulation · reader backlog","arrivals":50,"workers":2,"rate":15,"seconds":10}
```

### Causal feedback

Use two to six variables. Each sign describes the edge from this variable to the next, including the final edge back to the first. Use 1 for same-direction and -1 for opposite-direction effects, holding other influences fixed. Present proposed causal links as hypotheses.

```lab
{"kind":"loop","title":"Hypothesis · retries under overload","nodes":["Pending requests","Wait time","Timeouts","Retries"],"signs":[1,1,1,1]}
```

### Architecture comparison

Two to five named variants with two to eight ordered stages each. Keep identical stage names for shared operations. Differences are highlighted by stage membership. Use a graph for concurrency.

```lab
{"kind":"architecture","title":"Design options · evidence retrieval","variants":[{"name":"Direct","steps":["Query","Retrieve","Read passages"],"reason":"The reader sees the initial ranking."},{"name":"Reranked","steps":["Query","Retrieve","Rerank","Read passages"],"reason":"An extra scoring pass can change which passages reach the reader."}]}
```

### Training timeline

Supply 2–100 points in strictly increasing step order. Use one metric per chart. Only supplied observations appear. Add a short optional note to a checkpoint.

```lab
{"kind":"timeline","title":"Synthetic example · training checkpoints","metric":"Validation loss","points":[{"step":0,"value":2.3,"note":"Initial model"},{"step":10,"value":1.8},{"step":25,"value":1.65},{"step":40,"value":1.72,"note":"Check for overfitting"}]}
```

### Scaling curve

Plots floor + scale × (x / 10^reference)^−exponent. Copy fitted constants from the paper and name the equation or section. `reference`, `min` and `max` are integer powers of ten. Moving the exponent is a what-if. Say where the fitted data ends, since the curve continues past it.

```lab
{"kind":"power","title":"Illustration · loss against compute","floor":0.5,"scale":1,"exponent":0.2,"reference":20,"min":20,"max":25,"x":"FLOPs","y":"Loss"}
```

### Matrix orthogonalization

Shows a 2×2 matrix under X ← aX + b(XXᵀ)X + c(XXᵀ)²X, starting from its Frobenius-normalized form. Set the weak direction as a percentage of the strong one (1–100), one to ten steps and the source's coefficients.

```lab
{"kind":"orthogonalize","title":"Illustration · evening out an update","weak":10,"steps":5,"coefficients":[3.4445,-4.775,2.0315]}
```

### Results comparison

Two to four models and two to eight count metrics. Every metric needs its own denominator and a note that states what counted. Only use measured counts with a named source.

```lab
{"kind":"results","title":"Synthetic example · two runs","models":["Before","After"],"metrics":[{"name":"Finished","total":10,"values":[4,9],"note":"Runs that ended without an error."},{"name":"Correct","total":10,"values":[3,3],"note":"Finishing more often did not add correct answers."}]}
```
