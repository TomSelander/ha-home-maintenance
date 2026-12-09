# Home Maintenance Pro for Home Assistant

Track recurring home maintenance tasks with a beautiful sidebar panel built right into your Home Assistant instance.

---

## Features

- **Template library & CSV import/export** — 90+ pre-built tasks covering HVAC, plumbing, electrical, exterior, and more; bulk-import or export your own via CSV
- **Search, filter & labels** — filter tasks by title/description or by Home Assistant labels with clickable chips
- **Overdue notifications with a grace period** — a task gets a one-day "To Do" grace period on its due date before it counts as overdue; an optional persistent notification follows the same two stages
- **Seasonal tasks** — restrict a task to specific active months (e.g. spring/summer lawn care) instead of flagging it overdue year-round
- **Completion history** — opt-in per-task log of every completion, with an optional cap on how many entries to keep
- **NFC tag support** — scan a tag to mark a task complete instantly
- **Automation-friendly** — a binary sensor and complete-button per task, a global "any overdue" sensor, and `create_task`/`complete_task`/`mark_overdue` services
- **Localized, configurable panel** — sidebar UI follows your Home Assistant profile language (English/French/German, falling back to English), with a configurable title and optional admin-only access

---

## Installation

### HACS (Recommended)

1. Open HACS in your Home Assistant instance.
2. Go to **Integrations**.
3. Click the three-dot menu in the top-right corner and select **Custom repositories**.
4. Add `https://github.com/TomSelander/ha-home-maintenance` as an **Integration**.
5. Search for **Home Maintenance Pro** and click **Download**.
6. Restart Home Assistant.

### Manual Installation

