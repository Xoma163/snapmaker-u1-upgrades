"""Give the U1 cover detector time to settle before Klipper reports ready."""

import logging


class TopCoverWait:
    def __init__(self, config):
        self.printer = config.get_printer()
        self.timeout = config.getfloat("timeout", 3.0, minval=0.0, maxval=3.0)
        self.interval = config.getfloat("check_interval", 0.05,
                                        minval=0.02, maxval=0.5)
        self.printer.register_event_handler("klippy:connect", self._connect)

    def _connect(self):
        purifier = self.printer.lookup_object("purifier", None)
        if purifier is None or not self.timeout:
            return
        reactor = self.printer.get_reactor()
        start = reactor.monotonic()
        deadline = start + self.timeout
        while self.printer.get_state_message()[1] == "startup":
            now = reactor.monotonic()
            try:
                detected = purifier.get_status(now).get("power_detected")
            except Exception:
                logging.exception("[top_cover_wait] Status unavailable; skipping wait")
                return
            if detected is None or detected or now >= deadline:
                logging.info("[top_cover_wait] power_detected=%s after %.3fs",
                             detected, now - start)
                return
            # Yield to the MCU callbacks. Never override the reported cover state.
            reactor.pause(min(now + self.interval, deadline))


def load_config(config):
    return TopCoverWait(config)
