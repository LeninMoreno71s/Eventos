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


from django.contrib.auth.models import User
from django.contrib.auth.password_validation import validate_password
from django.core.exceptions import ValidationError as DjangoValidationError
from rest_framework import generics, permissions, serializers, status
from rest_framework.filters import OrderingFilter, SearchFilter
from rest_framework.response import Response
from rest_framework.views import APIView

from .models import Categoria, Etiqueta, Evento
from .pagination import EventoPagination
from .permissions import EsOrganizadorOReadOnly
from .serializers import (
    CategoriaSerializer,
    EtiquetaSerializer,
    EventoSerializer,
    EventoWriteSerializer,
    UserLiteSerializer,
)


# ─────────────────────────────────────────────────────────────────────────────
# ETIQUETAS (T1, T2)
# ─────────────────────────────────────────────────────────────────────────────

class EtiquetaListCreateView(generics.ListCreateAPIView):
    """
    Listado y creación de etiquetas.

    Contrato:
      - T1 GET  /etiquetas/  -> 200, arreglo en la raíz (sin paginar),
                                ordenado por nombre A-Z, cada elemento
                                con {id, nombre}.
      - T2 POST /etiquetas/  -> 201 con la etiqueta creada; 400 con la
                                clave `nombre` si falta o es inválida;
                                401 si no hay token.

    Notas de diseño:
      - `pagination_class = None` es obligatorio para que la respuesta
        sea una lista JSON y no el sobre {count, next, previous, results}.
      - No se exponen rutas de detalle/edición/borrado individual
        (T2 lo prohíbe explícitamente): por eso esta vista solo hereda
        de ListCreateAPIView y no de ModelViewSet.
    """

    queryset = Etiqueta.objects.all().order_by('nombre')
    serializer_class = EtiquetaSerializer
    pagination_class = None  # T1: arreglo en la raíz, sin paginar.

    def get_permissions(self):
        """
        Permisos por método HTTP.

        - GET  -> AllowAny: la consulta es pública (T1 no exige token).
        - POST -> IsAuthenticated: T2 devuelve 401 sin token.
        """
        if self.request.method == 'GET':
            return [permissions.AllowAny()]
        return [permissions.IsAuthenticated()]


# ─────────────────────────────────────────────────────────────────────────────
# EVENTOS (E1–E6)
# ─────────────────────────────────────────────────────────────────────────────

