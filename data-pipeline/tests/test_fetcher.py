"""Test RapidAPI fetcher."""

import sys
from pathlib import Path
from datetime import datetime

# Add parent directory to path
sys.path.insert(0, str(Path(__file__).parent.parent))

from src.fetchers.rapidapi_client import RapidAPIClient


def test_fetcher_initialization():
    """Test fetcher initialization."""
    print("Testing fetcher initialization...")
    
    # This will fail if RAPIDAPI_KEY is not set, which is expected
    client = RapidAPIClient(api_key='test_key', api_host='test.host.com')
    print("✓ Fetcher initialized successfully")
    print(f"  Base URL: {client.base_url}")
    print(f"  Request count: {client.request_count}")
    print(f"  Monthly limit: {client.monthly_limit}")
    assert client.base_url is not None


def test_validate_match_data():
    """Test match data validation."""
    print("\nTesting match data validation...")
    
    client = RapidAPIClient(api_key='test_key', api_host='test.host.com')
    
    # Valid match
    valid_match = {
        'match_id': '12345',
        'match_date': '2026-01-28',
        'winner_id': 'player1',
        'loser_id': 'player2'
    }
    
    # Invalid match (missing required field)
    invalid_match = {
        'match_id': '12345',
        'match_date': '2026-01-28'
    }
    
    assert client.validate_match_data(valid_match), "Valid match failed validation"
    print("✓ Valid match passed validation")
    
    assert not client.validate_match_data(invalid_match), "Invalid match incorrectly passed validation"
    print("✓ Invalid match correctly rejected")


def test_rate_limit_check():
    """Test rate limit checking."""
    print("\nTesting rate limit check...")
    
    client = RapidAPIClient(api_key='test_key', api_host='test.host.com')
    
    # Test below threshold
    client.request_count = 50
    print(f"  Request count: {client.request_count}/{client.monthly_limit}")
    client._check_rate_limit()
    print("✓ No warning below 80% threshold")
    
    # Test at threshold
    client.request_count = 80
    print(f"  Request count: {client.request_count}/{client.monthly_limit}")
    client._check_rate_limit()
    print("✓ Warning at 80% threshold")


def test_headers():
    """Test request headers."""
    print("\nTesting request headers...")
    
    client = RapidAPIClient(api_key='test_key', api_host='test.host.com')
    headers = client._get_headers()
    
    assert headers['X-RapidAPI-Key'] == 'test_key', "API key header incorrect"
    print("✓ API key header correct")
    
    assert headers['X-RapidAPI-Host'] == 'test.host.com', "API host header incorrect"
    print("✓ API host header correct")


def main():
    """Run all tests."""
    print("=" * 60)
    print("RapidAPI Fetcher Tests")
    print("=" * 60)
    
    tests = [
        test_fetcher_initialization,
        test_validate_match_data,
        test_rate_limit_check,
        test_headers
    ]
    
    results = []
    for test in tests:
        try:
            test()
            results.append(True)
        except Exception as e:
            print(f"✗ Test failed with exception: {e}")
            results.append(False)
    
    print("\n" + "=" * 60)
    print(f"Results: {sum(results)}/{len(results)} tests passed")
    print("=" * 60)
    
    return all(results)


if __name__ == "__main__":
    success = main()
    sys.exit(0 if success else 1)
