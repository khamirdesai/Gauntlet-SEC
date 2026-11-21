"""Print what the repository environment provides, as JSON. Standalone: runs in the target environment."""
import json
import platform
from importlib import metadata

distributions = sorted({(d.metadata["Name"] or "").lower().replace("_", "-") for d in metadata.distributions()}
                       - {""})
modules = sorted(m for m in metadata.packages_distributions() if m.isidentifier())
print(json.dumps({"python_version": platform.python_version(), "distributions": distributions,
                  "modules": modules}))
