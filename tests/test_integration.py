"""
Integration tests for the Song Repeat Detector.
These tests run against the actual radio API to validate functionality.
"""

import os
import pytest
import requests
from datetime import datetime, timezone, timedelta
from unittest.mock import patch

# Only run integration tests if explicitly requested
pytestmark = pytest.mark.integration


class TestRadioAPIIntegration:
    """Test integration with the actual Rogers Digital Media API."""
    
    def test_radio_api_accessibility(self):
        """Test that the radio API is accessible and returns expected structure."""
        try:
            response = requests.get(
                "https://radio.rogersdigitalmedia.com/service/now_playing",
                timeout=10
            )
            response.raise_for_status()
            
            data = response.json()
            
            # Verify response structure
            assert isinstance(data, list), "API should return a list of stations"
            assert len(data) > 0, "API should return at least one station"
            
            # Look for CHTT station
            chtt_station = next((item for item in data if item.get("call_letters") == "CHTT"), None)
            
            if chtt_station:
                print("✅ CHTT station found in API response")
                assert "now_playing" in chtt_station, "CHTT should have now_playing data"
                
                now_playing = chtt_station["now_playing"]
                assert "artist" in now_playing, "now_playing should have artist"
                assert "title" in now_playing, "now_playing should have title"
                
                print(f"🎵 Current song: {now_playing['artist']} - {now_playing['title']}")
            else:
                pytest.skip("CHTT station not found in API response - may be temporarily unavailable")
                
        except requests.RequestException as e:
            pytest.skip(f"Radio API not accessible: {e}")
    
    def test_api_response_consistency(self):
        """Test that API responses are consistent over multiple calls."""
        responses = []
        
        try:
            # Make 3 calls with small delays
            for i in range(3):
                response = requests.get(
                    "https://radio.rogersdigitalmedia.com/service/now_playing",
                    timeout=10
                )
                response.raise_for_status()
                responses.append(response.json())
                
                if i < 2:  # Don't sleep after last request
                    import time
                    time.sleep(2)
            
            # Verify all responses have the same structure
            for response in responses:
                assert isinstance(response, list)
                station_letters = [item.get("call_letters") for item in response]
                assert "CHTT" in station_letters or len([s for s in station_letters if s]) > 0
                
        except requests.RequestException as e:
            pytest.skip(f"Radio API not accessible: {e}")


class TestTimeZoneHandling:
    """Test timezone calculations for Pacific Time."""
    
    def test_pacific_time_calculation(self):
        """Test that Pacific Time dates are calculated correctly."""
        # Test various UTC times and their PT equivalents
        test_cases = [
            # UTC time, expected PT date
            (datetime(2024, 1, 15, 2, 0, 0, tzinfo=timezone.utc), "2024-01-14"),  # 2 AM UTC = 6 PM PT previous day
            (datetime(2024, 1, 15, 8, 0, 0, tzinfo=timezone.utc), "2024-01-15"),  # 8 AM UTC = 12 AM PT same day
            (datetime(2024, 1, 15, 16, 0, 0, tzinfo=timezone.utc), "2024-01-15"), # 4 PM UTC = 8 AM PT same day
        ]
        
        for utc_time, expected_pt_date in test_cases:
            pt_time = utc_time + timedelta(hours=-8)  # UTC-8 for PT
            pt_date = pt_time.strftime("%Y-%m-%d")
            assert pt_date == expected_pt_date, f"UTC {utc_time} should be PT date {expected_pt_date}, got {pt_date}"
    
    def test_daylight_saving_awareness(self):
        """Test awareness of daylight saving time transitions."""
        # Note: This test documents DST but doesn't implement it
        # The current implementation uses fixed UTC-8
        
        # Standard Time (UTC-8): November - March
        winter_utc = datetime(2024, 1, 15, 8, 0, 0, tzinfo=timezone.utc)
        winter_pt = winter_utc + timedelta(hours=-8)
        assert winter_pt.strftime("%Y-%m-%d") == "2024-01-15"
        
        # Daylight Time (UTC-7): March - November  
        # NOTE: Current implementation doesn't handle DST automatically
        summer_utc = datetime(2024, 7, 15, 7, 0, 0, tzinfo=timezone.utc)
        summer_pt_fixed = summer_utc + timedelta(hours=-8)  # Current implementation
        summer_pt_dst = summer_utc + timedelta(hours=-7)    # Correct DST handling
        
        print(f"Summer UTC: {summer_utc}")
        print(f"Summer PT (fixed UTC-8): {summer_pt_fixed}")
        print(f"Summer PT (with DST): {summer_pt_dst}")


