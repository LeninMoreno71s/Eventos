from django.contrib.auth.models import User
from django.contrib.auth.password_validation import validate_password
from rest_framework import serializers

from .models import Categoria, Etiqueta, Evento


class CategoriaSerializer(serializers.ModelSerializer):
    nombre = serializers.CharField(required=True, allow_blank=False, min_length=1, max_length=100)

    class Meta:
        model = Categoria
        fields = ["id", "nombre"]


class EtiquetaSerializer(serializers.ModelSerializer):
    nombre = serializers.CharField(required=True, allow_blank=False, min_length=1, max_length=50)

    class Meta:
        model = Etiqueta
        fields = ["id", "nombre"]


class EventoSerializer(serializers.ModelSerializer):
    # IDs planos que recibe el cliente
    categoria = serializers.PrimaryKeyRelatedField(
        queryset=Categoria.objects.all(),
        required=False,          # ← porque el contrato E2 lo hace opcional
        allow_null=True,         # ← porque categoria puede ser null
    )
    etiquetas = serializers.PrimaryKeyRelatedField(
        queryset=Etiqueta.objects.all(),
        many=True,
        required=False,
    )

    # Detalles anidados read-only
    categoria_detalle = CategoriaSerializer(source="categoria", read_only=True)
    etiquetas_detalle = EtiquetaSerializer(source="etiquetas", many=True, read_only=True)

    # organizador = username del User, SOLO LECTURA → E2 lo ignora
    organizador = serializers.SlugRelatedField(slug_field="username", read_only=True)

    class Meta:
        model = Evento
        fields = [
            "id",
            "titulo",
            "descripcion",
            "lugar",
            "categoria",
            "categoria_detalle",
            "etiquetas",
            "etiquetas_detalle",
            "organizador",
        ]


class UsuarioSerializer(serializers.ModelSerializer):
    """Solo para /auth/profile (el contrato no lo exige pero el profe lo tenía)."""
    class Meta:
        model = User
        fields = ["id", "username", "email"]


class RegistroSerializer(serializers.ModelSerializer):
    password = serializers.CharField(
        write_only=True, validators=[validate_password]
    )
    password2 = serializers.CharField(write_only=True, label="Confirmar contraseña")

    class Meta:
        model = User
        fields = ["id", "username", "email", "password", "password2"]

    def validate(self, attrs):
        if attrs["password"] != attrs["password2"]:
            raise serializers.ValidationError(
                {"password2": "Las contraseñas no coinciden."}
            )
        return attrs

    def create(self, validated_data):
        validated_data.pop("password2")
        return User.objects.create_user(**validated_data)