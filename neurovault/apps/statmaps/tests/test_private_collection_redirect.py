from django.contrib.auth.models import User
from django.test import TestCase

from neurovault.apps.statmaps.models import Collection
from neurovault.apps.statmaps.utils import generate_url_token


class PrivateCollectionOwnerRedirectTest(TestCase):
    """The owner of a private collection opening it by id is sent to its private link."""

    def setUp(self):
        self.owner = User.objects.create_user("Owner")
        self.collection = Collection.objects.create(
            owner=self.owner,
            name="Private",
            private=True,
            private_token=generate_url_token(),
        )

    def test_owner_redirected_from_id_to_token(self):
        self.client.force_login(self.owner)
        response = self.client.get("/collections/%s/" % self.collection.id)
        self.assertEqual(response.status_code, 302)
        self.assertEqual(
            response["Location"], "/collections/%s/" % self.collection.private_token
        )

    def test_others_still_refused(self):
        self.client.force_login(User.objects.create_user("Stranger"))
        response = self.client.get("/collections/%s/" % self.collection.id)
        self.assertEqual(response.status_code, 403)

    def test_anonymous_still_refused(self):
        response = self.client.get("/collections/%s/" % self.collection.id)
        self.assertEqual(response.status_code, 403)
