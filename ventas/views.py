from rest_framework import generics, status
from rest_framework.views import APIView
from rest_framework.response import Response
from rest_framework.permissions import IsAuthenticated
from .models import Venta, VentaItem
from .serializers import VentaSerializer
from autenticacion.models import Perfil
from inventario.models import Producto
from django.db.models import Sum, F, DecimalField, ExpressionWrapper
from django.utils import timezone
from autenticacion.roles import EsPropietario, EsPersonalDeTienda, perfil_de


def get_tienda(request):
    perfil = Perfil.objects.filter(usuario=request.user).first()
    return perfil.tienda if perfil else None


class VentaListCreateView(generics.ListCreateAPIView):
    permission_classes = [EsPersonalDeTienda]
    serializer_class   = VentaSerializer

    def get_queryset(self):
        tienda = get_tienda(self.request)
        qs     = Venta.objects.filter(id_tienda=tienda).order_by('-fecha_hora')

        # El tendero solo ve las ventas que él registró
        perfil = perfil_de(self.request.user)
        if perfil and perfil.rol == 'tendero':
            qs = qs.filter(id_usuario=self.request.user)

        # Filtros opcionales
        estado      = self.request.query_params.get('estado')
        metodo_pago = self.request.query_params.get('metodo_pago')
        fecha_desde = self.request.query_params.get('fecha_desde')
        fecha_hasta = self.request.query_params.get('fecha_hasta')

        if estado:      qs = qs.filter(estado=estado)
        if metodo_pago: qs = qs.filter(metodo_pago=metodo_pago)
        if fecha_desde: qs = qs.filter(fecha_hora__date__gte=fecha_desde)
        if fecha_hasta: qs = qs.filter(fecha_hora__date__lte=fecha_hasta)

        return qs

    def perform_create(self, serializer):
        tienda = get_tienda(self.request)
        serializer.save(id_tienda=tienda, id_usuario=self.request.user)


class VentaDetailView(generics.RetrieveAPIView):
    permission_classes = [EsPersonalDeTienda]
    serializer_class   = VentaSerializer

    def get_queryset(self):
        tienda = get_tienda(self.request)
        qs     = Venta.objects.filter(id_tienda=tienda)

        perfil = perfil_de(self.request.user)
        if perfil and perfil.rol == 'tendero':
            qs = qs.filter(id_usuario=self.request.user)

        return qs


class AnularVentaView(APIView):
    permission_classes = [EsPropietario]

    def patch(self, request, pk):
        tienda = get_tienda(request)
        try:
            venta = Venta.objects.get(pk=pk, id_tienda=tienda)
        except Venta.DoesNotExist:
            return Response(
                {'error': 'Venta no encontrada'},
                status=status.HTTP_404_NOT_FOUND
            )

        if venta.estado == 'anulada':
            return Response(
                {'error': 'La venta ya está anulada'},
                status=status.HTTP_400_BAD_REQUEST
            )

        motivo = request.data.get('motivo', '')
        if not motivo:
            return Response(
                {'error': 'Debe proporcionar un motivo de anulación'},
                status=status.HTTP_400_BAD_REQUEST
            )

        # Revierte el stock de cada item
        for item in venta.items.all():
            producto = item.id_producto
            producto.stock_actual += item.cantidad
            producto.save()

        venta.estado           = 'anulada'
        venta.motivo_anulacion = motivo
        venta.save()

        return Response(VentaSerializer(venta).data)


class StockBajoView(generics.ListAPIView):
    permission_classes = [EsPropietario]

    def get(self, request):
        tienda    = get_tienda(request)
        productos = Producto.objects.filter(
            id_tienda=tienda,
            activo=True,
        ).extra(where=['stock_actual <= stock_minimo'])

        from inventario.serializers import ProductoSerializer
        serializer = ProductoSerializer(productos, many=True)
        return Response(serializer.data)
class ResumenDiaView(APIView):
    """Datos del dashboard: lo que pasó hoy en la tienda.
    El propietario ve toda la tienda. El tendero solo ve sus propias
    ventas, sin ganancia ni stock bajo."""
    permission_classes = [EsPersonalDeTienda]

    def get(self, request):
        tienda = get_tienda(request)
        hoy    = timezone.localdate()
        perfil = perfil_de(request.user)
        es_propietario = bool(perfil and perfil.rol == 'propietario')

        # Solo ventas activas de hoy (las anuladas no cuentan)
        ventas_de_hoy = Venta.objects.filter(
            id_tienda=tienda,
            estado='activa',
            fecha_hora__date=hoy,
        )
        if not es_propietario:
            ventas_de_hoy = ventas_de_hoy.filter(id_usuario=request.user)

        total_vendido = ventas_de_hoy.aggregate(total=Sum('total'))['total'] or 0
        cantidad_transacciones = ventas_de_hoy.count()

        items_de_hoy = VentaItem.objects.filter(id_venta__in=ventas_de_hoy)

        # Producto más vendido del día (por unidades)
        producto_mas_vendido = (
            items_de_hoy
            .values('id_producto__nombre')
            .annotate(unidades=Sum('cantidad'))
            .order_by('-unidades')
            .first()
        )

        # La ganancia y el stock bajo son solo del propietario (HU-17, 38)
        ganancia_estimada = None
        cantidad_productos_stock_bajo = None
        if es_propietario:
            ganancia_estimada = items_de_hoy.aggregate(
                ganancia=Sum(ExpressionWrapper(
                    F('subtotal') - F('cantidad') * F('id_producto__precio_compra'),
                    output_field=DecimalField(max_digits=14, decimal_places=2),
                ))
            )['ganancia'] or 0

            cantidad_productos_stock_bajo = Producto.objects.filter(
                id_tienda=tienda,
                activo=True,
                stock_actual__lte=F('stock_minimo'),
            ).count()

        return Response({
            'fecha': hoy,
            'total_vendido': total_vendido,
            'cantidad_transacciones': cantidad_transacciones,
            'ganancia_estimada': ganancia_estimada,
            'producto_mas_vendido': {
                'nombre':   producto_mas_vendido['id_producto__nombre'],
                'unidades': producto_mas_vendido['unidades'],
            } if producto_mas_vendido else None,
            'cantidad_productos_stock_bajo': cantidad_productos_stock_bajo,
        })