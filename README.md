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
- Every node also has a plain page in `nodes/`, which works without JavaScript.
- Browse the same results as a grouped collection in [`no-go-theorems/`](no-go-theorems/index.html), with one page per result.

## Editing

All content lives in [`data/impossibilities.json`](data/impossibilities.json):

- `nodes`: each result has an `id`, a `parent` (a branch or another result), a `status` (`established`, `partial`, `conjectured`, `open`, `claimed`, `refuted`),
  a short map `label`, a full `title`, a `statement`, an optional `unknown`, `sources` (keys into `papers`) and optional `links`
  (`depends`, `narrows`, `generalises`, `evades`, `related`).
- `papers`: authors, year, title and URL.
- `layout`: which branches sit on the left and right of the map.

Then rebuild:

```sh
python3 build.py
```

The script validates the data (unknown parents, sources or relations fail the build), computes the layout and regenerates
`index.html`, `nodes/*.html`, and `no-go-theorems/*.html`. On every push to `main`, the workflow in `.github/workflows/pages.yml` rebuilds the map and deploys it to GitHub Pages.

Statuses summarise the cited literature. They are not re-derivations of the proofs, and each no-go theorem holds only
under its stated assumptions.
