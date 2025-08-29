#!/usr/bin/env python3
"""
Deployment validation script for Song Repeat Detector.
Validates the deployed AWS infrastructure and functionality.
"""

import json
import os
import sys
import boto3
import requests
from datetime import datetime
from typing import Dict, Any, List, Optional


def main():
    """Main validation routine."""
    print("🔍 Validating Song Repeat Detector deployment...")
    print("=" * 60)
    
    # Run all validation checks
    checks = [
        validate_aws_credentials,
        validate_lambda_function,
        validate_dynamodb_table,
        validate_cloudwatch_rule,
        validate_iam_permissions,
        validate_environment_variables,
        test_lambda_execution,
        test_radio_api_connectivity,
        validate_twilio_configuration
    ]
    
    passed = 0
    failed = 0
    
    for check in checks:
        try:
            result = check()
            if result:
                print(f"✅ {check.__name__}: PASSED")
                passed += 1
            else:
                print(f"❌ {check.__name__}: FAILED")
                failed += 1
        except Exception as e:
            print(f"❌ {check.__name__}: ERROR - {str(e)}")
            failed += 1
        print()
    
    # Summary
    total = passed + failed
    print("=" * 60)
    print(f"📊 Validation Summary: {passed}/{total} checks passed")
    
    if failed == 0:
        print("🎉 All validations passed! Deployment is ready.")
        return 0
    else:
        print(f"⚠️  {failed} validation(s) failed. Review issues above.")
        return 1


def validate_aws_credentials() -> bool:
    """Validate AWS credentials are configured and working."""
    try:
        sts = boto3.client('sts')
        identity = sts.get_caller_identity()
        print(f"   AWS Account: {identity['Account']}")
        print(f"   User/Role: {identity['Arn'].split('/')[-1]}")
        return True
    except Exception as e:
        print(f"   Error: {e}")
        return False


def validate_lambda_function() -> bool:
    """Validate Lambda function exists and is properly configured."""
    try:
        lambda_client = boto3.client('lambda')
        
        # Find the function (name includes stage)
        functions = lambda_client.list_functions()['Functions']
        checker_functions = [f for f in functions if 'checker' in f['FunctionName']]
        
        if not checker_functions:
            print("   No checker function found")
            return False
        
        func = checker_functions[0]  # Take the first match
        function_name = func['FunctionName']
        
        print(f"   Function: {function_name}")
        print(f"   Runtime: {func['Runtime']}")
        print(f"   Memory: {func['MemorySize']} MB")
        print(f"   Timeout: {func['Timeout']} seconds")
        
        # Check environment variables
        env_vars = func.get('Environment', {}).get('Variables', {})
        required_vars = ['TABLE_NAME', 'TZ_OFFSET', 'TWILIO_SID', 'FROM_NUMBER', 'TO_NUMBERS']
        
        missing_vars = [var for var in required_vars if var not in env_vars]
        if missing_vars:
            print(f"   Missing environment variables: {missing_vars}")
            return False
        
        print(f"   Environment variables: {len(env_vars)} configured")
        return True
        
    except Exception as e:
        print(f"   Error: {e}")
        return False


def validate_dynamodb_table() -> bool:
    """Validate DynamoDB table exists with correct configuration."""
    try:
        dynamodb = boto3.client('dynamodb')
        
        # Find table (name includes stage)
        tables = dynamodb.list_tables()['TableNames']
        song_tables = [t for t in tables if 'song-plays' in t]
        
        if not song_tables:
            print("   No song-plays table found")
            return False
        
        table_name = song_tables[0]
        table_info = dynamodb.describe_table(TableName=table_name)['Table']
        
        print(f"   Table: {table_name}")
        print(f"   Status: {table_info['TableStatus']}")
        print(f"   Billing Mode: {table_info['BillingModeSummary']['BillingMode']}")
        
        # Check key schema
        key_schema = {item['AttributeName']: item['KeyType'] for item in table_info['KeySchema']}
        expected_keys = {'date': 'HASH', 'song': 'RANGE'}
        
        if key_schema != expected_keys:
            print(f"   Incorrect key schema: {key_schema} (expected: {expected_keys})")
            return False
        
        # Check TTL configuration
        ttl_info = dynamodb.describe_time_to_live(TableName=table_name)
        ttl_status = ttl_info['TimeToLiveDescription']['TimeToLiveStatus']
        
        if ttl_status != 'ENABLED':
            print(f"   TTL not enabled (status: {ttl_status})")
            return False
        
        print(f"   TTL: {ttl_status} on 'ttl' attribute")
        return True
        
    except Exception as e:
        print(f"   Error: {e}")
        return False


def validate_cloudwatch_rule() -> bool:
    """Validate CloudWatch Events rule for scheduling."""
    try:
        events = boto3.client('events')
        
        # List rules and find the checker rule
        rules = events.list_rules()['Rules']
        checker_rules = [r for r in rules if 'checker' in r.get('Name', '')]
        
        if not checker_rules:
            print("   No CloudWatch rule found for checker")
            return False
        
        rule = checker_rules[0]
        rule_name = rule['Name']
        
        print(f"   Rule: {rule_name}")
        print(f"   State: {rule['State']}")
        print(f"   Schedule: {rule['ScheduleExpression']}")
        
        if rule['State'] != 'ENABLED':
            print("   Rule is not enabled")
            return False
        
        if 'rate(1 minute)' not in rule['ScheduleExpression']:
            print("   Incorrect schedule expression")
            return False
        
        # Check targets
        targets = events.list_targets_by_rule(Rule=rule_name)['Targets']
        if not targets:
            print("   No targets configured for rule")
            return False
        
        print(f"   Targets: {len(targets)} configured")
        return True
        
    except Exception as e:
        print(f"   Error: {e}")
        return False


