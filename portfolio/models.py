from django.db import models
from django.contrib.auth.models import User
from django.core.validators import MinLengthValidator
# Create your models here.




class Categoria(models.Model):
    nombre = models.CharField(max_length=100, validators=[MinLengthValidator(1)])

    class Meta:
        ordering = ["nombre"]

    def __str__(self):
        return self.nombre


class Etiqueta(models.Model):
    nombre = models.CharField(max_length=50, validators=[MinLengthValidator(1)])

    class Meta:
        ordering = ["nombre"]

    def __str__(self):
        return self.nombre


class Evento(models.Model):
    titulo = models.CharField(max_length=200, validators=[MinLengthValidator(3)])
    lugar = models.CharField(max_length=150, validators=[MinLengthValidator(1)])
    descripcion = models.TextField(validators=[MinLengthValidator(10)])

    organizador = models.ForeignKey(              
        User,
        on_delete=models.CASCADE,
        related_name="eventos_organizados",
    )
    categoria = models.ForeignKey(
        Categoria,
        on_delete=models.PROTECT,
        related_name="eventos",
        null=True,
        blank=True,
    )
    etiquetas = models.ManyToManyField(
        Etiqueta,
        related_name="eventos",
        blank=True,
    )

    asistentes = models.ManyToManyField(
        User,
        related_name="eventos_asistidos",
        blank=True,
    )

    class Meta:
        ordering = ["titulo"]

    def clean(self):
        super().clean()
        if self.titulo:
            self.titulo = self.titulo.strip()

    def __str__(self):
        return self.titulo