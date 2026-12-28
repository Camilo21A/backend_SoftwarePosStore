from datetime import timedelta

from django.contrib.auth.models import User
from django.db import models
from django.utils import timezone

DIAS_DE_AVISO = 15


class Tienda(models.Model):
    nombre = models.CharField(max_length=100)
    direccion = models.CharField(max_length=200, blank=True)
    telefono = models.CharField(max_length=20, blank=True)
    activa = models.BooleanField(default=True)
    # Día en que el admin avisó que la tienda se desactivará
    fecha_aviso_desactivacion = models.DateField(null=True, blank=True)

    @property
    def fecha_desactivacion(self):
        """Día en que la tienda pasa a modo consulta (aviso + 15 días)."""
        if self.fecha_aviso_desactivacion:
            return self.fecha_aviso_desactivacion + timedelta(days=DIAS_DE_AVISO)
        return None

    @property
    def en_modo_consulta(self):
        """Puede ver registros, pero no modificarlos."""
        if not self.activa:
            return True
        f = self.fecha_desactivacion
        return bool(f and timezone.localdate() >= f)

    @property
    def dias_restantes(self):
        """Días que faltan para la desactivación, si está programada."""
        f = self.fecha_desactivacion
        if self.activa and f:
            dias = (f - timezone.localdate()).days
            if dias > 0:
                return dias
        return None

    def __str__(self):
        return self.nombre


class Perfil(models.Model):
    ROLES = [
        ('propietario', 'Propietario'),
        ('tendero',     'Tendero'),
    ]

    usuario = models.OneToOneField(User, on_delete=models.CASCADE)
    tienda = models.ForeignKey(Tienda, on_delete=models.CASCADE, null=True, blank=True)
    # tienda = None -> este usuario es el admin (super-admin)
    rol = models.CharField(max_length=12, choices=ROLES, default='propietario')

    def __str__(self):
        return self.usuario.username