def validate_iam_permissions() -> bool:
    """Validate IAM role has necessary permissions."""
    try:
        lambda_client = boto3.client('lambda')
        
        # Get the Lambda function's role
        functions = lambda_client.list_functions()['Functions']
        checker_functions = [f for f in functions if 'checker' in f['FunctionName']]
        
        if not checker_functions:
            print("   No checker function found")
            return False
        
        func = checker_functions[0]
        role_arn = func['Role']
        role_name = role_arn.split('/')[-1]
        
        print(f"   IAM Role: {role_name}")
        
        # This is a basic check - full permission validation would require more complex IAM analysis
        iam = boto3.client('iam')
        
        try:
            role_info = iam.get_role(RoleName=role_name)
            print(f"   Role exists and is accessible")
            return True
        except iam.exceptions.NoSuchEntityException:
            print(f"   Role {role_name} not found")
            return False
        
    except Exception as e:
        print(f"   Error: {e}")
        return False


def validate_environment_variables() -> bool:
    """Validate all required environment variables are set."""
    try:
        lambda_client = boto3.client('lambda')
        
        functions = lambda_client.list_functions()['Functions']
        checker_functions = [f for f in functions if 'checker' in f['FunctionName']]
        
        if not checker_functions:
            print("   No checker function found")
            return False
        
        env_vars = checker_functions[0].get('Environment', {}).get('Variables', {})
        
        required_vars = {
            'TABLE_NAME': 'DynamoDB table name',
            'TZ_OFFSET': 'Timezone offset',
            'TWILIO_SID': 'Twilio Account SID',
            'TWILIO_TOKEN': 'Twilio Auth Token',
            'FROM_NUMBER': 'Twilio phone number',
            'TO_NUMBERS': 'Alert recipient numbers'
        }
        
        all_present = True
        for var, description in required_vars.items():
            if var in env_vars and env_vars[var]:
                print(f"   ✓ {var}: configured")
            else:
                print(f"   ✗ {var}: missing ({description})")
                all_present = False
        
        return all_present
        
    except Exception as e:
        print(f"   Error: {e}")
        return False


def test_lambda_execution() -> bool:
    """Test Lambda function execution."""
    try:
        lambda_client = boto3.client('lambda')
        
        functions = lambda_client.list_functions()['Functions']
        checker_functions = [f for f in functions if 'checker' in f['FunctionName']]
        
        if not checker_functions:
            print("   No checker function found")
            return False
        
        function_name = checker_functions[0]['FunctionName']
        
        # Invoke the function
        response = lambda_client.invoke(
            FunctionName=function_name,
            InvocationType='RequestResponse'
        )
        
        # Check response
        status_code = response['ResponseMetadata']['HTTPStatusCode']
        if status_code != 200:
            print(f"   Invoke failed with status {status_code}")
            return False
        
        # Parse payload
        payload = json.loads(response['Payload'].read())
        
        if 'errorMessage' in payload:
            print(f"   Function error: {payload['errorMessage']}")
            return False
        
        print(f"   Function executed successfully")
        print(f"   Response: {payload.get('statusCode', 'N/A')}")
        
        # Try to parse the body if present
        if 'body' in payload:
            try:
                body = json.loads(payload['body'])
                status = body.get('status', 'unknown')
                print(f"   Status: {status}")
            except:
                pass
        
        return True
        
    except Exception as e:
        print(f"   Error: {e}")
        return False


def test_radio_api_connectivity() -> bool:
    """Test connectivity to the radio station API."""
    try:
        response = requests.get(
            "https://radio.rogersdigitalmedia.com/service/now_playing",
            timeout=10
        )
        response.raise_for_status()
        
        data = response.json()
        
        # Look for CHTT station
        chtt_data = next((item for item in data if item.get("call_letters") == "CHTT"), None)
        
        if chtt_data:
            now_playing = chtt_data.get("now_playing", {})
            artist = now_playing.get("artist", "")
            title = now_playing.get("title", "")
            
            print(f"   Radio API accessible")
            print(f"   CHTT station found")
            if artist and title:
                print(f"   Current song: {artist} - {title}")
            return True
        else:
            print("   CHTT station not found in API response")
            return False
            
    except Exception as e:
        print(f"   Error: {e}")
        return False


def validate_twilio_configuration() -> bool:
    """Validate Twilio configuration (without sending SMS)."""
    try:
        lambda_client = boto3.client('lambda')
        
        functions = lambda_client.list_functions()['Functions']
        checker_functions = [f for f in functions if 'checker' in f['FunctionName']]
        
        if not checker_functions:
            print("   No checker function found")
            return False
        
        env_vars = checker_functions[0].get('Environment', {}).get('Variables', {})
        
        twilio_sid = env_vars.get('TWILIO_SID', '')
        from_number = env_vars.get('FROM_NUMBER', '')
        to_numbers = env_vars.get('TO_NUMBERS', '')
        
        # Basic format validation
        issues = []
        
        if not twilio_sid.startswith('AC'):
            issues.append("TWILIO_SID should start with 'AC'")
        
        if not from_number.startswith('+'):
            issues.append("FROM_NUMBER should start with '+'")
        
        if not to_numbers or ',' not in to_numbers:
            if not to_numbers.startswith('+'):
                issues.append("TO_NUMBERS should be comma-separated phone numbers starting with '+'")
        
        if issues:
            for issue in issues:
                print(f"   ✗ {issue}")
            return False
        
        print(f"   Twilio SID format: valid")
        print(f"   From number format: valid") 
        print(f"   To numbers: {len(to_numbers.split(','))} configured")
        
        return True
        
    except Exception as e:
        print(f"   Error: {e}")
        return False


if __name__ == "__main__":
    sys.exit(main())