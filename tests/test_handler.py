import json
import os
import pytest
from datetime import datetime, timezone, timedelta
from unittest.mock import Mock, patch, MagicMock

# Set up test environment variables
os.environ.update({
    'TWILIO_SID': 'test_sid',
    'TWILIO_TOKEN': 'test_token',
    'FROM_NUMBER': '+15551234567',
    'TO_NUMBERS': '+15559876543,+15555555555',
    'TZ_OFFSET': '-8',
    'TABLE_NAME': 'test-song-plays'
})

from src.handler import (
    lambda_handler,
    fetch_now_playing,
    is_repeat,
    record_song_play,
    send_sms_alert
)


class TestLambdaHandler:
    """Test the main lambda handler function."""
    
    @patch('src.handler.send_sms_alert')
    @patch('src.handler.is_repeat')
    @patch('src.handler.fetch_now_playing')
    def test_lambda_handler_repeat_detected(self, mock_fetch, mock_is_repeat, mock_send_sms):
        """Test lambda handler when a repeat is detected."""
        # Setup
        mock_fetch.return_value = {'artist': 'The Beatles', 'title': 'Hey Jude'}
        mock_is_repeat.return_value = True
        
        # Execute
        result = lambda_handler({}, {})
        
        # Verify
        assert result['statusCode'] == 200
        body = json.loads(result['body'])
        assert body['status'] == 'repeat_detected'
        assert body['song'] == 'The Beatles – Hey Jude'
        mock_send_sms.assert_called_once_with('The Beatles – Hey Jude')
    
    @patch('src.handler.record_song_play')
    @patch('src.handler.is_repeat')
    @patch('src.handler.fetch_now_playing')
    def test_lambda_handler_first_play(self, mock_fetch, mock_is_repeat, mock_record):
        """Test lambda handler when song is first play of the day."""
        # Setup
        mock_fetch.return_value = {'artist': 'Queen', 'title': 'Bohemian Rhapsody'}
        mock_is_repeat.return_value = False
        
        # Execute
        result = lambda_handler({}, {})
        
        # Verify
        assert result['statusCode'] == 200
        body = json.loads(result['body'])
        assert body['status'] == 'first_play'
        assert body['song'] == 'Queen – Bohemian Rhapsody'
        mock_record.assert_called_once()
    
    @patch('src.handler.fetch_now_playing')
    def test_lambda_handler_fetch_error(self, mock_fetch):
        """Test lambda handler when fetching radio data fails."""
        # Setup
        mock_fetch.return_value = None
        
        # Execute
        result = lambda_handler({}, {})
        
        # Verify
        assert result['statusCode'] == 200
        body = json.loads(result['body'])
        assert body['status'] == 'error'


class TestFetchNowPlaying:
    """Test the radio API fetching functionality."""
    
    @patch('src.handler.requests.get')
    def test_fetch_now_playing_success(self, mock_get):
        """Test successful fetching of now playing data."""
        # Setup
        mock_response = Mock()
        mock_response.json.return_value = [
            {
                "call_letters": "CHTT",
                "now_playing": {
                    "artist": "Led Zeppelin",
                    "title": "Stairway to Heaven"
                }
            }
        ]
        mock_get.return_value = mock_response
        
        # Execute
        result = fetch_now_playing()
        
        # Verify
        assert result == {'artist': 'Led Zeppelin', 'title': 'Stairway to Heaven'}
        mock_get.assert_called_once_with(
            "https://radio.rogersdigitalmedia.com/service/now_playing",
            timeout=10
        )
    
    @patch('src.handler.requests.get')
    def test_fetch_now_playing_station_not_found(self, mock_get):
        """Test when CHTT station is not in the API response."""
        # Setup
        mock_response = Mock()
        mock_response.json.return_value = [
            {
                "call_letters": "OTHER",
                "now_playing": {"artist": "Some Artist", "title": "Some Song"}
            }
        ]
        mock_get.return_value = mock_response
        
        # Execute
        result = fetch_now_playing()
        
        # Verify
        assert result is None
    
    @patch('src.handler.requests.get')
    def test_fetch_now_playing_http_error(self, mock_get):
        """Test handling of HTTP errors."""
        # Setup
        mock_get.side_effect = Exception("Connection failed")
        
        # Execute
        result = fetch_now_playing()
        
        # Verify
        assert result is None


