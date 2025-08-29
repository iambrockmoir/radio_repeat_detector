#!/bin/bash

# Quick Database Monitor Script
# Usage: ./quick_monitor.sh [state|logs|monitor]

cd "/Users/moirb/Projects/Agentic/Swarm Testing/repeat_spotter_app"
source venv/bin/activate

# Load environment from .env
export $(cat .env | grep -v '^#' | xargs)

# Set default AWS region
export AWS_DEFAULT_REGION=us-west-2

echo "🔍 Song Repeat Detector - Database Monitor"
echo "=========================================="

case "${1:-state}" in
    "state")
        echo "📊 Current Database State:"
        python monitor_db.py state
        ;;
    "logs")
        echo "📋 Recent Lambda Logs:"
        npx serverless logs -f checker --startTime 30m
        ;;
    "monitor")
        echo "🔄 Starting real-time monitoring (Ctrl+C to stop):"
        python monitor_db.py monitor ${2:-30}
        ;;
    "live")
        echo "🚀 Live Dashboard - Database + Logs:"
        echo "Current State:"
        python monitor_db.py state
        echo ""
        echo "Recent Activity:"
        npx serverless logs -f checker --startTime 10m
        ;;
    *)
        echo "Usage: $0 [state|logs|monitor|live] [interval]"
        echo ""
        echo "Commands:"
        echo "  state   - Show current database state (default)"
        echo "  logs    - Show recent Lambda function logs"
        echo "  monitor - Real-time database monitoring"
        echo "  live    - Show both current state and recent logs"
        echo ""
        echo "Examples:"
        echo "  $0 state              # Current database state"
        echo "  $0 monitor 10         # Monitor every 10 seconds"
        echo "  $0 logs               # Recent Lambda logs"
        echo "  $0 live               # Complete dashboard"
        ;;
esac