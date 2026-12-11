from rest_framework.views import APIView
from rest_framework.response import Response
from rest_framework import status
from rest_framework.authtoken.models import Token
from rest_framework.permissions import IsAuthenticated
from django.contrib.auth import authenticate
from .serializers import LoginSerializer, TiendaSerializer
from .models import Perfil
from rest_framework import generics
from .models import Tienda
from .permisos import EsAdmin
from django.contrib.auth.models import User

class LoginView(APIView):
    permission_classes = []  # público

    def post(self, request):
        serializer = LoginSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)

        usuario = authenticate(
            username=serializer.validated_data['username'],
            password=serializer.validated_data['password'],
        )
        if usuario is None:
            candidato = User.objects.filter(
                username=serializer.validated_data['username']).first()
            if (candidato and not candidato.is_active and
                    candidato.check_password(serializer.validated_data['password'])):
                return Response(
                    {'error': 'Tu cuenta está desactivada. Habla con el propietario de la tienda.'},
                    status=status.HTTP_403_FORBIDDEN)
            return Response({'error': 'Credenciales inválidas'},
                            status=status.HTTP_401_UNAUTHORIZED)

        perfil = Perfil.objects.filter(usuario=usuario).first()

        # Si tiene tienda asociada, verificar que esté activa
        if perfil and perfil.tienda and not perfil.tienda.activa:
            return Response(
                {'error': 'Esta tienda está desactivada. Solo puede consultar registros.'},
                status=status.HTTP_403_FORBIDDEN
            )

        token, _ = Token.objects.get_or_create(user=usuario)

        return Response({
            'token': token.key,
            'es_admin': perfil is None or perfil.tienda is None,
            'rol': perfil.rol if perfil and perfil.tienda else None,
            'tienda': TiendaSerializer(perfil.tienda).data if perfil and perfil.tienda else None,
        })

class LogoutView(APIView):
    permission_classes = [IsAuthenticated]

    def post(self, request):
        request.user.auth_token.delete()
        return Response(status=status.HTTP_204_NO_CONTENT)


class TiendaListView(generics.ListAPIView):
    permission_classes = [EsAdmin]
    queryset = Tienda.objects.all().order_by('nombre')
    serializer_class = TiendaSerializer


class TiendaToggleActivaView(APIView):
    permission_classes = [EsAdmin]

    def patch(self, request, pk):
        try:
            tienda = Tienda.objects.get(pk=pk)
        except Tienda.DoesNotExist:
            return Response({'error': 'Tienda no encontrada'}, status=status.HTTP_404_NOT_FOUND)

        tienda.activa = not tienda.activa
        tienda.save()

        return Response(TiendaSerializer(tienda).data)