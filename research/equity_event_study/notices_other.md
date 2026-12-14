# First-public-information audit: 21 non-Constellation trips

This audit separates the reactor's physical trip time from the time the operator **notified the NRC** and from the time a trader could first see the information. The companion [CSV](notices_other.csv) covers every eligible trip at Salem 2, Cook 1/2, Beaver Valley 1/2, North Anna 1, Davis-Besse 1, Susquehanna 1/2, and Perry 1. Its event IDs and onset times come from `data/curated/equity-mapping/events_to_map.csv`.

## How the timestamps were checked

The generator [build_notices_other.py](build_notices_other.py) reads the exact NRC HTML pinned under `data/raw/trip-response/{development,validation}` and its `inputs.json` source manifest. It matches each `#enNNNNN` event number, then uses the repo's `src.labels.pjm_events.notice_timestamps` parser to convert that event's **Notification Date** and **Notification Time [ET]** to UTC. The original local field string, canonical NRC URL, pinned SHA-based source ID, and retrieval timestamp remain in the CSV. The `report_date` is the day in the report page URL, not a verified posting time.

All 21 notification fields parsed. The elapsed onset-to-NRC-notification time ranges from **1.367 to 3.750 hours**, with a median of **2.833 hours**. This is a reporting lag, not a measured public-information lag. The NRC describes its [Event Notification System](https://www.nrc.gov/reading-rm/basic-ref/glossary/event-notification-system) as an internal system for tracking incoming notifications, while its [public event reports](https://www.nrc.gov/documents-reports/document-collections/events-reports-associated-with/event-notification-reports) are a separate publication surface.

## What the archived pages cannot establish

None of the pinned `nrc_notice` manifest records has a `published_at` value. The saved NRC pages have **Notification Date/Time** and **Last Update Date**, but no verified first-public-posting timestamp. Accordingly, every `public_posted_utc` is blank. Searches for contemporaneous company and ISO disclosures did not establish an earlier, outage-specific public timestamp for these 21 events; `earliest_other_public_utc` is blank as well. These blanks mean **unverified**, not that no other public signal existed.

Three page dates precede their own NRC notification **local** date: `2020:35` (Cook 2), `2021:17` (Cook 2), and `2021:18` (Davis-Besse). A daily-price analysis can compare alternative page-date windows, but those dates cannot be treated as the first public availability of these notices. Six saved 2021 pages (`2021:17`, `2021:18`, `2021:19`, `2021:23`, `2021:24`, `2021:30`) also contain later **EN Revision Imported Date** fields. Their current narrative may include information added after the initial notice, even where `Last Update Date` resembles the original notification day.

The pinned retrieval times are in December 2026. They prove only when this repo fetched the now-archived pages. They do not backdate availability to 2018–2023.

## Event-study implications

- Treat physical onset as an **oracle/perfect-information** time. A normal trader's NRC-notice strategy cannot use it without a separately verified leading signal.
- Treat NRC notification as the time the regulator was informed. Do not call it public publication or use it as a proven trade-entry time. The notice page date gives at most a coarse sensitivity grouping, and it fails even as a plausible release date in the three cases above.
- Check independent public channels and their timestamps before an implementable intraday trade test: contemporaneous NRC RSS archives, time-stamped company releases, PJM messages that explicitly identify the unit, or historical page captures. The first found timestamp must be saved with its source; current NRC page text is not an initial-version archive.
- Two events have particularly strong weather confounding. The [2019 Salem 2 NRC notice](https://www.nrc.gov/documents-reports/document-collections/events-reports-associated-with/event-notification-reports/2019/20190131en#en53852) says **frazil ice caused the trip** and Salem 1 simultaneously reduced power to 88%. The Dec. 24, 2022 Salem 2 trip fell within [PJM's Winter Storm Elliott emergency period](https://www.pjm.com/markets-and-operations/winter-storm-elliott), when market-wide outages, demand, and emergency actions moved prices; this is coincidence, not evidence that the storm caused Salem 2's trip. Several other trips followed scheduled tests or operational switching; those flags are in the CSV.

No record here proves the moment an equity investor could first learn of a specific outage. A return study should label its event time assumption explicitly and keep the oracle, NRC-receipt, and coarse report-date analyses separate.
