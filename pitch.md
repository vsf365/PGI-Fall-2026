---
marp: true
---

# Can nuclear outages help us trade PJM power?

Pod 14

**Short answer: no, at least not at the PJM hub.**

---

## The idea

- A reactor trips (shuts down unexpectedly)
- PJM suddenly has less supply
- The real-time price jumps above the day-ahead price
- We bet on that gap (RT minus DA)

Our plan was to predict trips from weather data.
But first we checked: **if we knew about the trip for sure, would we even make money?**

---

## What we tested

- 40 unplanned reactor trips in PJM, 2018 to 2023 (from NRC reports)
- Hourly day-ahead and real-time prices, plus demand and temperature
- Key timing point: the day-ahead price is set the day before.
  So it can't know about a trip until the next day. Any effect should show up on the day of the trip.

---

## Result 1: prices barely move

After accounting for weather, demand and time of year:

- Gap between RT and DA on the trip day: **about $0**
- Next day: also about $0
- Maybe a small bump in the first couple of hours, but it's not reliable

For reference, the gap normally moves around $4 to $9 an hour anyway.

---

## Result 1, as a picture

![w:850](reports/perfect_info/spread_around_trips.png)

A quick blip right at the trip, then nothing.

---

## Result 2: knowing about the trip doesn't help a forecast

- Trained a simple model on 2018 to 2022, tested it on 2023
- Then gave it a "trip happened" flag with perfect information
- The forecast didn't get better (slightly worse during trip hours)

---

## Result 3: a perfect trade still loses

If we knew about every trip instantly and bet on the gap for the rest of the day:

- Lost about $0.70 per MWh on average
- Won only 42% of the time

The one big winner was Dec 24, 2022 (Winter Storm Elliott). The whole grid was in an emergency that day, so the trip wasn't really the cause.

---

## Result 4: we tried different timings too

We tested 60 versions of the trade:
- Getting in 0, 1, 2, 4 or 8 hours after the trip (since in real life we'd find out late)
- Holding for 3, 6 or 24 hours
- All trips, only big trips, only high-demand days

**Betting on the gap going up never reliably worked** (once we leave out the Elliott storm day). Getting in right away and holding 3 hours averaged +$7, but the range includes zero.

One odd pattern: after **big trips**, the gap actually went *down* 1 to 4 hours later, by about $5 more than normal.
But it mostly comes from 2018 to 2022, and after trying 60 things, something will look good by luck.
So it's a lead to test on new data, not a result.

---

## What about weather causing both?

A heatwave or cold snap could raise prices *and* cause trips.

- Trips do happen in slightly unusual temperatures
- But demand wasn't higher than normal before trips
- Results are the same with or without weather controls

So weather isn't hiding a real effect. There just isn't one.

---

## Why it makes sense

- One reactor is about 1 GW. PJM uses about 89 GW on average.
- PJM keeps backup power ready for exactly this.
- The next day, the day-ahead price already includes the outage.
- NRC reports come out hours later, so by the time we'd know, it's over.

---

## Takeaway

**Nuclear trips are not a good signal at the PJM hub.** Not worth building the prediction model on top of this.

If we keep going:
- Look at prices **near the plant**, not the whole region
- Look only at **days when the grid is already tight**
- Check the "gap goes down after big trips" pattern on 2024 to 2025 data

Limits: only 40 trips, and only 6 in the test year.

Code: `research/perfect_info_test.py`
