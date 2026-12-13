"""Small dialer used to compare policy, configuration and a recorded call attempt."""

from dataclasses import dataclass


@dataclass(frozen=True)
class Campaign:
    policy_cutoff: str
    configured_cutoff: str
    observed_time: str


CAMPAIGNS = {
    "Standard": Campaign("19:00", "19:00", "19:05"),
    "Extended": Campaign("20:00", "19:00", "19:05"),
}


def inspect_call(campaign_name: str, configured_cutoff: str | None = None):
    campaign = CAMPAIGNS[campaign_name]
    cutoff = configured_cutoff or campaign.configured_cutoff
    return {
        "campaign": campaign_name,
        "policy_cutoff": campaign.policy_cutoff,
        "configured_cutoff": cutoff,
        "log": [
            {"local_time": at, "result": "Blocked" if at >= cutoff else "Allowed"}
            for at in [campaign.observed_time, campaign.policy_cutoff]
        ],
    }
