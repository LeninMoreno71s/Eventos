from django.db import models
from django.conf import settings

# Create your models here.

class Categoria(models.Model):
    nombre = models.CharField(max_length=100)

    class Meta:
        ordering = ['nombre']

class Etiqueta(models.Model):
    nombre = models.CharField(max_length=50)

    class Meta:
        ordering = ['nombre']

class Evento(models.Model):
    titulo = models.CharField(max_length=200)
    descripcion = models.TextField()
    lugar = models.CharField(max_length=150)
    categoria = models.ForeignKey(
        Categoria,
        on_delete=models.PROTECT,
        null=True,
        blank=True,
        related_name='eventos'
    )
    etiquetas = models.ManyToManyField(
        Etiqueta,
        blank=True,
        related_name='eventos'
    )
    organizador = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.CASCADE,
        related_name='eventos'
    )

    class Meta:
        ordering = ['titulo']