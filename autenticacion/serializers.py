from rest_framework import serializers
from .models import Tienda, Perfil


class TiendaSerializer(serializers.ModelSerializer):
    en_modo_consulta = serializers.BooleanField(read_only=True)
    dias_restantes = serializers.IntegerField(read_only=True)
    fecha_desactivacion = serializers.DateField(read_only=True)
    desactivacion_programada = serializers.SerializerMethodField()

    class Meta:
        model = Tienda
        fields = [
            'id', 'nombre', 'direccion', 'telefono', 'activa',
            'en_modo_consulta', 'dias_restantes', 'fecha_desactivacion',
            'desactivacion_programada',
        ]

    def get_desactivacion_programada(self, obj):
        return bool(obj.activa and obj.fecha_aviso_desactivacion
                    and not obj.en_modo_consulta)


class LoginSerializer(serializers.Serializer):
    username = serializers.CharField()
    password = serializers.CharField(write_only=True)