class EventoListCreateView(generics.ListCreateAPIView):
    """
    Listado paginado y creación de eventos.

    Contrato:
      - E1 GET /eventos/  -> 200 con el sobre {count, next, previous, results}.
        Parámetros de consulta:
          * page, page_size (por defecto 6, máximo 50).
          * search: filtra por titulo, descripcion o lugar (case-insensitive).
          * ordering: titulo o id, prefijo '-' para descendente;
                      por defecto titulo ascendente.
          * categoria: id numérico; si no es numérico se ignora.
          * mios=1: solo con token; sin token se ignora.
        404 si la página no existe (lo gestiona PageNumberPagination).

      - E2 POST /eventos/ -> 201 con el evento completo; el organizador
        es el dueño del token. 400 con una clave por cada campo inválido
        o faltante (incluye categoría o etiquetas inexistentes).
        401 sin token, o token inválido/vencido.

    Notas de diseño:
      - `select_related` + `prefetch_related` evitan el problema N+1
        al serializar categoria_detalle, etiquetas_detalle y organizador.
      - `get_serializer_class` separa lectura (EventoSerializer) de
        escritura (EventoWriteSerializer) para que el cliente envíe IDs
        planos y reciba objetos anidados.
      - El organizador NUNCA se recibe del cliente: se asigna en
        `create()` con `request.user`, que proviene del JWT verificado.
        Si el cliente envía `organizador`, el WriteSerializer lo ignora
        porque no está en `fields`.
    """

    pagination_class = EventoPagination
    filter_backends = [SearchFilter, OrderingFilter]

    # E1: búsqueda case-insensitive en estos tres campos.
    search_fields = ['titulo', 'descripcion', 'lugar']

    # E1: solo se permite ordenar por estos campos; el prefijo '-'
    # para descendente lo interpreta OrderingFilter.
    ordering_fields = ['titulo', 'id']

    # E1: orden por defecto = titulo ascendente.
    ordering = ['titulo']

    def get_queryset(self):
        """
        Construye el queryset de eventos aplicando los filtros del contrato.

        Filtros manuales (los que no cubre SearchFilter/OrderingFilter):
          - `categoria`: id numérico. Si el valor no se puede convertir
            a int (p. ej. `?categoria=abc`), se ignora silenciosamente
            y no se filtra, tal como exige E1.
          - `mios=1`: solo aplica si hay usuario autenticado. Sin token
            se ignora el parámetro (E1).
        """
        qs = (
            Evento.objects
            .select_related('categoria', 'organizador')  # FK -> JOIN
            .prefetch_related('etiquetas')               # M2M -> 2ª consulta
        )

        # --- Filtro por categoría (E1) -------------------------------------
        categoria = self.request.query_params.get('categoria')
        if categoria is not None:
            try:
                qs = qs.filter(categoria_id=int(categoria))
            except ValueError:
                # Valor no numérico: E1 dice "se ignora" -> no filtramos.
                pass

        # --- Filtro "mis eventos" (E1) -------------------------------------
        # Solo si hay token válido (request.user autenticado) y mios=1.
        # Sin token, `is_authenticated` es False y el parámetro se ignora.
        if (
            self.request.query_params.get('mios') == '1'
            and self.request.user.is_authenticated
        ):
            qs = qs.filter(organizador=self.request.user)

        return qs

    def get_serializer_class(self):
        """
        Selecciona el serializer según el método HTTP.

        - POST -> EventoWriteSerializer: acepta IDs planos de categoria y
          lista de IDs de etiquetas; valida longitudes mínimas.
        - GET  -> EventoSerializer: devuelve el formato rico del contrato
          (categoria_detalle, etiquetas_detalle, organizador como string).
        """
        if self.request.method == 'POST':
            return EventoWriteSerializer
        return EventoSerializer

    def get_permissions(self):
        """
        Permisos por método HTTP.

        - GET  -> AllowAny: E1 no exige token.
        - POST -> IsAuthenticated: E2 devuelve 401 sin token.
        """
        if self.request.method == 'GET':
            return [permissions.AllowAny()]
        return [permissions.IsAuthenticated()]

    def create(self, request, *args, **kwargs):
        """
        Crea un evento (E2).

        Pasos:
          1. Valida con EventoWriteSerializer (400 si algo falla).
          2. Asigna el organizador a partir de `request.user`
             (dueño del token JWT). El cliente no puede falsificarlo.
          3. Responde 201 con el formato de lectura completo
             (EventoSerializer), no con el de escritura.
        """
        s = self.get_serializer(data=request.data)
        s.is_valid(raise_exception=True)
        s.save(organizador=request.user)
        return Response(
            EventoSerializer(s.instance).data,
            status=status.HTTP_201_CREATED,
        )


