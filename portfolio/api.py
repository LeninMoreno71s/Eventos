from rest_framework import filters, viewsets, permissions, generics, status, mixins
from .models import Categoria, Etiqueta, Usuario, Evento
from .serializers import CategoriaSerializer, EtiquetaSerializer, RegistroSerializer, UsuarioSerializer, EventoSerializer
from .pagination import PaginacionEstandar
from django.db.models import ProtectedError
from rest_framework.exceptions import PermissionDenied
from rest_framework.response import Response


class CategoriaViewSet(viewsets.ModelViewSet):
    queryset = Categoria.objects.order_by('nombre')
    serializer_class = CategoriaSerializer
    pagination_class = PaginacionEstandar
    filter_backends = [filters.SearchFilter, filters.OrderingFilter]
    search_fields = ['nombre']
    ordering_fields = ['nombre', 'id']
    ordering = ['nombre']


class EtiquetaViewSet(viewsets.ModelViewSet):
    queryset = Etiqueta.objects.order_by('nombre')
    serializer_class = EtiquetaSerializer
    pagination_class = PaginacionEstandar
    filter_backends = [filters.SearchFilter, filters.OrderingFilter]
    search_fields = ['nombre']
    ordering_fields = ['nombre', 'id']
    ordering = ['nombre']




class RegistroView(generics.CreateAPIView):
    serializer_class = RegistroSerializer
    permission_classes = [permissions.AllowAny]


class PerfilView(generics.RetrieveAPIView):
    serializer_class = UsuarioSerializer
    permission_classes = [permissions.IsAuthenticated]

    def get_object(self):
        return self.request.user




# ───────────────────────── Categorías (K1-K5) ─────────────────────────
class CategoriaViewSet(viewsets.ModelViewSet):
    queryset = Categoria.objects.order_by("nombre")
    serializer_class = CategoriaSerializer
    pagination_class = PaginacionEstandar                     # ← K1: arreglo en raíz

    def destroy(self, request, *args, **kwargs):
        try:
            return super().destroy(request, *args, **kwargs)
        except ProtectedError:
            return Response(
                {"detail": "La categoría tiene eventos asociados."},
                status=status.HTTP_409_CONFLICT,
            )


class EtiquetaViewSet(
    mixins.ListModelMixin,
    mixins.CreateModelMixin,
    viewsets.GenericViewSet,
):
    queryset = Etiqueta.objects.order_by("nombre")
    serializer_class = EtiquetaSerializer
    pagination_class = PaginacionEstandar                    


class EventoViewSet(viewsets.ModelViewSet):
    serializer_class = EventoSerializer
    pagination_class = PaginacionEstandar
    filter_backends = [filters.SearchFilter, filters.OrderingFilter]
    search_fields = ["titulo", "descripcion", "lugar"]
    ordering_fields = ["titulo", "id"]
    ordering = ["titulo"]

    def get_queryset(self):
        qs = (
            Evento.objects.select_related("organizador", "categoria")
            .prefetch_related("etiquetas")
        )

        cat = self.request.query_params.get("categoria")
        if cat is not None:
            try:
                qs = qs.filter(categoria_id=int(cat))
            except (TypeError, ValueError):
                pass

        if (
            self.request.query_params.get("mios") == "1"
            and self.request.user.is_authenticated
        ):
            qs = qs.filter(organizador=self.request.user)

        return qs

    def perform_create(self, serializer):
        serializer.save(organizador=self.request.user)

    def perform_update(self, serializer):
        if serializer.instance.organizador_id != self.request.user.id:
            raise PermissionDenied("No eres el organizador de este evento.")
        serializer.save()

    def perform_destroy(self, instance):
        if instance.organizador_id != self.request.user.id:
            raise PermissionDenied("No eres el organizador de este evento.")
        instance.delete()



class RegistroView(generics.CreateAPIView):
    serializer_class = RegistroSerializer
    permission_classes = [permissions.AllowAny]


class PerfilView(generics.RetrieveAPIView):
    serializer_class = UsuarioSerializer
    permission_classes = [permissions.IsAuthenticated]

    def get_object(self):
        return self.request.user    