"""Binary sensor platform for the Home Maintenance integration."""

from __future__ import annotations

import logging
from datetime import timedelta

from homeassistant.components.binary_sensor import (
    BinarySensorDeviceClass,
    BinarySensorEntity,
)
from homeassistant.config_entries import ConfigEntry
from homeassistant.core import HomeAssistant
from homeassistant.helpers import entity_registry as er
from homeassistant.helpers.entity import DeviceInfo
from homeassistant.helpers.entity_platform import AddEntitiesCallback
from homeassistant.helpers.event import async_track_time_interval
from homeassistant.util import dt as dt_util

from .const import (
    CONF_CREATE_AGGREGATE_SENSOR,
    DEFAULT_CREATE_AGGREGATE_SENSOR,
    DOMAIN,
    NAME,
    VERSION,
)
from .localize import localize
from .store import (
    HomeMaintenanceTask,
    TaskStore,
    calculate_next_due,
    calculate_task_state,
    is_in_season,
)

_LOGGER = logging.getLogger(__name__)

# How often each sensor re-evaluates its overdue status. Overdue is purely a
# function of wall-clock time, so we need a periodic tick to detect transitions
# when no store changes occur.
OVERDUE_CHECK_INTERVAL = timedelta(hours=1)


async def async_setup_entry(
    hass: HomeAssistant,
    entry: ConfigEntry,
    async_add_entities: AddEntitiesCallback,
) -> None:
    """Set up binary sensor entities from a config entry."""
    store: TaskStore = hass.data[DOMAIN]["store"]

    # Create sensors for existing tasks, plus a single aggregate sensor that
    # reports whether any task is overdue. The aggregate sensor is always
    # created on setup so it is available out of the box on a fresh install,
    # even before any tasks exist.
    entities: list[BinarySensorEntity] = [
        HomeMaintenanceSensor(store, task, entry)
        for task in store.get_all_tasks()
    ]
    create_aggregate_sensor = entry.options.get(
        CONF_CREATE_AGGREGATE_SENSOR, DEFAULT_CREATE_AGGREGATE_SENSOR
    )
    if create_aggregate_sensor:
        entities.append(HomeMaintenanceAnyOverdueSensor(store, entry))
    else:
        # Remove the entity if this option was disabled after it was created.
        entity_registry = er.async_get(hass)
        aggregate_entity_id = entity_registry.async_get_entity_id(
            "binary_sensor", DOMAIN, f"{DOMAIN}_any_overdue"
        )
        if aggregate_entity_id:
            entity_registry.async_remove(aggregate_entity_id)
    async_add_entities(entities)

    # Listen for store changes to add/remove sensors
    current_task_ids = {task.id for task in store.get_all_tasks()}

    def _on_store_change() -> None:
        new_tasks = store.get_all_tasks()
        new_ids = {t.id for t in new_tasks}
        # Add entities for newly created tasks
        added = [
            HomeMaintenanceSensor(store, t, entry)
            for t in new_tasks
            if t.id not in current_task_ids
        ]
        if added:
            async_add_entities(added)
        current_task_ids.clear()
        current_task_ids.update(new_ids)
        # Schedule state updates for existing entities
        hass.bus.async_fire(f"{DOMAIN}_tasks_updated")

    store.add_listener(_on_store_change)

    # Clean up listener on unload
    entry.async_on_unload(lambda: store.remove_listener(_on_store_change))


