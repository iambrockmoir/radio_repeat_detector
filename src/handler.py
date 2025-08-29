import json
import os
import time
from datetime import datetime, timezone, timedelta
from typing import Dict, Any, Optional

import boto3
import requests
from twilio.rest import Client
from botocore.exceptions import ClientError


# Environment configuration
TWILIO_SID = os.environ['TWILIO_SID']
TWILIO_TOKEN = os.environ['TWILIO_TOKEN']
FROM_NUMBER = os.environ['FROM_NUMBER']
TO_NUMBERS = os.environ['TO_NUMBERS'].split(',')
TZ_OFFSET = int(os.environ.get('TZ_OFFSET', -8))  # Pacific Time UTC-8
TABLE_NAME = os.environ['TABLE_NAME']

# Initialize clients
dynamodb = boto3.resource('dynamodb')
table = dynamodb.Table(TABLE_NAME)
twilio_client = Client(TWILIO_SID, TWILIO_TOKEN)


def lambda_handler(event: Dict[str, Any], context: Any) -> Dict[str, Any]:
    """
    Main Lambda handler for detecting song repeats on JACK 103.1.
    Only operates 8am-11:59pm PT and stops after finding first repeat of the day.
    
    Returns:
        Dict with status and details of execution
    """
    try:
        # Get current time in Pacific Time
        now_utc = datetime.now(timezone.utc)
        now_pt = now_utc + timedelta(hours=TZ_OFFSET)
        today_pt = now_pt.strftime("%Y-%m-%d")
        current_hour_pt = now_pt.hour
        
        print(f"Checking for repeats on {today_pt} at {now_utc.isoformat()} (PT hour: {current_hour_pt})")
        
        # 1. Check if we should be monitoring (8am-6pm PDT, weekdays only)
        
        # Check if it's a weekend (Saturday=5, Sunday=6 in Python weekday())
        current_weekday = now_pt.weekday()  # Monday=0, Sunday=6
        if current_weekday >= 5:  # Saturday or Sunday
            print(f"📅 Weekend: No contest monitoring on weekends (day {current_weekday})")
            return {
                'statusCode': 200,
                'body': json.dumps({'status': 'weekend', 'message': 'Contest only runs on weekdays', 'weekday': current_weekday})
            }
        
        # Check time window (8am-6pm PDT only)
        if current_hour_pt < 8:
            print(f"⏰ Too early: {current_hour_pt}:xx PDT. Contest starts at 8am PDT.")
            return {
                'statusCode': 200,
                'body': json.dumps({'status': 'too_early', 'message': 'Contest starts at 8am PDT', 'current_hour_pt': current_hour_pt})
            }
        
        if current_hour_pt >= 18:  # 6pm or later
            print(f"⏰ Too late: {current_hour_pt}:xx PDT. Contest ends at 6pm PDT.")
            return {
                'statusCode': 200,
                'body': json.dumps({'status': 'too_late', 'message': 'Contest ends at 6pm PDT', 'current_hour_pt': current_hour_pt})
            }
            
        # 2. Continue monitoring - no daily halt for multiple repeats
        
        # 3. Fetch current "now playing" data
        song_data = fetch_now_playing()
        if not song_data:
            return {
                'statusCode': 200,
                'body': json.dumps({'status': 'error', 'message': 'Failed to fetch radio data'})
            }
        
        artist = song_data['artist'].strip()
        title = song_data['title'].strip()
        song_id = f"{artist} – {title}".lower()
        
        print(f"Current song: {song_id}")
        
        # 4. Check if this is the same song as last check (avoid consecutive duplicates)
        if is_same_as_last_song(today_pt, song_id):
            print(f"🎵 Same song still playing: {song_id}")
            return {
                'statusCode': 200,
                'body': json.dumps({
                    'status': 'same_song_playing',
                    'song': f"{artist} – {title}",
                    'date': today_pt
                })
            }
        
        # 5. Update the "last song" tracker
        update_last_song(today_pt, song_id)
        
        # 6. Check if this song was played earlier today (non-consecutive repeat)
        if is_repeat(today_pt, song_id):
            print(f"🔁 REPEAT DETECTED: {song_id}")
            
            # Check if we've already sent SMS for this song today
            if not already_sent_sms_for_song(today_pt, song_id):
                # Send SMS alert with just the song title (first time this song repeats)
                send_sms_alert(title)
                
                # Mark that we've sent SMS for this song
                mark_sms_sent_for_song(today_pt, song_id)
                
                print(f"📱 SMS sent for first repeat of: {song_id}")
                sms_status = "sms_sent"
            else:
                print(f"📱 SMS already sent for this song, skipping")
                sms_status = "sms_already_sent"
            
            return {
                'statusCode': 200,
                'body': json.dumps({
                    'status': 'repeat_detected',
                    'song': f"{artist} – {title}",
                    'date': today_pt,
                    'sms_status': sms_status,
                    'monitoring_continues': True
                })
            }
        else:
            # First time today - record it
            record_song_play(today_pt, song_id, now_utc)
            print(f"✅ First play recorded: {song_id}")
            
            return {
                'statusCode': 200,
                'body': json.dumps({
                    'status': 'first_play',
                    'song': f"{artist} – {title}",
                    'date': today_pt
                })
            }
            
    except Exception as e:
        print(f"❌ Error in lambda_handler: {str(e)}")
        return {
            'statusCode': 500,
            'body': json.dumps({'status': 'error', 'message': str(e)})
        }


