#!/usr/bin/env python3
"""
Real-time DynamoDB monitor for Song Repeat Detector.
Shows all database writes and current state.
"""

import json
import time
import boto3
from datetime import datetime, timezone, timedelta
from typing import Dict, Any, List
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
    now_pt = now_utc + timedelta(hours=-8)  # Pacific Time UTC-8
    return now_pt.strftime("%Y-%m-%d")


def format_timestamp(timestamp) -> str:
    """Format Unix timestamp to readable PT time."""
    # Handle DynamoDB Decimal type
    timestamp_int = int(timestamp) if timestamp else 0
    if timestamp_int == 0:
        return "Unknown"
    dt = datetime.fromtimestamp(timestamp_int, tz=timezone.utc) + timedelta(hours=-8)
    return dt.strftime("%I:%M:%S %p PT")


def get_all_records_for_date(date: str) -> List[Dict[str, Any]]:
    """Get all database records for a specific date."""
    try:
        # Use query with date as partition key
        response = table.query(
            KeyConditionExpression='#date = :date',
            ExpressionAttributeNames={'#date': 'date'},
            ExpressionAttributeValues={':date': date}
        )
        return response.get('Items', [])
    except Exception as e:
        print(f"❌ Error querying database: {e}")
        return []


def display_current_state(date: str) -> Dict[str, Any]:
    """Display current database state for monitoring."""
    records = get_all_records_for_date(date)
    
    state = {
        'date': date,
        'total_records': len(records),
        'songs_played': [],
        'last_song': None,
        'repeat_found': None,
        'monitoring_active': True
    }
    
    print(f"\n📊 DATABASE STATE FOR {date}")
    print("=" * 60)
    
    if not records:
        print("🆕 No records yet - fresh start!")
        return state
    
    # Categorize records
    for record in records:
        song_key = record.get('song', '')
        
        if song_key.startswith('LAST_SONG_'):
            state['last_song'] = {
                'song': record.get('actual_song', ''),
                'updated_at': format_timestamp(record.get('updated_at', 0))
            }
            print(f"🎵 Last Song Tracked: {record.get('actual_song', 'Unknown')}")
            print(f"   Updated: {format_timestamp(record.get('updated_at', 0))}")
            
        elif song_key.startswith('REPEAT_FOUND_'):
            state['repeat_found'] = {
                'song': record.get('repeat_song', ''),
                'found_at': format_timestamp(record.get('found_at', 0))
            }
            state['monitoring_active'] = False
            print(f"🔁 REPEAT FOUND: {record.get('repeat_song', 'Unknown')}")
            print(f"   Found at: {format_timestamp(record.get('found_at', 0))}")
            print(f"   🛑 MONITORING HALTED FOR TODAY")
            
        else:
            # Regular song record
            song_info = {
                'song': song_key,
                'first_seen': format_timestamp(record.get('first_seen', 0)),
                'ttl': record.get('ttl', 0)
            }
            state['songs_played'].append(song_info)
    
    # Display songs played
    if state['songs_played']:
        print(f"\n🎼 SONGS PLAYED TODAY ({len(state['songs_played'])} total):")
        for i, song in enumerate(state['songs_played'], 1):
            print(f"   {i:2d}. {song['song']}")
            print(f"       First played: {song['first_seen']}")
    
    # Status summary
    print(f"\n📈 SUMMARY:")
    print(f"   Songs recorded: {len(state['songs_played'])}")
    print(f"   Monitoring: {'🛑 HALTED' if not state['monitoring_active'] else '✅ ACTIVE'}")
    print(f"   Next check: {'Tomorrow 8am PT' if not state['monitoring_active'] else 'Every minute'}")
    
    return state


def monitor_realtime(interval: int = 30):
    """Monitor database changes in real-time."""
    print("🔍 STARTING REAL-TIME DATABASE MONITOR")
    print("=" * 60)
    print("Press Ctrl+C to stop monitoring")
    
    last_record_count = 0
    
    try:
        while True:
            current_date = get_current_pt_date()
            current_time = datetime.now().strftime("%I:%M:%S %p")
            
            print(f"\n⏰ {current_time} - Checking database...")
            
            state = display_current_state(current_date)
            
            # Check for changes
            if state['total_records'] != last_record_count:
                if state['total_records'] > last_record_count:
                    print(f"\n🆕 NEW ACTIVITY! {state['total_records'] - last_record_count} new record(s)")
                    
                    # Check what changed
                    if state['repeat_found']:
                        print(f"🚨 REPEAT DETECTED: {state['repeat_found']['song']}")
                        print(f"📱 SMS should have been sent!")
                        
                last_record_count = state['total_records']
            else:
                print("📊 No new database activity")
            
            print(f"\n⏳ Next check in {interval} seconds... (Ctrl+C to stop)")
            time.sleep(interval)
            
    except KeyboardInterrupt:
        print("\n\n👋 Monitoring stopped by user")
    except Exception as e:
        print(f"\n❌ Monitor error: {e}")


def show_lambda_logs():
    """Show recent Lambda function logs."""
    try:
        import subprocess
        print("\n📋 RECENT LAMBDA LOGS:")
        print("=" * 40)
        
        # Get the project directory
        script_dir = os.path.dirname(os.path.abspath(__file__))
        
        result = subprocess.run([
            'npx', 'serverless', 'logs', '-f', 'checker', '--startTime', '10m'
        ], cwd=script_dir, capture_output=True, text=True, timeout=30)
        
        if result.returncode == 0:
            print(result.stdout)
        else:
            print(f"❌ Could not fetch logs: {result.stderr}")
            
    except Exception as e:
        print(f"❌ Error fetching logs: {e}")


def main():
    """Main monitoring interface."""
    import sys
    
    if len(sys.argv) > 1:
        command = sys.argv[1].lower()
        
        if command == 'state':
            # Show current state once
            current_date = get_current_pt_date()
            display_current_state(current_date)
            
        elif command == 'logs':
            # Show Lambda logs
            show_lambda_logs()
            
        elif command == 'monitor':
            # Real-time monitoring
            interval = int(sys.argv[2]) if len(sys.argv) > 2 else 30
            monitor_realtime(interval)
            
        else:
            print(f"❌ Unknown command: {command}")
            print("Usage: python monitor_db.py [state|logs|monitor] [interval]")
    else:
        # Default: show current state
        current_date = get_current_pt_date()
        display_current_state(current_date)


if __name__ == "__main__":
    main()