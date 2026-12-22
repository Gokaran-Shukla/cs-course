---
title: "Documentation, licences and citation"
minutes: 80
objectives:
  - "Write the four kinds of documentation a research code needs, with docstrings and examples that are tested"
  - "Explain what a licence grants, compare permissive and copyleft licences, read SPDX expressions and choose a licence for a project and its dependencies"
  - "Make software citable with a CITATION.cff file, archived releases with DOIs and intrinsic identifiers, and cite the software you use"
  - "Prepare a code to outlive its author: contributor guides, archiving and the FAIR principles for research software"
---

A postdoc spends three years writing a solver that becomes the standard tool in a small field. When
they leave, their successor finds no documentation beyond a README that says "run `main.py`", a
licence nobody chose (so, legally, nobody else may reuse the code at all), and a citation count of
three, because the forty papers that used the solver cited the original physics paper, or nothing.
The code was good. It still failed as research software: it could not be learnt, could not legally be
shared, and gave its author no credit. This final lesson covers the three things that turn working
code into a scholarly contribution: documentation people can learn from, a licence that lets them use
it, and a way to cite it.

## Documentation people actually use

Daniele Procida's **Diátaxis** framework observes that documentation serves four different needs, and
that mixing them is why so much of it is hard to use:

| Kind | Reader's need | Form | Example for a fitting library |
|---|---|---|---|
| **Tutorial** | "teach me" | a lesson that works, start to finish | fit your first spectrum in ten minutes |
| **How-to guide** | "help me do X" | numbered steps for one task | how to fit with bounds; how to run on a cluster |
| **Reference** | "tell me exactly" | complete, dry, generated from code | every function, parameter, unit, return value |
| **Explanation** | "help me understand" | discussion | why a Voigt profile; how the uncertainty estimate works |

For research code a fifth part matters as much as these: **the science**. Write down the equations the
code solves, the units of every input and output, the sign and normalisation conventions, the
approximations and where they break down, how the code was verified (lesson 3), and the papers it
implements. A reader who cannot find out whether your Fourier transform includes a factor of $2\pi$, or
whether energies are in hartree or electronvolts, cannot use the result safely.

The minimum viable documentation is a **README** that answers, in this order: what the software does
and for whom; how to install it; a short example that runs; how to cite it; its licence; how to get help
or contribute. Everything else can grow from there.

The reference part should live in the code as **docstrings**, so it changes when the code does.
Scientific Python uses the **numpydoc** format, with fixed section names that tools understand:

```python run
import doctest
import numpy as np

def msd(positions, max_lag):
    """Mean squared displacement of a trajectory.

    Parameters
    ----------
    positions : ndarray, shape (n_steps, n_particles, dim)
        Unwrapped particle positions, in nanometres, at equally spaced times.
    max_lag : int
        Largest time lag, in steps. Must be less than ``n_steps``.

    Returns
    -------
    ndarray, shape (max_lag + 1,)
        MSD at lags 0, 1, ..., max_lag, in nm**2, averaged over particles and time origins.

    Raises
    ------
    ValueError
        If ``max_lag`` is not less than the number of steps.

    Notes
    -----
    Uses all time origins: MSD(k) = < |r(t + k) - r(t)|^2 > over t and particles.

    Examples
    --------
    One particle moving one unit per step along x:

    >>> pos = np.arange(5.0).reshape(5, 1, 1)
    >>> msd(pos, 3)
    array([0., 1., 4., 9.])
    """
    n = positions.shape[0]
    if max_lag >= n:
        raise ValueError("max_lag must be less than the number of steps")
    out = np.zeros(max_lag + 1)
    for k in range(1, max_lag + 1):
        d = positions[k:] - positions[:-k]
        out[k] = np.mean(np.sum(d**2, axis=-1))
    return out

runner = doctest.DocTestRunner()
for test in doctest.DocTestFinder().find(msd, "msd", globs={"np": np, "msd": msd}):
    runner.run(test)
print(runner.summarize(verbose=False))
```

The `Examples` section is a **doctest**: Python's `doctest` module runs the lines after `>>>` and checks
the output. Doctests keep examples honest, because an example that stops working fails the test suite
(`pytest --doctest-modules` runs them). Use them for small illustrative cases; real tests belong in the
test suite.

From docstrings, tools generate the reference documentation: **Sphinx** (with its `autodoc` and
`napoleon` extensions, used by NumPy and SciPy) or **MkDocs** (with `mkdocstrings`). Build the
documentation in continuous integration, so a broken example or a missing page fails the build, and
publish one version of the documentation per release, so users of 0.4 can read 0.4's documentation.

:::example Finding documentation that has drifted from the code
**Problem.** A function gained a parameter and lost another, but its docstring was never updated.
Find such drift automatically.

**Plan.** Compare the parameters in the function's signature (from `inspect.signature`) with the names
listed in the docstring's `Parameters` section.

**Solution.**

1. Extract the `Parameters` section: the lines after the `Parameters` heading and its dashes, until the
   next heading (a line followed by a line of dashes).
2. A documented parameter is a line of the form `name : type` at the section's own indentation.
3. Compare the two sets in both directions.

