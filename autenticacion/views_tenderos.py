from django.contrib.auth.models import User
from django.contrib.auth.password_validation import validate_password
from django.core.exceptions import ValidationError as DjangoValidationError
from django.db import transaction
from rest_framework.authtoken.models import Token
from rest_framework.response import Response
from rest_framework.views import APIView

from .models import Perfil
from .roles import EsPropietario, perfil_de


def _datos(perfil):
    u = perfil.usuario
    return {'id': u.id, 'nombre': u.first_name,
            'usuario': u.username, 'activo': u.is_active}


def _tendero_de_mi_tienda(request, pk):
    mi = perfil_de(request.user)
    return Perfil.objects.select_related('usuario').filter(
        usuario_id=pk, tienda_id=mi.tienda_id, rol='tendero').first()


class TenderoListCreateView(APIView):
    permission_classes = [EsPropietario]

    def get(self, request):
        mi = perfil_de(request.user)
        perfiles = Perfil.objects.select_related('usuario').filter(
            tienda_id=mi.tienda_id, rol='tendero'
        ).order_by('usuario__first_name')
        return Response([_datos(p) for p in perfiles])

    def post(self, request):
        mi       = perfil_de(request.user)
        nombre   = (request.data.get('nombre') or '').strip()
        username = (request.data.get('usuario') or '').strip()
        clave    = request.data.get('clave') or ''
        errores  = {}

        if not nombre:
            errores['nombre'] = 'El nombre es obligatorio.'
        if not username:
            errores['usuario'] = 'El usuario es obligatorio.'
        elif User.objects.filter(username__iexact=username).exists():
            errores['usuario'] = 'Ese usuario ya existe.'
        if not clave:
            errores['clave'] = 'La contraseña es obligatoria.'
        else:
            try:
                validate_password(clave, user=User(username=username))
            except DjangoValidationError as e:
                errores['clave'] = list(e.messages)

        if errores:
            return Response(errores, status=400)

        with transaction.atomic():
            u = User.objects.create_user(
                username=username, password=clave, first_name=nombre)
            p = Perfil.objects.create(
                usuario=u, tienda_id=mi.tienda_id, rol='tendero')
        return Response(_datos(p), status=201)


class TenderoToggleView(APIView):
    permission_classes = [EsPropietario]

    def patch(self, request, pk):
        p = _tendero_de_mi_tienda(request, pk)
        if not p:
            return Response({'error': 'Tendero no encontrado'}, status=404)
        u = p.usuario
        u.is_active = not u.is_active
        u.save(update_fields=['is_active'])
        if not u.is_active:
            Token.objects.filter(user=u).delete()  # cierra su sesión
        return Response(_datos(p))


class TenderoClaveView(APIView):
    permission_classes = [EsPropietario]

    def post(self, request, pk):
        p = _tendero_de_mi_tienda(request, pk)
        if not p:
            return Response({'error': 'Tendero no encontrado'}, status=404)
        clave = request.data.get('clave') or ''
        try:
            validate_password(clave, user=p.usuario)
        except DjangoValidationError as e:
            return Response({'clave': list(e.messages)}, status=400)
        p.usuario.set_password(clave)
        p.usuario.save()
        Token.objects.filter(user=p.usuario).delete()  # cierra su sesión
        return Response({'ok': True})