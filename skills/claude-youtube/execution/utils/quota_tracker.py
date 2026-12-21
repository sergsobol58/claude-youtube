"""
YouTube Data API v3 quota tracker.

Default daily limits (reset at midnight Pacific Time):
    search.list    100 calls, own bucket, 1 per call
    videos.insert  100 calls, own bucket, 1 per call
    everything else shares 10,000 units; *.list costs 1 unit per call
    (captions.list costs 50)

The cost is per API call, not per item returned: one videos.list call for
50 IDs costs 1 unit.
Source: https://developers.google.com/youtube/v3/determine_quota_cost

Usage:
    python execution/utils/quota_tracker.py --check
    python execution/utils/quota_tracker.py --can-afford search.list --count 3
    python execution/utils/quota_tracker.py --consume videos.list
    python execution/utils/quota_tracker.py --reset
"""

import argparse
import json
import sys
from datetime import datetime, timedelta, timezone
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from utils.paths import cache_dir, read_json, write_json

SHARED = "shared"
LIMITS = {SHARED: 10000, "search.list": 100, "videos.insert": 100}
WARN_THRESHOLD = 0.80

OPERATION_COSTS = {
    "search.list": 1,
    "videos.insert": 1,
    "videos.list": 1,
    "channels.list": 1,
    "playlistItems.list": 1,
    "commentThreads.list": 1,
    "playlists.list": 1,
    "captions.list": 50,
}

_memory = {}  # used when the cache directory is not writable


def _pacific_date():
    """Return the current date in Pacific Time."""
    now = datetime.now(timezone.utc)
    try:
        from zoneinfo import ZoneInfo
        return now.astimezone(ZoneInfo("America/Los_Angeles")).strftime("%Y-%m-%d")
    except Exception:  # Python < 3.9 or no timezone data: fixed PST
        return (now - timedelta(hours=8)).strftime("%Y-%m-%d")


def _quota_file():
    return cache_dir() / f"quota_v2_{_pacific_date()}.json"


def _load_quota():
    today = _pacific_date()
    if _memory.get("date") == today:
        return _memory
    data = read_json(_quota_file())
    if not data or "used" not in data:
        data = {"date": today, "used": {}, "operations": {}}
    return data


def _save_quota(data):
    if not write_json(_quota_file(), data):
        _memory.clear()
        _memory.update(data)


def bucket_for(operation):
    """Return the quota bucket an operation draws from."""
    return operation if operation in LIMITS else SHARED


def check_quota(operation=None, count=1):
    """Return usage per bucket and, for an operation, whether it fits."""
    data = _load_quota()
    result = {"date": data["date"], "buckets": {}}
    warnings = []
    for name, limit in LIMITS.items():
        used = data["used"].get(name, 0)
        result["buckets"][name] = {"used": used, "limit": limit, "remaining": limit - used}
        if used >= limit * WARN_THRESHOLD:
            warnings.append(f"{name}: {limit - used} of {limit} left today.")
    if warnings:
        result["warning"] = " ".join(warnings)

    if operation:
        if operation not in OPERATION_COSTS:
            result["error"] = f"Unknown operation '{operation}'."
            result["can_execute"] = False
            return result
        bucket = bucket_for(operation)
        cost = OPERATION_COSTS[operation] * count
        remaining = result["buckets"][bucket]["remaining"]
        result.update(operation=operation, operation_cost=cost, bucket=bucket,
                      remaining=remaining, can_execute=cost <= remaining)
        if cost > remaining:
            result["error"] = (f"{operation} x{count} needs {cost} from the '{bucket}' bucket, "
                               f"but only {remaining} left today.")
    return result


def consume_quota(operation, count=1):
    """Record `count` API calls."""
    status = check_quota(operation, count)
    if "error" in status:
        return status
    data = _load_quota()
    bucket = status["bucket"]
    data["used"][bucket] = data["used"].get(bucket, 0) + status["operation_cost"]
    data["operations"][operation] = data["operations"].get(operation, 0) + count
    _save_quota(data)
    return check_quota()


def reset_quota():
    """Reset today's local counter (testing only)."""
    _memory.clear()
    _save_quota({"date": _pacific_date(), "used": {}, "operations": {}})
    return {"status": "reset", "date": _pacific_date()}


def main():
    parser = argparse.ArgumentParser(description="YouTube API quota tracker")
    parser.add_argument("--check", action="store_true", help="Show quota status")
    parser.add_argument("--consume", help="Record calls of an operation")
    parser.add_argument("--can-afford", help="Check whether an operation fits")
    parser.add_argument("--count", type=int, default=1, help="Number of API calls (default: 1)")
    parser.add_argument("--reset", action="store_true", help="Reset the local counter (testing only)")
    args = parser.parse_args()

    if args.reset:
        result = reset_quota()
    elif args.consume:
        result = consume_quota(args.consume, args.count)
    elif args.can_afford:
        result = check_quota(args.can_afford, args.count)
    elif args.check:
        result = check_quota()
    else:
        parser.print_help()
        return

    print(json.dumps(result, indent=2))
    if "error" in result:
        sys.exit(1)


if __name__ == "__main__":
    main()