```python run
import inspect
import re

def fit_lineshape(x, y, model="voigt", bounds=None, weights=None):
    """Fit a line shape.

    Parameters
    ----------
    x : ndarray
        Frequencies.
    y : ndarray
        Intensities.
    model : str
        One of 'gauss', 'lorentz', 'voigt'.
    p0 : sequence, optional
        Initial guess.

    Returns
    -------
    dict
        Fitted parameters.
    """

def documented_params(func):
    lines = inspect.getdoc(func).splitlines()
    names, inside = [], False
    for i, line in enumerate(lines):
        nxt = lines[i + 1] if i + 1 < len(lines) else ""
        if re.fullmatch(r"-{3,}", nxt.strip()):          # this line is a section heading
            inside = line.strip() == "Parameters"
            continue
        m = re.match(r"^(\*{0,2}\w+)\s*:", line)        # unindented "name : type"
        if inside and m:
            names.append(m.group(1).lstrip("*"))
    return names

actual = list(inspect.signature(fit_lineshape).parameters)
documented = documented_params(fit_lineshape)
print("in the signature but undocumented:", [p for p in actual if p not in documented])
print("documented but no longer exist   :", [p for p in documented if p not in actual])
```

**Check.** The check reports `bounds` and `weights` as undocumented and `p0` as stale, which is exactly
the drift. Run a check like this (or a linter such as numpydoc's validation or pydocstyle) in CI, and
the documentation of parameters can no longer fall behind the code.
:::

## Licences: who may do what with your code

Under copyright law in almost every country, code is protected the moment it is written, and the
default is **all rights reserved**: without permission, nobody else may copy, modify or redistribute
it. Putting code in a public repository does not change that. A **licence** is the permission. *No
licence* means *no reuse*, which is rarely what a researcher intends.

Who owns the copyright, and so who may choose the licence? Often not you: many employers and funders
own what their staff write in the course of their work. Find out your organisation's policy before
releasing code, and record contributors so that the ownership of every part is clear.

Open-source licences fall into two families:

* **Permissive** licences let anyone use, modify and redistribute the code, including in closed-source
  products, provided they keep the copyright notice and licence text. **MIT** and **BSD-3-Clause** are
  short and widely used; **Apache-2.0** adds an explicit patent licence from contributors and terminates
  it for anyone who sues over patents.
* **Copyleft** licences also let anyone use and modify the code, but anyone who *distributes* a
  modified or combined version must release it under the same licence, with its source. **GPL-3.0** is
  the strong form (the whole combined program); **LGPL-3.0** is weaker (others may link to the library
  from code under other licences); **MPL-2.0** works file by file; **AGPL-3.0** extends the obligation
  to software offered to users over a network.

| Licence | Use in closed products | Modifications must be shared | Patent grant | Typical choice for |
|---|---|---|---|---|
| MIT, BSD-3-Clause | yes | no | no explicit grant | most scientific Python libraries |
| Apache-2.0 | yes | no | yes | code with industry users or patents in view |
| MPL-2.0 | yes | modified files only | yes | a middle way |
| LGPL-3.0 | yes, by linking | the library itself | yes | libraries that should stay open |
| GPL-3.0 | no (when distributed) | the whole combined work | yes | applications that should stay open |
| AGPL-3.0 | no, even as a web service | the whole work, also for network use | yes | web services that should stay open |

Copyleft obligations are triggered by **distribution** (and, for the AGPL, network use), not by private
use: you can run GPL software in your own analysis and publish the results with no obligations about
your scripts. The question arises when you *ship* code that includes or links GPL code.

**Licence compatibility** decides whether code under different licences can be combined and
distributed. Permissive code can go into a project under almost any licence. GPL-3.0 code can be
combined with MIT, BSD and Apache-2.0 code, but the combination as a whole must then be distributed
under the GPL. GPL-2.0-only and Apache-2.0 are incompatible, as are GPL-2.0-only and GPL-3.0. Your own
files can keep a permissive licence inside a GPL combination; it is the distributed whole that takes on
the GPL's conditions.

Licences are named by **SPDX identifiers**: short, exact strings such as `MIT`, `BSD-3-Clause`,
`Apache-2.0`, `GPL-3.0-or-later`, `GPL-3.0-only`, `MPL-2.0`. Note the difference between `-only` and
`-or-later`. When several licences apply, an **SPDX expression** combines them: `MIT OR Apache-2.0`
means "your choice of either" (dual licensing, common in the Rust world), `MIT AND BSD-3-Clause` means
"both apply" (to different parts), and `GPL-2.0-or-later WITH Classpath-exception-2.0` adds a standard
exception. `WITH` binds tightest, then `AND`, then `OR`, and parentheses group. Put a one-line header in
every source file so that the licence travels with the file even when it is copied alone:

```python
# SPDX-FileCopyrightText: 2026 Ada Researcher and the fitkit contributors
# SPDX-License-Identifier: BSD-3-Clause
```

The REUSE tool checks that every file in a repository carries such a header. Two further points:
**data** and **documentation** are usually better licensed with Creative Commons licences (`CC-BY-4.0`,
or `CC0-1.0` to waive rights), which are designed for them and not for code; and none of this is legal
advice. For anything with commercial stakes, ask your organisation's technology-transfer or legal
office.

:::example Choosing a licence for a package and its dependencies
**Problem.** You want to release fitkit under a permissive licence. Its dependencies are NumPy
(BSD-3-Clause), SciPy (BSD-3-Clause), a small C library you vendored (MIT), and an optional plotting
back end that is GPL-3.0-only. Can you, and what must you do?

**Plan.** Classify each dependency's licence, decide which are *distributed with* fitkit (vendored or
bundled) and which are merely installed alongside it by the user, and check what each requires.

