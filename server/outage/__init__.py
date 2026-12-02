"""Sudden outage monitoring: official channels, air-raid alerts, and crowd reports (T-026)."""

from __future__ import annotations

from server.outage.aggregator import CONFIRM_REPORT_THRESHOLD, SUSPECT_REPORT_THRESHOLD, evaluate_outage_status
from server.outage.alerts import AlertsClient, AlertsInUaClient, AlertSnapshot, StubAlertsClient, build_alerts_client
from server.outage.channels import (
    OFFICIAL_CHANNELS,
    ChannelMonitor,
    ChannelPost,
    OfficialChannel,
    OutageTextClassifier,
    RuleBasedOutageClassifier,
    parse_telegram_channel_html,
)
from server.outage.models import OutageReportRequest, OutageSourceOut, OutageStatusResponse, TextClassification
from server.outage.reports import ChannelSignal, CrowdSummary, OutageStore, RateLimitExceeded
from server.outage.router import OutageService, router

__all__ = [
    "CONFIRM_REPORT_THRESHOLD",
    "OFFICIAL_CHANNELS",
    "SUSPECT_REPORT_THRESHOLD",
    "AlertSnapshot",
    "AlertsClient",
    "AlertsInUaClient",
    "ChannelMonitor",
    "ChannelPost",
    "ChannelSignal",
    "CrowdSummary",
    "OfficialChannel",
    "OutageReportRequest",
    "OutageService",
    "OutageSourceOut",
    "OutageStatusResponse",
    "OutageStore",
    "OutageTextClassifier",
    "RateLimitExceeded",
    "RuleBasedOutageClassifier",
    "StubAlertsClient",
    "TextClassification",
    "build_alerts_client",
    "evaluate_outage_status",
    "parse_telegram_channel_html",
    "router",
]
