"""
Alerting configuration for SAGE AI Service.
Defines alert rules, thresholds, and notification channels
for production monitoring and incident response.
"""

import asyncio
import logging
import time
from dataclasses import dataclass, field
from enum import Enum
from typing import Any

from pydantic import Field
from pydantic_settings import BaseSettings

logger = logging.getLogger(__name__)


class AlertSeverity(str, Enum):
    """Alert severity levels following standard practices."""

    CRITICAL = "critical"  # Requires immediate attention
    WARNING = "warning"  # May require attention soon
    INFO = "info"  # Informational alert


class AlertChannel(str, Enum):
    """Available alert notification channels."""

    LOG = "log"  # Log-based alerts (always enabled)
    WEBHOOK = "webhook"  # HTTP webhook (Slack, Discord, PagerDuty)
    EMAIL = "email"  # Email notifications
    SENTRY = "sentry"  # Sentry error tracking


class AlertingSettings(BaseSettings):
    """Alerting configuration settings."""

    # Enable/disable alerting
    alerting_enabled: bool = Field(default=True, description="Enable alerting system")

    # Webhook configuration
    alert_webhook_url: str = Field(default="", description="Webhook URL for alerts (Slack, etc.)")
    alert_webhook_channel: str = Field(default="#alerts", description="Webhook channel name")

    # Sentry configuration
    sentry_dsn: str = Field(default="", description="Sentry DSN for error tracking")
    sentry_environment: str = Field(default="development", description="Sentry environment name")

    # Email configuration
    alert_email_enabled: bool = Field(default=False, description="Enable email alerts")
    alert_email_recipients: str = Field(
        default="", description="Comma-separated list of email recipients"
    )
    alert_email_from: str = Field(default="alerts@sage.ai", description="Alert email sender")

    # Rate limiting for alerts (prevent alert storms)
    alert_cooldown_seconds: int = Field(
        default=300, description="Minimum seconds between same alert type"
    )

    model_config = {
        "env_prefix": "ALERT_",
    }


def get_alerting_settings() -> AlertingSettings:
    """Get alerting settings from environment."""
    return AlertingSettings()


@dataclass
class AlertRule:
    """
    Definition of an alert rule.

    Attributes:
        name: Unique name for the alert
        description: Human-readable description
        severity: Alert severity level
        metric: Prometheus metric name to monitor
        condition: Lambda function that evaluates the condition
        threshold: Threshold value for comparison
        duration_seconds: How long condition must be true before alerting
        labels: Additional labels for the alert
    """

    name: str
    description: str
    severity: AlertSeverity
    condition_description: str
    threshold: float | int
    duration_seconds: int = 60
    labels: dict[str, str] = field(default_factory=dict)


@dataclass
class Alert:
    """An active or triggered alert."""

    rule: AlertRule
    triggered_at: float
    value: float | int
    message: str
    metadata: dict[str, Any] = field(default_factory=dict)

    @property
    def duration(self) -> float:
        """How long the alert has been active."""
        return time.time() - self.triggered_at


# ============================================================================
# PREDEFINED ALERT RULES
# ============================================================================

