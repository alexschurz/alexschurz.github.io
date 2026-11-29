# alexschurz.github.io

Personal academic website of Alexander Schurz, built with Quarto, in English (`en/`, default) and German (`de/`).
Published with GitHub Pages at <https://alexschurz.github.io>.

## Structure

| Path | Content |
|---|---|
| `en/`, `de/` | One Quarto project per language: About, CV, Publications, Work in progress, Talks |
| `shared/` | Design (`light.scss`, `dark.scss`, `rules.scss`), logo «APS» (`logo.svg`, also favicon), language switch (`site.html`), photo (600 px, from the ZHAW portrait), CV PDFs. Copied to `en/assets` and `de/assets` at build |
| `data/pubmed.json` | Publication list from PubMed (generated, do not edit) |
| `data/manual.json` | Publications PubMed does not list: accepted articles, thesis, reports |
| `data/profile.json` | Contact buttons (without e-mail addresses: these come from the repository secret `EMAIL_WORK` (only the ZHAW address is shown); for a local preview from `data/profile.local.json`, not in git). Buttons: (ZHAW and personal e-mail, ORCID, LinkedIn, GitHub, ZHAW, Google Scholar). Empty value hides the button |
| `tools/` | `pubmed_update.py`, `build.py`, `cv_web.py` |

## Common tasks

```bash
python3 tools/pubmed_update.py   # refresh publications (also runs every Monday in GitHub Actions)
python3 tools/build.py           # build both languages into _site/
python3 tools/cv_web.py          # CV PDFs from sczx-personal/CV, without phone number
```

- **New publication** appears automatically once PubMed lists it. Accepted articles go into `data/manual.json` (`peer_reviewed`, with a `match` phrase from the title). The entry disappears once PubMed has the article.
- **Namesake in PubMed:** add the PMID to `EXCLUDE_PMIDS` in `tools/pubmed_update.py`.
- **CV changes:** edit the CV in sczx-personal, run `tools/cv_web.py`, commit the PDFs in `shared/`. The script stops if a phone number, postal address or birth date is found.
- **Text changes:** edit `en/*.qmd` and `de/*.qmd` together.
- **Accepted or submitted articles** have a card under Work in progress (`cards/en|de/<name>.html`, listed in `data/manual.json` → `wip_until_pubmed`). The card disappears automatically at the next build once PubMed lists an article whose title contains `match`.

## Publishing

Every push to `main` and every Monday the workflow `.github/workflows/publish.yml` refreshes PubMed, builds both languages and deploys to GitHub Pages.
Settings → Pages → Source: «GitHub Actions».

No personal data beyond professional contact details: no phone number, no postal address, no birth date.
Fonts are system fonts; the site loads nothing from Google.

## Logos and icons

- `shared/logo.svg` (also favicon): monogram «AS»: A from Playfair Display Italic, S from Great Vibes (both SIL Open Font License), converted to paths.
- `shared/logos/`: logos of employers and universities, from their official websites. No EQK logo: the federal administration logo may not be used by private persons.
- `shared/apps/`: software icons from Devicon (MIT) and Simple Icons (CC0); Microsoft Office via Bootstrap Icons.
