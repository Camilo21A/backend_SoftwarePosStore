from rest_framework.permissions import BasePermission, SAFE_METHODS
from .models import Perfil

MENSAJE_CONSULTA = ('Tu tienda está en modo consulta: puedes ver los '
                    'registros, pero no modificarlos.')


def perfil_de(user):
    if not user or not user.is_authenticated:
        return None
    return Perfil.objects.select_related('tienda').filter(usuario=user).first()


def _bloquea_escritura(request, perfil):
    """True si la petición modifica datos y la tienda está en modo consulta."""
    return (request.method not in SAFE_METHODS
            and perfil.tienda is not None
            and perfil.tienda.en_modo_consulta)


class EsPropietario(BasePermission):
    message = 'Solo el propietario de la tienda puede hacer esto.'

    def has_permission(self, request, view):
        p = perfil_de(request.user)
        if not (p and p.tienda_id and p.rol == 'propietario'):
            return False
        if _bloquea_escritura(request, p):
            self.message = MENSAJE_CONSULTA
            return False
        return True


class EsPersonalDeTienda(BasePermission):
    message = 'Necesitas una cuenta de tienda.'

    def has_permission(self, request, view):
        p = perfil_de(request.user)
        if not (p and p.tienda_id):
            return False
        if _bloquea_escritura(request, p):
            self.message = MENSAJE_CONSULTA
            return False
        return True


class PropietarioParaEscribir(BasePermission):
    """Leer: propietario o tendero. Crear, editar o borrar: solo propietario."""
    message = 'Solo el propietario de la tienda puede modificar esto.'

    def has_permission(self, request, view):
        p = perfil_de(request.user)
        if not (p and p.tienda_id):
            return False
        if request.method in SAFE_METHODS:
            return True
        if _bloquea_escritura(request, p):
            self.message = MENSAJE_CONSULTA
            return False
        return p.rol == 'propietario'