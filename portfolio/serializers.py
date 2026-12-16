from django.contrib.auth import get_user_model
from rest_framework import serializers

from .models import Categoria, Etiqueta, Evento

User = get_user_model()


class CategoriaSerializer(serializers.ModelSerializer):
    class Meta:
        model = Categoria
        fields = ['id', 'nombre']
        read_only_fields = ['id']


class EtiquetaSerializer(serializers.ModelSerializer):
    class Meta:
        model = Etiqueta
        fields = ['id', 'nombre']
        read_only_fields = ['id']


class UserLiteSerializer(serializers.ModelSerializer):
    class Meta:
        model = User
        fields = ['id', 'username', 'email']


class EventoSerializer(serializers.ModelSerializer):
    categoria = serializers.IntegerField(source='categoria_id', read_only=True)
    categoria_detalle = serializers.SerializerMethodField()
    etiquetas = serializers.PrimaryKeyRelatedField(many=True, read_only=True)
    etiquetas_detalle = serializers.SerializerMethodField()
    organizador = serializers.CharField(source='organizador.username')

    class Meta:
        model = Evento
        fields = [
            'id', 'titulo', 'descripcion', 'lugar',
            'categoria', 'categoria_detalle',
            'etiquetas', 'etiquetas_detalle', 'organizador',
        ]
        read_only_fields = fields

    def get_categoria_detalle(self, obj):
        if obj.categoria is None:
            return None
        return {'id': obj.categoria.id, 'nombre': obj.categoria.nombre}

    def get_etiquetas_detalle(self, obj):
        return [{'id': e.id, 'nombre': e.nombre} for e in obj.etiquetas.all()]


class EventoWriteSerializer(serializers.ModelSerializer):
    categoria = serializers.PrimaryKeyRelatedField(
        queryset=Categoria.objects.all(), required=False, allow_null=True
    )
    etiquetas = serializers.PrimaryKeyRelatedField(
        queryset=Etiqueta.objects.all(), many=True, required=False
    )

    class Meta:
        model = Evento
        fields = ['titulo', 'descripcion', 'lugar', 'categoria', 'etiquetas']

    def validate_titulo(self, value):
        v = value.strip()
        if len(v) < 3:
            raise serializers.ValidationError(
                'El título debe tener al menos 3 caracteres.'
            )
        return v

    def validate_descripcion(self, value):
        v = value.strip()
        if len(v) < 10:
            raise serializers.ValidationError(
                'La descripción debe tener al menos 10 caracteres.'
            )
        return v

    def validate_lugar(self, value):
        v = value.strip()
        if not v:
            raise serializers.ValidationError('El lugar es obligatorio.')
        if len(v) > 150:
            raise serializers.ValidationError(
                'El lugar no puede superar 150 caracteres.'
            )
        return v

    def create(self, validated_data):
        etiquetas = validated_data.pop('etiquetas', [])
        evento = Evento.objects.create(**validated_data)
        evento.etiquetas.set(etiquetas)
        return evento

    def update(self, instance, validated_data):
        etiquetas = validated_data.pop('etiquetas', None)
        for attr, val in validated_data.items():
            setattr(instance, attr, val)
        instance.save()
        if etiquetas is not None:
            instance.etiquetas.set(etiquetas)
        return instance
