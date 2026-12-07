import re
from decimal import Decimal

from django.contrib.auth import get_user_model
from django.test import TestCase
from django.urls import reverse

from apps.productos.models import Categoria, Contenedor, Producto, ProductoContenedor
from apps.usuarios.models import PerfilUsuario
from apps.ventas.models import DetalleVenta, Venta


class ReporteVentasProductosTests(TestCase):
    def setUp(self):
        self.user = get_user_model().objects.create_user(username='admin', password='123456')
        self.user_profile = PerfilUsuario.objects.create(
            usuario=self.user,
            rol='administrador',
            nombre_ubicacion='Sede Central',
        )
        self.categoria = Categoria.objects.create(nombre='Ropa', creado_por=self.user)
        self.producto_a = Producto.objects.create(
            codigo='A-001',
            nombre='Camisa',
            categoria=self.categoria,
            precio_compra=Decimal('50.00'),
            precio_unidad=Decimal('120.00'),
            activo=True,
            publicado=True,
        )
        self.producto_b = Producto.objects.create(
            codigo='B-002',
            nombre='Pantalón',
            categoria=self.categoria,
            precio_compra=Decimal('20.00'),
            precio_unidad=Decimal('80.00'),
            activo=True,
            publicado=True,
        )

        self.venta_1 = Venta.objects.create(
            codigo='VENTA-001',
            ubicacion=self.user_profile,
            cliente='Cliente 1',
            vendedor=self.user,
            estado='completada',
            subtotal=Decimal('300.00'),
            descuento=Decimal('0.00'),
            total=Decimal('300.00'),
        )
        DetalleVenta.objects.create(
            venta=self.venta_1,
            producto=self.producto_a,
            cantidad=2,
            cantidad_cajas=0,
            precio_unitario=Decimal('120.00'),
            subtotal=Decimal('240.00'),
            descuento=Decimal('0.00'),
            modalidad='unidad',
        )

        self.venta_2 = Venta.objects.create(
            codigo='VENTA-002',
            ubicacion=self.user_profile,
            cliente='Cliente 2',
            vendedor=self.user,
            estado='completada',
            subtotal=Decimal('120.00'),
            descuento=Decimal('0.00'),
            total=Decimal('120.00'),
        )
        DetalleVenta.objects.create(
            venta=self.venta_2,
            producto=self.producto_b,
            cantidad=3,
            cantidad_cajas=0,
            precio_unitario=Decimal('80.00'),
            subtotal=Decimal('240.00'),
            descuento=Decimal('40.00'),
            modalidad='unidad',
        )

    def test_totales_de_compra_y_costo_suman_por_cantidad(self):
        self.client.force_login(self.user)
        response = self.client.get(reverse('reporte_ventas_productos'))

        self.assertEqual(response.status_code, 200)
        column_indexes = re.findall(
            r'class="custom-control-input columna-imprimir" id="[^"]+" value="(\d+)"',
            response.content.decode(),
        )
        self.assertEqual(column_indexes, [str(index) for index in [0, 1, 2, *range(4, 14)]])
        self.assertNotContains(response, 'id="colImpGenero"')
        self.assertNotContains(response, 'id="colImpAcciones"')
        self.assertContains(response, 'id="colImpDescuento" value="9" checked')
        self.assertContains(response, 'id="colImpVentas" value="10" checked')
        self.assertContains(response, 'id="colImpNumVentas" value="13" checked')
        self.assertEqual(response.context['total_precio_compra'], Decimal('160.00'))
        self.assertEqual(response.context['total_costo'], Decimal('160.00'))
        self.assertEqual(response.context['total_descuento'], Decimal('40.00'))
        self.assertEqual(response.context['total_ventas_monto'], Decimal('440.00'))
        self.assertEqual(response.context['total_utilidad'], Decimal('280.00'))

    def test_impresion_incluye_todos_los_productos_filtrados_fuera_de_la_pagina(self):
        for index in range(3, 12):
            producto = Producto.objects.create(
                codigo=f'P-{index:03d}',
                nombre=f'Producto {index}',
                categoria=self.categoria,
                precio_compra=Decimal('10.00'),
                precio_unidad=Decimal('20.00'),
                activo=True,
                publicado=True,
            )
            DetalleVenta.objects.create(
                venta=self.venta_1,
                producto=producto,
                cantidad=1,
                cantidad_cajas=0,
                precio_unitario=Decimal('20.00'),
                subtotal=Decimal('20.00'),
                descuento=Decimal('0.00'),
                modalidad='unidad',
            )

        self.client.force_login(self.user)
        params = {'categoria': str(self.categoria.id)}
        response_impresion = self.client.get(
            reverse('reporte_ventas_productos'),
            {**params, 'imprimir': '1'},
        )
        response_pagina = self.client.get(
            reverse('reporte_ventas_productos'),
            {**params, 'page': '2'},
        )

        self.assertEqual(response_impresion.status_code, 200)
        self.assertEqual(response_impresion.context['total_productos'], 11)
        self.assertEqual(response_impresion.content.decode().count('class="codigo-producto"'), 11)
        self.assertEqual(len(response_pagina.context['items_reporte']), 1)


