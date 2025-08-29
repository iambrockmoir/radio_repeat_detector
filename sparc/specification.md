# Song-Repeat Alert App — Functional Specification

## Purpose
Win a radio-station contest by detecting when JACK 103.1 (CHTT-FM) repeats a song on the same day and instantly texting a small group of people so they can enter.

## Core User Story
> “As a contest participant, I want to be alerted the moment CHTT replays a song, so I can submit it while the track is still on air.”

## Requirements

| # | Requirement | Notes |
|---|-------------|-------|
| 1 | **Poll Endpoint** — Query `https://radio.rogersdigitalmedia.com/service/now_playing` once per minute. | Interval chosen for near-zero cost on AWS Lambda free tier. |
| 2 | **Filter Station** — Extract the object where `call_letters == "CHTT"`. | Station = JACK 103.1 Victoria. |
| 3 | **Song Identity** — Treat `"artist" + " – " + "title"` (trimmed) as a unique song. | Case-insensitive compare. |
| 4 | **Detect Duplicate** — Maintain a list of songs played since 00:00 PT (UTC-8). If the current song exists in today’s list, fire an alert. | Day boundary at local midnight. |
| 5 | **Persistence** — Store today’s songs in DynamoDB `SongPlays` table: `(date, song)` as composite key. | TTL auto-expires rows after 2 days. |
| 6 | **Alert** — Send an SMS via Twilio to a configurable list of numbers, body: “🔁 Repeat detected:  Artist – Title”. | Ignore throttling for v1; every repeat → SMS. |
| 7 | **Reliability** — If a poll fails, log and try again next minute. Occasional misses acceptable; never run slower than 2 min. |
| 8 | **Cost Ceiling** — Must stay within AWS free tier (Lambda ≤ 1 GB-s/day, DynamoDB ≤ 25 GB-RCU/WCU). |
| 9 | **Deployment** — Entire stack deployable from a Unix shell with a single `serverless deploy` command. No UI clicks beyond one-time AWS & Twilio setup. |
|10 | **Secrets** — All creds & phone numbers supplied as environment variables or AWS Secrets Manager values; never hard-coded. |

## Out of Scope (v1)
* Web dashboard, OAuth, retries finer than 60 s, alert throttling, historical analytics, retries on Twilio failures.

## Success Criteria
* ≥ 95 % of real-world repeats generate an SMS within 60 s of start-of-replay.  
* Total monthly AWS cost \$0 (free tier) + Twilio SMS charges only.
