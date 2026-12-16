from django.urls import path
from rest_framework_simplejwt.views import TokenObtainPairView, TokenRefreshView
from .api import RegisterView, ProfileView
from .api import CategoriaListCreateView, CategoriaDetailView
from .api import EtiquetaListCreateView
from .api import EventoListCreateView, EventoDetailView

urlpatterns = [
    path('auth/register/', RegisterView.as_view()),
    path('auth/token/', TokenObtainPairView.as_view()),
    path('auth/token/refresh/', TokenRefreshView.as_view()),
    path('auth/profile/', ProfileView.as_view()),

    path('categorias/', CategoriaListCreateView.as_view()),
    path('categorias/<int:pk>/', CategoriaDetailView.as_view()),

    path('etiquetas/', EtiquetaListCreateView.as_view()),

    path('eventos/', EventoListCreateView.as_view()),
    path('eventos/<int:pk>/', EventoDetailView.as_view()),
]