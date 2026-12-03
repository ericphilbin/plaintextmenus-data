# PlainTextMenus data

The restaurant menus behind **PlainTextMenus**, one plain-text file per restaurant, written in [MenuMarkup](https://github.com/menumarkup/menumarkup).

Anyone can add or fix a menu. Anyone can reuse the data under the [ODbL](LICENSE.md).

## Layout

```
menus/
  <country>/<state-or-region>/<city>/<restaurant-name>.menu

menus/us/ca/folsom/luigis-trattoria.menu
menus/us/ca/sacramento/el-camion-dorado.menu
```

All path segments are lowercase with hyphens. The path decides the restaurant's page address on the website.

## Contribute

- **Add or update a menu:** see [CONTRIBUTING.md](CONTRIBUTING.md). Start from [`TEMPLATE.menu.txt`](TEMPLATE.menu.txt).
- **Don't have time to transcribe?** [Request a menu](../../issues/new?template=request-menu.yml) or [report an outdated one](../../issues/new?template=outdated-menu.yml).

Every pull request is checked automatically by `tools/validate.py`. To check locally (Python 3.8+, no installs):

```sh
python3 tools/validate.py
```

## Use the data

Clone the repository, or download it as a ZIP. Each file is plain text you can read directly, or parse with any MenuMarkup parser. The reference parser is in `tools/menumarkup.py`:

```sh
python3 tools/menumarkup.py menus/us/ca/folsom/some-restaurant.menu   # prints JSON
```

Credit "© PlainTextMenus contributors, ODbL" and share improved versions of the database under the same license. Details in [LICENSE.md](LICENSE.md).

## Connecting the website

The website repository (`plaintextmenus`) builds from this repo. To have it rebuild as soon as a change is merged here, rather than waiting for its scheduled build:

1. Create a fine-grained personal access token with **Actions: read and write** on the `plaintextmenus` repository only.
2. Here, in **Settings → Secrets and variables → Actions**:
   - add the secret `SITE_DISPATCH_TOKEN` with that token;
   - add the variable `SITE_REPO` with the website repo, e.g. `yourname/plaintextmenus`.
