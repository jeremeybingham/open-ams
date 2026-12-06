# Theming the portal and the website

How an association gives the member portal and the public website its own look (D-0077, D-0187). There are two
ways, and most associations need only the first:

1. **The theme setting** in the staff shell: a logo, a favicon, colours and fonts. No files to edit, nothing to build.
2. **Template overrides**: the association's own copy of a template, for changes the setting cannot make.

The portal keeps its theme with the website off: the theme is served from `/theme/`, not from the website.

The staff shell is not themed by either: it has its own navy and slate colours, with the association's name
(`OPEN_AMS_SITE_NAME`) in its sidebar. Its colours are all in `open_ams/branding/static/branding/staff-colours.css`.

## The theme setting

Staff with the executive role open **Settings → Theme** in the staff shell.

- **Logo:** an image shown in the header of the portal and the website, beside the association's name
  (`OPEN_AMS_SITE_NAME`). Turn off "show the name beside the logo" when the logo holds the name; screen readers
  still read the name. The logo sits on the brand colour, so it should read well there.
- **Favicon:** a square image, cut to 64 by 64 pixels, for browser tabs.
- **Colours:** brand (header, buttons, links), text on the brand colour, text, quieter text, portal background,
  panel and website background, borders, focus outline, error and success colours.
- **Fonts:** for text and for headings, either a stack of fonts already on people's devices (system sans-serif,
  humanist, geometric, transitional serif, old style serif) or an uploaded WOFF2 or WOFF file (up to 2 MB). Make
  sure the font's licence allows use on a website. Fonts never come from an outside font service.

### Contrast is checked on save

Every place one theme colour sits on another is checked against WCAG 2.2 AA when the theme is saved: text pairs need
at least 4.5:1, the focus outline 3:1. A failing pair is refused, with the ratio and where the pair is used, on the
colour that sits in front:

| Colour in front | Behind it | Needs |
|---|---|---|
| Text on the brand colour | brand colour, error colour (buttons that remove something) | 4.5:1 |
| Text colour, quieter text colour | portal background, panel and website background | 4.5:1 |
| Brand colour (links) | portal background, panel and website background | 4.5:1 |
| Error colour, success colour | portal background, panel and website background | 4.5:1 |
| Focus outline colour | portal background, panel and website background | 3:1 |

The border colour is not checked: it marks lines between rows, not the edges of form fields (those use the quieter
text colour).

### How it works

The theme is a stylesheet of CSS custom properties written from the setting, at `/theme/theme.css`. It is linked
after the portal's (`portal/portal.css`) and the website's (`website/website.css`) own stylesheets and overrides
their defaults (`--portal-*` and `--site-*`). Its address carries the theme's version, so browsers keep it for a
year and fetch it again only after a change. Uploaded fonts are served from the install at `/theme/fonts/body` and
`/theme/fonts/heading`, so the Content Security Policy stays as it is (D-0143) whatever the file storage.

## Template overrides

Put the association's own templates in a directory and point `OPEN_AMS_TEMPLATES_DIR` at it. A file there with the
same name as one of ours (for example `portal/includes/brand.html`) is used instead of ours; everything else comes
from the app as before. Start from a copy of our template (in `src/open_ams/<app>/templates/`) and change what you
need.

With the Compose install (`deploy/compose/`), keep the directory next to `compose.yaml`, mount it into the web and
worker services with a `compose.override.yaml`, and add the variable to `.env`:

```yaml
# compose.override.yaml
services:
  web:
    volumes:
      - ./templates:/data/templates:ro
  worker:
    volumes:
      - ./templates:/data/templates:ro
```

```sh
# .env
OPEN_AMS_TEMPLATES_DIR=/data/templates
```

Then run `docker compose up -d --wait`. After every upgrade, read the release notes for changes to the templates
you override.

Two rules still hold for your templates: no inline scripts or styles (`<script>` with code, `style="..."`); the
Content Security Policy blocks them (D-0143); put them in files your templates link. And keep the pages accessible
(WCAG 2.2 AA): headings in order, a label on every field, the skip link and `<main id="main">` kept.

## Templates safe to override

These templates keep their names, blocks and context across releases; a change to any of them is listed in the
release notes. Other templates may change in any release: override them at your own risk.

| Template | What it is | Context and blocks |
|---|---|---|
| `portal/includes/brand.html` | The logo and name in the portal and website header | `theme` (the setting), `site_name`, `href` (the website's home, empty in the portal) |
| `portal/includes/theme_head.html` | The favicon (the theme's, else our mark) and the theme's stylesheet link | `theme`; keep the stylesheet link |
| `portal/base.html` | The layout of every portal page and the login pages | blocks `head_title`, `extra_head`, `content`, `extra_body`; `request`, `messages` |
| `portal/home.html` | The portal home page | `person`, `pages` (the portal's other pages: `label`, `description`, `url_name`) |
| `website/base.html` | The layout of every website page | blocks `head_title`, `page_meta` (description, canonical address and sharing tags; replace to change them), `extra_head`, `content`, `extra_body`; `page`, `request`; keep `{% wagtailuserbar %}` before `</body>` (D-0194) |
| `website/search.html` | The search page | `query`, `results` (one page of results, a Django `Page`, or `None` without a query) |
| `website/home_page.html` | The website home page | `page` |
| `website/content_page.html` | A content page | `page` |
| `website/section_page.html` | A section (landing) page | `page`, `children` (its live pages) |
| `website/news_index_page.html` | The news list | `page`, `posts` (one page of posts, a Django `Page`) |
| `website/news_post.html` | A news post | `page` |
| `website/form_page.html` | A form page (#131) | `page`, `form`, `limited` (over the rate limit); keep the `honeypot` field (hidden by the `form-trap` class) and the `shown_at_name`/`shown_at` hidden field, or every post is taken for spam |
| `website/form_page_landing.html` | After a form is sent | `page` (its `thank_you_text`) |
| `website/directory_page.html` | The member directory page (#133) | `page`, `directory_public` (false: no public fields, nothing listed), `columns`, `rows`, `results_page` (a Django `Page`), `q`, `type`, `types`, `searches`, `query`, `searched`; keep `{% include "directory/includes/listing.html" %}` for the search form and table |
| `website/includes/body.html` | A page's body of blocks | `page` |
| `website/blocks/rich_text.html` | The rich text block | `value` |
| `website/blocks/image.html` | The image block | `value` (`image`, `alt`, `caption`) |
| `website/blocks/call_to_action.html` | The call to action block | `value` (`heading`, `text`, `link`) |
| `website/blocks/people.html` | The people block | `value` (`heading`), `people` (each `name`, `position`) |
| `website/blocks/report.html` | The published report block | `value` (`heading`), `table` (`headers`, `rows`, `more`), `when` |
| `website/blocks/video.html` | The video block | `value` (`title`, `caption`), `player` (the checked player address) |

Letters and certificates (D-0169) and email messages (D-0062) have their own templates, edited by staff in the staff
shell; they are not themed here.