**Solution.**

```python run
FAMILY = {"MIT": "permissive", "BSD-3-Clause": "permissive", "Apache-2.0": "permissive",
          "MPL-2.0": "weak copyleft", "LGPL-3.0-or-later": "weak copyleft",
          "GPL-3.0-only": "strong copyleft", "GPL-3.0-or-later": "strong copyleft",
          "AGPL-3.0-only": "network copyleft"}

deps = [  # (name, licence, how it reaches users)
    ("numpy", "BSD-3-Clause", "installed separately by pip"),
    ("scipy", "BSD-3-Clause", "installed separately by pip"),
    ("tinyfft (vendored C)", "MIT", "copied into our wheel"),
    ("plotback (optional)", "GPL-3.0-only", "installed separately, only with fitkit[plot]"),
]
for name, lic, how in deps:
    fam = FAMILY[lic]
    if fam == "permissive":
        duty = "keep its copyright notice and licence text where it is distributed"
    else:
        duty = "if distributed together with fitkit, the combination must follow its terms"
    print(f"{name:22} {lic:14} {fam:16} {how:44} -> {duty}")
```

1. NumPy and SciPy are permissive and are not shipped inside fitkit; listing them as dependencies
   creates no obligation beyond respecting their licences.
2. The vendored MIT library *is* distributed in your wheel: include its copyright notice and licence
   text (for example in `LICENSES/MIT.txt`), and record it in the package's licence expression,
   `BSD-3-Clause AND MIT`.
3. The GPL back end is optional and installed separately; fitkit's own files can be BSD. Anyone who
   distributes a *combined* product containing both must follow the GPL for that combination. Say so in
   the documentation of the `plot` extra, and keep the dependency optional so that the permissive core
   stays usable everywhere.

**Check.** The decision turned on *distribution*, not on use: nothing you vendor is copyleft, so a
permissive licence for fitkit is consistent. If you later copied GPL code into fitkit itself, the
distributed package would have to be GPL; that is the moment to stop and decide deliberately.
:::

## Making software citable

Software is a research output, and its authors deserve credit as authors of papers do; credit is also
how a research software engineer's work is recognised in hiring and funding. The *Software Citation
Principles* published by the FORCE11 working group in 2016 summarise the consensus: software should be
cited like any other research output, with its authors, a persistent identifier, and the **specific
version** used, in the reference list rather than a footnote.

Make that easy. A **`CITATION.cff`** file (the Citation File Format, plain YAML) at the top of your
repository tells people and tools how to cite you. Its required keys are `cff-version`, `message`,
`title` and `authors`:

```yaml
# CITATION.cff
cff-version: 1.2.0
message: "If you use this software, please cite it as below."
title: "fitkit: robust fitting of spectral line shapes"
version: 0.5.0
date-released: 2026-11-30
doi: 10.5555/fitkit.0.5.0
license: BSD-3-Clause
authors:
  - family-names: Researcher
    given-names: Ada
    orcid: "<your ORCID identifier>"
  - family-names: Coder
    given-names: Bob
  - name: "The fitkit contributors"
repository-code: "<the repository's address>"
keywords: [spectroscopy, fitting, line shapes]
```

Code-hosting platforms read this file and offer a ready-made citation, reference managers import it,
and `cffconvert` turns it into BibTeX, APA or CodeMeta (`codemeta.json`, a vocabulary for software
metadata that many archives understand).

A citation needs a **persistent identifier**. A repository address is not one: repositories move,
get renamed or disappear. Two kinds of identifier fill the gap:

* An **extrinsic** identifier, a **DOI**, issued when you deposit a release in an archive such as
  Zenodo or Figshare. Connected to your repository, such an archive can store every tagged release
  automatically. It issues a **version DOI** for each release and a **concept DOI** that always resolves
  to the latest; papers should cite the version DOI of the version they used.
* An **intrinsic** identifier computed from the content itself. **Software Heritage**, which archives
  publicly available source code, identifies every file, directory and commit by a hash of its
  content: a **SWHID** such as `swh:1:cnt:` followed by the Git hash of a file, or `swh:1:dir:` for a
  directory. Like the content addressing of lessons 2 and 5, it names exactly one artefact, needs no
  registry, and can be checked by anyone who has the files.

For a citable *paper* about the software itself, the **Journal of Open Source Software** publishes
short articles reviewed openly, mostly on the software's documentation, tests and usefulness. Similar
software tracks exist in many domain journals.

Citing the software you *use* matters as much: in the methods section, give each package and its
version ("fits used fitkit 0.5.0 with SciPy 1.13.1"), cite each one's preferred reference, and archive
your own analysis code with the paper. The lock file from lesson 2 is the complete list; the methods
section names the packages that shaped the results. Credit within a project matters too: the
**CRediT** taxonomy's 14 contributor roles include *Software*, *Data curation* and *Validation*, so a
paper can say who wrote the code even when they are not the first author.

