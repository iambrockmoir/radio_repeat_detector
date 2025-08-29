#!/bin/bash

# Song Repeat Detector - Deployment Script
# Deploys the complete serverless stack to AWS

set -e  # Exit on any error

echo "🚀 Starting deployment of Song Repeat Detector..."

# Check for required tools
command -v serverless >/dev/null 2>&1 || { echo "❌ Serverless Framework not installed. Run: npm install -g serverless"; exit 1; }
command -v aws >/dev/null 2>&1 || { echo "❌ AWS CLI not installed"; exit 1; }
command -v python3 >/dev/null 2>&1 || { echo "❌ Python 3 not installed"; exit 1; }

# Check for .env file
if [ ! -f .env ]; then
    echo "❌ .env file not found. Copy .env.example and configure your settings."
    exit 1
fi

# Load environment variables
echo "📋 Loading environment variables..."
export $(cat .env | grep -v '^#' | xargs)

# Validate required environment variables
required_vars=("TWILIO_SID" "TWILIO_TOKEN" "FROM_NUMBER" "TO_NUMBERS")
for var in "${required_vars[@]}"; do
    if [ -z "${!var}" ]; then
        echo "❌ Missing required environment variable: $var"
        exit 1
    fi
done

echo "✅ Environment variables validated"

# Check AWS credentials
echo "🔐 Checking AWS credentials..."
aws sts get-caller-identity > /dev/null || { 
    echo "❌ AWS credentials not configured. Run: aws configure"; 
    exit 1; 
}
echo "✅ AWS credentials valid"

# Install Node.js dependencies
echo "📦 Installing Node.js dependencies..."
npm install

# Install Python dependencies (for testing)
echo "🐍 Installing Python dependencies..."
pip3 install -r requirements.txt pytest pytest-mock

# Run tests
echo "🧪 Running tests..."
python3 -m pytest tests/ -v || {
    echo "❌ Tests failed. Fix issues before deploying."
    exit 1
}
echo "✅ All tests passed"

# Deploy to AWS
echo "☁️ Deploying to AWS..."
serverless deploy

# Get deployment info
echo ""
echo "🎉 Deployment completed successfully!"
echo ""
echo "📊 Stack Information:"
serverless info

# Test the deployed function
echo ""
echo "🔍 Testing deployed function..."
serverless invoke -f checker

echo ""
echo "✅ Deployment and validation complete!"
echo ""
echo "📝 Next steps:"
echo "   1. Monitor logs: serverless logs -f checker -t"
echo "   2. Check CloudWatch Events rule is enabled"
echo "   3. Verify Twilio phone numbers are correct"
echo "   4. Monitor first few executions for any issues"
echo ""
echo "💰 Cost: This should run within AWS free tier limits"
echo "   - Lambda: ~0.038 GB-seconds/day"
echo "   - DynamoDB: ~300 operations/day"  
echo "   - Only variable cost is Twilio SMS (~$0.0075/message)"