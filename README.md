# Song Repeat Detector 🎵

**⚠️ ARCHIVED PROJECT - Contest Ended**

This AWS Lambda function was designed to monitor JACK 103.1 (CHTT-FM) for song repeats and send SMS alerts via Twilio for radio contest participation. The contest has ended and the project is now archived for reference.

## 🎯 Original Purpose

This tool was built to win radio station contests by detecting when JACK 103.1 replayed a song on the same day and instantly alerting a group of people so they could enter while the track was still on air.

## 🏗️ Architecture

- **AWS Lambda**: Checks for repeats every minute (triggered by CloudWatch Events)
- **DynamoDB**: Stores daily song plays with automatic TTL cleanup after 2 days  
- **Twilio**: Sends SMS alerts to configured phone numbers
- **CloudWatch Events**: Triggers Lambda function on 1-minute schedule

## 🚀 Quick Start

### Prerequisites

1. **AWS Account** with CLI configured
2. **Twilio Account** with phone number
3. **Node.js 18+** and **Python 3.12**
4. **Serverless Framework**: `npm install -g serverless`

### Environment Setup

1. **Clone and install dependencies:**
   ```bash
   git clone <this-repo>
   cd repeat_spotter_app
   npm install
   ```

2. **Configure environment variables:**
   ```bash
   cp .env.example .env
   # Edit .env with your Twilio credentials and phone numbers
   ```

3. **Deploy to AWS:**
   ```bash
   export $(cat .env | xargs)  # Load environment variables
   serverless deploy
   ```

### Environment Variables

| Variable | Description | Example |
|----------|-------------|---------|
| `TWILIO_SID` | Twilio Account SID | `AC123...` |
| `TWILIO_TOKEN` | Twilio Auth Token | `abc123...` |
| `FROM_NUMBER` | Twilio phone number | `+15551234567` |
| `TO_NUMBERS` | Comma-separated alert recipients | `+15559876543,+15555555555` |

## 🧪 Testing

```bash
# Install test dependencies
pip install pytest pytest-mock boto3 requests twilio

# Run all tests
npm test
# or
python -m pytest tests/ -v

# Test single function locally
serverless invoke -f checker

# View logs
serverless logs -f checker -t
```

## 📊 Monitoring

- **CloudWatch Logs**: All execution logs and errors
- **CloudWatch Metrics**: Lambda invocations, duration, errors
- **DynamoDB Metrics**: Read/write capacity usage

## 💰 Cost Estimation

**AWS (Free Tier):**
- Lambda: ~0.038 GB-seconds/day (well under 400,000 limit)
- DynamoDB: ~300 operations/day (under 25 RCU/WCU limit)
- CloudWatch: Minimal logging costs

**Variable Costs:**
- Twilio SMS: ~$0.0075 per message in North America

**Total: $0/month AWS + SMS costs only**

## 🔧 Configuration

### Serverless Framework

The `serverless.yml` configures:
- Lambda function with 1-minute CloudWatch trigger
- DynamoDB table with TTL auto-cleanup
- IAM permissions (least privilege)
- Environment variable injection

### Song Detection Logic

1. **Fetch**: Pull current song from Rogers Digital Media API
2. **Normalize**: Create song ID as `"artist – title"` (case-insensitive)
3. **Check**: Query DynamoDB for today's plays
4. **Action**:
   - **First play**: Store in database
   - **Repeat**: Send SMS alert to all configured numbers

### Time Zone Handling

Uses Pacific Time (UTC-8) to align with radio station's local schedule. Day boundaries reset at midnight PT.

## 🛠️ Development

### Project Structure

```
repeat_spotter_app/
├── src/
│   └── handler.py          # Main Lambda function
├── tests/
│   └── test_handler.py     # Comprehensive test suite
├── sparc/                  # Original specification docs
├── serverless.yml          # AWS infrastructure config
├── requirements.txt        # Python dependencies
└── package.json           # Node.js scripts
```

### Adding Features

The SPARC docs outline future enhancements:
- More frequent polling (5-second intervals)
- Web dashboard for monitoring
- Historical analytics with S3/Athena
- Exponential backoff and DLQ for robustness

### Debugging

```bash
# Check recent executions
aws logs describe-log-groups --log-group-name-prefix /aws/lambda/song-repeat

# View specific log stream
aws logs get-log-events --log-group-name /aws/lambda/song-repeat-detector-dev-checker --log-stream-name [stream-name]

# Test API endpoint manually
curl "https://radio.rogersdigitalmedia.com/service/now_playing" | jq '.[] | select(.call_letters == "CHTT")'
```

## 🚨 Troubleshooting

### Common Issues

1. **"CHTT not found"**: Radio API structure changed
2. **DynamoDB access denied**: Check IAM permissions in serverless.yml
3. **Twilio SMS failed**: Verify phone number format (+1XXXXXXXXXX)
4. **Lambda timeout**: Increase timeout in serverless.yml (currently 30s)

### Logs to Monitor

- `✅ First play recorded`: Normal operation
- `🔁 REPEAT DETECTED`: Alert triggered
- `❌ Error messages`: Require investigation

## 📝 License

MIT License - Feel free to modify for other radio stations or contest types.

---

## 📚 Project History

This project was built using Claude Flow Swarm for advanced AI-driven development with parallel orchestration. It served as a contest entry tool that successfully monitored radio station song repeats.

**Final Status**: Project completed and archived after contest ended.

**⚡ Originally Generated by Claude Flow Swarm** - Advanced AI-driven development with parallel orchestration