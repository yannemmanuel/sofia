import logging

logger = logging.getLogger("sodeci")


class RequestExceptionLoggingMiddleware:
    """Journalise toute exception non interceptée par DRF (ex. vues classiques, erreurs 500)."""

    def __init__(self, get_response):
        self.get_response = get_response

    def __call__(self, request):
        return self.get_response(request)

    def process_exception(self, request, exception):
        logger.error("Erreur non gérée sur %s %s : %s", request.method, request.path, exception)
        return None
