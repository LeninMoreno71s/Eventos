from drf_spectacular import serializers
from rest_framework import generics, permissions, status
from rest_framework.filters import OrderingFilter, SearchFilter
from rest_framework.response import Response
from .models import Categoria, Etiqueta, Evento
from .pagination import EventoPagination
from .permissions import EsOrganizadorOReadOnly
from .serializers import CategoriaSerializer, EtiquetaSerializer, EventoSerializer, EventoWriteSerializer, User, UserLiteSerializer
from django.core.exceptions import ValidationError as DjangoValidationError
from django.contrib.auth.password_validation import validate_password
from django.contrib.auth import get_user_model
from rest_framework.views import APIView
from rest_framework import serializers


class EtiquetaListCreateView(generics.ListCreateAPIView):
    queryset = Etiqueta.objects.all().order_by('nombre')
    serializer_class = EtiquetaSerializer
    pagination_class = None          
    
    def get_permissions(self):
        if self.request.method == 'GET':
            return [permissions.AllowAny()]
        return [permissions.IsAuthenticated()]


class EventoListCreateView(generics.ListCreateAPIView):
    pagination_class = EventoPagination
    filter_backends = [SearchFilter, OrderingFilter]
    search_fields = ['titulo', 'descripcion', 'lugar']
    ordering_fields = ['titulo', 'id']
    ordering = ['titulo']

    def get_queryset(self):
        qs = (Evento.objects
              .select_related('categoria', 'organizador')
              .prefetch_related('etiquetas'))

        categoria = self.request.query_params.get('categoria')
        if categoria is not None:
            try:
                qs = qs.filter(categoria_id=int(categoria))
            except ValueError:
                pass

        if self.request.query_params.get('mios') == '1' and self.request.user.is_authenticated:
            qs = qs.filter(organizador=self.request.user)
        return qs

    def get_serializer_class(self):
        return EventoWriteSerializer if self.request.method == 'POST' else EventoSerializer

    def get_permissions(self):
        if self.request.method == 'GET':
            return [permissions.AllowAny()]
        return [permissions.IsAuthenticated()]

    def create(self, request, *args, **kwargs):
        s = self.get_serializer(data=request.data)
        s.is_valid(raise_exception=True)
        s.save(organizador=request.user)
        return Response(EventoSerializer(s.instance).data,
                        status=status.HTTP_201_CREATED)


class EventoDetailView(generics.RetrieveUpdateDestroyAPIView):
    queryset = (Evento.objects
                .select_related('categoria', 'organizador')
                .prefetch_related('etiquetas'))

    def get_serializer_class(self):
        if self.request.method in ('PUT', 'PATCH'):
            return EventoWriteSerializer
        return EventoSerializer

    def get_permissions(self):
        if self.request.method == 'GET':
            return [permissions.AllowAny()]
        return [permissions.IsAuthenticated(), EsOrganizadorOReadOnly()]

    def update(self, request, *args, **kwargs):
        partial = kwargs.pop('partial', False)
        inst = self.get_object()
        s = self.get_serializer(inst, data=request.data, partial=partial)
        s.is_valid(raise_exception=True)
        s.save()
        return Response(EventoSerializer(inst).data)

    def destroy(self, request, *args, **kwargs):
        inst = self.get_object()
        inst.delete()
        return Response(status=status.HTTP_204_NO_CONTENT)


class CategoriaListCreateView(generics.ListCreateAPIView):
    queryset = Categoria.objects.all().order_by('nombre')
    serializer_class = CategoriaSerializer
    pagination_class = None          
    
    def get_permissions(self):
        if self.request.method == 'GET':
            return [permissions.AllowAny()]
        return [permissions.IsAuthenticated()]


class CategoriaDetailView(generics.RetrieveUpdateDestroyAPIView):
    queryset = Categoria.objects.all()
    serializer_class = CategoriaSerializer

    def get_permissions(self):
        if self.request.method == 'GET':
            return [permissions.AllowAny()]
        return [permissions.IsAuthenticated()]

    def destroy(self, request, *args, **kwargs):
        categoria = self.get_object()
        if categoria.eventos.exists():
            return Response(
                {'detail': 'No se puede eliminar una categoría con eventos asociados.'},
                status=status.HTTP_409_CONFLICT,
            )
        categoria.delete()
        return Response(status=status.HTTP_204_NO_CONTENT)


class RegisterSerializer(serializers.Serializer):
    username = serializers.CharField()
    email = serializers.EmailField(required=False, allow_blank=True)
    password = serializers.CharField(write_only=True)
    password2 = serializers.CharField(write_only=True)

    def validate_username(self, value):
        if User.objects.filter(username=value).exists():
            raise serializers.ValidationError(
                'Este nombre de usuario ya está en uso.'
            )
        return value

    def validate(self, attrs):
        if attrs['password'] != attrs['password2']:
            raise serializers.ValidationError(
                {'password2': ['Las contraseñas no coinciden.']}
            )
        try:
            validate_password(attrs['password'])
        except DjangoValidationError as e:
            raise serializers.ValidationError(
                {'password': list(e.messages)}
            )
        return attrs 

    def create(self, validated_data):
        validated_data.pop('password2')
        return User.objects.create_user(**validated_data)


class RegisterView(generics.CreateAPIView):
    permission_classes = [permissions.AllowAny]
    serializer_class = RegisterSerializer

    def create(self, request, *args, **kwargs):
        serializer = self.get_serializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        user = serializer.save()
        return Response(
            UserLiteSerializer(user).data,
            status=status.HTTP_201_CREATED,
        )


class ProfileView(APIView):
    permission_classes = [permissions.IsAuthenticated]

    def get(self, request):
        return Response(UserLiteSerializer(request.user).data)