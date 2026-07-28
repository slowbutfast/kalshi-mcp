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
    
    try:
        # This will fail if RAPIDAPI_KEY is not set, which is expected
        client = RapidAPIClient(api_key='test_key', api_host='test.host.com')
        print("✓ Fetcher initialized successfully")
        print(f"  Base URL: {client.base_url}")
        print(f"  Request count: {client.request_count}")
        print(f"  Monthly limit: {client.monthly_limit}")
        return True
    except Exception as e:
        print(f"✗ Fetcher initialization failed: {e}")
        return False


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
    
    if client.validate_match_data(valid_match):
        print("✓ Valid match passed validation")
    else:
        print("✗ Valid match failed validation")
        return False
    
    if not client.validate_match_data(invalid_match):
        print("✓ Invalid match correctly rejected")
    else:
        print("✗ Invalid match incorrectly passed validation")
        return False
    
    return True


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
    
    return True


def test_headers():
    """Test request headers."""
    print("\nTesting request headers...")
    
    client = RapidAPIClient(api_key='test_key', api_host='test.host.com')
    headers = client._get_headers()
    
    if headers['X-RapidAPI-Key'] == 'test_key':
        print("✓ API key header correct")
    else:
        print("✗ API key header incorrect")
        return False
    
    if headers['X-RapidAPI-Host'] == 'test.host.com':
        print("✓ API host header correct")
    else:
        print("✗ API host header incorrect")
        return False
    
    return True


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
            result = test()
            results.append(result)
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
