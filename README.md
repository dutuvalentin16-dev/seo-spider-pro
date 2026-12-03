# Independent SEO Spider — v0.1

An independent local desktop technical SEO crawler. No subscription, API keys, paid API, remote backend or connection to another project is required. Internet access is needed to crawl a remote website. Python 3.11+ with Tk is required. This is a working starter, not a feature-complete alternative to commercial crawlers.

## Run

Windows (install Python from python.org with Tcl/Tk enabled):

```powershell
py app.py
```

macOS / Linux:

```sh
python3 app.py
```

On Linux, if Tk is missing, install the distribution's `python3-tk` package. On macOS use a Python installation with Tk. No pip dependencies.

Enter an absolute HTTP(S) URL (including the correct hostname and scheme), confirm you have authorization, and press Start. Filter findings from the right sidebar. Inspect a URL using the lower pane. File menu: save and reopen a JSON crawl; export the currently filtered table as CSV. Use Pause/Resume/Stop during crawling. The progress bar shows the count relative to the selected cap, not an estimate of total website size.

## Implemented

- 2,000 unique URL records maximum per crawl; configurable downwards; no limit on repeated crawls. Blocked, failed and redirect URLs count toward the cap. No licensing/activation code yet.
- Same-origin HTML link discovery, robots.txt checks, request delay, request timeout, response size cap, 429/503 stop, no automatic redirect following; observed redirect destinations within the same origin are queued.
- 11 views: Internal, Response Codes, Page Titles, Meta Description, H1, H2, Canonicals, Directives, Images, Content, External.
- 24 audit rule types, clickable issue counts, remediation guidance, URL/metadata search, HTTP class filter, sorting, URL details and observed inlinks/outlinks.
- Local JSON save/open and spreadsheet-safe CSV export. No telemetry.

## Boundaries

- Single worker with 0.5-second default request spacing. Pause/stop take effect between requests; the ongoing request has a timeout. No JS rendering, sitemap crawling, image HTTP checks, reciprocal hreflang, schema validation, crawl comparison, auth, Lighthouse, or large-site database yet. External links are discovered but not fetched. Only followed internal anchors are recorded; nofollow edges are omitted. robots.txt parsing is basic and robots redirects are conservatively blocked. The program can access local/private hosts: use only trusted URLs on authorized networks; never expose it as a public URL fetching service.
- Indexability is a heuristic candidate classification, not a search engine index check. Title/description/word thresholds are review opportunities, not ranking requirements. Broken links, duplicate titles and redirect cycles reflect observed coverage only. No claims of traffic gains.
- Desktop source distribution only; no signed installer. The GUI has been smoke-tested under virtual Linux display, not on Windows/macOS. Real-site crawl not tested here; tests use an authorized localhost fixture.
- Keep client reports private; do not upload them to GitHub. Save files outside the repository or under the ignored reports directory.

## Tests

```sh
python -m unittest -v
```

Includes normalization, controlled HTTP crawl with missing alt, duplicate titles, HTTP errors, robots blocking, broken links and redirect loop; URL cap. 

## Roadmap (proposed, not implemented)

- V0.2: sitemap index ingestion, durable SQLite crawl state, complete edge records, bulk exports, adjustable crawl scope and rules.
- V0.3: optional local Chromium rendering and raw/rendered comparison, image resource checks, schema and hreflang validation, visual graphs, crawl comparison.
- V1: signed desktop packages, stronger security and performance validation, offline signed licenses, 100,000+ URL target subject to benchmarks, scheduling and advanced extraction. Free tier 2,000 URLs; paid license without metered crawling or paid APIs. Pricing and product name are provisional.
