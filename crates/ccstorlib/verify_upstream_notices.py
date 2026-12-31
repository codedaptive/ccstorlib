"""Check the raw licence and notice bytes of one pinned SDK against its locked digests."""
import hashlib


def verify_upstream_notices(sdk, originals):
    """Raise ValueError naming the first original path that is missing or differs from the SDK's digest."""
    for path in (sdk["license"], *sdk["notices"]):
        if path not in originals or hashlib.sha256(originals[path]).hexdigest() != sdk["sha256"][path]:
            raise ValueError(f"upstream notice digest mismatch: {path}")
