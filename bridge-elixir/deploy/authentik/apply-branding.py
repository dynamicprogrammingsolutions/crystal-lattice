"""Run with ``ak shell < apply-branding.py`` inside the Authentik server.

Set CRYSTAL_BRANDING_DIR to the directory of the maintained SVG assets.
The default is the sibling branding directory in the synced deployment.
"""

import json
from datetime import datetime, timezone
from pathlib import Path
import os
import shutil

from django.db import transaction
from authentik.brands.models import Brand
from authentik.flows.models import Flow

assets = Path(os.environ.get("CRYSTAL_BRANDING_DIR", "/tmp/crystal-lattice-branding"))
assert all(
    (assets / name).is_file()
    for name in ("wordmark-light.svg", "wordmark-dark.svg", "icon.svg")
)
fields = ("branding_title", "branding_logo", "branding_favicon", "branding_custom_css")
with transaction.atomic():
    brand = Brand.objects.select_for_update().get(default=True)
    flow = Flow.objects.get(slug="default-authentication-flow")
    backup = Path("/data/backups/crystal-lattice-branding")
    backup.mkdir(parents=True, exist_ok=True, mode=0o700)
    record = {
        "brand_pk": str(brand.pk),
        "brand": {key: getattr(brand, key) for key in fields},
        "flow_pk": str(flow.pk),
        "flow_title": flow.title,
    }
    target = backup / (
        datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%S%fZ") + ".json"
    )
    target.write_text(json.dumps(record, indent=2))
    target.chmod(0o600)
    media = Path("/data/media/public/branding/crystal-lattice")
    media.mkdir(parents=True, exist_ok=True)
    for name in ("wordmark-light.svg", "wordmark-dark.svg", "icon.svg"):
        if (
            not (media / name).is_file()
            or (media / name).read_bytes() != (assets / name).read_bytes()
        ):
            shutil.copyfile(assets / name, media / name)
    brand.branding_title = "Crystal Lattice"
    brand.branding_logo = "branding/crystal-lattice/wordmark-%(theme)s.svg"
    brand.branding_favicon = "branding/crystal-lattice/icon.svg"
    brand.branding_custom_css = """
:host { --pf-c-login__header-brand--MarginBottom: 1.5rem; }
.pf-c-login__main-header.pf-c-brand { width: min(340px, 100%); height: auto; max-height: 76px; }
.pf-c-title { letter-spacing: -.015em; }
.pf-c-login__footer, ak-brand-links, :host(ak-brand-links) { display: none; }
""".strip()
    brand.save(update_fields=fields)
    flow.title = "Sign in to Crystal Lattice"
    flow.save(update_fields=["title"])
print("Crystal Lattice branding applied; private backup: " + str(target))
