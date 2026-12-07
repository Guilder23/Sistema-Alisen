from decimal import Decimal

from django.contrib.auth.models import User
from django.test import TestCase
from django.urls import reverse

from apps.inventario.models import Inventario
from apps.productos.models import Producto
from apps.usuarios.models import PerfilUsuario


class InventarioGeneralValoracionTests(TestCase):
    def setUp(self):
        usuario = User.objects.create_user(username='admin_inventario', password='test-password')
        PerfilUsuario.objects.create(usuario=usuario, rol='administrador')
        self.client.force_login(usuario)

        self.producto = Producto.objects.create(
            codigo='INV-VAL-001',
            nombre='Producto de prueba',
            precio_compra=Decimal('5.50'),
            precio_unidad=Decimal('10.00'),
        )
        self.ubicacion = PerfilUsuario.objects.create(
            rol='tienda',
            nombre_ubicacion='Tienda de prueba',
        )
        Inventario.objects.create(producto=self.producto, ubicacion=self.ubicacion, cantidad=3)

    def test_incluye_precios_unitarios_y_valoracion_del_stock_en_ambas_vistas(self):
        url = reverse('ver_inventario_general')

        response_normal = self.client.get(url, {'vista_tipo': 'normal'})
        self.assertEqual(response_normal.status_code, 200)
        item_normal = response_normal.context['inventario_expandido'][0]
        self.assertEqual(item_normal['precio_compra_unitario'], Decimal('5.50'))
        self.assertEqual(item_normal['precio_venta_unitario'], Decimal('10.00'))
        self.assertEqual(item_normal['valor_compra'], Decimal('16.50'))
        self.assertEqual(item_normal['valor_venta'], Decimal('30.00'))
        self.assertEqual(response_normal.context['total_compra_normal'], Decimal('16.50'))
        self.assertEqual(response_normal.context['total_venta_normal'], Decimal('30.00'))

        response_avanzada = self.client.get(url, {'vista_tipo': 'avanzada'})
        self.assertEqual(response_avanzada.status_code, 200)
        item_avanzado = response_avanzada.context['inventario_consolidado'][0]
        self.assertEqual(item_avanzado['valor_compra'], Decimal('16.50'))
        self.assertEqual(item_avanzado['valor_venta'], Decimal('30.00'))
        self.assertEqual(response_avanzada.context['total_compra_avanzada'], Decimal('16.50'))
        self.assertEqual(response_avanzada.context['total_venta_avanzada'], Decimal('30.00'))

    def test_impresion_incluye_todos_los_resultados_que_coinciden_con_el_filtro(self):
        for index in range(11):
            producto = Producto.objects.create(
                codigo=f'INV-PRINT-{index:02d}',
                nombre=f'Impresion {index:02d}',
                precio_compra=Decimal('2.00'),
                precio_unidad=Decimal('4.00'),
            )
            Inventario.objects.create(producto=producto, ubicacion=self.ubicacion, cantidad=1)

        url = reverse('ver_inventario_general')
        parametros = {'vista_tipo': 'normal', 'buscar': 'Impresion'}
        response_paginada = self.client.get(url, parametros)
        self.assertEqual(len(response_paginada.context['inventario_expandido']), 10)

        response_impresion = self.client.get(url, {**parametros, 'imprimir_todos': '1'})
        self.assertEqual(response_impresion.status_code, 200)
        self.assertEqual(len(response_impresion.context['inventario_expandido']), 11)
        self.assertFalse(response_impresion.context['is_paginated_normal'])

        parametros['vista_tipo'] = 'avanzada'
        response_avanzada = self.client.get(url, {**parametros, 'imprimir_todos': '1'})
        self.assertEqual(len(response_avanzada.context['inventario_consolidado']), 11)