class EventoDetailView(generics.RetrieveUpdateDestroyAPIView):
    """
    Detalle, actualización y borrado de un evento (E3–E6).

    Contrato:
      - E3 GET    /eventos/{id}/ -> 200 con el evento completo; 404 si no existe.
      - E4 PUT    /eventos/{id}/ -> 200 actualizado; 400 campos faltantes o
        inválidos; 401 sin token; 403 si el token no es del organizador;
        404 si no existe.
      - E5 PATCH  /eventos/{id}/ -> 200 actualizado; 400 campo inválido;
        401/403/404 igual que E4. Solo cambia lo enviado.
      - E6 DELETE /eventos/{id}/ -> 204 sin cuerpo; 401/403/404.

    Notas de diseño:
      - El serializer de lectura/escritura se alterna con
        `get_serializer_class` (PUT/PATCH -> WriteSerializer).
      - La regla 403 vive en `EsOrganizadorOReadOnly`, que se aplica
        SOLO a métodos no seguros (PUT/PATCH/DELETE). En GET no se
        evalúa porque el permiso devuelve True para métodos seguros.
      - 404 vs 403: DRF resuelve primero `get_object()` (404 si no
        existe) y solo después evalúa los permisos de objeto (403).
        Por eso "no existe" siempre gana a "no eres el dueño".
    """

    queryset = (
        Evento.objects
        .select_related('categoria', 'organizador')
        .prefetch_related('etiquetas')
    )

    def get_serializer_class(self):
        """
        Alterna entre serializer de escritura y de lectura según el método.

        - PUT/PATCH -> EventoWriteSerializer: interpreta IDs planos.
        - GET       -> EventoSerializer: devuelve formato rico.
        """
        if self.request.method in ('PUT', 'PATCH'):
            return EventoWriteSerializer
        return EventoSerializer

    def get_permissions(self):
        """
        Permisos por método HTTP.

        - GET -> AllowAny (E3 no exige token).
        - PUT/PATCH/DELETE -> IsAuthenticated + EsOrganizadorOReadOnly.
          El primero garantiza 401 sin token; el segundo produce 403 si
          el usuario autenticado no es el organizador.
        """
        if self.request.method == 'GET':
            return [permissions.AllowAny()]
        return [
            permissions.IsAuthenticated(),
            EsOrganizadorOReadOnly(),
        ]

    def update(self, request, *args, **kwargs):
        """
        Actualiza un evento (E4 PUT o E5 PATCH).

        `partial=True` (PATCH) hace que DRF no exija los campos
        obligatorios del serializer; solo valida los que llegan.

        Devuelve siempre el formato de lectura (EventoSerializer)
        para que el cliente vea categoria_detalle, etiquetas_detalle y
        organizador en la respuesta.
        """
        partial = kwargs.pop('partial', False)
        inst = self.get_object()
        s = self.get_serializer(inst, data=request.data, partial=partial)
        s.is_valid(raise_exception=True)
        s.save()
        return Response(EventoSerializer(inst).data)

    def destroy(self, request, *args, **kwargs):
        """
        Elimina un evento (E6).

        Respuesta 204 sin cuerpo. El 401/403/404 ya lo gestionan
        `get_permissions` + `get_object`. La comprobación de que el
        usuario es el organizador ocurre en `EsOrganizadorOReadOnly`
        antes de llegar a este método.
        """
        inst = self.get_object()
        inst.delete()
        return Response(status=status.HTTP_204_NO_CONTENT)


# ─────────────────────────────────────────────────────────────────────────────
# CATEGORÍAS (K1–K5)
# ─────────────────────────────────────────────────────────────────────────────

class CategoriaListCreateView(generics.ListCreateAPIView):
    """
    Listado y creación de categorías.

    Contrato:
      - K1 GET  /categorias/ -> 200, arreglo en la raíz, ordenado por
        nombre A-Z, cada elemento {id, nombre}. Sin paginar.
      - K2 POST /categorias/ -> 201 con la categoría creada; 400 con la
        clave `nombre`; 401 sin token.

    Notas de diseño:
      - `pagination_class = None` cumple K1 ("arreglo en la raíz").
      - `order_by('nombre')` cumple el orden A-Z que exige K1.
    """

    queryset = Categoria.objects.all().order_by('nombre')
    serializer_class = CategoriaSerializer
    pagination_class = None  # K1: arreglo en la raíz.

    def get_permissions(self):
        """
        Permisos por método HTTP.

        - GET  -> AllowAny (K1 no exige token).
        - POST -> IsAuthenticated (K2 devuelve 401 sin token).
        """
        if self.request.method == 'GET':
            return [permissions.AllowAny()]
        return [permissions.IsAuthenticated()]


class CategoriaDetailView(generics.RetrieveUpdateDestroyAPIView):
    """
    Detalle, actualización y borrado de una categoría (K3–K5).

    Contrato:
      - K3 GET    /categorias/{id}/ -> 200 con {id, nombre}; 404 si no existe.
      - K4 PUT    /categorias/{id}/ -> 200 actualizada; 400 nombre faltante
        o inválido; 401 sin token; 404 si no existe.
      - K4b PATCH /categorias/{id}/ -> 200; 400 dato inválido; 401; 404.
      - K5 DELETE /categorias/{id}/ -> 204 sin cuerpo; 401; 404;
        409 si la categoría tiene eventos asociados (regla obligatoria).

    Notas de diseño:
      - El 409 se implementa en `destroy` comprobando
        `categoria.eventos.exists()`. La FK `Evento.categoria` usa
        `on_delete=PROTECT`, así que aunque se intentara forzar el
        borrado, Django lanzaría ProtectedError. Aquí lo convertimos
        en una respuesta HTTP controlada.
    """

    queryset = Categoria.objects.all()
    serializer_class = CategoriaSerializer

    def get_permissions(self):
        """
        Permisos por método HTTP.

        - GET -> AllowAny (K3 no exige token).
        - PUT/PATCH/DELETE -> IsAuthenticated (K4, K4b, K5 -> 401 sin token).
        """
        if self.request.method == 'GET':
            return [permissions.AllowAny()]
        return [permissions.IsAuthenticated()]

    def destroy(self, request, *args, **kwargs):
        """
        Elimina una categoría (K5).

        Regla de integridad: si la categoría tiene al menos un evento
        asociado (`categoria.eventos.exists()`), se devuelve 409 y NO se
        borra nada. En caso contrario, 204 sin cuerpo.

        El 404 (categoría inexistente) ya lo produce `get_object()`.
        El 401 lo produce `get_permissions` (IsAuthenticated).
        """
        categoria = self.get_object()
        if categoria.eventos.exists():
            return Response(
                {'detail': 'No se puede eliminar una categoría con eventos asociados.'},
                status=status.HTTP_409_CONFLICT,
            )
        categoria.delete()
        return Response(status=status.HTTP_204_NO_CONTENT)


