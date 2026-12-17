# No-go atlas: impossibility results in quantum information

An interactive frontier map of **impossibility results** in quantum computing, quantum information and
generalised probabilistic theories (GPTs). For each result it shows what is proved, what is only partly settled,
what is conjectured or open, and which statements have been refuted.

Live site: https://quantum-research-center.github.io/impossibilities/

Or open `index.html` locally in a browser. No build tools or dependencies are needed to view it.

## Branches

| Branch | Examples |
| --- | --- |
| Forbidden operations | no-cloning, no-broadcasting, no-deleting, no-signalling, no-hiding, no-masking, no universal NOT |
| Hidden variables & realism | Bell, Tsirelson, Kochen–Specker, Gleason, PBR, Colbeck–Renner, Frauchiger–Renner, local friendliness, real-number QM |
| Cryptography | bit commitment, two-party computation, coin flipping, position verification, obfuscation, copy-protection, quantum money |
| Computation & codes | BBBV, Eastin–Knill, Bravyi–König, self-correcting memories, spectral-gap undecidability, MIP* = RE, quantum PCP / NLTS |
| Communication & channels | Holevo, Nayak, Hastings' non-additivity, superactivation, computability of quantum capacity |
| Measurement & thermodynamics | third law, ideal measurement costs, Wigner–Araki–Yanase, error–disturbance, noisy metrology |
| Generalised probabilistic theories | generalised no-broadcasting, PR boxes, information causality, macroscopic locality, local orthogonality, almost-quantum correlations, box-world dynamics, reconstructions, higher-order interference |

## Using the map

- Click a node, or use **Find a node**, to see its statement, what is still unknown, its connections and its sources.
- **Show → Only the frontier** keeps only partial, conjectured, open and claimed nodes.
- Track your own progress and notes per node. They are stored only in your browser; use **Save or restore my notes** to export a Markdown research log or a JSON backup.
- Every node has a page in `nodes/`. With JavaScript disabled, formulas remain readable as TeX source.
- Browse the same results as a grouped collection in [`no-go-theorems/`](no-go-theorems/index.html), with one page per result.

## Editing

The atlas uses [`data/impossibilities.json`](data/impossibilities.json).

- `nodes`: each result has an `id`, a `parent` (a branch or another result), a `status` (`established`, `partial`, `conjectured`, `open`, `claimed`, `refuted`),
  a short map `label`, a full `title`, a `statement`, an optional `unknown`, `sources` (keys into `papers`) and optional `links`
  (`depends`, `narrows`, `generalises`, `evades`, `related`).
- `papers`: authors, year, title and URL.
- `layout`: which branches sit on the left and right of the map.
- `notation` maps plain text in each node to TeX for the individual pages and theorem directory.
  The map keeps its plain-text labels and search terms.

### Mathematical derivations

Both page collections include the same derivations. Each arrow in
[`data/derivations.json`](data/derivations.json) runs from a premise to a consequence.
The builder follows every incoming path back to its starting theorem. For example,
[no-cloning](nodes/no-cloning.html#derivations) has independent proofs through
no-broadcasting and information–disturbance. Expand **Derive the premise** to see the earlier steps.

Use [`data/proofs.json`](data/proofs.json) for the mathematics. Key each starting argument by
its result ID and give it a `scope`. Key each subsequent proof by `from--to` using the IDs
from the corresponding edge, which supplies its scope and references. Each proof has a
`title` and `steps`. A string is a paragraph and an array of strings is a block of equations,
one per line. Write inline math as `\\(x_i\\)` in JSON. For a display, use an array such as
`["x = \\frac{1}{2}"]`. The builder supplies the display delimiters and aligns multi-line
equations at `&` when present. Double backslashes in JSON represent a single TeX backslash.

Pages with formulas load MathJax 3.2.2 from `assets/mathjax/tex-svg.js` for offline typesetting.
This is the unmodified `es5/tex-svg.js` bundle from the `mathjax` npm package, distributed under
the [Apache 2.0 license](assets/mathjax/LICENSE).

Rebuild with

```sh
python3 build.py
```

The script validates the data (unknown parents, sources or relations fail the build), computes the layout and regenerates
`index.html`, `nodes/*.html`, and `no-go-theorems/*.html`. On every push to `main`, the workflow in `.github/workflows/pages.yml` rebuilds the map and deploys it to GitHub Pages.

Statuses summarise the cited literature. Each derivation specifies its assumptions and identifies
the theorems or lemmas it uses.
