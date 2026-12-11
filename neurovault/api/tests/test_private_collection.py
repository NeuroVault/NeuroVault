import gzip
import io
import re

import nibabel as nib
import numpy as np
from django.apps import apps
from django.contrib.auth.models import User
from django.core.files.uploadedfile import SimpleUploadedFile
from rest_framework import status
from rest_framework.test import APITestCase

from neurovault.apps.statmaps.models import Collection
from neurovault.apps.statmaps.tests.utils import clearDB

TOKEN = re.compile(r"^[A-Z]{8}$")


def _tiny_nifti():
    data = np.random.RandomState(0).randn(91, 109, 91).astype("float32")
    affine = np.array(
        [[-2, 0, 0, 90], [0, 2, 0, -126], [0, 0, 2, -72], [0, 0, 0, 1]], float
    )
    img = nib.Nifti1Image(data, affine)
    raw = io.BytesIO()
    with gzip.GzipFile(fileobj=raw, mode="wb") as gz:
        gz.write(img.to_bytes())
    return SimpleUploadedFile("tiny.nii.gz", raw.getvalue())


class TestPrivateCollectionMadeThroughAPI(APITestCase):
    """A private collection made with POST /api/collections/ opens at its private link."""

    def setUp(self):
        self.user = User.objects.create_user("PrivateOwner")
        self.client.force_authenticate(user=self.user)
        response = self.client.post(
            "/api/collections/", {"name": "Unlisted", "private": True}, format="json"
        )
        self.assertEqual(response.status_code, status.HTTP_201_CREATED)
        self.created = response.data
        self.collection = Collection.objects.get(pk=response.data["id"])

    def tearDown(self):
        clearDB()

    def test_token_is_the_form_the_lookups_accept(self):
        token = self.collection.private_token
        self.assertRegex(token, TOKEN)
        self.assertTrue(self.created["url"].endswith("/collections/%s/" % token))

    def test_collection_opens_at_its_token(self):
        token = self.collection.private_token
        self.client.force_authenticate(user=None)
        response = self.client.get("/api/collections/%s/" % token)
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertEqual(response.data["id"], self.collection.id)
        response = self.client.get("/collections/%s/" % token)
        self.assertEqual(response.status_code, status.HTTP_200_OK)

    def test_id_stays_closed(self):
        self.client.force_authenticate(user=None)
        response = self.client.get("/api/collections/%s/" % self.collection.id)
        self.assertIn(response.status_code, (403, 404))

    def test_owner_uploads_at_token_and_image_opens_at_token(self):
        token = self.collection.private_token
        response = self.client.post(
            "/api/collections/%s/images/" % token,
            {
                "name": "map",
                "modality": "Other",
                "map_type": "T",
                "file": _tiny_nifti(),
            },
            format="multipart",
        )
        self.assertEqual(response.status_code, status.HTTP_201_CREATED, response.data)
        image_id = response.data["id"]

        self.client.force_authenticate(user=None)
        response = self.client.get("/api/images/%s-%s/" % (token, image_id))
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertEqual(response.data["id"], image_id)


class TestRegeneratePrivateTokens(APITestCase):
    def tearDown(self):
        clearDB()

    def test_lowercase_tokens_replaced(self):
        from importlib import import_module

        migration = import_module(
            "neurovault.apps.statmaps.migrations.0006_regenerate_private_tokens"
        )
        user = User.objects.create_user("Legacy")
        legacy = Collection.objects.create(owner=user, name="legacy", private=True)
        good = Collection.objects.create(owner=user, name="good", private=True)
        good_token = good.private_token
        # what the API used to store
        Collection.objects.filter(pk=legacy.pk).update(private_token="7ce1f2cb")

        migration.regenerate_private_tokens(apps, None)

        legacy.refresh_from_db()
        good.refresh_from_db()
        self.assertRegex(legacy.private_token, TOKEN)
        self.assertEqual(good.private_token, good_token)
