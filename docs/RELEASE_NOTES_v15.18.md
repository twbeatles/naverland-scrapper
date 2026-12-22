## Naverland Scrapper v15.18

A full UI/UX pass over every screen, built around how listings are collected,
stored and compared. One map-crawl fix; saved data and export formats are
unchanged.

## New in v15.18

- **Dashboard that separates trade types:** asking prices (low / median /
  high) for sale, jeonse and monthly rent are no longer mixed in one chart. A
  per-complex table compares price per pyeong and jeonse ratio, and the screen
  is filled from the database before the first crawl.
- **Open saved listings after a restart:** the empty result screen offers
  "저장된 매물 보기", which loads up to 3,000 stored listings (disappeared ones
  excluded) and labels them as saved records, not a new crawl.
- **Easier result table:** prices are no longer cut off, columns run price →
  change → area → price per pyeong, favorites can be starred right in the
  table, and five optional columns that never appeared now do.
- **Price alerts in 억:** the alert dialog previews the range in 억, accepts
  prices above 10억 comfortably, starts from a sensible range for monthly
  rent, and warns when the minimum exceeds the maximum.
- **Consistent and accessible:** rises are red and falls are blue everywhere,
  light-theme contrast and small windows are improved, cards work from the
  keyboard, inputs carry screen-reader names, and number fields show their
  up/down arrows again.

## Fixed

- Map crawl: the region-code lookup always came back empty because of a
  missing import, and the error was swallowed.
- The low / mid / high floor filter now understands `10/20`-style floors.
- Saving only the visible table rows and switching themes no longer fail with
  a `NameError`.
- Crawl history shows local time instead of UTC (it was 9 hours behind).

## Verified

- Full suite, `pyright` and `ruff check` clean on the pinned dependencies.
- Screens rendered with synthetic listings in dark and light themes, at
  1200×800 and 960×640, and at 100 / 125 / 150 % scaling.
- Not verified: a live crawl against Naver, and hands-on use with a screen
  reader.