```python run
cff = {
    "title": "fitkit: robust fitting of spectral line shapes",
    "version": "0.5.0",
    "date-released": "2026-11-30",
    "doi": "10.5555/fitkit.0.5.0",
    "authors": [{"family-names": "Researcher", "given-names": "Ada"},
                {"family-names": "Coder", "given-names": "Bob"},
                {"name": "The fitkit contributors"}],
}

def initials(given):
    return " ".join(part[0] + "." for part in given.split())

def apa_like(c):
    names = [f"{a['family-names']}, {initials(a['given-names'])}" if "family-names" in a else a["name"]
             for a in c["authors"]]
    who = ", ".join(names[:-1]) + ", & " + names[-1] if len(names) > 1 else names[0]
    return (f"{who} ({c['date-released'][:4]}). {c['title']} (Version {c['version']}) "
            f"[Computer software]. doi:{c['doi']}")

print(apa_like(cff))
```

## Built to outlive its author

Most research code dies when its author changes jobs. Code that survives has a few things in common:

* **A low bus factor is fought deliberately.** The **bus factor** is the number of people who would have
  to leave before nobody could maintain the code. Documentation of *how* to maintain it (how to run the
  tests, how to release, where the hard parts are) raises it as much as documentation of how to use it.
* **Community files** make contributing predictable: `CONTRIBUTING.md` (how to set up a development
  environment, run the tests, propose a change), a code of conduct, issue and pull-request templates,
  and a changelog (lesson 4). se-370's lesson on open source covers running such a project.
* **An honest status.** Say in the README whether the code is actively maintained, maintained for
  bug fixes only, or archived. An unmaintained package that says so is more useful than one that
  pretends.
* **Archiving.** Deposit releases in a long-term archive (a DOI-issuing repository and Software
  Heritage). Then the exact code behind a paper remains available even if the repository disappears.

The **FAIR principles** (Findable, Accessible, Interoperable, Reusable), formulated for data by Wilkinson
and colleagues in 2016 and adapted for research software as the FAIR4RS principles in 2022, summarise the
whole module:

| Principle | For software means | Where in this module |
|---|---|---|
| Findable | persistent identifiers, rich metadata, indexed in registries | DOIs, SWHIDs, `CITATION.cff`, `codemeta.json` |
| Accessible | retrievable by its identifier through open protocols, metadata kept even if the code is withdrawn | archives, PyPI, conda-forge |
| Interoperable | standard formats and interfaces, qualified references to other objects | packaging standards, documented data formats |
| Reusable | clear licence, provenance, documentation and tests | licences, provenance records, tests, docs |

Here is a checklist you can apply to any research code before a paper that uses it is submitted:

| | Check |
|---|---|
| ✓ | Installs with one command into a fresh environment; versions locked for the study (lessons 2, 4) |
| ✓ | Tests pass, including convergence and statistical tests, in CI (lesson 3) |
| ✓ | Every figure and table is produced by the workflow, with provenance records (lessons 1, 5) |
| ✓ | README with install, example, citation, licence; reference docs built from docstrings |
| ✓ | Licence chosen deliberately, with SPDX headers; dependencies' licences respected |
| ✓ | `CITATION.cff`; the release used in the paper is archived with a DOI and cited by version |

:::warning Common mistakes
1. **No licence.** "It's on a public repository" grants nothing; others cannot legally reuse it. Choose a
   licence on day one (after checking who owns the code).
2. **Writing your own licence, or adding clauses** ("free for academic use only"). Custom terms are
   unclear, usually incompatible with everything else, and make your code unusable by many. Use a
   standard licence by its SPDX identifier.
3. **Vendoring code without its licence.** Copying a permissively licensed file into your project
   obliges you to keep its notice; copying a GPL file changes what your distributed package must be.
4. **Citing the repository address, or no version.** Addresses rot and versions differ. Cite the
   version DOI of the version you used.
5. **Documentation that is only a reference.** A list of functions does not teach anyone where to start.
   Write a tutorial and a few how-to guides, and document the science: equations, units, conventions,
   limits.
6. **Examples that are never run.** Untested examples drift from the code. Make them doctests or
   generate them from tested scripts, and build the documentation in CI.
:::

:::quiz Quick check
- q: "You publish code in a public repository with no licence file. What may others legally do with it?"
  options: ["Anything, because it is public", "Use, modify and redistribute it, as under the MIT licence", "Read it, but not copy, modify or redistribute it without your permission", "Use it only for non-commercial research"]
  answer: C
  solution: |
    1. Copyright applies automatically, and the default is all rights reserved.
    2. A licence is the permission to copy, modify and redistribute; without one, others may look but not reuse: **C**.
    3. A and B confuse visibility with permission. D describes a custom licence that nobody granted.
