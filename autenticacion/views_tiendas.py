from django.contrib.auth.models import User
from django.contrib.auth.password_validation import validate_password
from django.core.exceptions import ValidationError as DjangoValidationError
from django.db import transaction
from django.utils import timezone
from rest_framework.response import Response
from rest_framework.views import APIView

from .models import Perfil, Tienda
from .permisos import EsAdmin
from .roles import EsPersonalDeTienda, perfil_de
from .serializers import TiendaSerializer


class TiendaListCreateView(APIView):
    """HU-02: el admin lista tiendas y registra una nueva con su propietario."""
    permission_classes = [EsAdmin]

    def get(self, request):
        tiendas = Tienda.objects.all().order_by('nombre')
        return Response(TiendaSerializer(tiendas, many=True).data)

    def post(self, request):
        d = request.data
        nombre      = (d.get('nombre') or '').strip()
        direccion   = (d.get('direccion') or '').strip()
        telefono    = (d.get('telefono') or '').strip()
        nom_prop    = (d.get('propietario_nombre') or '').strip()
        usuario     = (d.get('propietario_usuario') or '').strip()
        clave       = d.get('propietario_clave') or ''
        errores     = {}

        if not nombre:
            errores['nombre'] = 'El nombre de la tienda es obligatorio.'
        if not nom_prop:
            errores['propietario_nombre'] = 'El nombre del propietario es obligatorio.'
        if not usuario:
            errores['propietario_usuario'] = 'El usuario del propietario es obligatorio.'
        elif User.objects.filter(username__iexact=usuario).exists():
            errores['propietario_usuario'] = 'Ese usuario ya existe.'
        if not clave:
            errores['propietario_clave'] = 'La contraseña es obligatoria.'
        else:
            try:
                validate_password(clave, user=User(username=usuario))
            except DjangoValidationError as e:
                errores['propietario_clave'] = list(e.messages)

        if errores:
            return Response(errores, status=400)

        # Todo o nada: no queda una tienda sin propietario
        with transaction.atomic():
            tienda = Tienda.objects.create(
                nombre=nombre, direccion=direccion, telefono=telefono)
            u = User.objects.create_user(
                username=usuario, password=clave, first_name=nom_prop)
            Perfil.objects.create(usuario=u, tienda=tienda, rol='propietario')

        datos = TiendaSerializer(tienda).data
        datos['propietario'] = {'usuario': u.username, 'nombre': u.first_name}
        return Response(datos, status=201)


class TiendaAlternarView(APIView):
    """HU-03: programa la desactivación (aviso de 15 días) o la cancela.

    - Tienda activa y sin programar  -> programa la desactivación (hoy + 15 días)
    - Tienda programada o en consulta -> la reactiva y borra el aviso
    """
    permission_classes = [EsAdmin]

    def patch(self, request, pk):
        try:
            tienda = Tienda.objects.get(pk=pk)
        except Tienda.DoesNotExist:
            return Response({'error': 'Tienda no encontrada'}, status=404)

        if tienda.en_modo_consulta or tienda.fecha_aviso_desactivacion:
            tienda.activa = True
            tienda.fecha_aviso_desactivacion = None
        else:
            tienda.fecha_aviso_desactivacion = timezone.localdate()
        tienda.save()
        return Response(TiendaSerializer(tienda).data)


class MiTiendaView(APIView):
    """Estado de mi tienda, para mostrar el aviso en la app."""
    permission_classes = [EsPersonalDeTienda]

    def get(self, request):
        perfil = perfil_de(request.user)
        return Response(TiendaSerializer(perfil.tienda).data)