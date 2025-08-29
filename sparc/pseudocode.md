# Song-Repeat Alert — Pseudocode

## Environment Variables
TWILIO_SID, TWILIO_TOKEN, FROM_NUMBER, TO_NUMBERS  # comma-sep list
TZ_OFFSET = -8      # Pacific Time (UTC-8)
TABLE_NAME = "SongPlays"

---

function lambda_handler(event, context):
    now_utc = current_utc_datetime()
    today_pt = (now_utc + TZ_OFFSET).format("YYYY-MM-DD")

    # 1. Fetch “now playing” JSON
    response = http_get("https://radio.rogersdigitalmedia.com/service/now_playing", timeout=10)
    data = parse_json(response.body)

    # 2. Locate CHTT entry
    station_record = first(item for item in data if item["call_letters"] == "CHTT")
    artist = trim(station_record["now_playing"]["artist"])
    title  = trim(station_record["now_playing"]["title"])
    song_id = f"{artist} – {title}".lower()

    # 3. Look up song in DynamoDB
    if db_get(Key={"date": today_pt, "song": song_id}) exists:
        send_sms(song_id)   # duplicate detected
    else:
        db_put(Item={
            "date": today_pt,
            "song": song_id,
            "first_seen": epoch_seconds(now_utc),
            "ttl": epoch_seconds(now_utc) + 2*86400   # auto-purge after 2 days
        })

---

function send_sms(song_id):
    body = f"🔁 Repeat detected: {song_id}"
    for number in TO_NUMBERS.split(","):
        twilio_client.messages.create(body=body, from_=FROM_NUMBER, to=number)
