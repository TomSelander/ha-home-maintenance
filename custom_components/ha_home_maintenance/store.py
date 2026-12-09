"""Task storage for the Home Maintenance integration."""

from __future__ import annotations

import contextlib
import logging
import uuid
from dataclasses import asdict, dataclass, field
from datetime import date, timedelta
from typing import Any

from dateutil.relativedelta import relativedelta
from homeassistant.const import Platform
from homeassistant.core import HomeAssistant
from homeassistant.helpers import entity_registry as er
from homeassistant.helpers.storage import Store
from homeassistant.util import dt as dt_util

from .const import DOMAIN, GRACE_PERIOD_DAYS

_LOGGER = logging.getLogger(__name__)

STORAGE_VERSION = 1
STORAGE_KEY = "ha_home_maintenance"


@dataclass
class HomeMaintenanceTask:
    """Representation of a single maintenance task."""

    id: str = field(default_factory=lambda: uuid.uuid4().hex)
    title: str = ""
    description: str = ""
    interval_value: int = 30
    interval_type: str = "days"
    last_performed: str | None = None  # ISO date string
    tag_id: str | None = None
    icon: str = "mdi:toolbox"
    labels: list[str] = field(default_factory=list)
    notify_when_overdue: bool = False
    track_history: bool = False
    completion_history: list[str] = field(default_factory=list)
    active_months: list[int] = field(default_factory=list)  # 1-12; empty = year-round
    # Forces "overdue" status on a never-performed task, bypassing the
    # indefinite "due" state below. Set by the mark_overdue service.
    force_overdue: bool = False


def is_in_season(task: HomeMaintenanceTask) -> bool:
    """Return True if the task is currently within its active months."""
    if not task.active_months:
        return True
    return dt_util.now().month in task.active_months


def calculate_next_due(task: HomeMaintenanceTask) -> date | None:
    """Return calculated next due date for the given task."""
    if not task.last_performed:
        return None
    last = dt_util.parse_date(task.last_performed)
    if last is None:
        return None
    unit = task.interval_type if task.interval_type in {"days", "weeks", "months"} else "days"
    next_due = last + relativedelta(**{unit: task.interval_value})
    if not task.active_months:
        return next_due

    # skip inactive months
    for offset in range(12):
        if unit == "months":
            shifted_date = last + relativedelta(months=task.interval_value + offset)
        else:
            shifted_date = next_due + relativedelta(months=offset)
        if shifted_date.month in task.active_months:
            return shifted_date

    return None


def calculate_task_state(task: HomeMaintenanceTask) -> str:
    """Return the task's current status: "ok", "due", "overdue", or "out_of_season".

    "due" is a one-day grace period a task enters on its due date, before it
    counts as fully "overdue". A task that has never been performed has no
    due date to grace off of, so it stays "due" indefinitely until it's
    completed once -- unless force_overdue is set (see the mark_overdue
    service), which reports it as "overdue" right away.
    """
    if not is_in_season(task):
        return "out_of_season"

    if task.last_performed is None:
        return "overdue" if task.force_overdue else "due"

    next_due = calculate_next_due(task)
    if next_due is None:
        return "overdue"

    today = dt_util.now().date()
    if today < next_due:
        return "ok"
    if today < next_due + timedelta(days=GRACE_PERIOD_DAYS):
        return "due"
    return "overdue"


