from django.db import models

# Create your models here.
class Categoria(models.Model):
    nombre = models.CharField(max_length=100, validators=[models.validators.MinLengthValidator(1)])
    descripcion = models.TextField(blank=True)

    def __str__(self):
        return self.nombre


class Etiqueta(models.Model):
    nombre = models.CharField(max_length=50, validators=[models.validators.MinLengthValidator(1)])

    def __str__(self):
        return self.nombre


class Usuario(models.Model):
    nombre = models.CharField(max_length=100)
    correo_electronico = models.EmailField(unique=True, blank=True)

    eventos_asistidos = models.ManyToManyField(
        "Evento",
        related_name="asistentes",
        blank=True,
    )

    def __str__(self):
        return self.nombre


class Evento(models.Model):
    titulo = models.CharField(max_length=200, validators=[models.validators.MinLengthValidator(3)])
    lugar = models.CharField(max_length=150, validators=[models.validators.MinLengthValidator(1)])
    descripcion = models.TextField(validators=[models.validators.MinLengthValidator(10)])

    organizador = models.ForeignKey(
        Usuario,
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
        null=True,
    )


    def clean(self):
        super().clean()
        if self.titulo:
            self.titulo = self.titulo.strip()

    def __str__(self):
        return self.titulo