ALERT_RULES: list[AlertRule] = [
    # Error Rate Alerts
    AlertRule(
        name="high_error_rate_5xx",
        description="High rate of 5xx errors",
        severity=AlertSeverity.CRITICAL,
        condition_description="5xx error rate > 5% over 5 minutes",
        threshold=0.05,  # 5%
        duration_seconds=300,
        labels={"category": "availability"},
    ),
    AlertRule(
        name="high_error_rate_4xx",
        description="Elevated rate of 4xx errors",
        severity=AlertSeverity.WARNING,
        condition_description="4xx error rate > 20% over 5 minutes",
        threshold=0.20,  # 20%
        duration_seconds=300,
        labels={"category": "client_errors"},
    ),
    # Latency Alerts
    AlertRule(
        name="high_query_latency_p95",
        description="Query latency P95 is too high",
        severity=AlertSeverity.WARNING,
        condition_description="Query P95 latency > 10 seconds",
        threshold=10.0,  # 10 seconds
        duration_seconds=300,
        labels={"category": "performance"},
    ),
    AlertRule(
        name="critical_query_latency_p95",
        description="Query latency P95 critically high",
        severity=AlertSeverity.CRITICAL,
        condition_description="Query P95 latency > 30 seconds",
        threshold=30.0,  # 30 seconds
        duration_seconds=120,
        labels={"category": "performance"},
    ),
    AlertRule(
        name="high_document_processing_time",
        description="Document processing taking too long",
        severity=AlertSeverity.WARNING,
        condition_description="Document processing P95 > 5 minutes",
        threshold=300.0,  # 5 minutes
        duration_seconds=600,
        labels={"category": "performance"},
    ),
    # Database Alerts
    AlertRule(
        name="neo4j_connection_errors",
        description="Neo4j connection errors detected",
        severity=AlertSeverity.CRITICAL,
        condition_description="Neo4j error rate > 1% over 1 minute",
        threshold=0.01,
        duration_seconds=60,
        labels={"category": "database"},
    ),
    AlertRule(
        name="neo4j_slow_queries",
        description="Neo4j queries running slow",
        severity=AlertSeverity.WARNING,
        condition_description="Neo4j query P95 > 5 seconds",
        threshold=5.0,
        duration_seconds=300,
        labels={"category": "database"},
    ),
    # Resource Alerts
    AlertRule(
        name="high_memory_usage",
        description="Memory usage is high",
        severity=AlertSeverity.WARNING,
        condition_description="Memory usage > 80%",
        threshold=0.80,
        duration_seconds=300,
        labels={"category": "resources"},
    ),
    AlertRule(
        name="critical_memory_usage",
        description="Memory usage is critical",
        severity=AlertSeverity.CRITICAL,
        condition_description="Memory usage > 95%",
        threshold=0.95,
        duration_seconds=60,
        labels={"category": "resources"},
    ),
    AlertRule(
        name="high_disk_usage",
        description="Disk space running low",
        severity=AlertSeverity.WARNING,
        condition_description="Disk usage > 80%",
        threshold=0.80,
        duration_seconds=600,
        labels={"category": "resources"},
    ),
    AlertRule(
        name="critical_disk_usage",
        description="Disk space critically low",
        severity=AlertSeverity.CRITICAL,
        condition_description="Disk usage > 95%",
        threshold=0.95,
        duration_seconds=60,
        labels={"category": "resources"},
    ),
    # Rate Limiting Alerts
    AlertRule(
        name="high_rate_limit_hits",
        description="Too many rate limit hits",
        severity=AlertSeverity.WARNING,
        condition_description="Rate limit hits > 100/minute",
        threshold=100,
        duration_seconds=60,
        labels={"category": "rate_limiting"},
    ),
    # LLM Provider Alerts
    AlertRule(
        name="llm_provider_errors",
        description="LLM provider errors detected",
        severity=AlertSeverity.WARNING,
        condition_description="LLM error rate > 5% over 5 minutes",
        threshold=0.05,
        duration_seconds=300,
        labels={"category": "llm"},
    ),
    AlertRule(
        name="llm_all_providers_down",
        description="All LLM providers unavailable",
        severity=AlertSeverity.CRITICAL,
        condition_description="No LLM provider available",
        threshold=0,
        duration_seconds=60,
        labels={"category": "llm"},
    ),
    # Job Queue Alerts
    AlertRule(
        name="job_queue_backlog",
        description="Job queue has significant backlog",
        severity=AlertSeverity.WARNING,
        condition_description="Pending jobs > 100",
        threshold=100,
        duration_seconds=300,
        labels={"category": "jobs"},
    ),
    AlertRule(
        name="job_failures",
        description="High job failure rate",
        severity=AlertSeverity.WARNING,
        condition_description="Job failure rate > 10% over 10 minutes",
        threshold=0.10,
        duration_seconds=600,
        labels={"category": "jobs"},
    ),
]