def fetch_now_playing() -> Optional[Dict[str, str]]:
    """
    Fetch current song from Rogers Digital Media API for JACK 103.1 (CHTT).
    
    Returns:
        Dict with artist and title, or None if fetch fails
    """
    try:
        response = requests.get(
            "https://radio.rogersdigitalmedia.com/service/now_playing",
            timeout=10
        )
        response.raise_for_status()
        
        data = response.json()
        
        # Find CHTT station data
        chtt_data = next((item for item in data if item.get("call_letters") == "CHTT"), None)
        
        if not chtt_data:
            print("❌ CHTT station not found in API response")
            return None
            
        now_playing = chtt_data.get("now_playing", {})
        artist = now_playing.get("artist", "")
        title = now_playing.get("title", "")
        
        if not artist or not title:
            print("❌ Missing artist or title in CHTT data")
            return None
            
        return {"artist": artist, "title": title}
        
    except requests.RequestException as e:
        print(f"❌ HTTP error fetching radio data: {e}")
        return None
    except (KeyError, ValueError) as e:
        print(f"❌ JSON parsing error: {e}")
        return None


def is_repeat(date: str, song_id: str) -> bool:
    """
    Check if song was already played today by querying DynamoDB.
    
    Args:
        date: Date string in YYYY-MM-DD format
        song_id: Normalized song identifier
        
    Returns:
        True if song was already played today
    """
    try:
        response = table.get_item(
            Key={
                'date': date,
                'song': song_id
            }
        )
        
        return 'Item' in response
        
    except ClientError as e:
        print(f"❌ DynamoDB error checking repeat: {e}")
        return False


def record_song_play(date: str, song_id: str, timestamp: datetime) -> None:
    """
    Record a song play in DynamoDB with TTL for auto-cleanup.
    
    Args:
        date: Date string in YYYY-MM-DD format
        song_id: Normalized song identifier  
        timestamp: UTC timestamp of first play
    """
    try:
        # TTL set to 2 days after first play
        ttl = int(timestamp.timestamp()) + (2 * 24 * 60 * 60)
        
        table.put_item(
            Item={
                'date': date,
                'song': song_id,
                'first_seen': int(timestamp.timestamp()),
                'ttl': ttl
            }
        )
        
    except ClientError as e:
        print(f"❌ DynamoDB error recording song: {e}")
        raise


def send_sms_alert(song: str) -> None:
    """
    Send SMS alert to all configured phone numbers via Twilio.
    
    Args:
        song: Song string in "Artist – Title" format
    """
    message_body = f"Repeat\n{song}\nYour Name"
    
    for phone_number in TO_NUMBERS:
        phone_number = phone_number.strip()
        if not phone_number:
            continue
            
        try:
            message = twilio_client.messages.create(
                body=message_body,
                from_=FROM_NUMBER,
                to=phone_number
            )
            print(f"✅ SMS sent to {phone_number}: {message.sid}")
            
        except Exception as e:
            print(f"❌ Failed to send SMS to {phone_number}: {e}")
            # Continue sending to other numbers even if one fails


