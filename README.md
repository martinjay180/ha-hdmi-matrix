# HDMI 8×8 Matrix for Home Assistant

**Version 0.1.0 — initial implementation; hardware validation pending.**

A local-polling integration for generic 8×8 HDMI matrices whose web interface exposes `HDMI_8X8.js`, `@PORTn`, and `@PORTAll`. No cloud, MQTT broker, Raspberry Pi, ESP32 or serial adapter required. This repository does not contain the original vendor's JavaScript or copied UI.

## Features

- Eight native Home Assistant select entities, one per physical HDMI output.
- Choose a source by its friendly name. Customize the eight input and output names independently.
- UI setup; no YAML configuration needed.
- Asynchronous HTTP with serialized read/write operations, a 5-second timeout per request, and no automatic re-sending of writes.
- Shared polling (default every 30 seconds; configurable 5–3600 seconds); one read returns all eight outputs.
- Verified switching, with immediate state propagation after successful readback and an error if the device does not confirm a command.
- A device-scoped `hdmi_matrix.route_all` action for full routing presets.
- Supports multiple matrices, distinguished by reported MAC.
- Home Assistant marks select entities unavailable when a scheduled poll fails.
- Repository structured for HACS custom integration installation.

## Quick start: manual installation (recommended for initial testing)

1. Unzip the repository.
2. Copy **the entire `custom_components/hdmi_matrix` directory** to your Home Assistant configuration directory, so the destination is `/config/custom_components/hdmi_matrix/manifest.json`. On HA OS, Samba Share, Studio Code Server or another supported file access method works. With a container installation, use the host path mounted as `/config`.
3. Restart Home Assistant.
4. Go to **Settings → Devices & services → Add integration**, search for **HDMI 8x8 Matrix** and select it.
5. Set the address to the matrix's IP (e.g. `192.0.2.10`) or your internal DNS hostname (`matrix.example`). These are illustrative addresses; substitute your actual matrix address. You can include a port if necessary. The matrix must be reachable from the HA VM/container itself.
6. Use the defaults initially: polling **30**, state indexing **0**, mixed PORTAll **off**. Setup performs a read only.
7. On the new device's page, check that eight selectors are present and that their current inputs match the actual matrix.
8. Use the integration's **Configure** option to set the friendly labels and adjust connection settings. Options reload the integration automatically.

The intended Home Assistant baseline is 2025.1 or newer. The protocol tests have run successfully, but the integration has not yet been loaded in a live Home Assistant installation here. Keep a working HA backup before installing any custom component.

### HACS installation

1. Install HACS first, if it is not already installed.
2. Open **HACS → ⋮ → Custom repositories**.
3. Enter `https://github.com/martinjay180/ha-hdmi-matrix` and select **Integration**.
4. Find **HDMI 8x8 Matrix** in HACS, download it and restart Home Assistant.
5. Add the integration through **Settings → Devices & services → Add integration** and enter your matrix's actual IP or hostname.
6. Do not maintain simultaneous manual and HACS copies of the same component.

For development forks, run `python3 prepare_repository.py YOUR_GITHUB_USERNAME/ha-hdmi-matrix` before publishing. Increment the manifest version and publish a GitHub release for versioned updates.

