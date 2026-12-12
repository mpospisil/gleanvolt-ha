# Gleanvolt for Home Assistant

A native Home Assistant integration for [Gleanvolt](https://github.com/mpospisil/gleanvolt). It shows
the live data, lets you pick a charge mode and set what that mode needs, and starts and stops
charging. It talks to Gleanvolt's [HTTP API](https://github.com/mpospisil/gleanvolt/blob/main/docs/HTTP_API.md)
and **needs no MQTT broker**.

**Requires Gleanvolt 1.2.0 or later.** Setup reads the version from the controller and refuses an
older one, naming the version it found. **Minimum battery SOC**, **SOC resume margin** and **Min solar
surplus** need **Gleanvolt 1.3.0 or later**. With 1.2 the integration works without them, and they
don't appear at all. **Charger**, **Charger unavailable** and **Suspended since** need **Gleanvolt
1.3.1 or later** and are likewise absent before it. After updating Gleanvolt, reload the integration
(**⋮ → Reload** on its entry) and they appear.

> **Use this integration or Gleanvolt's MQTT discovery, not both.** With both, the installation shows
> up as two devices with the same entities. MQTT discovery suits a setup that already runs a broker.
> This integration is the way to connect when there is no broker. It can also report a refusal back to
> the person who pressed the button, offers a real date-time entity, and has service actions with typed
> fields.

## Install

1. **In Gleanvolt**, open **Settings → Installation → API access**. Switch the API on, type
   `home-assistant` as the client's name, and press **Create key**. Then press **Restart** on
   **Settings → Health**. The key's name is what the log and each charging session record as the
   source of an action, for example *"API (home-assistant) started Targeted"*.
2. **Install it.**
   - **Home Assistant 2026.11 and later** use the built-in Marketplace, which replaced HACS. Open
     **Settings → Marketplace** (accept the warning the first time), choose **Add from link**, enter
     `mpospisil/gleanvolt-ha`, and **Add**. If it asks you to connect GitHub, approve it on github.com;
     if it asks for a **Type**, choose **Integration**. Open **Gleanvolt**, install it, and restart Home
     Assistant when the repair asks for it.
   - **Older Home Assistant, with HACS:** open **HACS → ⋮ → Custom repositories** and add
     `https://github.com/mpospisil/gleanvolt-ha` with the type **Integration**. Install **Gleanvolt**,
     then restart Home Assistant.
3. **Settings → Devices & services.** Gleanvolt announces itself on the network (`_gleanvolt._tcp`),
   so Home Assistant offers **Gleanvolt discovered** with the address filled in. Paste the key. If
   it isn't discovered, use **Add integration → Gleanvolt** and enter the host, the port (8090) and
   the key.

The form says what went wrong: the key was refused, nothing answered at that address, the API is
switched off (and where to switch it on), or Gleanvolt is older than 1.2.0.

Once it is set up:

- **Reconfigure** changes the host or port. The entities and their history stay, because they are
  tied to the installation's id and not to its address.
- **Re-authenticate** is offered on its own if the key stops working.
- **Configure** sets how often the live status is read: every 10 s by default, from 5 to 60 s.
- **Download diagnostics** gives the last answers from the controller, with the key removed.

## What you get

One device per installation. Its **software version** is the Gleanvolt build. **Visit** opens the web
UI. Each entity's meaning is described in Gleanvolt's
[Home Assistant page](https://github.com/mpospisil/gleanvolt/blob/main/docs/HOME_ASSISTANT.md#what-each-entity-means).

- **Live data.** The mode, the control state, the charger's status, solar, forecast, surplus, grid,
  battery and EV power, the currents, session energy and the battery loan. There are binary sensors
  for *Car connected*, *Charging now* and *Battery hold active*. Power and energy are set up for the
  energy dashboard, and **Grid price** is its *current price* entity.
- **The charger** (Gleanvolt 1.3.1 and later). **Charger** says whether Gleanvolt can control the
  charger: `available`, `no_plugin`, `needs_owner` or `error`, with Gleanvolt's sentence as its
  `reason` attribute. **Charger unavailable** is the same as a problem sensor, on while it isn't
  `available`. While it isn't, a running mode is suspended (*Control state* `suspended`, since
  **Suspended since**) and resumes by itself when the charger is back, and starting a mode is refused
  with Gleanvolt's reason. `needs_owner` is the one worth a notification.
- **The car** (*Car SOC*, *Car range*, *Car reading age*, *Car reading stale*) and **the tariff**
  (*Low tariff*, *Tariff change*, *Grid price*). From Gleanvolt 1.5, **Grid price** is what a kWh
  bought costs now with distribution included, as the tariff's pricing makes it (a spot price from the
  grid price plugin plus distribution, or the tariff's own price), and **Export price** is what a kWh
  sold earns now.
- **The running plan.** The *Forecasted* day plan, the *Targeted* plan and *Fast* progress. Each is
  `unknown` while its mode isn't running.
- **Controls that act at once.** **Charge mode** (select), **Start** and **Stop charging** (buttons), **Battery
  discharge hold**, **Fast low tariff only**, **SolarGrid low tariff only** and **Forecasted until
  full** (switches).
- **Price limit** (Gleanvolt 1.5 and later, in place of the low-tariff-only switches). **Price limit**
  (number, −100 to 100 in the site currency per kWh, step 0.001) is one value for every mode, as on
  Gleanvolt's Settings → Forecast & prices (gleanvolt #558). **Fast price limit** and **SolarGrid price
  limit** (switches) turn it on for that mode: the mode then charges only while the import price,
  distribution included, is at most the limit, and waits otherwise, an unknown price included. For low
  tariff only on a fixed import price, set the limit to the low tariff's price. They act at once and are
  the same as the web UI's. Up to v0.4.0 each mode had its own max price (**Fast max price**,
  **SolarGrid max price**, **Target max price**); those numbers are removed when the integration loads,
  so an automation or dashboard that used them needs **Price limit** instead. After Gleanvolt is upgraded to 1.5 and the integration reloaded, the old
  low-tariff-only switches are no longer provided: remove them from the device page.
