# Cocktailmaster

Public cocktail recommender. FastAPI backend, plain JavaScript frontend with no build step, no accounts, no database.
Live at https://cocktailmaster.onrender.com. Never run tests or load against the live site.

## Run
`python -X utf8 -m uvicorn app:app --port 8000` (also in .claude/launch.json)

## Tests: run only the file that matches the change
| Changed | Run |
| --- | --- |
| planner.js, shopping.py, popularity.py | `python -m pytest -q test_planner.py` |
| security.py, limits or headers in app.py, AI errors | `python -m pytest -q test_security.py test_substitutions.py` |
| substitutions.py, substitutions.json, swaps.js, AI prompts in logic.py | `python -m pytest -q test_substitutions.py` |
| flavor_engine.py, catalog.py, build_catalog.py, any recipe data | `python -m pytest -q test_flavors.py test_planner.py` |

test_matching_algorithm.py and test_backend_exhaustive.py take minutes and cover only the old search in logic.py, which the site no longer uses.
script.js, swaps.js, index.html and style.css have almost no tests: check them in the browser at phone and desktop width.
A new test_*.py file must also be added to the matrix in .github/workflows/checks.yml.

## Catalog
cocktails.json is generated. Never edit it by hand. Fix a recipe in catalog_fixes.json, add drinks in the source files
listed at the top of build_catalog.py, then run `python build_catalog.py`. Every picture needs a free license and a full credit.

## Conventions
- Code comments are in Hebrew, short, and explain why. Everything a visitor sees is in English.
- Open files with encoding="utf-8". The Windows default here is cp1255.
- requirements.txt is pinned to what runs live. Tests and data tools go in requirements-dev.txt.
- Keys live only in .env and on Render. The repo is public.
