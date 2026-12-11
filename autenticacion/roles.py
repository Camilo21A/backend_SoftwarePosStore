from rest_framework.permissions import BasePermission, SAFE_METHODS
from .models import Perfil


def perfil_de(user):
    if not user or not user.is_authenticated:
        return None
    return Perfil.objects.select_related('tienda').filter(usuario=user).first()


class EsPropietario(BasePermission):
    message = 'Solo el propietario de la tienda puede hacer esto.'

    def has_permission(self, request, view):
        p = perfil_de(request.user)
        return bool(p and p.tienda_id and p.rol == 'propietario')


class EsPersonalDeTienda(BasePermission):
    message = 'Necesitas una cuenta de tienda.'

    def has_permission(self, request, view):
        p = perfil_de(request.user)
        return bool(p and p.tienda_id)


class PropietarioParaEscribir(BasePermission):
    """Leer: propietario o tendero. Crear, editar o borrar: solo propietario."""
    message = 'Solo el propietario de la tienda puede modificar esto.'

    def has_permission(self, request, view):
        p = perfil_de(request.user)
        if not (p and p.tienda_id):
            return False
        if request.method in SAFE_METHODS:
            return True
        return p.rol == 'propietario'