"""Give every private link the token form that NeuroVault can look up.

Collections made through the API got ``str(uuid.uuid4())[:8]`` as their private
token: lowercase hex. ``get_collection()`` and the image API only treat
``^[A-Z]{8}$`` as a private token, so those links never opened (the lookup fell
through to the primary key and failed). Nothing that worked depends on the old
values, so they are replaced with tokens of the form ``generate_url_token()``
makes. A private collection with no token gets one too.
"""
import random
import string

from django.db import migrations

TOKEN_PATTERN = r"^[A-Z]{8}$"


def _new_token(Collection, taken):
    while True:
        token = "".join(random.choice(string.ascii_uppercase) for _ in range(8))
        if token not in taken and not Collection.objects.filter(private_token=token).exists():
            taken.add(token)
            return token


def regenerate_private_tokens(apps, schema_editor):
    Collection = apps.get_model("statmaps", "Collection")
    taken = set()
    stale = Collection.objects.exclude(private_token__isnull=True).exclude(
        private_token__regex=TOKEN_PATTERN
    )
    missing = Collection.objects.filter(private=True, private_token__isnull=True)
    for collection in list(stale) + list(missing):
        collection.private_token = _new_token(Collection, taken)
        collection.save(update_fields=["private_token"])


class Migration(migrations.Migration):

    dependencies = [
        ("statmaps", "0005_alter_basecollectionitem_modify_date"),
    ]

    operations = [
        migrations.RunPython(regenerate_private_tokens, migrations.RunPython.noop),
    ]