1. Download the latest release from the [GitHub releases page](https://github.com/TomSelander/ha-home-maintenance/releases).
2. Copy the `custom_components/ha_home_maintenance` directory into your Home Assistant `config/custom_components/` directory.
3. Restart Home Assistant.

---

## Configuration

1. Go to **Settings > Devices & Services**.
2. Click **Add Integration**.
3. Search for and select **Home Maintenance Pro**.
4. Follow the setup wizard.

### Options

After the integration is set up, you can adjust its options at any time via **Settings > Devices & Services > Home Maintenance Pro > Configure**:

| Option | Default | Description |
|---|---|---|
| `admin_only` | `true` | Restrict the sidebar panel to admin users only |
| `sidebar_title` | `"Maintenance"` | The title displayed in the sidebar navigation |
| `max_completion_history` | `0` (unlimited) | Oldest completion-history entries are dropped once a task exceeds this count |
| `create_aggregate_sensor` | `true` | Create `binary_sensor.home_maintenance_any_overdue`, which is on when any task is overdue |

---

## Usage

### Creating a Task

1. Open the **Home Maintenance Pro** panel from the sidebar.
2. Click **Add Task**.
3. Fill in the task name, interval (value and type: days/weeks/months), and an optional description.
4. Optionally set the **Last Performed** date if the task has been done before.
5. Click **Save**.

### Using the Template Library

1. Click **Browse Templates** from the task list.
2. Browse or search the 90+ pre-built tasks.
3. Click a template to pre-fill the form, then adjust as needed and click **Save**.

### Importing Tasks from CSV

1. Click **Browse Templates** from the task list.
2. Click the **Import CSV** button.
3. Select a `.csv` file. The required column is `title`; optional columns are `description`, `interval_value`, `interval_type`, `last_performed`, and `icon`.
4. Review the preview table and click **Import** to create all tasks.

Example CSV:

```csv
title,description,interval_value,interval_type,last_performed,icon
Replace HVAC Filter,Change the air filter,90,days,2026-01-15,mdi:air-filter
Clean Gutters,Remove debris from gutters,180,days,,mdi:home-roof
```

### Migrating from Legacy Integration

If you were using the original "home_maintenance" integration (or a fork of it), you can migrate all your existing tasks using the CSV import feature.

#### Migration Steps

1. **Export your legacy data**
   - Locate your legacy integration's storage file at `config/.storage/home_maintenance`
   - Open it in a text editor and review your task data

2. **Create a CSV file**
   - Create a new `.csv` file with the following columns: `title`, `description`, `interval_value`, `interval_type`, `last_performed`, `icon`

3. **Map legacy fields to CSV columns**
   - `name` → `title`
   - `frequency` or `frequency_value` → `interval_value`
   - `frequency_type` or `frequency_unit` → `interval_type` (use `days`, `weeks`, or `months`)
   - `last_done` or `last_completed` → `last_performed` (format: `YYYY-MM-DD`)
   - `icon` → `icon` (e.g., `mdi:air-filter`)
   - Any other notes → `description`

4. **Import via the UI**
   - Go to **Browse Templates** → **Import CSV**
   - Upload your CSV file
   - Review the preview to ensure all fields are correct
   - Click **Import** to create all tasks

#### Example Migration CSV

```csv
title,description,interval_value,interval_type,last_performed,icon
Replace HVAC Filter,Change the air filter,90,days,2026-01-15,mdi:air-filter
Clean Gutters,Remove debris from gutters,180,days,2026-02-10,mdi:home-roof
Drain Furnace Trap,Annual drainage of condensation trap,365,days,2025-01-20,mdi:water-pump-off
```

#### Important Notes

- **Additive import** — The import will not delete your existing tasks. Review and clean up duplicates if needed.
- **Interval format** — The `interval_value` should be a number (e.g., 90, 180, 365) and `interval_type` must be `days`, `weeks`, or `months`.
- **Date format** — Use `YYYY-MM-DD` format for `last_performed` dates. Leave blank if the date is unknown.

### Exporting Tasks to CSV

1. From the task list, click **Export CSV**.
2. A `home_maintenance_tasks.csv` file will be downloaded containing all tasks with their title, description, interval, last performed date, icon, labels, and notification setting.

### Searching and Filtering

- Use the **search box** at the top of the task list to filter by title or description.
- Click **label chips** below the search box to filter by one or more Home Assistant labels. Tasks matching any selected label are shown (OR logic). Click a selected chip again to deselect it, or use the **Clear** button to reset all label filters.

### Editing a Task

1. Click the pencil icon on any row in the task table.
2. Modify any fields and click **Save**.

### Completing a Task

- Click the checkmark icon on a task row to mark it complete. The last performed date is set to today and the next due date advances by the task's interval.
- Alternatively, scan the NFC tag associated with the task (see NFC setup below).

### Overdue Notifications

Each task has a **Notify when overdue** toggle on the create/edit form. When enabled, a task that reaches its due date gets a one-day grace period shown as **To Do** before it counts as fully overdue. A task that has never been completed at all stays **To Do** indefinitely — with no due date to grace off of, it doesn't age into overdue on its own; it only becomes overdue once completed at least once and then missing its next due date, or if forced via the `mark_overdue` service. Home Assistant reflects the due date case with two notifications, never more than one active at a time:

1. On the due date, a **Maintenance Due** notification is created.
2. If the task still isn't done the next day, that notification is replaced by a single **Maintenance Overdue** one — it isn't repeated on later days.

Completing the task (or the task leaving season) dismisses whichever of the two is showing.

**Notification language:** persistent notifications are shared by every user and created by a background timer, so they can't follow an individual user's profile language. They use Home Assistant's instance-wide language instead (**Settings → System → General → Language**), falling back to English when no translation exists. The panel UI, by contrast, follows each user's own profile language.

### Completion History

Each task has a **Track completion history** toggle on the create/edit form (off by default). When enabled, every completion is timestamped and shown in a scrollable **Completion History** section (newest first) on the edit form. History is unbounded by default — cap it per the `max_completion_history` option above if you'd rather trim old entries.

### Entity Attributes

Every task binary sensor exposes the following attributes for use in automations and dashboards:

| Attribute | Type | Description |
|---|---|---|
| `title` | string | Task title |
| `description` | string | Task description |
| `last_performed` | string \| null | ISO date of the last completion (`null` if never performed) |
| `next_due` | string | ISO date when the task is next due |
| `days_until_due` | integer \| null | Days until next due (`0` = due today, negative = overdue, `null` if never performed) |
| `status` | string | `ok`, `due` (in its grace period, or never performed), `overdue`, or `out_of_season` |
| `interval` | string | Repeat interval, e.g. `12 months` |
| `icon` | string | MDI icon name, e.g. `mdi:wrench` |
| `tag_id` | string \| null | NFC tag ID linked to the task (`null` if none) |
| `track_history` | boolean | Whether completion history tracking is enabled |
| `completion_count` | integer \| null | Total number of recorded completions (`null` when `track_history` is off) |
| `last_completed` | string \| null | ISO timestamp of the most recent completion (`null` when `track_history` is off or no completions yet) |
| `labels` | list | HA labels assigned to the task (empty list if none) |

**Example — notify a specific person when their tasks are overdue:**

```yaml
condition:
  - condition: template
    value_template: "{{ 'Mike' in state_attr('binary_sensor.my_task', 'labels') }}"
```

**Example — skip notification if the task was performed recently:**

```yaml
condition:
  - condition: template
    value_template: "{{ state_attr('binary_sensor.my_task', 'last_performed') < (now().date() - timedelta(days=7)).isoformat() }}"
```

### NFC Tags

1. Edit a task and note its **Task ID** displayed in the form.
2. Write the following URL to an NFC tag using any NFC writing app:

   ```
   https://your-ha-instance.local/api/ha_home_maintenance/complete/<task_id>
   ```

3. Scanning the tag will mark the task complete immediately.

---

## Button Entities

Each task exposes a `button` entity named **"\<Task Title\> Complete"**. Pressing the button marks the task as completed (sets last performed to today), identical to clicking the checkmark in the sidebar panel.

Button entities are automatically created when tasks are added and become unavailable when tasks are deleted. They can be placed on any Home Assistant dashboard using the standard **Button card**.

### Example Dashboard Card

```yaml
type: button
entity: button.replace_hvac_filter_complete
name: Mark HVAC Filter Done
icon: mdi:check-circle
```

Because it's a standard `button` entity, `button.press` can also be called from an automation — so any switch, NFC tag, or sensor state change can mark a task complete without touching the panel.

---

## Automations

Each task exposes a `binary_sensor` entity with a name derived from the task. The sensor is `on` when the task is fully overdue and `off` while it is current or still within its one-day **To Do** grace period (see the `status` attribute above for the finer-grained state).

A global sensor `binary_sensor.home_maintenance_any_overdue` is `on` whenever at least one task is fully overdue.

### Example Automation

```yaml
automation:
  alias: "Notify when maintenance is overdue"
  trigger:
    - platform: state
      entity_id: binary_sensor.home_maintenance_any_overdue
      to: "on"
  action:
    - service: notify.mobile_app_your_phone
      data:
        title: "Home Maintenance Pro Overdue"
        message: "One or more home maintenance tasks need attention."
```

### Completing a Task from an Automation

Call `button.press` against the task's `button.<task>_complete` entity from any automation, triggered by a physical button, a switch, or a sensor state:

```yaml
automation:
  alias: "Mark driveway shoveled from a smart button"
  trigger:
    - platform: device
      device_id: your_smart_button_device_id
      domain: button
      type: press
  action:
    - service: button.press
      target:
        entity_id: button.shovel_driveway_complete
```

### Services

The integration also exposes services for automations that need more than `button.press`:

| Service | Purpose |
|---|---|
| `ha_home_maintenance.reset_last_performed` | Set a task's last-performed date to a specific date (defaults to today). Targets the task's `binary_sensor` entity. |
| `ha_home_maintenance.mark_overdue` | Force a task to become overdue immediately, e.g. when a sensor reports a fault. Targets the task's `binary_sensor` entity. |
| `ha_home_maintenance.create_task` | Create a new task from an automation. Takes a `title` plus the same optional fields as the create form (`description`, `interval_value`, `interval_type`, `icon`, `labels`, `notify_when_overdue`, `track_history`, `tag_id`). If a task with the same title already exists, this is a no-op — safe to call repeatedly from a flapping sensor. |
| `ha_home_maintenance.complete_task` | Mark a task complete. Accepts either an entity target or a `title` field — the `title` form is useful for a task created dynamically via `create_task`, since its entity id isn't known ahead of time. |

**Example — create a task when a sensor reports a fault, complete it when the sensor recovers:**

```yaml
automation:
  - alias: "Create filter-replacement task when purifier filter is empty"
    trigger:
      - platform: numeric_state
        entity_id: sensor.air_purifier_filter_life
        below: 1
    action:
      - service: ha_home_maintenance.create_task
        data:
          title: "Replace air purifier filter"
          icon: "mdi:air-filter"
          notify_when_overdue: true

  - alias: "Complete filter-replacement task when purifier filter is refilled"
    trigger:
      - platform: numeric_state
        entity_id: sensor.air_purifier_filter_life
        above: 99
    action:
      - service: ha_home_maintenance.complete_task
        data:
          title: "Replace air purifier filter"
```

---

## Screenshots

![Home Maintenance Pro task list](screenshots/ha-1.png)

---

## Contributing

Pull requests are welcome. For major changes, please open an issue first to discuss what you would like to change.

1. Fork the repository.
2. Run `scripts/setup` to install all dependencies.
3. Make your changes.
4. Run `scripts/lint` to check Python code style.
5. Run `scripts/develop` to build the frontend bundle.
6. Submit a pull request.
