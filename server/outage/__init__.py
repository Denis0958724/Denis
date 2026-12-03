"""Sudden outage monitoring: official channels, air-raid alerts, and crowd reports (T-026)."""

from __future__ import annotations

from server.outage.aggregator import DEFAULT_WINDOW_MINUTES, REPORT_SUSPECT_THRESHOLD, evaluate_outage_status
from server.outage.alerts import (
    AlertLevel,
    AlertsClient,
    AlertsInUaClient,
    AlertSnapshot,
    StubAlertsClient,
    build_alerts_client,
    parse_iot_alerts_string,
)
from server.outage.channels import (
    OFFICIAL_CHANNELS,
    ChannelMonitor,
    ChannelPost,
    ModelOutageClassifier,
    OfficialChannel,
    OutageTextClassifier,
    RuleBasedOutageClassifier,
    load_default_classifier,
    parse_telegram_channel_html,
)
from server.outage.models import OutageReportRequest, OutageSourceOut, OutageStatusResponse, TextClassification
from server.outage.reports import ChannelSignal, CrowdSummary, OutageStore, OutageStoreFull, RateLimitExceeded
from server.outage.router import OutageService, router

__all__ = [
    "DEFAULT_WINDOW_MINUTES",
    "OFFICIAL_CHANNELS",
    "REPORT_SUSPECT_THRESHOLD",
    "AlertLevel",
    "AlertSnapshot",
    "AlertsClient",
    "AlertsInUaClient",
    "ChannelMonitor",
    "ChannelPost",
    "ChannelSignal",
    "CrowdSummary",
    "ModelOutageClassifier",
    "OfficialChannel",
    "OutageReportRequest",
    "OutageService",
    "OutageSourceOut",
    "OutageStatusResponse",
    "OutageStore",
    "OutageStoreFull",
    "OutageTextClassifier",
    "RateLimitExceeded",
    "RuleBasedOutageClassifier",
    "StubAlertsClient",
    "TextClassification",
    "build_alerts_client",
    "evaluate_outage_status",
    "load_default_classifier",
    "parse_iot_alerts_string",
    "parse_telegram_channel_html",
    "router",
]
