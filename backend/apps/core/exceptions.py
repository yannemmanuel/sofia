import logging

from rest_framework.views import exception_handler

logger = logging.getLogger("sodeci")


class RegleMetierError(Exception):
    """Levée par la couche service quand une règle métier empêche l'opération demandée."""


def exception_handler_standardise(exc, context):
    """Uniformise le format JSON des erreurs API : {"erreur": {"code", "message", "details"}}.

    Sans ce handler, DRF renvoie des formats hétérogènes selon le type d'exception, ce qui
    complique l'exploitation côté front-end (3 profils de tableaux de bord) et les intégrations.
    """
    response = exception_handler(exc, context)

    if response is not None:
        response.data = {
            "erreur": {
                "code": response.status_code,
                "message": _message_principal(response.data),
                "details": response.data,
            }
        }
        return response

    logger.exception("Exception non gérée dans %s", context.get("view"))
    return None


def _message_principal(data):
    if isinstance(data, dict):
        for cle in ("detail", "non_field_errors"):
            if cle in data:
                valeur = data[cle]
                return valeur[0] if isinstance(valeur, list) else str(valeur)
        premiere_cle = next(iter(data), None)
        if premiere_cle is not None:
            valeur = data[premiere_cle]
            return f"{premiere_cle}: {valeur[0] if isinstance(valeur, list) else valeur}"
    if isinstance(data, list) and data:
        return str(data[0])
    return "Une erreur est survenue."