- q: "Your MIT-licensed package uses a GPL-3.0-only library that users install separately. Which statements are true? Select all that apply."
  type: multi
  options: ["Your own source files can stay MIT-licensed", "Someone who distributes a product combining both must follow the GPL for the combination", "Running the combination privately in your own analysis triggers the GPL's source-sharing obligations", "You must relicense your package as GPL before anyone may install it"]
  answer: [A, B]
  solution: |
    1. A: MIT is compatible with the GPL, so your files can keep their licence.
    2. B: the GPL's conditions apply to a distributed combined work.
    3. C is false: copyleft obligations are triggered by distribution (and, for the AGPL, network use), not private use.
    4. D is false: users installing both themselves is not you distributing a combination.
    5. So **A and B**.
- q: "Under SPDX precedence, what does `MIT OR GPL-3.0-only AND BSD-3-Clause` mean?"
  options: ["`(MIT OR GPL-3.0-only) AND BSD-3-Clause`", "`MIT OR (GPL-3.0-only AND BSD-3-Clause)`", "All three licences apply at once", "It is not a valid expression"]
  answer: B
  solution: |
    1. In SPDX expressions `AND` binds more tightly than `OR` (and `WITH` more tightly than both).
    2. So the `AND` groups first: `MIT OR (GPL-3.0-only AND BSD-3-Clause)`: **B**.
    3. A needs explicit parentheses; C ignores the `OR`; D is wrong because the expression is valid.
- q: "A paper used version 0.5.0 of a package that has a concept DOI and a version DOI for each release. What should the reference cite?"
  options: ["The repository's address", "The concept DOI, which always points to the latest version", "The version DOI of 0.5.0", "The package's PyPI name only"]
  answer: C
  solution: |
    1. A citation should identify exactly what was used, persistently.
    2. The version DOI of 0.5.0 does both: **C**.
    3. A is not persistent; B resolves to whatever is newest, which may differ from what was used; D has neither a version nor a persistent identifier.
:::

## Exercises

:::exercise [easy] Audit a README
Write `readme_missing(text)` returning the sorted list of required sections that a Markdown README
lacks. The required sections are `"installation"`, `"usage"`, `"citation"` and `"licence"`. A section
counts as present if any heading (a line starting with one or more `#` and a space) contains, case
insensitively, one of its keywords: installation: `install`; usage: `usage`, `example`, `quick start`;
citation: `cite`, `citation`; licence: `licence`, `license`. Text that is not in a heading does not
count.

```python starter
def readme_missing(text):
    # your code here
    pass
```

```python tests
full = """# fitkit
Robust line-shape fitting.
## Installation
pip install fitkit
## Quick start
...
## How to cite
...
### License
BSD-3-Clause
"""
assert readme_missing(full) == []
partial = """# fitkit
To install, run pip install fitkit. Licensed under the MIT license.
## Usage
...
"""
assert readme_missing(partial) == ["citation", "installation", "licence"], readme_missing(partial)
assert readme_missing("") == ["citation", "installation", "licence", "usage"]
assert readme_missing("#Installation\n## Examples\n") == ["citation", "installation", "licence"], "a heading needs a space after #"
```

:::solution
```python
import re

def readme_missing(text):
    keywords = {"installation": ["install"], "usage": ["usage", "example", "quick start"],
                "citation": ["cite", "citation"], "licence": ["licence", "license"]}
    headings = [line.lower() for line in text.splitlines() if re.match(r"^#+ ", line)]
    return sorted(section for section, words in keywords.items()
                  if not any(w in h for h in headings for w in words))
```
Only headings count, because a reader scanning for "how do I cite this?" looks at the headings, and a
licence mentioned in passing in the first paragraph is easy to miss. A check like this in CI keeps
the essentials from disappearing when the README is rewritten.
:::
:::

:::exercise [easy] Author lists for BibTeX
Write `bibtex_authors(authors)` for a list of CFF author dictionaries. A person (with
`"family-names"` and `"given-names"`) becomes `Family, Given`; an entity (with `"name"`) becomes the name
wrapped in braces, `{The fitkit contributors}`, so BibTeX does not split it into first and last names.
Join the entries with `" and "`.

```python starter
def bibtex_authors(authors):
    # your code here
    pass
```

```python tests
authors = [{"family-names": "Researcher", "given-names": "Ada"},
           {"family-names": "van der Berg", "given-names": "Jan Willem"},
           {"name": "The fitkit contributors"}]
assert bibtex_authors(authors) == "Researcher, Ada and van der Berg, Jan Willem and {The fitkit contributors}", bibtex_authors(authors)
assert bibtex_authors([{"name": "CMS Collaboration"}]) == "{CMS Collaboration}"
assert bibtex_authors([{"family-names": "Coder", "given-names": "Bob"}]) == "Coder, Bob"
```

:::solution
```python
def bibtex_authors(authors):
    parts = []
    for a in authors:
        if "family-names" in a:
            parts.append(f"{a['family-names']}, {a['given-names']}")
        else:
            parts.append("{" + a["name"] + "}")
    return " and ".join(parts)
```
BibTeX separates authors with the word `and` and parses each name; the `Family, Given` form is the
unambiguous one, which matters for names with particles such as *van der Berg*. Braces protect an
organisation's name from being parsed as a person ("Collaboration, CMS").
:::
:::

:::exercise [medium] Validate a CITATION.cff
Write `validate_cff(data)` for a dictionary loaded from a `CITATION.cff`, returning the sorted list of
problems:

* `"missing:<key>"` for each of `cff-version`, `message`, `title`, `authors` that is absent;
* `"no-authors"` if `authors` is present but empty;
* `"author-<i>-unnamed"` (1-based `i`) for an author with neither `family-names` nor `name`;
* `"bad-date"` if `date-released` is present but is not a real date written `YYYY-MM-DD`;
* `"bad-doi"` if `doi` is present but does not match `10.` followed by 4 to 9 digits, a `/`, and at
  least one non-space character.

```python starter
import datetime
import re

def validate_cff(data):
    # your code here
    pass
```

```python tests
good = {"cff-version": "1.2.0", "message": "Please cite", "title": "fitkit",
        "authors": [{"family-names": "Researcher", "given-names": "Ada"}, {"name": "Team"}],
        "date-released": "2026-11-30", "doi": "10.5555/fitkit.0.5.0"}
assert validate_cff(good) == []
bad = {"title": "fitkit", "authors": [{"given-names": "Ada"}, {"name": "Team"}, {}],
       "date-released": "2026-02-30", "doi": "doi:10.5555/x"}
assert validate_cff(bad) == ["author-1-unnamed", "author-3-unnamed", "bad-date", "bad-doi",
                             "missing:cff-version", "missing:message"], validate_cff(bad)
assert validate_cff({"cff-version": "1.2.0", "message": "m", "title": "t", "authors": []}) == ["no-authors"]
assert "bad-date" in validate_cff(dict(good, **{"date-released": "20261130"})), "the format must be YYYY-MM-DD"
assert "bad-doi" in validate_cff(dict(good, doi="10.55/x")), "the registrant code needs 4 to 9 digits"
```

:::hint
Check the format of the date with a regular expression first, then let
`datetime.date.fromisoformat` reject impossible dates such as 30 February (it raises `ValueError`).
:::

:::solution
```python
import datetime
import re

def validate_cff(data):
    problems = []
    for key in ("cff-version", "message", "title", "authors"):
        if key not in data:
            problems.append(f"missing:{key}")
    authors = data.get("authors")
    if authors is not None:
        if not authors:
            problems.append("no-authors")
        for i, a in enumerate(authors, 1):
            if "family-names" not in a and "name" not in a:
                problems.append(f"author-{i}-unnamed")
    if "date-released" in data:
        d = str(data["date-released"])
        ok = re.fullmatch(r"\d{4}-\d{2}-\d{2}", d) is not None
        if ok:
            try:
                datetime.date.fromisoformat(d)
            except ValueError:
                ok = False
        if not ok:
            problems.append("bad-date")
    if "doi" in data and not re.fullmatch(r"10\.\d{4,9}/\S+", str(data["doi"])):
        problems.append("bad-doi")
    return sorted(problems)
```
The regular expression enforces the written form and `fromisoformat` the calendar; neither alone is
enough, since `fromisoformat` in recent Pythons also accepts compact forms such as `20261130`. A DOI is
written without any `doi:` prefix or resolver address in a CFF file, because tools add those
themselves. The official `cffconvert --validate` checks the full schema; small checks like these in
CI catch the common slips before a release goes out with a broken citation.
:::
:::

:::exercise [medium] A BibTeX entry from CFF metadata
Write `bibtex_from_cff(cff)` that returns a BibTeX `@software` entry as a string, exactly in this
form (fields `version` and `doi` only when present; `year` from the first four characters of
`date-released`):

```text
@software{researcher2026,
  author = {Researcher, Ada and Coder, Bob},
  title = {fitkit: robust fitting},
  version = {0.5.0},
  year = {2026},
  doi = {10.5555/fitkit.0.5.0},
}
```

The key is the first author's family name (or, for an entity, the first word of its name), lower-cased
with everything but letters removed, followed by the year. Format authors as in the previous exercise.

```python starter
import re

def bibtex_from_cff(cff):
    # your code here
    pass
```

```python tests
cff = {"title": "fitkit: robust fitting", "version": "0.5.0", "date-released": "2026-11-30",
       "doi": "10.5555/fitkit.0.5.0",
       "authors": [{"family-names": "Researcher", "given-names": "Ada"},
                   {"family-names": "Coder", "given-names": "Bob"}]}
expected = """@software{researcher2026,
  author = {Researcher, Ada and Coder, Bob},
  title = {fitkit: robust fitting},
  version = {0.5.0},
  year = {2026},
  doi = {10.5555/fitkit.0.5.0},
}"""
assert bibtex_from_cff(cff) == expected, bibtex_from_cff(cff)
cff2 = {"title": "qslab", "date-released": "2025-03-01",
        "authors": [{"family-names": "O'Neil-Smith", "given-names": "Kay"}, {"name": "The qslab team"}]}
assert bibtex_from_cff(cff2) == """@software{oneilsmith2025,
  author = {O'Neil-Smith, Kay and {The qslab team}},
  title = {qslab},
  year = {2025},
}""", bibtex_from_cff(cff2)
assert bibtex_from_cff({"title": "x", "date-released": "2024-01-01",
                        "authors": [{"name": "CMS Collaboration"}]}).startswith("@software{cms2024,")
```