class AlertManager:
    """
    Manages alert evaluation, triggering, and notifications.

    This class is responsible for:
    - Evaluating alert conditions
    - Managing alert state (firing, resolved)
    - Rate limiting alert notifications
    - Sending alerts to configured channels
    """

    def __init__(self, settings: AlertingSettings | None = None):
        """
        Initialize the alert manager.

        Args:
            settings: Alerting configuration settings
        """
        self.settings = settings or get_alerting_settings()
        self.rules = {rule.name: rule for rule in ALERT_RULES}
        self.active_alerts: dict[str, Alert] = {}
        self.last_notification: dict[str, float] = {}
        self._running = False
        self._check_task: asyncio.Task | None = None

    async def start(self) -> None:
        """Start the alert manager background task."""
        if not self.settings.alerting_enabled:
            logger.info("Alerting is disabled")
            return

        self._running = True
        self._check_task = asyncio.create_task(self._alert_check_loop())
        logger.info("Alert manager started")

    async def stop(self) -> None:
        """Stop the alert manager."""
        self._running = False
        if self._check_task:
            self._check_task.cancel()
            try:
                await self._check_task
            except asyncio.CancelledError:
                pass
        logger.info("Alert manager stopped")

    async def _alert_check_loop(self) -> None:
        """Background loop to check alert conditions."""
        while self._running:
            try:
                await self._check_alerts()
                await asyncio.sleep(30)  # Check every 30 seconds
            except asyncio.CancelledError:
                break
            except Exception as e:
                logger.exception(f"Error in alert check loop: {e}")
                await asyncio.sleep(60)  # Longer sleep on error

    async def _check_alerts(self) -> None:
        """Check all alert conditions."""
        # This is a placeholder - in production, this would:
        # 1. Query Prometheus/metrics endpoint
        # 2. Evaluate each rule's condition
        # 3. Trigger or resolve alerts as needed
        pass

    async def trigger_alert(
        self,
        rule_name: str,
        value: float | int,
        message: str,
        metadata: dict[str, Any] | None = None,
    ) -> None:
        """
        Trigger an alert.

        Args:
            rule_name: Name of the alert rule
            value: Current value that triggered the alert
            message: Human-readable alert message
            metadata: Additional context for the alert
        """
        if rule_name not in self.rules:
            logger.warning(f"Unknown alert rule: {rule_name}")
            return

        rule = self.rules[rule_name]

        # Check if alert is already active
        if rule_name in self.active_alerts:
            # Update existing alert
            self.active_alerts[rule_name].value = value
            self.active_alerts[rule_name].message = message
            return

        # Create new alert
        alert = Alert(
            rule=rule,
            triggered_at=time.time(),
            value=value,
            message=message,
            metadata=metadata or {},
        )

        self.active_alerts[rule_name] = alert

        # Send notification (with rate limiting)
        await self._notify_alert(alert)

    async def resolve_alert(self, rule_name: str) -> None:
        """
        Resolve an active alert.

        Args:
            rule_name: Name of the alert rule to resolve
        """
        if rule_name in self.active_alerts:
            alert = self.active_alerts.pop(rule_name)
            logger.info(
                f"Alert resolved: {rule_name} (was active for {alert.duration:.0f}s)",
                extra={
                    "event": "alert_resolved",
                    "alert_name": rule_name,
                    "duration_seconds": alert.duration,
                },
            )

    async def _notify_alert(self, alert: Alert) -> None:
        """
        Send alert notification through configured channels.

        Args:
            alert: The alert to notify about
        """
        rule_name = alert.rule.name

        # Check cooldown
        last_notified = self.last_notification.get(rule_name, 0)
        if time.time() - last_notified < self.settings.alert_cooldown_seconds:
            return

        self.last_notification[rule_name] = time.time()

        # Log the alert (always)
        log_method = (
            logger.critical if alert.rule.severity == AlertSeverity.CRITICAL else logger.warning
        )
        log_method(
            f"ALERT [{alert.rule.severity.value.upper()}] {alert.rule.name}: {alert.message}",
            extra={
                "event": "alert_triggered",
                "alert_name": alert.rule.name,
                "severity": alert.rule.severity.value,
                "threshold": alert.rule.threshold,
                "value": alert.value,
                "description": alert.rule.description,
                "labels": alert.rule.labels,
                "metadata": alert.metadata,
            },
        )

        # Send to webhook if configured
        if self.settings.alert_webhook_url:
            await self._send_webhook(alert)

    async def _send_webhook(self, alert: Alert) -> None:
        """
        Send alert to webhook (Slack, Discord, PagerDuty, etc.).

        Args:
            alert: The alert to send
        """
        try:
            import httpx

            # Format payload for Slack-compatible webhooks
            severity_emoji = {
                AlertSeverity.CRITICAL: ":rotating_light:",
                AlertSeverity.WARNING: ":warning:",
                AlertSeverity.INFO: ":information_source:",
            }

            severity_color = {
                AlertSeverity.CRITICAL: "#FF0000",
                AlertSeverity.WARNING: "#FFA500",
                AlertSeverity.INFO: "#0000FF",
            }

            payload = {
                "channel": self.settings.alert_webhook_channel,
                "username": "SAGE Alerts",
                "icon_emoji": severity_emoji.get(alert.rule.severity, ":bell:"),
                "attachments": [
                    {
                        "color": severity_color.get(alert.rule.severity, "#808080"),
                        "title": f"{alert.rule.severity.value.upper()}: {alert.rule.name}",
                        "text": alert.message,
                        "fields": [
                            {
                                "title": "Description",
                                "value": alert.rule.description,
                                "short": False,
                            },
                            {
                                "title": "Condition",
                                "value": alert.rule.condition_description,
                                "short": True,
                            },
                            {
                                "title": "Current Value",
                                "value": str(alert.value),
                                "short": True,
                            },
                        ],
                        "footer": "SAGE AI Service",
                        "ts": int(alert.triggered_at),
                    }
                ],
            }

            async with httpx.AsyncClient() as client:
                response = await client.post(
                    self.settings.alert_webhook_url,
                    json=payload,
                    timeout=10.0,
                )
                if response.status_code != 200:
                    logger.warning(
                        f"Failed to send alert webhook: {response.status_code} {response.text}"
                    )

        except Exception as e:
            logger.exception(f"Error sending alert webhook: {e}")

    def get_active_alerts(self) -> list[dict[str, Any]]:
        """Get list of currently active alerts."""
        return [
            {
                "name": alert.rule.name,
                "severity": alert.rule.severity.value,
                "message": alert.message,
                "triggered_at": alert.triggered_at,
                "duration_seconds": alert.duration,
                "value": alert.value,
                "threshold": alert.rule.threshold,
                "labels": alert.rule.labels,
            }
            for alert in self.active_alerts.values()
        ]