Repository format follows [HACS integration publishing guidance](https://www.hacs.xyz/docs/publish/integration/). Home Assistant integration patterns are described in the [config flow](https://developers.home-assistant.io/docs/config_entries_config_flow_handler/), [options flow](https://developers.home-assistant.io/docs/config_entries_options_flow_handler/), [data fetching](https://developers.home-assistant.io/docs/integration_fetching_data/) and [actions](https://developers.home-assistant.io/docs/dev_101_services/) docs. HACS validation itself has not been run against a real published repository.

## Use in automations

The integration creates native `select` entities. Verify the actual entity IDs under the device page, especially after renaming. An example for a matrix whose output 1 is named Living Room:

```yaml
action: select.select_option
target:
  entity_id: select.hdmi_matrix_living_room
data:
  option: Apple TV
```

Use an exact source name from the selector's options, such as TV Antenna, DVD or Apple TV. The entity ID above is illustrative; select the actual entity in the automation editor.

### Whole-house presets

Open **Developer tools → Actions**, select **HDMI 8x8 Matrix: Route all outputs**, choose your matrix in the device picker, and enter the routing string. The action YAML will look like:

```yaml
action: hdmi_matrix.route_all
data:
  device_id: YOUR_ACTUAL_MATRIX_DEVICE_ID
  routing: "11111111"
```

The first digit is output 1's input; the last digit is output 8's input. Numbers are physical input numbers, always 1–8, not source names or raw SWP values.

| Routing | Effect |
|---|---|
| `11111111` | All outputs to input 1 |
| `33333333` | All outputs to input 3 |
| `11223344` | Output pairs map to inputs 1–4 |
| `12345678` | Each output maps to same-numbered input |

Uniform routing uses the single PORTAll command. Mixed routing defaults to **eight serialized individual commands** for safety, potentially causing a brief stagger, and is not atomic. A partial failure may leave some outputs changed; the integration refreshes to report actual state, and the action raises an error. After verifying mixed PORTAll on your matrix, enable the experimental option to send one bulk command instead.

### Physical remote

For a tabletop Zigbee remote, pair a compatible remote using ZHA or Zigbee2MQTT (or use an existing compatible smart button). Make one Home Assistant automation per button press with the `select.select_option` action for the living-room output. Put clear labels on the buttons. This doesn't require custom remote firmware or the matrix's own IR remote. The TV must be on and set to the matrix's HDMI input; separate TV power/input control can be included in the automation where supported.

## Protocol notes and hardware verification

The following paths were captured from the existing web interface:

| Operation | Path |
|---|---|
| Select input 1 on output 8 | `/@PORT8=1.0.9247888853333431` |
| Route every output to input 1 | `/@PORTAll=11111111.0.01240548602013869` |
| Read all state | `/HDMI_8X8.js` |

The random suffix appears to prevent caching; each write generates a fresh suffix with the same `.0.<digits>` format. HTTP is plaintext by default. The client does not follow redirects or blindly trust an HTTP 200 as proof of switching. Do not expose your matrix's HTTP interface directly to the internet.

### Assumption 1: state is zero-based (default)

An observed status response after setting all outputs to input 1 contained `SWP1Data:"0"`, etc. This suggests zero-based indexing, but the relation was not tested across all eight inputs. The integration converts values 0–7 into 1–8 by default; select one-based mode in options if your actual matrix reports 1–8.

Use a non-critical output and a connected source. The following examples deliberately change physical routing; check that no one is watching before testing. Replace matrix.example with the actual DNS name or IP reachable on your own network.

```bash
curl -fsS 'http://matrix.example/HDMI_8X8.js'
curl -fsS 'http://matrix.example/@PORT8=1.0.13794265821371826'
curl -fsS 'http://matrix.example/HDMI_8X8.js'
curl -fsS 'http://matrix.example/@PORT8=8.0.59389126935748325'
curl -fsS 'http://matrix.example/HDMI_8X8.js'
```

Expected zero-based raw values for output 8: 0 then 7. Expected one-based values: 1 then 8. Intermediate raw values alone are ambiguous. Restore the original routing afterward.

### Assumption 2: mixed PORTAll digit order (disabled by default)

After documenting or saving your original routing, test on an idle matrix:

```bash
curl -fsS 'http://matrix.example/@PORTAll=12345678.0.25645571295303482'
curl -fsS 'http://matrix.example/HDMI_8X8.js'
```

Expected raw SWP1–SWP8 values: 0,1,2,3,4,5,6,7 in zero-based mode (1–8 in one-based mode). If physical outputs and reported state are correct, enable mixed PORTAll in the integration options. If not, leave it off. Restore original routing.

### Assumption 3: complete JSONP and timing

The original file showed a complete callback; the later pasted response was truncated. This integration requires a complete valid `settingsCallback({...});` with a valid MAC and all eight SWP fields. It rejects incomplete responses, HTML, invalid indexing or unexpected ranges instead of displaying guessed routing. No JavaScript execution is used.

A successful HTTP write is followed by state readback after a short delay. If state remains mismatched, the integration retries the read (not the write) up to three times. A firmware that takes longer or reports stale state may require tuning in `api.py`. If setup fails, run curl from the HA network and save the full response. Some embedded servers may have firmware-specific quirks; this is only for this observed protocol.

## Tests

Run from the extracted repository:

```bash
python3 -m venv .venv
source .venv/bin/activate
pip install -r requirements-test.txt
python -m unittest discover -s tests -v
python -m compileall -q custom_components
```

The tests exercise parsing, both state-index modes, malformed/truncated responses, invalid input, hostname validation, command formatting, HTTP status failures, missing readback, uniform and mixed routing, the experimental mixed mode and concurrent writes against a real local aiohttp mock server. GitHub Actions runs these tests on pushes and PRs.

Not tested: actual matrix hardware, full HA runtime/config-flow integration tests, HACS repository validation, or an actual HA UI. A hardware acceptance checklist is in [VALIDATION.md](VALIDATION.md).

## Uninstall

Delete the integration entry in Home Assistant, remove the component folder manually or uninstall through HACS (whichever installed it), then restart. No routing is changed during setup or removal. Automations referencing removed entities must be edited or deleted.