:::solution
```python
import re

def bibtex_from_cff(cff):
    def fmt(a):
        if "family-names" in a:
            return f"{a['family-names']}, {a['given-names']}"
        return "{" + a["name"] + "}"

    first = cff["authors"][0]
    stem = first["family-names"] if "family-names" in first else first["name"].split()[0]
    year = cff["date-released"][:4]
    key = re.sub(r"[^a-z]", "", stem.lower()) + year
    lines = [f"@software{{{key},",
             f"  author = {{{' and '.join(fmt(a) for a in cff['authors'])}}},",
             f"  title = {{{cff['title']}}},"]
    if "version" in cff:
        lines.append(f"  version = {{{cff['version']}}},")
    lines.append(f"  year = {{{year}}},")
    if "doi" in cff:
        lines.append(f"  doi = {{{cff['doi']}}},")
    lines.append("}")
    return "\n".join(lines)
```
In an f-string, `{{` and `}}` produce literal braces, which is why the template looks busy. The
`@software` entry type is understood by biblatex and recent BibTeX styles; for older styles, tools fall
back to `@misc`. Including the version and DOI is the whole point: they make the citation identify
the exact code, as the Software Citation Principles ask.
:::
:::

:::exercise [hard] Evaluate an SPDX expression
Write `spdx_allows(expr, allowed)`. `expr` is an SPDX licence expression made of licence identifiers
(letters, digits, `.`, `-`, `+`), the operators `AND`, `OR`, `WITH`, and parentheses. `allowed` is a set
of identifiers your project accepts. Return `True` if the expression can be satisfied using only
allowed licences: an identifier is satisfied if it is in `allowed`; `X WITH exception` is satisfied if
`X` is (an exception only adds permissions); `A AND B` needs both; `A OR B` needs either. Precedence:
`WITH` binds tightest, then `AND`, then `OR`; parentheses group. Raise `ValueError` for malformed
expressions.

```python starter
import re

def spdx_allows(expr, allowed):
    # your code here
    pass
```

```python tests
A = {"MIT", "BSD-3-Clause", "Apache-2.0"}
assert spdx_allows("MIT", A) and not spdx_allows("GPL-3.0-only", A)
assert spdx_allows("MIT OR Apache-2.0", {"Apache-2.0"})
assert not spdx_allows("GPL-2.0-or-later AND MIT", {"MIT"})
assert spdx_allows("MIT OR GPL-3.0-only AND BSD-3-Clause", {"MIT"}), "AND binds tighter: MIT OR (GPL AND BSD)"
assert not spdx_allows("MIT OR GPL-3.0-only AND BSD-3-Clause", {"BSD-3-Clause"})
assert spdx_allows("(MIT OR GPL-3.0-only) AND BSD-3-Clause", {"MIT", "BSD-3-Clause"})
assert not spdx_allows("(MIT OR GPL-3.0-only) AND BSD-3-Clause", {"MIT"})
assert spdx_allows("GPL-2.0-or-later WITH Classpath-exception-2.0", {"GPL-2.0-or-later"})
assert spdx_allows("((Apache-2.0))", A)
for bad in ["MIT OR", "(MIT", "MIT Apache-2.0", "AND MIT", "MIT WITH", "MIT)", ""]:
    try:
        spdx_allows(bad, A)
        assert False, f"{bad!r} should raise ValueError"
    except ValueError:
        pass
```

:::hint
Tokenise with `re.findall(r"\(|\)|[A-Za-z0-9.+-]+", expr)` (and check that the tokens rebuild the
expression apart from spaces). Then write a recursive-descent parser with one function per precedence
level: `parse_or` calls `parse_and`, which calls `parse_with`, which reads an identifier or a
parenthesised `parse_or`. Each function returns a boolean and advances a position index.
:::

:::solution
```python
import re

def spdx_allows(expr, allowed):
    tokens = re.findall(r"\(|\)|[A-Za-z0-9.+-]+", expr)
    if "".join(tokens) != re.sub(r"\s+", "", expr) or not tokens:
        raise ValueError("unexpected characters or empty expression")
    pos = 0
    OPS = {"AND", "OR", "WITH"}

    def peek():
        return tokens[pos] if pos < len(tokens) else None

    def take():
        nonlocal pos
        if pos >= len(tokens):
            raise ValueError("unexpected end of expression")
        pos += 1
        return tokens[pos - 1]

    def parse_or():
        value = parse_and()
        while peek() == "OR":
            take()
            right = parse_and()
            value = value or right
        return value

    def parse_and():
        value = parse_with()
        while peek() == "AND":
            take()
            right = parse_with()
            value = value and right
        return value

    def parse_with():
        tok = take()
        if tok == "(":
            value = parse_or()
            if take() != ")":
                raise ValueError("expected )")
        elif tok in OPS or tok == ")":
            raise ValueError(f"expected a licence, got {tok}")
        else:
            value = tok in allowed
        if peek() == "WITH":
            take()
            exc = take()
            if exc in OPS or exc in "()":
                raise ValueError("WITH needs an exception identifier")
        return value

    result = parse_or()
    if pos != len(tokens):
        raise ValueError(f"unexpected token {tokens[pos]}")
    return result
```
One function per precedence level is the standard recursive-descent pattern (pl-290): the lowest
precedence operator (`OR`) is parsed at the top, so the tighter `AND` groups are complete before an
`OR` combines them. Evaluating both sides of every operator, rather than short-circuiting, makes sure
the whole expression is parsed and syntax errors are always reported. The same evaluator answers a
practical question for every dependency in a lock file: "is each of these licences acceptable for our
project?", which is how licence-compliance tools screen dependencies.
:::
:::