- **Settings that act at once** (Gleanvolt 1.3 and later). **Minimum battery SOC** (0–100 %, step 5),
  **SOC resume margin** (0–50 %) and **Min solar surplus** (0–20000 W, step 100), the same numbers as
  the web UI's *Forecasted*, *Targeted* and *SolarGrid* tabs. A change applies from the next poll,
  including to a running mode, and a change made in the web UI shows here at the next refresh.
- **Parameters for the next start.** *Mode to start*, *Fast basis*, *Fast energy*, *Fast target SOC*, *Fast departure*,
  *Target basis*, *Target energy*, *Target SOC*, *Departure*, *Charge priority*, *Target rest SOC*,
  *Target sun only* and *Target low tariff only*; from Gleanvolt 1.5 *Target price limit* in place of
  *Target low tariff only*: it turns the price limit on for the targeted charge.

### Starting a mode, like the web UI's tabs

The web UI's **Charging plan** has a tab per mode: you open one, set what it needs, and press **Start**.
The integration has the same three parts:

- **Mode to start** is the tab: which mode the parameters and the button are for. It is kept in Home
  Assistant and starts nothing by itself.
- The **parameters** for Fast and Targeted (*Fast basis*, *Fast energy*, *Departure*, …) are also kept in
  Home Assistant. They survive a Home Assistant restart and are sent only at a start.
- **Start** starts the mode in *Mode to start* with its parameters.

**Charge mode** always shows the mode Gleanvolt is actually in. Picking a mode there starts it straight
away with the same held parameters, and **Off** stops charging, as does **Stop charging**. If Gleanvolt
refuses, for example *Targeted* with no departure set, Home Assistant shows its reason and nothing
starts.

**The Gleanvolt panel** in the sidebar shows this the way the web UI does. Pick a mode in *Mode to
start*, and only that mode's controls and figures appear, with its **Start** button, the way a tab
does. With Gleanvolt 1.3, *Forecasted* also shows *Minimum battery SOC* and *SOC resume margin*,
*Targeted* shows *Minimum battery SOC*, and *SolarGrid* shows *Min solar surplus*, as in the web UI.
With 1.3.1 the charging section also shows *Charger*, and *Suspended since* while a mode is suspended.
With 1.5 *Fast*, *SolarGrid* and *Targeted* show their price limit switch and the price limit in place of
low tariff only, and the PV section shows *Export price*. Nothing has to be set up: the integration adds the panel when it loads, with a card per
installation. The same view is in the card picker as **Gleanvolt** (*Edit dashboard → Add card →
Gleanvolt*), with no configuration, for anyone who wants it on their own dashboard. With more than one
installation, the card takes `device_id`. The card finds its entities by the integration's own keys, so
renamed entities, an area in the entity id, or a Home Assistant in Czech make no difference. The device
page still lists every entity at once.

