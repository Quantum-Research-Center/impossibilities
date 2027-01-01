# Quantum impossibilities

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

- The round map places each result by year, oldest at the centre, and by branch. Click a dot, or use **Find on the map**, to see its
  statement, what is still unknown, its connections and its sources.
- **Browse every node** shows the status of every result by name, with the same details, and a list of them all.
- Both maps can be narrowed to the frontier (partial, conjectured, open and claimed), to one status or to one source.
- Track your own progress and notes per node. They are stored only in your browser; use **Save or restore my notes** to export a Markdown research log or a JSON backup.
- Every result has its own page, grouped by branch in [`problems/`](problems/index.html). With JavaScript disabled, formulas remain readable as TeX source.

## Layout

| Path | Contents |
| --- | --- |
| `index.html` | the interactive map |
| `problems/index.html` | every result, grouped by branch |
| `problems/<branch>/index.html` | one branch and its results |
| `problems/<branch>/<id>.html` | one result: statement, open parts, derivations, connections, sources |
| `data/` | the content everything above is built from |
| `assets/` | styles, scripts and MathJax |
| `build.py` | the builder |

`index.html` and `problems/` are generated, so edit `data/` instead. Pages used to live in `nodes/` and
`no-go-theorems/`; the deployment adds redirects from those addresses with `python3 build.py --redirects _site`.

## Editing

The map uses [`data/impossibilities.json`](data/impossibilities.json).

- `nodes`: each result has an `id`, a `parent` (a branch or another result), a `status` (`established`, `partial`, `conjectured`, `open`, `claimed`, `refuted`),
  a short map `label`, a full `title`, a `statement`, an optional `unknown`, `sources` (keys into `papers`) and optional `links`
  (`depends`, `narrows`, `generalises`, `evades`, `related`).
- Each branch is a node with `"kind": "topic"` and a `folder`, the name of its folder in `problems/`. An optional long-form
  introduction in `data/introductions/<id>.html` replaces the branch page.
- `papers`: authors, year, title and URL.
- `layout`: the order of the branches around the map, clockwise from the top: `right`, then `left`. Give a new branch a colour
  `--c-<id>` in `assets/map.css`.

### Maths

Formulas and variables in the JSON files are TeX between `\\(` and `\\)` (the backslash is doubled in JSON), and MathJax sets them
on every page, in the map's labels and in its panels. Search, page titles and the downloaded log use their text form.
The build stops at maths outside TeX.

Every page loads MathJax 3.2.2 from `assets/mathjax/tex-svg.js` and the settings of quantumresearch.center. The copy is the
unmodified `es5/tex-svg.js` bundle from the `mathjax` npm package, distributed under the [Apache 2.0 license](assets/mathjax/LICENSE).

### Mathematical derivations

Result pages include mathematical derivations. Each arrow in
[`data/derivations.json`](data/derivations.json) runs from a premise to a consequence.
The builder follows every incoming path back to its starting theorem. For example,
[no-cloning](problems/forbidden-operations/no-cloning.html#derivations) has independent proofs through
no-broadcasting and information–disturbance. Expand **Derive the premise** to see the earlier steps.

Use [`data/proofs.json`](data/proofs.json) for the mathematics. Key each starting argument by
its result ID and give it a `scope`. Key each subsequent proof by `from--to` using the IDs
from the corresponding edge, which supplies its scope and references. Each proof has a
`title` and `steps`. A string is a paragraph and an array of strings is a block of equations,
one per line. Write inline math as `\\(x_i\\)` in JSON. For a display, use an array such as
`["x = \\frac{1}{2}"]`. The builder supplies the display delimiters and aligns multi-line
equations at `&` when present. Double backslashes in JSON represent a single TeX backslash.

Rebuild with

```sh
python3 build.py
```

The script validates the data (unknown parents, sources or relations fail the build), computes the layout and regenerates
`index.html` and `problems/`. On every push to `main`, the workflow in `.github/workflows/pages.yml` rebuilds the map and deploys it to GitHub Pages.

Statuses summarise the cited literature. Each derivation specifies its assumptions and identifies
the theorems or lemmas it uses.