# Global alert manager instance
alert_manager = AlertManager()


# ============================================================================
# CONVENIENCE FUNCTIONS
# ============================================================================


async def check_and_alert_error_rate(
    total_requests: int,
    error_count: int,
    error_type: str = "5xx",
) -> None:
    """
    Check error rate and trigger alert if threshold exceeded.

    Args:
        total_requests: Total number of requests in the window
        error_count: Number of errors in the window
        error_type: Type of errors ("5xx" or "4xx")
    """
    if total_requests == 0:
        return

    error_rate = error_count / total_requests

    rule_name = f"high_error_rate_{error_type}"
    rule = alert_manager.rules.get(rule_name)

    if rule and error_rate > rule.threshold:
        await alert_manager.trigger_alert(
            rule_name=rule_name,
            value=error_rate,
            message=f"{error_type} error rate is {error_rate:.1%} (threshold: {rule.threshold:.1%})",
            metadata={
                "total_requests": total_requests,
                "error_count": error_count,
            },
        )
    elif rule_name in alert_manager.active_alerts:
        await alert_manager.resolve_alert(rule_name)


async def check_and_alert_latency(
    metric_name: str,
    p95_value: float,
) -> None:
    """
    Check latency P95 and trigger alert if threshold exceeded.

    Args:
        metric_name: Name of the metric (e.g., "query", "document_processing")
        p95_value: P95 latency value in seconds
    """
    rule_name = f"high_{metric_name}_latency_p95"
    rule = alert_manager.rules.get(rule_name)

    if rule and p95_value > rule.threshold:
        await alert_manager.trigger_alert(
            rule_name=rule_name,
            value=p95_value,
            message=f"{metric_name} P95 latency is {p95_value:.2f}s (threshold: {rule.threshold}s)",
        )
    elif rule_name in alert_manager.active_alerts:
        await alert_manager.resolve_alert(rule_name)


async def alert_service_down(service_name: str, error: str) -> None:
    """
    Trigger alert when a service is down.

    Args:
        service_name: Name of the service
        error: Error message
    """
    await alert_manager.trigger_alert(
        rule_name=f"{service_name}_connection_errors",
        value=1,
        message=f"{service_name} is unavailable: {error}",
        metadata={"error": error},
    )


async def alert_service_recovered(service_name: str) -> None:
    """
    Resolve alert when a service recovers.

    Args:
        service_name: Name of the service
    """
    await alert_manager.resolve_alert(f"{service_name}_connection_errors")
