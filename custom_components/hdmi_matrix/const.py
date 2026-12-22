"""Configuration constants."""
DOMAIN = "hdmi_matrix"
PORTS = 8
CONF_POLL_INTERVAL = "poll_interval"
CONF_STATE_INDEX = "state_index"
CONF_MIXED_BULK = "mixed_bulk"
CONF_INPUT_PREFIX = "input_"
CONF_OUTPUT_PREFIX = "output_"
DEFAULT_POLL_INTERVAL = 30
DEFAULT_STATE_INDEX = 0
DEFAULT_MIXED_BULK = False
SERVICE_ROUTE = "route_all"

def input_names(settings):
    """Return ordered source labels."""
    return [settings.get(f"input_{i}", f"Input {i}") for i in range(1, 9)]

def output_names(settings):
    """Return ordered destination labels."""
    return [settings.get(f"output_{i}", f"Output {i}") for i in range(1, 9)]
