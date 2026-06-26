from rest_framework.permissions import IsAuthenticated
from rest_framework.response import Response
from rest_framework.views import APIView

from apps.alerts.models import Alerte, OUVERTS
from apps.alerts.services import compter_par_niveau
from apps.core.permissions import EstResponsableOuDirection, PerimetreMagasinMixin, obtenir_magasin_ids_perimetre
from apps.core.utils import borner
from apps.forecasting.models import PrevisionConsommation
from apps.forecasting.serializers import PrevisionConsommationSerializer
from apps.kpis.models import KPISnapshot
from apps.kpis.services import synthetiser
from apps.scoring.models import ScoreApprovisionnement
from apps.scoring.serializers import ScoreApprovisionnementSerializer

from .serializers import ClassementMagasinSerializer
from .services import besoins_urgents, classement_magasins, tendances, top_risques

NB_ELEMENTS_TOP = 10
JOURS_TENDANCE_DEFAUT = 30


class SyntheseDashboardView(PerimetreMagasinMixin, APIView):
    """Vue de synthèse unique pour les tableaux de bord : son contenu s'adapte automatiquement
    au périmètre de l'utilisateur authentifié (Magasinier -> son/ses magasin(s), Responsable ->
    sa région, Direction -> vision nationale), sans endpoint distinct par profil."""

    permission_classes = [IsAuthenticated]
    magasin_lookup_field = "magasin"

    def get(self, request):
        user = request.user

        kpis_queryset = self.filtrer_par_perimetre(KPISnapshot.objects.all())
        alertes_queryset = self.filtrer_par_perimetre(Alerte.objects.all()).filter(statut__in=OUVERTS)
        scores_queryset = self.filtrer_par_perimetre(
            ScoreApprovisionnement.objects.select_related("article", "magasin")
        )
        previsions_queryset = self.filtrer_par_perimetre(
            PrevisionConsommation.objects.select_related("article", "magasin")
        )

        donnees = {
            "profil": {
                "role": user.role,
                "nb_magasins_perimetre": None if user.est_direction else user.magasins.count(),
            },
            "kpis": synthetiser(kpis_queryset) or {},
            "alertes": compter_par_niveau(alertes_queryset),
            "top_risques": ScoreApprovisionnementSerializer(
                top_risques(scores_queryset, NB_ELEMENTS_TOP), many=True
            ).data,
            "besoins_urgents": PrevisionConsommationSerializer(
                besoins_urgents(previsions_queryset, NB_ELEMENTS_TOP), many=True
            ).data,
        }
        return Response(donnees)


class ClassementMagasinsView(APIView):
    """Classement des magasins du périmètre par niveau de risque décroissant : vue de
    comparaison réservée aux profils Responsable/Direction (peu pertinente pour un Magasinier,
    généralement affecté à un seul magasin)."""

    permission_classes = [EstResponsableOuDirection]

    def get(self, request):
        magasin_ids = obtenir_magasin_ids_perimetre(request.user)
        queryset = classement_magasins(magasin_ids)
        return Response(ClassementMagasinSerializer(queryset, many=True).data)


class TendancesDashboardView(APIView):
    """Série temporelle des indicateurs du périmètre (paramètre `jours`, 1 à 365, défaut 30) :
    alimente les graphiques de tendance des tableaux de bord."""

    permission_classes = [IsAuthenticated]

    def get(self, request):
        try:
            jours = int(request.query_params.get("jours", JOURS_TENDANCE_DEFAUT))
        except (TypeError, ValueError):
            jours = JOURS_TENDANCE_DEFAUT
        jours = int(borner(jours, 1, 365))

        magasin_ids = obtenir_magasin_ids_perimetre(request.user)
        return Response(tendances(magasin_ids, jours))