# ─────────────────────────────────────────────────────────────────────────────
# AUTENTICACIÓN (register / profile)
# ─────────────────────────────────────────────────────────────────────────────
# Estos endpoints NO forman parte del contrato de la API de eventos,
# pero son necesarios para que el cliente obtenga el JWT que luego usa
# en las rutas protegidas (K2, K4, E2, E4, E5, E6).


class RegisterSerializer(serializers.Serializer):
    """
    Serializer para el registro de nuevos usuarios.

    Campos:
      - username: obligatorio, único (validado en `validate_username`).
      - email: opcional, puede venir vacío.
      - password: obligatorio, write_only (nunca se devuelve en la respuesta).
      - password2: confirmación de contraseña, write_only.

    Validaciones:
      - `validate_username`: rechaza si el username ya existe.
      - `validate`: comprueba que password == password2 y aplica los
        validadores de contraseña de Django (`validate_password`).
        Los errores se agrupan bajo las claves `password` o `password2`.
    """

    username = serializers.CharField()
    email = serializers.EmailField(required=False, allow_blank=True)
    password = serializers.CharField(write_only=True)
    password2 = serializers.CharField(write_only=True)

    def validate_username(self, value):
        """Rechaza nombres de usuario ya registrados."""
        if User.objects.filter(username=value).exists():
            raise serializers.ValidationError(
                'Este nombre de usuario ya está en uso.'
            )
        return value

    def validate(self, attrs):
        """
        Valida el par password/password2 y los requisitos de contraseña.

        Los errores se devuelven agrupados por clave:
          - `password2`: cuando las contraseñas no coinciden.
          - `password`: cuando incumple los validadores de Django
            (longitud mínima, contraseña común, solo numérica, etc.).
        """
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
        """
        Crea el usuario con `create_user` (hashea la contraseña).

        Se elimina `password2` antes de persistir porque no es un campo
        del modelo User.
        """
        validated_data.pop('password2')
        return User.objects.create_user(**validated_data)


class RegisterView(generics.CreateAPIView):
    """
    Endpoint POST /auth/register/.

    Crea un usuario y devuelve 201 con su información pública
    (UserLiteSerializer: id, username, email). NO devuelve contraseña
    ni datos sensibles.

    Permiso: AllowAny (es el punto de entrada para usuarios nuevos).
    """

    permission_classes = [permissions.AllowAny]
    serializer_class = RegisterSerializer

    def create(self, request, *args, **kwargs):
        """
        Crea el usuario y responde con UserLiteSerializer.

        Pasos:
          1. Valida con RegisterSerializer (400 con claves `username`,
             `email`, `password`, `password2` si algo falla).
          2. Persiste con `serializer.save()`.
          3. Devuelve 201 con la representación ligera del usuario.
        """
        serializer = self.get_serializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        user = serializer.save()
        return Response(
            UserLiteSerializer(user).data,
            status=status.HTTP_201_CREATED,
        )


class ProfileView(APIView):
    """
    Endpoint GET /auth/profile/.

    Devuelve la información del usuario autenticado en el token JWT.
    No forma parte del contrato de eventos, pero el frontend suele
    usarlo para mostrar el nombre de usuario tras el login.

    Permiso: IsAuthenticated -> 401 sin token.
    """

    permission_classes = [permissions.IsAuthenticated]

    def get(self, request):
        """
        Devuelve los datos del usuario extraídos del token.

        `request.user` es el User resuelto por JWTAuthentication a
        partir del header `Authorization: Bearer <access_token>`.
        """
        return Response(UserLiteSerializer(request.user).data)