class ReporteContenedoresImpresionTests(TestCase):
    def setUp(self):
        self.user = get_user_model().objects.create_user(username='admin', password='123456')
        self.categoria = Categoria.objects.create(nombre='Ropa', creado_por=self.user)
        self.contenedor = Contenedor.objects.create(
            nombre='Contenedor principal',
            proveedor='Proveedor',
            creado_por=self.user,
        )
        for index in range(1, 12):
            producto = Producto.objects.create(
                codigo=f'C-{index:03d}',
                nombre=f'Producto {index}',
                categoria=self.categoria,
                activo=True,
                publicado=True,
                creado_por=self.user,
            )
            ProductoContenedor.objects.create(
                producto=producto,
                contenedor=self.contenedor,
                cantidad=index,
                cantidad_recibida=index,
                creado_por=self.user,
            )
        self.client.force_login(self.user)

    def test_impresion_incluye_todos_los_registros_contenedor_filtrados(self):
        response = self.client.get(
            reverse('reporte_contenedores'),
            {'imprimir': '1', 'buscar': 'Producto'},
        )

        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.context['total_items'], 11)
        self.assertEqual(response.content.decode().count('class="codigo-badge"'), 11)
        self.assertContains(response, 'C-011')

    def test_reporte_contenedores_mantiene_paginacion_normal(self):
        response = self.client.get(reverse('reporte_contenedores'), {'page': '2'})

        self.assertEqual(response.status_code, 200)
        self.assertEqual(len(response.context['items_reporte']), 1)


class ReporteVentasImpresionTests(TestCase):
    def setUp(self):
        self.user = get_user_model().objects.create_user(username='admin', password='123456')
        self.ubicacion = PerfilUsuario.objects.create(
            usuario=self.user,
            rol='administrador',
            nombre_ubicacion='Sede Central',
        )
        for index in range(1, 12):
            Venta.objects.create(
                codigo=f'VENTA-{index:03d}',
                ubicacion=self.ubicacion,
                cliente=f'Cliente {index}',
                vendedor=self.user,
                estado='completada',
                metodo_pago='efectivo',
                total=Decimal('100.00'),
            )
        Venta.objects.create(
            codigo='VENTA-012',
            ubicacion=self.ubicacion,
            cliente='Cliente QR',
            vendedor=self.user,
            estado='completada',
            metodo_pago='qr',
            total=Decimal('100.00'),
        )
        Venta.objects.create(
            codigo='VENTA-013',
            ubicacion=self.ubicacion,
            cliente='Cliente pendiente',
            vendedor=self.user,
            estado='pendiente',
            metodo_pago='efectivo',
            total=Decimal('100.00'),
        )
        self.client.force_login(self.user)

    def test_impresion_incluye_todas_las_ventas_coincidentes_con_los_filtros(self):
        response = self.client.get(
            reverse('reporte_ventas_impresion'),
            {'estado': 'completada', 'metodo_pago': 'efectivo', 'ordenar': 'codigo'},
        )

        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.content.decode().count('class="codigo-venta"'), 11)
        self.assertContains(response, 'VENTA-011')
        self.assertNotContains(response, 'VENTA-012')
        self.assertNotContains(response, 'VENTA-013')

    def test_reporte_en_pantalla_conserva_paginacion_y_aplica_metodo_de_pago(self):
        response = self.client.get(
            reverse('reporte_ventas'),
            {'estado': 'completada', 'metodo_pago': 'efectivo'},
        )

        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.context['ventas'].paginator.count, 11)
        self.assertEqual(len(response.context['ventas']), 10)
        self.assertContains(response, 'Reporte de Ventas por Cliente')
