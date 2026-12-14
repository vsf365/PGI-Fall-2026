# Exelon/Constellation trip notice timing audit

This audit covers the 19 eligible trip events at the ten NRC dockets in `research/equity_mapping/exelon_sites.csv`. Each row in [`notices_exelon.csv`](notices_exelon.csv) points to the NRC Event Notification Report and the immutable HTML snapshot pinned in `data/raw/trip-response/{development,validation}/inputs.json`. Rebuild with `python -m research.equity_event_study.audit_exelon_notices`.

## Three different clocks

1. **Event onset** (`onset_utc`) is the reviewed reactor trip time from `research/reviewed_trips.json`, checked against the notice narrative. A trader may not have known it then.
2. **NRC notification** (`notification_utc`) is the notice's `Notification Date` and `Notification Time`, converted to UTC by `src.labels.pjm_events.notice_timestamps`. This is when the licensee's report reached the NRC, **not** a verified public release time. The NRC describes its [Event Notification System](https://www.nrc.gov/reading-rm/basic-ref/glossary/event-notification-system) as an internal system tracking incoming notifications. Its [event reports index](https://www.nrc.gov/documents-reports/document-collections/events-reports-associated-with) describes these as submissions to the NRC.
3. **Public posting** (`public_posted_utc`) would be when the event information first became publicly accessible. No pinned notice or source manifest provides a historical posting timestamp, so this field is blank in all 19 rows. `earliest_other_public_utc` is also blank because no independently timestamped earlier company/ISO release was verified in this audit. Blank means **unknown**, not no public disclosure.

`report_date` is the day encoded in the NRC report URL; `report_title_date` is the day displayed in its page heading. Neither has a clock or proves the page was public on that day. Among these 19, the URL date is the same day as notification for 3 and later for 16; none precedes notification. The title date equals the local notification date for all 19. Other reactor notices can have a report date before their notification date, consistent with a daily page that is later revised, so the report date cannot generally be treated as first public availability. The snapshot `retrieved_at` dates are in 2026 and likewise do not establish availability in 2018–2023.

The notification follows reviewed onset by **75–239 minutes** (median **197 minutes**) in these 19 events. For example, Braidwood event `2018:20` began at 09:20 CDT / 14:20 UTC and has an NRC notification at 14:00 ET / 18:00 UTC, a 220-minute gap. This measures reporting delay, **not** public-information delay.

## Source details affecting an equity test

- The `Event Time` header is `00:00` for `2018:32` (Quad Cities 1) and `2018:33` (Dresden 3). The notice narratives instead state 19:08 CDT on September 26 and 11:30 EDT on September 30, respectively, matching the reviewed onset. The CSV retains the raw headers and flags this in `notes`.
- `Last Update Date` has no time of day and is not an initial-publication field. For `2021:28`, it is January 30, 2024 despite a November 2021 event.
- `confounder_flag=not_assessed` means these notices alone do not establish whether simultaneous weather, grid, or corporate news affected the stock. A subsequent event study must check these separately.

**Implication:** Use notification time only as an agency-receipt proxy, clearly labeled non-tradable; test a delayed first-session or later-session entry as sensitivity. A daily-price study can also anchor to URL `report_date` as a conservative date sensitivity, but cannot claim that exact first public availability was established. Align any event and report date to the relevant exchange calendar and ticker's trading session before measuring returns. A causal or tradable announcement test needs a timestamped public source or historical webpage/feed capture.