def already_sent_sms_for_song(date: str, song_id: str) -> bool:
    """
    Check if we've already sent SMS for this song's repeat today.
    
    Args:
        date: Date string in YYYY-MM-DD format
        song_id: Song identifier to check
        
    Returns:
        True if SMS was already sent for this song today
    """
    try:
        response = table.get_item(
            Key={
                'date': date,
                'song': f"SMS_SENT_{song_id}"
            }
        )
        
        return 'Item' in response
        
    except ClientError as e:
        print(f"❌ DynamoDB error checking SMS status: {e}")
        return False


def mark_sms_sent_for_song(date: str, song_id: str) -> None:
    """
    Mark that we've sent SMS for this song's repeat today.
    
    Args:
        date: Date string in YYYY-MM-DD format
        song_id: Song identifier
    """
    try:
        # TTL set to 2 days to ensure cleanup
        ttl = int(datetime.now(timezone.utc).timestamp()) + (2 * 24 * 60 * 60)
        
        table.put_item(
            Item={
                'date': date,
                'song': f"SMS_SENT_{song_id}",
                'sms_sent_at': int(datetime.now(timezone.utc).timestamp()),
                'ttl': ttl
            }
        )
        
    except ClientError as e:
        print(f"❌ DynamoDB error marking SMS sent: {e}")
        raise


def is_same_as_last_song(date: str, song_id: str) -> bool:
    """
    Check if this is the same song as the last check to avoid consecutive duplicates.
    
    Args:
        date: Date string in YYYY-MM-DD format
        song_id: Normalized song identifier
        
    Returns:
        True if this is the same song as last check
    """
    try:
        response = table.get_item(
            Key={
                'date': date,
                'song': f"LAST_SONG_{date}"
            }
        )
        
        if 'Item' in response:
            last_song = response['Item'].get('actual_song', '')
            return last_song == song_id
        
        return False
        
    except ClientError as e:
        print(f"❌ DynamoDB error checking last song: {e}")
        return False


def update_last_song(date: str, song_id: str) -> None:
    """
    Update the record of what song was playing in the last check.
    
    Args:
        date: Date string in YYYY-MM-DD format
        song_id: Normalized song identifier
    """
    try:
        # TTL set to 3 days to ensure cleanup
        ttl = int(datetime.now(timezone.utc).timestamp()) + (3 * 24 * 60 * 60)
        
        table.put_item(
            Item={
                'date': date,
                'song': f"LAST_SONG_{date}",
                'actual_song': song_id,
                'updated_at': int(datetime.now(timezone.utc).timestamp()),
                'ttl': ttl
            }
        )
        
    except ClientError as e:
        print(f"❌ DynamoDB error updating last song: {e}")


def already_found_repeat_today(date: str) -> bool:
    """
    Check if we already found a repeat today and should halt monitoring.
    
    Args:
        date: Date string in YYYY-MM-DD format
        
    Returns:
        True if repeat already found today
    """
    try:
        response = table.get_item(
            Key={
                'date': date,
                'song': f"REPEAT_FOUND_{date}"
            }
        )
        
        return 'Item' in response
        
    except ClientError as e:
        print(f"❌ DynamoDB error checking repeat status: {e}")
        return False


def mark_repeat_found_today(date: str, song_id: str) -> None:
    """
    Mark that a repeat was found today to halt further monitoring.
    
    Args:
        date: Date string in YYYY-MM-DD format
        song_id: The song that was the repeat
    """
    try:
        # TTL set to 3 days to ensure cleanup
        ttl = int(datetime.now(timezone.utc).timestamp()) + (3 * 24 * 60 * 60)
        
        table.put_item(
            Item={
                'date': date,
                'song': f"REPEAT_FOUND_{date}",
                'repeat_song': song_id,
                'found_at': int(datetime.now(timezone.utc).timestamp()),
                'ttl': ttl
            }
        )
        
    except ClientError as e:
        print(f"❌ DynamoDB error marking repeat found: {e}")