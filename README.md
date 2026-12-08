# [Warning Replay](https://coolcode.ca/warningreplay/)

Play Environment Canada bulletins in the order they were issued. Follow a place as the wording, warning area or status changes.

<!-- coolcode:guide -->
Play a sequence or step one bulletin at a time. Read what changed for one area and check the source message. Use WeatherCAN or the official alerts page for current warnings.
<!-- /coolcode:guide -->

By Jeffrey Dyer. Free access without an account. The public interface reads saved files. Searches stay in the browser. Shared URLs can contain the selection.

## Expand or customize

Contains modified information supplied by Environment and Climate Change Canada under the [ECCC data licence](https://eccc-msc.github.io/open-data/licence/readme_en/). Independent historical display only. Always use [official alerts](https://weather.gc.ca/) for safety. Basemap from Natural Earth, public domain, 1:50m. Regenerate map.json with pyshp installed and scripts/basemap.py.

The collector reads dated MSC Datamart CAP directories for the present and previous UTC day and intervening missed days within the rolling archive. Failed days are retried. The archive starts November 9, 2026. We backfilled the available rolling directories on December 8. The archive search opens seven-day windows by place, hazard, office or date. Counts on its links describe the office and hazard on the end date. The map labels the selected warning area, not a surveyed town position. Each office/day gzip JSON stores unique actual public messages, the original URL and SHA-256, both available languages, original CAP references and deduplicated simplified polygons. Download the files named in status.json and decompress with gzip. Historical coverage is partial. Older XML links expire. Collection is hourly, with every available issue between checks retained. No live push or public alerting service.

The map uses a local longitude scale at the middle latitude. The browser keys active areas by CLC code (or place name) and bulletin designation within each office/event window. Explicit cancellations, ends and transitions retire matching areas. Expiry is evaluated at the next issue. Unknown statuses are shown only in their own frame. Earlier text is a local chronological comparison. References are available separately to trace official relationships. A place filter preserves all updates to the underlying map while stepping only on relevant issues.

## Collection and publication

The GitHub Actions schedule is `23 * * * *` in UTC. Manual runs use the same writer lock. A push builds the saved archive offline. Pull requests cannot update the archive. The workflow checks out current main after acquiring the lock, validates the files, tests the site, then pushes the archive without force. A conflicting push fails safely and the recovery artifact preserves the attempted files. Review and merge only missing observations against the current archive. A skipped or delayed run cannot establish what happened during a gap.

Install Python 3.12, Node 24 and the dependencies in `requirements.txt`. Run `python scripts/collect.py` for an online update. Review changes in `web/data`. Run `python -m unittest discover -s tests`, `node --test tests/*.test.mjs`, then `python scripts/build.py`. Install `tests/browser-requirements.txt` and Playwright Chromium and run `python tests/browser_smoke.py`. Serve `dist/` locally with `python -m http.server -d dist`. GitHub Pages publishes the validated main build. Keep Pages set to GitHub Actions and grant the existing CoolCode watchdog App repository access if its installation is selective.

Source records retain their publishers’ terms. CoolCode is independent of the publishers. Status times describe the checks. The dates shown beside individual records describe the evidence.
