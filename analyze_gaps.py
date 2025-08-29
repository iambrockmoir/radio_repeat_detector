#!/usr/bin/env python3
"""
Analyze time gaps between consecutive songs to detect potential back-to-back plays.
Large gaps might indicate a song played multiple times consecutively.
"""

import json
import boto3
from datetime import datetime, timezone, timedelta
from typing import Dict, Any, List, Tuple
import os

# Load environment variables
from dotenv import load_dotenv
load_dotenv()

# AWS and table configuration
TABLE_NAME = os.environ.get('TABLE_NAME', 'song-repeat-detector-v2-song-plays-dev')
AWS_REGION = os.environ.get('AWS_REGION', 'us-west-2')

# Initialize DynamoDB
dynamodb = boto3.resource('dynamodb', region_name=AWS_REGION)
table = dynamodb.Table(TABLE_NAME)


def get_current_pt_date() -> str:
    """Get current Pacific Time date."""
    now_utc = datetime.now(timezone.utc)
    now_pt = now_utc + timedelta(hours=-7)  # Pacific Daylight Time UTC-7
    return now_pt.strftime("%Y-%m-%d")


def format_timestamp(timestamp) -> str:
    """Format Unix timestamp to readable PT time."""
    timestamp_int = int(timestamp) if timestamp else 0
    if timestamp_int == 0:
        return "Unknown"
    dt = datetime.fromtimestamp(timestamp_int, tz=timezone.utc) + timedelta(hours=-7)
    return dt.strftime("%I:%M:%S %p PT")


def get_songs_chronologically(date: str) -> List[Dict[str, Any]]:
    """Get all song records for a date, sorted chronologically."""
    try:
        response = table.query(
            KeyConditionExpression='#date = :date',
            ExpressionAttributeNames={'#date': 'date'},
            ExpressionAttributeValues={':date': date}
        )
        
        songs = []
        for record in response.get('Items', []):
            song_key = record.get('song', '')
            
            # Skip control records (LAST_SONG_, SMS_SENT_, etc.)
            if any(prefix in song_key for prefix in ['LAST_SONG_', 'SMS_SENT_', 'REPEAT_FOUND_']):
                continue
                
            first_seen = record.get('first_seen', 0)
            if first_seen:
                songs.append({
                    'song': song_key,
                    'timestamp': int(first_seen),
                    'time_str': format_timestamp(first_seen)
                })
        
        # Sort by timestamp
        songs.sort(key=lambda x: x['timestamp'])
        return songs
        
    except Exception as e:
        print(f"❌ Error querying database: {e}")
        return []


def analyze_time_gaps(songs: List[Dict[str, Any]]) -> List[Tuple[Dict[str, Any], int, str]]:
    """Analyze time gaps between consecutive songs."""
    gaps = []
    
    for i in range(len(songs) - 1):
        current_song = songs[i]
        next_song = songs[i + 1]
        
        gap_seconds = next_song['timestamp'] - current_song['timestamp']
        gap_minutes = gap_seconds / 60
        
        # Format gap duration
        if gap_minutes < 60:
            gap_str = f"{gap_minutes:.1f} minutes"
        else:
            hours = gap_minutes / 60
            gap_str = f"{hours:.1f} hours"
        
        gaps.append((current_song, gap_seconds, gap_str))
    
    # Sort by gap size (descending)
    gaps.sort(key=lambda x: x[1], reverse=True)
    return gaps


def main():
    """Main analysis function."""
    current_date = get_current_pt_date()
    print(f"🔍 ANALYZING TIME GAPS FOR {current_date}")
    print("=" * 70)
    
    songs = get_songs_chronologically(current_date)
    if not songs:
        print("❌ No songs found for analysis")
        return
    
    print(f"📊 Total songs analyzed: {len(songs)}")
    print(f"⏰ Time range: {songs[0]['time_str']} → {songs[-1]['time_str']}")
    print()
    
    gaps = analyze_time_gaps(songs)
    
    print("🏆 TOP 5 LONGEST GAPS BETWEEN CONSECUTIVE SONGS:")
    print("=" * 70)
    print("(Large gaps might indicate back-to-back plays of the same song)")
    print()
    
    for i, (song, gap_seconds, gap_str) in enumerate(gaps[:5], 1):
        next_song_idx = None
        for j, s in enumerate(songs):
            if s['timestamp'] == song['timestamp']:
                if j + 1 < len(songs):
                    next_song_idx = j + 1
                break
        
        if next_song_idx:
            next_song = songs[next_song_idx]
            print(f"{i}. 🎵 {song['song']}")
            print(f"   ⏰ Played at: {song['time_str']}")
            print(f"   ⏭️  Next song: {next_song['song']}")
            print(f"   ⏳ Gap: {gap_str} ({gap_seconds} seconds)")
            
            # Flag potentially suspicious gaps
            if gap_seconds > 300:  # More than 5 minutes
                print(f"   🚨 SUSPICIOUS: Gap longer than typical song length!")
            elif gap_seconds > 240:  # More than 4 minutes
                print(f"   ⚠️  NOTABLE: Gap longer than average song")
            
            print()
    
    print("\n📈 GAP ANALYSIS SUMMARY:")
    print("=" * 40)
    total_gaps = len(gaps)
    avg_gap = sum(gap[1] for gap in gaps) / total_gaps if total_gaps > 0 else 0
    
    long_gaps = [gap for gap in gaps if gap[1] > 240]  # > 4 minutes
    very_long_gaps = [gap for gap in gaps if gap[1] > 300]  # > 5 minutes
    
    print(f"Average gap: {avg_gap/60:.1f} minutes")
    print(f"Gaps > 4 min: {len(long_gaps)} ({len(long_gaps)/total_gaps*100:.1f}%)")
    print(f"Gaps > 5 min: {len(very_long_gaps)} ({len(very_long_gaps)/total_gaps*100:.1f}%)")
    
    if very_long_gaps:
        print(f"\n🔍 POTENTIAL BACK-TO-BACK CANDIDATES:")
        print("These songs had unusually long gaps, possibly indicating multiple plays:")
        for song, gap_seconds, gap_str in very_long_gaps[:10]:
            print(f"   • {song['song']} ({gap_str})")


if __name__ == "__main__":
    main()