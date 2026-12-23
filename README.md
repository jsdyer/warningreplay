# [Warning Replay](https://coolcode.ca/warningreplay/)

Replay Canadian weather bulletins, follow UK warning revisions on a map or explore Norway’s hourly polar low checks.

<!-- coolcode:guide -->
Play a sequence or step one bulletin at a time. In United Kingdom, try Scotland wind and choose Find a revision to see which regions changed. In Norway, choose a UTC hour. Zero means the check returned no polar low alerts. A dash means there is no saved check. Check official sources for current warnings.
<!-- /coolcode:guide -->

By Jeffrey Dyer. Free access without an account. The public interface reads saved files. Searches stay in the browser. Shared URLs can contain the selection.

## Expand or customize

Contains modified information supplied by Environment and Climate Change Canada under the [ECCC data licence](https://eccc-msc.github.io/open-data/en/licence/). Independent historical display only. Always use [official alerts](https://weather.gc.ca/) for safety. Basemap from Natural Earth, public domain, 1:50m. Regenerate map.json with pyshp installed and scripts/basemap.py.

The collector reads dated MSC Datamart CAP directories for the present and previous UTC day and intervening missed days within the rolling archive. Failed days are retried. The archive starts November 9, 2026. We backfilled the available rolling directories on December 8. The archive search opens seven-day windows by place, hazard, office or date. Counts on its links describe the office and hazard on the end date. The map labels the selected warning area, not a surveyed town position. Each office/day gzip JSON stores unique actual public messages, the original URL and SHA-256, both available languages, original CAP references and deduplicated simplified polygons. Download the files named in status.json and decompress with gzip. Historical coverage is partial. Older XML links expire. Collection is hourly, with every available issue between checks retained. No live push or public alerting service.

The map uses a local longitude scale at the middle latitude. The browser keys active areas by CLC code (or place name) and bulletin designation within each office/event window. Explicit cancellations, ends and transitions retire matching areas. Expiry is evaluated at the next issue. Unknown statuses are shown only in their own frame. Earlier text is a local chronological comparison. References are available separately to trace official relationships. A place filter preserves all updates to the underlying map while stepping only on relevant issues.

## UK archive and publication statistics

[United Kingdom](https://coolcode.ca/warningreplay/?view=uk) reads the National Meteorological Library and Archive's [historical Met Office Weather Warnings](https://www.metoffice.gov.uk/research/library-and-archive/publications/national-severe-weather-warning-service). Contains public sector information licensed under the [Open Government Licence v3.0](https://www.nationalarchives.gov.uk/doc/open-government-licence/version/3/). Met Office Weather Warnings, British Crown. Powered by Met Office data.

The library publishes annual metadata indexes from 2016. Earlier material and some more recent warnings are only in the official folders. We read the year, month, day and sorting code in the archive identifier. The date column can instead describe the original issue and is not used to place subsequent versions. No clock time is inferred. Exact duplicate identifiers count once. The later 2018 index includes the earlier records too. Rows sharing a UUID are related versions, while older rows without a UUID stand alone. A region in this index means that part of the region was included. The selectable dots show approximate locations on a Natural Earth outline. No warning boundaries are reconstructed. Each file links to its official archive folder and metadata source. Missing records and changes in the warning system affect comparisons. A record count cannot measure the number of storms.

The [Met Office Weather DataHub API](https://datahub.metoffice.gov.uk/docs/g/category/warnings/overview) supplies a separate publishing-activity chart. The hourly GitHub workflow reads the NSWWS v1.1 Atom feed, validates the issued object when initializing, and counts entries from updated objects by publication date in Europe/London, weather combination, status and region. Counts may overlap across regions. The 24-hour feed can miss changes after gaps. Short-lived link hashes prevent double counts. The app keeps no API warning text, identifiers, dates of validity or polygons and does not distribute a live warning feed. Check [official UK warnings](https://weather.metoffice.gov.uk/warnings-and-advice/uk-warnings) for safety.

Under Expand or customize, change the first metadata year or the approved library folders in `scripts/uk-library.json`. The weekly check discovers new years from the folders. Keep earlier published years. The normal hourly workflow runs `python scripts/uk_library.py` and skips the library download until seven days have passed. Set the GitHub Actions repository secret `METOFFICE_WARNINGS_API_KEY` for `python scripts/uk.py`. Use the main workflow’s Run workflow button to check the feed immediately. On failure the previous verified file remains available and the review job flags the check. For the map only, install pyshp and run `python scripts/uk_map.py`. Search runs on this device. The UK share link includes filters and the typed search in a URL fragment.

## Norway’s polar low checks

In [Norway · Polar lows](https://coolcode.ca/warningreplay/?view=polar) choose any hour in the archive. If that hour contains several checks, pick a time to inspect their individual counts. Earlier and Later skip missing observations. Shared links preserve an exact check where available. The Finnmark and Troms examples are separate historical cases from MET Norway. They do not populate the time series.

The hourly collector reads the [active polar low list](https://developer.barentswatch.no/docs/polarlows/) from the Norwegian Meteorological Institute. [Data delivered by BarentsWatch](https://www.barentswatch.no/polarelavtrykk/). [API terms](https://www.barentswatch.no/en/articles/api-terms-and-conditions/) and [Norwegian Licence for Open Government Data](https://data.norge.no/nlod/en). CoolCode independently counts returned entries and keeps their original issue timestamps. This historical sample cannot establish current safety or count storms. An alert can appear in several checks. A successful empty list counts as zero. A failed or missing check has no observation.

The [historical map](https://coolcode.ca/warningreplay/?view=polar#polar-history) uses a separate source. Two selected archive months from the [Norwegian Meteorological Institute](https://api.met.no/weatherapi/metalerts/2.0/documentation) cover the dates of the case studies. Both months returned matching CAP identifiers in the RSS and GeoJSON downloads. We use RSS publication times and GeoJSON intervals. A message can update an earlier alert. Comparing consecutive messages does not establish a single storm track. December 2022 predates the May 2024 CAP profile change. The two periods are examples, unsuitable for estimating long-term trends.

MET Norway data are available under [CC BY 4.0](https://creativecommons.org/licenses/by/4.0/). CoolCode extracted selected fields and projected warning polygons onto a [Natural Earth](https://www.naturalearthdata.com/) 1:50m public domain coastline, clipped to the region and simplified. The source endpoints and retrieval date are stored in `web/data/polar-archive.json`. [Licence and credit](https://www.met.no/en/free-meteorological-data/Licensing-and-crediting/) · [API terms](https://api.met.no/doc/TermsOfService).

### Expand or customize

To extend the fixed examples, add another month with polar low warnings to `MONTHS` in `scripts/polar_archive.py`. Install the optional pyshp package alongside the project requirements and run `python scripts/polar_archive.py` once. The script downloads the two formats in sequence, rejects missing records, mismatched titles and unsupported geometry, and writes the file only after validating all months. Adjust `BOUNDS` and inspect the map when adding coverage outside the existing extent. Test, review and commit the new snapshot with the script. This manual archive import does not affect BarentsWatch status or trigger extra hourly downloads.

Set repository Actions secrets `BARENTSWATCH_CLIENT_ID` and `BARENTSWATCH_CLIENT_SECRET` for the same general API client with scope `api`. Use the raw fields. The main workflow checks the saved archive hourly and initializes the polar series on first push. Select **Check only the BarentsWatch polar low feed** under Run workflow for a separate retry. The collector requests one token and one English list in sequence. It omits all free text, identifiers, geometry, links and credentials. Change `WINDOW` in `scripts/polar.py` to adjust the 30-day rolling display. Older observations may remain in public Git history. Failure preserves previous samples and the last good timestamp in `data/polar.json`. Both credential names share the same checked result in `api-health.json`. A failed check fails the review job after publication. Use the offline build instructions below to test changes before pushing to main.

## Collection and publication

The GitHub Actions schedule is `23 * * * *` in UTC. Manual runs use the same writer lock. A push normally builds the saved archive offline, except to initialize a missing UK or polar series. Pull requests cannot update the archive. The workflow checks out current main after acquiring the lock, validates the files, tests the site, then pushes the archive without force. A conflicting push fails safely and the recovery artifact preserves the attempted files. Review and merge only missing observations against the current archive. A skipped or delayed run cannot establish what happened during a gap.

Install Python 3.12, Node 24 and the dependencies in `requirements.txt`. Run `python scripts/collect.py` for an online update. Review changes in `web/data`. Run `python -m unittest discover -s tests`, `node --test tests/*.test.mjs`, then `python scripts/build.py`. Install `tests/browser-requirements.txt` and Playwright Chromium and run `python tests/browser_smoke.py`. Serve `dist/` locally with `python -m http.server -d dist`. GitHub Pages publishes the validated main build. Keep Pages set to GitHub Actions and grant the existing CoolCode watchdog App repository access if its installation is selective.

Source records retain their publishers’ terms. CoolCode is independent of the publishers. Status times describe the checks. The dates shown beside individual records describe the evidence.

### UK library workbook formats

The weekly check reads Excel and OpenDocument spreadsheets. The [2026 metadata workbook](https://digital.nmla.metoffice.gov.uk/IO_13fefe34-fc8e-4609-892d-f236d5e2b89f/) added November in OpenDocument format. That sheet starts with a title and then the first warning. The collector recognises the optional column headings and applies the same warning, time, colour, region and duplicate checks to both formats. The hourly DataHub series remains separate.

## Looking beyond the Datamart window

ECCC confirmed the 30-day CAP availability window on December 21, 2026. The Canada view links to the [Pelmorex public alert archive](https://alertsarchive.pelmorex.com/en.php) for independent lookups. This link does not add its messages to the replay, change the collector, or imply reuse permission.