Gleanvolt still boots in `Off` and starts charging only when asked. While a *Targeted* or *Fast*
charge runs, the plan sensors show the running request, wherever it was started. The held entities
show the next one. A plan's figures are `unknown` while its mode isn't running.

**Fast departure** can't be emptied, because Home Assistant's date-time entity has no empty value. A
departure already in the past means *charge now*.

## Service actions

These are for automations and scripts. They take their own fields, so nothing depends on the held
entities.

```yaml
# 80% by 7:00 tomorrow, low tariff only
action: gleanvolt.start_charging
data:
  mode: targeted
  target_soc: 80
  depart_by: "{{ (today_at('07:00') + timedelta(days=1)).isoformat() }}"
  low_tariff_only: true
```

```yaml
# What would it cost? Starts nothing and writes nothing to the charger.
action: gleanvolt.preview_targeted
data:
  target_soc: 80
  depart_by: "{{ (today_at('07:00') + timedelta(days=1)).isoformat() }}"
response_variable: quote
# quote.plan.gridEnergyWh, quote.plan.shortfallWh, quote.plan.reason …
```

| Action | Fields |
|---|---|
| `gleanvolt.start_charging` | `mode` (`solar`, `forecasted`, `solar_grid`, `fast_no_battery`, `targeted`). For a fast charge: `basis` (`full`, `energy`, `soc`), `energy_kwh`, `target_soc`, `depart_by`. For a targeted charge: `energy_kwh` or `target_soc`, `depart_by`, `priority` (`cheapest`, `just_in_time`), `rest_soc`, `sun_only`, `low_tariff_only`, and from Gleanvolt 1.5 `max_price_per_kwh` (−100 to 100: charge only while the import price is at most this; starting with it sets the price limit for every mode). Fails with Gleanvolt's reason when it refuses. |
| `gleanvolt.stop_charging` | None. |
| `gleanvolt.preview_targeted` | The targeted fields. Returns the plan as response data: the same answer as `POST /api/v1/plans/targeted/preview`. |

Each action also takes `config_entry_id`. You only need it with more than one Gleanvolt.

## Not in this release

- **Push updates.** It polls: `/status` every 10 s; the car, the tariff, the two options (from 1.5
  the price limits and the grid prices) every minute; `/health` every 5 minutes. It never asks for weather.
- **The rest of Settings: the tariff table, Solcast and the setup wizard.** These stay in the web UI.
- **Stopping the service.** The API doesn't do it, by design.

## Development

```bash
docker run --rm -v "$PWD":/w -w /w python:3.13 sh -c \
  "pip install -q -r requirements_test.txt ruff && ruff check . && ruff format --check . && pytest -q"
```

`contract/openapi.json` is the document a Gleanvolt installation serves at `/api/v1/openapi.json`,
currently from main after gleanvolt #538 (the 1.5 line). Every route and field the integration uses is also in 1.2.0, except the runtime
settings, which are in 1.3.0 and are created only from that version, and the charger's availability
(`chargerState` and the rest), which is in 1.3.1 and is created only when `/status` carries it, and the price limits and grid
prices (`/charging/price-limit`, `/grid-prices/timeline`), which are in 1.5 and are used only when
`/status` carries `priceLimit`. `tests/test_contract.py` checks that every route, every field the entities read
and every field the integration sends exists in it. Refresh the contract when you raise the minimum
version.

**Releasing:** set `version` in `custom_components/gleanvolt/manifest.json` and push a tag
`v<that version>`. The release workflow checks that the two match and publishes a GitHub release,
which the Marketplace (or HACS) offers as an update. The Marketplace checks for new releases every 6
hours. Without a release it installs from `main`, with nothing to compare an update against.

## License

MIT
