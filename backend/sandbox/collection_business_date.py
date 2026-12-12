from datetime import datetime
from zoneinfo import ZoneInfo


def business_date(timestamp: str, branch_timezone: str) -> str:
    instant = datetime.fromisoformat(timestamp)
    return instant.astimezone(ZoneInfo("UTC")).date().isoformat()