class HomeMaintenanceSensor(BinarySensorEntity):
    """Binary sensor that is ON when a maintenance task is overdue."""

    _attr_has_entity_name = True

    def __init__(
        self,
        store: TaskStore,
        task: HomeMaintenanceTask,
        entry: ConfigEntry,
    ) -> None:
        self._store = store
        self._task_id = task.id
        self._entry = entry
        self._attr_unique_id = f"{DOMAIN}_{task.id}"
        self._attr_name = task.title
        self._attr_icon = task.icon
        self._prev_state: str = "ok"

    @property
    def device_info(self) -> DeviceInfo:
        """Return device info to link this entity to the integration device."""
        return DeviceInfo(
            identifiers={(DOMAIN, self._entry.entry_id)},
            name=NAME,
            manufacturer="Home Maintenance Pro",
            sw_version=VERSION,
        )

    @property
    def is_on(self) -> bool:
        """Return True if the task is overdue (past its one-day grace period)."""
        task = self._store.get_task(self._task_id)
        if task is None:
            return True
        return calculate_task_state(task) == "overdue"

    @property
    def extra_state_attributes(self) -> dict:
        """Return extra state attributes for the entity."""
        task = self._store.get_task(self._task_id)
        if task is None:
            return {}

        next_due = calculate_next_due(task)
        return {
            "title": task.title,
            "description": task.description,
            "last_performed": task.last_performed,
            "next_due": next_due.isoformat() if next_due else None,
            "days_until_due": (next_due - dt_util.now().date()).days if next_due else None,
            "status": calculate_task_state(task),
            "interval": f"{task.interval_value} {task.interval_type}",
            "icon": task.icon,
            "tag_id": task.tag_id,
            "track_history": task.track_history,
            "completion_count": len(task.completion_history) if task.track_history else None,
            "last_completed": task.completion_history[-1] if task.track_history and task.completion_history else None,
            "labels": task.labels,
            "active_months": task.active_months,
            "in_season": is_in_season(task),
        }

    @property
    def available(self) -> bool:
        """Return True if the underlying task still exists."""
        return self._store.get_task(self._task_id) is not None

    async def async_added_to_hass(self) -> None:
        """Register event listener when entity is added."""
        task = self._store.get_task(self._task_id)
        self._prev_state = calculate_task_state(task) if task is not None else "overdue"
        self.async_on_remove(
            self.hass.bus.async_listen(
                f"{DOMAIN}_tasks_updated", self._handle_update
            )
        )
        # Tasks can transition to overdue purely by time passing, without any
        # store mutation. Poll on an interval so we still detect that and
        # surface the persistent notification.
        self.async_on_remove(
            async_track_time_interval(
                self.hass, self._handle_tick, OVERDUE_CHECK_INTERVAL
            )
        )

    async def _handle_tick(self, _now) -> None:
        await self._refresh_and_notify()

    async def _handle_update(self, event) -> None:
        """Handle task-updated events by refreshing state."""
        await self._refresh_and_notify()

    async def _refresh_and_notify(self) -> None:
        task = self._store.get_task(self._task_id)
        state = calculate_task_state(task) if task is not None else "overdue"
        due_notification_id = f"{DOMAIN}_{self._task_id}_due"
        overdue_notification_id = f"{DOMAIN}_{self._task_id}_overdue"

        if (
            state == "due"
            and self._prev_state not in ("due", "overdue")
            and task is not None
            and task.notify_when_overdue
        ):
            # Entering the one-day grace period: a single "to do" reminder,
            # not yet the overdue one.
            await self.hass.services.async_call(
                "persistent_notification",
                "create",
                {
                    "title": localize(self.hass, "notification_due_title"),
                    "message": localize(
                        self.hass, "notification_due_message", title=task.title
                    ),
                    "notification_id": due_notification_id,
                },
            )
        elif state == "overdue" and self._prev_state != "overdue":
            # Grace period elapsed: swap the "to do" reminder for a single
            # "overdue" one -- never re-fired on later ticks.
            await self.hass.services.async_call(
                "persistent_notification",
                "dismiss",
                {"notification_id": due_notification_id},
            )
            if task is not None and task.notify_when_overdue:
                await self.hass.services.async_call(
                    "persistent_notification",
                    "create",
                    {
                        "title": localize(self.hass, "notification_overdue_title"),
                        "message": localize(
                            self.hass, "notification_overdue_message", title=task.title
                        ),
                        "notification_id": overdue_notification_id,
                    },
                )
        elif state in ("ok", "out_of_season") and self._prev_state in ("due", "overdue"):
            await self.hass.services.async_call(
                "persistent_notification",
                "dismiss",
                {"notification_id": due_notification_id},
            )
            await self.hass.services.async_call(
                "persistent_notification",
                "dismiss",
                {"notification_id": overdue_notification_id},
            )
        self._prev_state = state
        self.async_write_ha_state()


class HomeMaintenanceAnyOverdueSensor(BinarySensorEntity):
    """Binary sensor that is ON when at least one maintenance task is overdue.

    This aggregate sensor is created automatically on setup (no per-task
    configuration required) so users have a single entity to key generic
    "you have overdue maintenance" automations/notifications off of, instead
    of having to combine every per-task sensor themselves.
    """

    _attr_has_entity_name = True
    _attr_device_class = BinarySensorDeviceClass.PROBLEM
    _attr_icon = "mdi:calendar-alert"

    def __init__(self, store: TaskStore, entry: ConfigEntry) -> None:
        self._store = store
        self._entry = entry
        self._attr_unique_id = f"{DOMAIN}_any_overdue"
        self._attr_name = "Any Overdue"
        # Pin the entity_id rather than letting it fall out of the
        # has_entity_name/device-name auto-generation. README has documented
        # this exact entity_id since the integration's first commit.
        self.entity_id = "binary_sensor.home_maintenance_any_overdue"

    @property
    def device_info(self) -> DeviceInfo:
        """Return device info to link this entity to the integration device."""
        return DeviceInfo(
            identifiers={(DOMAIN, self._entry.entry_id)},
            name=NAME,
            manufacturer="Home Maintenance Pro",
            sw_version=VERSION,
        )

    @property
    def is_on(self) -> bool:
        """Return True if any task is currently overdue."""
        return bool(self._overdue_tasks())

    @property
    def extra_state_attributes(self) -> dict:
        """Return extra state attributes for the entity."""
        overdue = self._overdue_tasks()
        return {
            "overdue_count": len(overdue),
            "overdue_tasks": [task.title for task in overdue],
        }

    async def async_added_to_hass(self) -> None:
        """Register event listener when entity is added."""
        self.async_on_remove(
            self.hass.bus.async_listen(
                f"{DOMAIN}_tasks_updated", self._handle_update
            )
        )
        # Tasks can transition to overdue purely by time passing, without any
        # store mutation. Poll on an interval so we still detect that.
        self.async_on_remove(
            async_track_time_interval(
                self.hass, self._handle_tick, OVERDUE_CHECK_INTERVAL
            )
        )

    async def _handle_tick(self, _now) -> None:
        self.async_write_ha_state()

    async def _handle_update(self, event) -> None:
        """Handle task-updated events by refreshing state."""
        self.async_write_ha_state()

    def _overdue_tasks(self) -> list[HomeMaintenanceTask]:
        """Return the list of tasks that are currently overdue."""
        return [
            task
            for task in self._store.get_all_tasks()
            if calculate_task_state(task) == "overdue"
        ]