class TestEndToEndScenario:
    """Test complete end-to-end scenarios without external dependencies."""
    
    @patch('src.handler.send_sms_alert')
    @patch('src.handler.table')
    @patch('src.handler.requests.get')
    def test_first_play_scenario(self, mock_get, mock_table, mock_sms):
        """Test complete flow when a song is played for the first time."""
        # Setup mock API response
        mock_response = type('MockResponse', (), {
            'json': lambda: [
                {
                    "call_letters": "CHTT",
                    "now_playing": {
                        "artist": "Pink Floyd",
                        "title": "Wish You Were Here"
                    }
                }
            ],
            'raise_for_status': lambda: None
        })()
        mock_get.return_value = mock_response
        
        # Setup mock DynamoDB (no existing record)
        mock_table.get_item.return_value = {}
        mock_table.put_item.return_value = {}
        
        # Import and test
        from src.handler import lambda_handler
        result = lambda_handler({}, {})
        
        # Verify results
        assert result['statusCode'] == 200
        body = result['body']
        assert 'first_play' in body
        assert 'Pink Floyd – Wish You Were Here' in body
        
        # Verify database write occurred
        mock_table.put_item.assert_called_once()
        
        # Verify no SMS sent
        mock_sms.assert_not_called()
    
    @patch('src.handler.send_sms_alert')
    @patch('src.handler.table')
    @patch('src.handler.requests.get')
    def test_repeat_detection_scenario(self, mock_get, mock_table, mock_sms):
        """Test complete flow when a repeat is detected."""
        # Setup mock API response
        mock_response = type('MockResponse', (), {
            'json': lambda: [
                {
                    "call_letters": "CHTT",
                    "now_playing": {
                        "artist": "The Eagles",
                        "title": "Hotel California"
                    }
                }
            ],
            'raise_for_status': lambda: None
        })()
        mock_get.return_value = mock_response
        
        # Setup mock DynamoDB (existing record found)
        mock_table.get_item.return_value = {
            'Item': {
                'date': '2024-01-15',
                'song': 'the eagles – hotel california',
                'first_seen': 1705315200
            }
        }
        
        # Import and test
        from src.handler import lambda_handler
        result = lambda_handler({}, {})
        
        # Verify results
        assert result['statusCode'] == 200
        body = result['body']
        assert 'repeat_detected' in body
        assert 'The Eagles – Hotel California' in body
        
        # Verify SMS alert sent
        mock_sms.assert_called_once_with('The Eagles – Hotel California')
        
        # Verify no database write (repeat detected)
        mock_table.put_item.assert_not_called()


class TestErrorHandling:
    """Test error handling and resilience."""
    
    @patch('src.handler.requests.get')
    def test_api_timeout_handling(self, mock_get):
        """Test handling of API timeouts."""
        # Setup timeout error
        mock_get.side_effect = requests.Timeout("Connection timed out")
        
        from src.handler import lambda_handler
        result = lambda_handler({}, {})
        
        # Should handle gracefully and return error status
        assert result['statusCode'] == 200
        body = result['body']
        assert 'error' in body
    
    @patch('src.handler.table')
    @patch('src.handler.requests.get')
    def test_dynamodb_error_handling(self, mock_get, mock_table):
        """Test handling of DynamoDB errors."""
        # Setup successful API response
        mock_response = type('MockResponse', (), {
            'json': lambda: [{"call_letters": "CHTT", "now_playing": {"artist": "Test", "title": "Song"}}],
            'raise_for_status': lambda: None
        })()
        mock_get.return_value = mock_response
        
        # Setup DynamoDB error
        from botocore.exceptions import ClientError
        mock_table.get_item.side_effect = ClientError(
            {'Error': {'Code': 'ResourceNotFoundException'}},
            'GetItem'
        )
        
        from src.handler import lambda_handler
        result = lambda_handler({}, {})
        
        # Should handle gracefully
        assert result['statusCode'] == 200


# Run integration tests with: python -m pytest tests/test_integration.py -m integration -v
if __name__ == "__main__":
    pytest.main([__file__, "-v"])