from rest_framework import serializers

from apps.kpis.serializers import KPISnapshotSerializer


class ClassementMagasinSerializer(KPISnapshotSerializer):
    region = serializers.CharField(source="magasin.region", read_only=True)
    nb_alertes_ouvertes = serializers.IntegerField(read_only=True)

    class Meta(KPISnapshotSerializer.Meta):
        fields = KPISnapshotSerializer.Meta.fields + ["region", "nb_alertes_ouvertes"]
