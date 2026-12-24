"""Select the registered OAuth sources in the existing Authentik sign-in stage.

Run inside Authentik using `ak shell`. Keep the password flow and any other
sources intact. Allow the worker time to reconcile the optional blueprint.
"""

from time import monotonic, sleep

from django.db import transaction
from authentik.sources.oauth.models import OAuthSource
from authentik.stages.identification.models import IdentificationStage


def select_sources():
    slugs = ["crystal-bridge-apple", "crystal-bridge-google"]
    deadline = monotonic() + 180
    while monotonic() < deadline:
        sources = list(OAuthSource.objects.filter(slug__in=slugs, enabled=True))
        if len(sources) == 2:
            break
        sleep(2)
    else:
        raise RuntimeError("The Apple and Google sources are not ready")
    for source in sources:
        if (
            source.user_matching_mode != "identifier"
            or source.provider_type != source.slug.removeprefix("crystal-bridge-")
            or not source.consumer_key
            or not source.consumer_secret
        ):
            raise RuntimeError(
                "Check the provider configuration and identifier matching"
            )
    with transaction.atomic():
        stages = IdentificationStage.objects.select_for_update()
        stage = stages.filter(name="crystal-email-identification").first()
        if stage is None:
            stage = stages.get(name="default-authentication-identification")
        else:
            from django.conf import settings

            if "data.crystal_identity.ManagedSources" not in settings.MIDDLEWARE:
                raise RuntimeError("The managed callback handler is missing")
        stage.sources.add(*sources)
        if not stage.show_source_labels:
            stage.show_source_labels = True
            stage.save(update_fields=["show_source_labels"])
    print("CRYSTAL_SOCIAL_SOURCES_READY")


select_sources()
