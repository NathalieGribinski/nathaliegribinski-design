# nathaliegribinski.design

The portfolio website of Nathalie Gribinski, graphic designer and illustrator in Chicago.

## How it works

- **The words** are in two files: `content/site.json` (home page, about, services, testimonials) and `content/projects.json` (every project).
- **The look** (colors, fonts, spacing) is in `static/style.css`. The main colors are at the top.
- **The images** are in `images/`. They were copied from the old Squarespace site automatically.
- `build.py` turns those files into the web pages.

Every time a change is saved to the `main` branch, GitHub rebuilds the site and publishes it (see the **Actions** tab). It takes about a minute.

## Making changes

The easiest way: ask Claude, for example "add a new branding project called X with these images" or "change the home page headline". Claude edits the files and you approve the change on GitHub.

To check the site on your own computer: run `python3 build.py`, then open `dist/index.html`.

Live site: https://nathaliegribinski.github.io/nathaliegribinski-design/ (until the domain is connected)
