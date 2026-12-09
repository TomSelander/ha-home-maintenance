"""Constants for the Home Maintenance integration."""

from __future__ import annotations

DOMAIN = "ha_home_maintenance"
NAME = "Home Maintenance Pro"
VERSION = "1.14.0"

# Panel constants
PANEL_URL = "/api/panel_custom/ha_home_maintenance"
PANEL_TITLE = "Home Maintenance Pro"
PANEL_ICON = "mdi:toolbox"
PANEL_NAME = "ha-home-maintenance-panel"

# Config schema constants
CONF_ADMIN_ONLY = "admin_only"
CONF_SIDEBAR_TITLE = "sidebar_title"
CONF_MAX_COMPLETION_HISTORY = "max_completion_history"
CONF_CREATE_AGGREGATE_SENSOR = "create_aggregate_sensor"
DEFAULT_ADMIN_ONLY = True
DEFAULT_SIDEBAR_TITLE = "Maintenance"
DEFAULT_MAX_COMPLETION_HISTORY = 0  # 0 = unlimited
DEFAULT_CREATE_AGGREGATE_SENSOR = True

# Interval type constants
INTERVAL_DAYS = "days"
INTERVAL_WEEKS = "weeks"
INTERVAL_MONTHS = "months"

# A task stays in the "due" grace status for this many days, starting on its
# due date, before it flips to "overdue".
GRACE_PERIOD_DAYS = 1

# Service constants
SERVICE_RESET_LAST_PERFORMED = "reset_last_performed"
SERVICE_MARK_OVERDUE = "mark_overdue"
SERVICE_CREATE_TASK = "create_task"
SERVICE_COMPLETE_TASK = "complete_task"