class TaskStore:
    """Manages persistence of maintenance tasks via HA storage helper."""

    def __init__(self, hass: HomeAssistant, max_completion_history: int = 0) -> None:
        self._hass = hass
        self._store: Store = Store(hass, STORAGE_VERSION, STORAGE_KEY)
        self._tasks: dict[str, HomeMaintenanceTask] = {}
        self._listeners: list = []
        self.max_completion_history = max_completion_history

    async def async_load(self) -> None:
        """Load tasks from storage."""
        try:
            data = await self._store.async_load()
        except Exception:
            _LOGGER.exception("Failed to load maintenance tasks from storage")
            return
        if data and "tasks" in data:
            for task_data in data["tasks"]:
                try:
                    # Filter to only known fields to handle schema changes
                    known = {f.name for f in HomeMaintenanceTask.__dataclass_fields__.values()}
                    filtered = {k: v for k, v in task_data.items() if k in known}
                    task = HomeMaintenanceTask(**filtered)
                    self._tasks[task.id] = task
                except Exception:
                    _LOGGER.exception(
                        "Skipping malformed task data: %s", task_data
                    )

    async def async_save(self) -> None:
        """Save tasks to storage."""
        data: dict[str, Any] = {
            "tasks": [asdict(t) for t in self._tasks.values()]
        }
        await self._store.async_save(data)

    def get_all_tasks(self) -> list[HomeMaintenanceTask]:
        """Return a list of all tasks."""
        return list(self._tasks.values())

    def get_task(self, task_id: str) -> HomeMaintenanceTask | None:
        """Return a single task by id, or None."""
        return self._tasks.get(task_id)

    def get_task_by_title(self, title: str) -> HomeMaintenanceTask | None:
        """Return the first task with a matching title (case-insensitive), or None.

        Titles aren't enforced unique, so if more than one task shares a
        title (case-insensitively), only the first match in dict iteration
        order is returned — callers (e.g. the create_task/complete_task
        services) rely on titles being unique in practice.
        """
        title_lower = title.strip().lower()
        for task in self._tasks.values():
            if task.title.strip().lower() == title_lower:
                return task
        return None

    async def async_add_task(
        self, task_data: dict[str, Any]
    ) -> HomeMaintenanceTask:
        """Create and persist a new task."""
        task = HomeMaintenanceTask(**task_data)
        self._tasks[task.id] = task
        await self.async_save()
        self._notify_listeners()
        return task

    async def async_update_task(
        self, task_id: str, task_data: dict[str, Any]
    ) -> HomeMaintenanceTask | None:
        """Update an existing task. Returns None if not found."""
        task = self._tasks.get(task_id)
        if task is None:
            return None
        for key, value in task_data.items():
            if hasattr(task, key) and key != "id":
                setattr(task, key, value)
        await self.async_save()
        self._notify_listeners()
        return task

    async def async_complete_task(
        self, task_id: str
    ) -> HomeMaintenanceTask | None:
        """Mark a task as completed today. Returns None if not found."""
        task = self._tasks.get(task_id)
        if task is None:
            return None
        task.last_performed = dt_util.now().strftime("%Y-%m-%d")
        task.force_overdue = False
        if task.track_history:
            task.completion_history.append(dt_util.now().isoformat())
            if self.max_completion_history > 0 and len(task.completion_history) > self.max_completion_history:
                task.completion_history = task.completion_history[-self.max_completion_history :]
        await self.async_save()
        self._notify_listeners()
        return task

    async def async_remove_task(self, task_id: str) -> bool:
        """Remove a task. Returns True if deleted, False if not found."""
        if task_id in self._tasks:
            del self._tasks[task_id]

            # remove the task's entities from the HA registry
            ent_reg = er.async_get(self._hass)
            for platform, unique_id in (
                (Platform.BINARY_SENSOR, f"{DOMAIN}_{task_id}"),
                (Platform.BUTTON, f"{DOMAIN}_{task_id}_complete"),
            ):
                entity_id = ent_reg.async_get_entity_id(platform, DOMAIN, unique_id)
                if entity_id:
                    ent_reg.async_remove(entity_id)

            await self.async_save()
            self._notify_listeners()
            return True
        return False

    def add_listener(self, listener: Any) -> None:
        """Register a callback that fires when tasks change."""
        self._listeners.append(listener)

    def remove_listener(self, listener: Any) -> None:
        """Unregister a previously registered listener."""
        with contextlib.suppress(ValueError):
            self._listeners.remove(listener)

    def _notify_listeners(self) -> None:
        """Call all registered listeners."""
        for listener in self._listeners:
            try:
                listener()
            except Exception:
                _LOGGER.exception("Error in task store listener")
