from django.http import HttpResponseRedirect
from django.utils.deprecation import MiddlewareMixin

from neurovault.apps.statmaps.utils import HttpRedirectException


class CollectionRedirectMiddleware(MiddlewareMixin):
    """Turn HttpRedirectException into a redirect.

    get_collection() and get_image() raise it to send the owner of a private
    collection from its numeric id to its private link.
    """

    def process_exception(self, request, exception):
        if isinstance(exception, HttpRedirectException):
            return HttpResponseRedirect(exception.args[0])