class TestDynamoDBOperations:
    """Test DynamoDB interaction functions."""
    
    @patch('src.handler.table')
    def test_is_repeat_true(self, mock_table):
        """Test is_repeat when song exists in database."""
        # Setup
        mock_table.get_item.return_value = {'Item': {'date': '2024-01-01', 'song': 'test'}}
        
        # Execute
        result = is_repeat('2024-01-01', 'test song')
        
        # Verify
        assert result is True
        mock_table.get_item.assert_called_once_with(
            Key={'date': '2024-01-01', 'song': 'test song'}
        )
    
    @patch('src.handler.table')
    def test_is_repeat_false(self, mock_table):
        """Test is_repeat when song doesn't exist in database."""
        # Setup
        mock_table.get_item.return_value = {}
        
        # Execute
        result = is_repeat('2024-01-01', 'new song')
        
        # Verify
        assert result is False
    
    @patch('src.handler.table')
    def test_record_song_play(self, mock_table):
        """Test recording a song play in DynamoDB."""
        # Setup
        timestamp = datetime(2024, 1, 1, 12, 0, 0, tzinfo=timezone.utc)
        
        # Execute
        record_song_play('2024-01-01', 'test song', timestamp)
        
        # Verify
        mock_table.put_item.assert_called_once()
        call_args = mock_table.put_item.call_args[1]['Item']
        assert call_args['date'] == '2024-01-01'
        assert call_args['song'] == 'test song'
        assert call_args['first_seen'] == int(timestamp.timestamp())
        assert call_args['ttl'] == int(timestamp.timestamp()) + (2 * 24 * 60 * 60)


class TestSMSFunctionality:
    """Test Twilio SMS integration."""
    
    @patch('src.handler.twilio_client')
    def test_send_sms_alert_success(self, mock_client):
        """Test successful SMS sending."""
        # Setup
        mock_message = Mock()
        mock_message.sid = 'test_sid_123'
        mock_client.messages.create.return_value = mock_message
        
        # Execute
        send_sms_alert('Test Artist – Test Song')
        
        # Verify
        assert mock_client.messages.create.call_count == 2  # Two phone numbers
        
        # Check first call
        first_call = mock_client.messages.create.call_args_list[0][1]
        assert first_call['body'] == '🔁 Repeat detected: Test Artist – Test Song'
        assert first_call['from_'] == '+15551234567'
        assert first_call['to'] == '+15559876543'
    
    @patch('src.handler.twilio_client')
    def test_send_sms_alert_partial_failure(self, mock_client):
        """Test SMS sending with partial failures."""
        # Setup - first call succeeds, second fails
        mock_message = Mock()
        mock_message.sid = 'test_sid_123'
        mock_client.messages.create.side_effect = [mock_message, Exception("SMS failed")]
        
        # Execute - should not raise exception
        send_sms_alert('Test Song')
        
        # Verify both attempts were made
        assert mock_client.messages.create.call_count == 2


@pytest.fixture
def sample_lambda_event():
    """Sample CloudWatch Events event for testing."""
    return {
        "id": "cdc73f9d-aea9-11e3-9d5a-835b769c0d9c",
        "detail-type": "Scheduled Event",
        "source": "aws.events",
        "account": "123456789012",
        "time": "1970-01-01T00:00:00Z",
        "region": "us-west-2",
        "detail": {}
    }


@pytest.fixture
def sample_lambda_context():
    """Sample Lambda context for testing."""
    context = Mock()
    context.function_name = "song-repeat-detector-dev-checker"
    context.memory_limit_in_mb = 128
    context.invoked_function_arn = "arn:aws:lambda:us-west-2:123456789012:function:test"
    context.aws_request_id = "test-request-id"
    return context