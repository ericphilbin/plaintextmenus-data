# Contributing a menu

Thanks for helping. A menu takes about 15 minutes to transcribe.

## Add a new menu

1. **Check it isn't already here.** Browse `menus/<country>/<state>/<city>/`.
2. **Copy the template.** Copy `TEMPLATE.menu.txt` to
   `menus/<country>/<state>/<city>/<restaurant-name>.menu`:
   - all lowercase, hyphens instead of spaces, no punctuation
   - country: 2-letter code (`us`, `ca`, `mx`); state or region: its usual abbreviation (`ca`, `ny`, `on`)
   - example: Luigi's Trattoria in Folsom, California → `menus/us/ca/folsom/luigis-trattoria.menu`
3. **Transcribe the menu.** The [MenuMarkup cheat sheet](https://github.com/menumarkup/menumarkup#cheat-sheet) covers everything. Keep the restaurant's section order and wording.
4. **Check it.** Run `python3 tools/validate.py`, or just open the pull request and the same check runs automatically.
5. **Open a pull request** and tick the boxes in the description.

You can do all of this in the browser: on GitHub, open the city folder, choose **Add file → Create new file**, type the file name, paste your menu, and choose **Propose changes**. If the city folder doesn't exist yet, type the whole path (`us/ca/folsom/luigis-trattoria.menu`) while inside `menus/` and GitHub creates the folders.

## Update a menu

Edit the file, change `@updated` to today's date, and open a pull request. If you can't make the change yourself, open an issue with **Report an outdated or wrong menu**.

If a restaurant has closed, open an issue rather than deleting the file, so a maintainer can confirm it.

## Rules

- **Copy, don't add.** Only include what the restaurant publishes. Don't add dietary tags (`[v]`, `[gf]`) the menu doesn't state, and don't add opinions.
- **Mark uncertainty** with a comment: `// price hard to read in photo`.
- **Text only.** Don't add photos, logos or artwork.
- **Real menus only.** No fictional or test restaurants.

## Contributor terms

By submitting a contribution to this repository, you agree that:

1. your contribution is licensed under the Open Database License 1.0 as part of the PlainTextMenus database, and any rights in its individual contents under the Database Contents License 1.0; and
2. you have the right to submit it, and it consists of factual menu information as published by the restaurant, transcribed by you.

## For maintainers

Before merging, check that the validation passed, the location path is right, and the menu looks like a faithful copy. A quick look at the restaurant's own website is often enough to confirm prices.
