from django.contrib.auth.password_validation import validate_password
from rest_framework import serializers

from .models import Utilisateur


class UtilisateurSerializer(serializers.ModelSerializer):
    role_libelle = serializers.CharField(source="get_role_display", read_only=True)
    magasins_codes = serializers.SlugRelatedField(
        source="magasins", slug_field="code", many=True, read_only=True
    )

    class Meta:
        model = Utilisateur
        fields = [
            "id", "username", "first_name", "last_name", "email",
            "role", "role_libelle", "matricule", "telephone", "fonction",
            "magasins", "magasins_codes", "is_active", "date_joined",
        ]
        read_only_fields = ["id", "date_joined"]
        extra_kwargs = {"magasins": {"write_only": True, "required": False}}


class UtilisateurCreateSerializer(serializers.ModelSerializer):
    password = serializers.CharField(write_only=True, validators=[validate_password])

    class Meta:
        model = Utilisateur
        fields = [
            "id", "username", "first_name", "last_name", "email", "password",
            "role", "matricule", "telephone", "fonction", "magasins",
        ]

    def create(self, validated_data):
        password = validated_data.pop("password")
        magasins = validated_data.pop("magasins", [])
        utilisateur = Utilisateur(**validated_data)
        utilisateur.set_password(password)
        utilisateur.save()
        utilisateur.magasins.set(magasins)
        return utilisateur


class MeSerializer(serializers.ModelSerializer):
    role_libelle = serializers.CharField(source="get_role_display", read_only=True)
    magasins = serializers.SlugRelatedField(slug_field="code", many=True, read_only=True)

    class Meta:
        model = Utilisateur
        fields = [
            "id", "username", "first_name", "last_name", "email",
            "role", "role_libelle", "fonction", "magasins", "is_staff", "is_superuser",
        ]
        read_only_fields = fields
