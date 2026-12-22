# Acceptance checklist — initial deployment

Record the Home Assistant and matrix firmware versions, physical input/output mappings, and date. Use a test output and sources before configuring household-wide automations.

- [ ] HA can resolve and reach the matrix's HTTP address.
- [ ] GET /HDMI_8X8.js returns a complete callback, MAC and eight SWP values.
- [ ] Capture existing routing before any test.
- [ ] Test first and last inputs on a single output; verify state index using the README.
- [ ] Install the integration and restart. Confirm eight select entities and one device.
- [ ] Verify initial read-only setup, correct current inputs, and no unexpected changes.
- [ ] Set a single output using HA; verify its physical source and immediate readback.
- [ ] Change routing on the matrix web interface or front panel; verify HA sees it by the next poll.
- [ ] Rename sources and outputs in Configure; verify selectors and stable entity unique IDs.
- [ ] Set a uniform route via the action UI; verify all physical outputs.
- [ ] Set a mixed route with experimental option off; verify the sequential fallback.
- [ ] Optional: validate a mixed PORTAll request directly before enabling experimental mode.
- [ ] Disconnect matrix network temporarily; entities should become unavailable; reconnect and confirm recovery.
- [ ] Restore the previously recorded routing.
- [ ] If publishing: set manifest metadata, push and validate HACS custom repository download/update flow.
- [ ] Create living room automations for the actual antenna, DVD and Apple TV input names.
