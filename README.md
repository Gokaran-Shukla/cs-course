# Computer Science: From First Program to Research

A free, complete computer science course, from your first program to research level, as a
website and an installable app (PWA) that works offline.

**Course website: https://gokaran-shukla.github.io/cs-course/**

- 6 levels, 17 tracks, 81 modules, about 480 lessons (being written in stages)
- Runnable Python, JavaScript and SQL in every lesson, right in the browser
- Graded exercises with automatic tests and full solutions
- A quiz bank of 100+ questions per module, basic to advanced, single and multiple answer, with step-by-step solutions
- "Build your own project" pages after every level and module, with leads and frontier directions
- Progress tracking on your own device, light and dark themes, search

## Build the site

```sh
pip install -r requirements.txt
python build.py            # writes the site to ./site
python build.py --check    # validate content without writing
python -m http.server -d site 8000   # then open http://localhost:8000
```

Check that every runnable example and exercise solution works:

```sh
python tools/verify.py                 # all lessons
python tools/verify.py content/lessons/prog-110
```

## Layout

| Path | What |
|---|---|
| `content/curriculum.yaml` | Levels, tracks, modules and lesson titles |
| `content/lessons/<module>/NN-slug.md` | Lessons |
| `content/quizzes/<module>.yaml` | Quiz banks |
| `content/projects/` | Project pages per level and per module |
| `assets/` | CSS, JavaScript, icons, vendored KaTeX and sql.js |
| `build.py` | Static site generator |
| `AUTHORING.md` | How to write lessons and quizzes |

## Publishing

The workflow in `.github/workflows/pages.yml` builds the site and deploys it to GitHub Pages
on every push to `main` (Pages must be enabled with source "GitHub Actions").

Third-party libraries: KaTeX and sql.js (MIT licences in `assets/vendor/`); Pyodide is loaded
from its CDN.

## Author

**Gokaran Shukla** — computational condensed matter physicist

[GitHub](https://github.com/Gokaran-Shukla) · [Website](https://gokaran-shukla.github.io) · [Google Scholar](https://scholar.google.com/citations?user=ChR9ktYAAAAJ) · [ORCID](https://orcid.org/0000-0001-9332-3332)