:::exercise [hard] Intrinsic identifiers
Software Heritage identifies a file by its Git blob hash and a directory by its Git tree hash. Write:

* `blob_id(data)`: the SHA-1 hex digest of `b"blob " + str(len(data)).encode() + b"\0" + data`;
* `tree_id(tree)`: for a dictionary mapping names to `bytes` (files) or nested dictionaries
  (directories), build one entry per item, `b"100644 " + name + b"\0" + raw_blob_id` for a file and
  `b"40000 " + name + b"\0" + raw_tree_id` for a directory (raw = the 20 bytes, not hex), sort the entries
  by name **as bytes**, with a directory's name compared as if it ended in `/`, concatenate them into a
  body, and return the SHA-1 hex of `b"tree " + str(len(body)).encode() + b"\0" + body`;
* `swhid(obj)`: `"swh:1:cnt:" + blob_id(obj)` for bytes and `"swh:1:dir:" + tree_id(obj)` for a dictionary.

```python starter
import hashlib

def blob_id(data):
    # your code here
    pass

def tree_id(tree):
    # your code here
    pass

def swhid(obj):
    # your code here
    pass
```

```python tests
assert blob_id(b"") == "e69de29bb2d1d6434b8b29ae775ad8c2e48c5391", "Git's well-known empty blob"
assert blob_id(b"hello\n") == "ce013625030ba8dba906f756967f9e9ca394464a"
assert tree_id({}) == "4b825dc642cb6eb9a060e54bf8d69288fbee4904", "Git's well-known empty tree"
t1 = {"a.txt": b"x", "a": {"b": b"y"}}
t2 = {"a": {"b": b"y"}, "a.txt": b"x"}
assert tree_id(t1) == tree_id(t2), "insertion order must not matter"
assert tree_id(t1) == "da78765a8edadff62f42b345420473d0d1a85f63", tree_id(t1)
assert tree_id({"a": {"b": b"z"}, "a.txt": b"x"}) != tree_id(t1), "a change deep inside changes the root"
assert swhid(b"hello\n") == "swh:1:cnt:ce013625030ba8dba906f756967f9e9ca394464a"
assert swhid({}) == "swh:1:dir:4b825dc642cb6eb9a060e54bf8d69288fbee4904"
```

:::hint
Build a list of `(sort_key, entry_bytes)` pairs, where `sort_key` is `name.encode()` for a file and
`name.encode() + b"/"` for a directory, sort it, and join the entries. Directories recurse into
`tree_id`; `bytes.fromhex` turns a hex digest into the raw 20 bytes.
:::

:::solution
```python
import hashlib

def blob_id(data):
    return hashlib.sha1(b"blob " + str(len(data)).encode() + b"\0" + data).hexdigest()

def tree_id(tree):
    entries = []
    for name, value in tree.items():
        n = name.encode()
        if isinstance(value, dict):
            entries.append((n + b"/", b"40000 " + n + b"\0" + bytes.fromhex(tree_id(value))))
        else:
            entries.append((n, b"100644 " + n + b"\0" + bytes.fromhex(blob_id(value))))
    body = b"".join(entry for _, entry in sorted(entries))
    return hashlib.sha1(b"tree " + str(len(body)).encode() + b"\0" + body).hexdigest()

def swhid(obj):
    return "swh:1:cnt:" + blob_id(obj) if isinstance(obj, bytes) else "swh:1:dir:" + tree_id(obj)
```
This is exactly how Git names its objects, which is why Software Heritage can use Git hashes as
identifiers. Because a tree's hash contains its children's hashes, it is a Merkle tree (lesson 5):
identical directories have identical identifiers wherever they are found, and any change, however
deep, changes the root. The odd sorting rule (`a.txt` before the directory `a`, because `.` sorts before
`/`) is part of Git's format; get it wrong and every identifier differs. Such an identifier in a paper
lets anyone verify that the code they downloaded is byte for byte the code that was used.
:::
:::

:::summary
- Research software needs four kinds of documentation (**tutorials, how-to guides, reference,
  explanation**) plus the science: equations, units, conventions, limits and verification.
- Keep reference documentation in **numpydoc** docstrings, test examples as **doctests**, generate docs
  with Sphinx or MkDocs, and check in CI that docs and signatures agree.
- Without a **licence**, nobody may reuse your code. **Permissive** licences (MIT, BSD-3-Clause,
  Apache-2.0) allow almost anything with attribution; **copyleft** licences (GPL, LGPL, MPL, AGPL)
  require distributed derivatives to stay open. Obligations follow **distribution**; check who owns the
  code; name licences by **SPDX** identifiers and expressions (`WITH` > `AND` > `OR`).
- Make software citable with **`CITATION.cff`**, archived releases with **version DOIs**, and intrinsic
  **SWHIDs**; cite the software you use with its version, and credit software work with CRediT roles.
- Code outlives its author through maintainer documentation, community files, honest status and
  archiving: the **FAIR** principles for research software tie this whole module together.
:::
