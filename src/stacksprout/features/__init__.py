"""Optional product modules.

A generated product rarely ships every capability on day one, but the wiring for it
should exist from the start. Each module registers a `Feature`: a configuration flag,
a router factory and a default. `mount_features` decides what the running app exposes.
"""

from stacksprout.features.registry import FEATURES, Feature, enabled_features, mount_features

__all__ = ["FEATURES", "Feature", "enabled_features", "mount_features"]
