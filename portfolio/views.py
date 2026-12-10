from django.shortcuts import render
from rest_framework import viewsets
from .models import Evento
from .serializers import EventoSerializer
# Create your views here.



class EventoViewSet(viewsets.ModelViewSet):
    queryset = Evento.objects.select_related("organizador", "categoria").prefetch_related("etiquetas")
    serializer_class = EventoSerializer