from io import BytesIO

from django.contrib.auth.models import User
from django.test import TestCase
from django.urls import reverse
from pypdf import PdfReader

from apps.almacenes.models import Almacen
from apps.inventario.models import Inventario, MovimientoInventario
from apps.productos.models import Contenedor, Producto, ProductoContenedor
from apps.tiendas.models import Tienda
from apps.usuarios.models import PerfilUsuario

from .models import DetallePedido, Pedido


class PedidoFlujoTests(TestCase):
    def setUp(self):
        self.almacen = Almacen.objects.create(
            nombre='Almacén de prueba',
            direccion='Calle 1',
            ciudad='Ciudad',
            departamento='Departamento',
        )
        self.tienda = Tienda.objects.create(
            nombre='Tienda de prueba',
            almacen=self.almacen,
            direccion='Calle 2',
            ciudad='Ciudad',
            departamento='Departamento',
        )

        self.usuario_almacen = User.objects.create_user(username='almacen_pedidos')
        self.perfil_almacen = PerfilUsuario.objects.create(
            usuario=self.usuario_almacen,
            rol='almacen',
            nombre_ubicacion='Almacén de prueba',
            almacen=self.almacen,
        )
        self.usuario_tienda = User.objects.create_user(username='tienda_pedidos')
        self.perfil_tienda = PerfilUsuario.objects.create(
            usuario=self.usuario_tienda,
            rol='tienda',
            nombre_ubicacion='Tienda de prueba',
            tienda=self.tienda,
        )

        self.producto = Producto.objects.create(codigo='PED-001', nombre='Producto de pedido')
        contenedor = Contenedor.objects.create(
            nombre='Contenedor de prueba',
            proveedor='Proveedor de prueba',
        )
        ProductoContenedor.objects.create(
            producto=self.producto,
            contenedor=contenedor,
            cantidad=10,
            cantidad_recibida=10,
        )
        Inventario.objects.create(
            producto=self.producto,
            ubicacion=self.perfil_almacen,
            cantidad=10,
        )
        self.pedido = Pedido.objects.create(
            codigo='PED-TEST-001',
            solicitante=self.perfil_tienda,
            proveedor=self.perfil_almacen,
            estado='pendiente',
            creado_por=self.usuario_tienda,
        )
        DetallePedido.objects.create(
            pedido=self.pedido,
            producto=self.producto,
            cantidad=3,
        )

    def test_pedido_se_acepta_envia_y_recibe_actualizando_inventarios(self):
        self.client.force_login(self.usuario_almacen)
        self.client.post(reverse('aceptar_pedido', args=[self.pedido.id]))
        self.pedido.refresh_from_db()
        self.assertEqual(self.pedido.estado, 'aceptado')

        response = self.client.post(reverse('enviar_pedido', args=[self.pedido.id]))

        self.assertEqual(response.status_code, 302)
        self.pedido.refresh_from_db()
        self.assertEqual(self.pedido.estado, 'enviado')
        self.assertEqual(self.producto.stock, 7)
        inventario_almacen = Inventario.objects.get(
            producto=self.producto,
            ubicacion=self.perfil_almacen,
        )
        self.assertEqual(inventario_almacen.cantidad, 7)
        self.assertTrue(MovimientoInventario.objects.filter(
            producto=self.producto,
            ubicacion=self.perfil_almacen,
            tipo='salida',
            cantidad=3,
            referencia=self.pedido.codigo,
        ).exists())

        self.client.force_login(self.usuario_tienda)
        self.client.post(reverse('recibir_pedido', args=[self.pedido.id]))
        self.pedido.refresh_from_db()
        self.assertEqual(self.pedido.estado, 'recibido')
        inventario_tienda = Inventario.objects.get(
            producto=self.producto,
            ubicacion=self.perfil_tienda,
        )
        self.assertEqual(inventario_tienda.cantidad, 3)
        self.assertTrue(MovimientoInventario.objects.filter(
            producto=self.producto,
            ubicacion=self.perfil_tienda,
            tipo='entrada',
            cantidad=3,
            referencia=self.pedido.codigo,
        ).exists())

    def test_reporte_pdf_contiene_solo_los_productos_del_pedido(self):
        otro_pedido = Pedido.objects.create(
            codigo='PED-TEST-002',
            solicitante=self.perfil_tienda,
            proveedor=self.perfil_almacen,
            estado='recibido',
            creado_por=self.usuario_tienda,
        )
        DetallePedido.objects.create(
            pedido=otro_pedido,
            producto=self.producto,
            cantidad=2,
        )

        self.client.force_login(self.usuario_tienda)
        response = self.client.get(
            reverse('descargar_reporte_pedido', args=[self.pedido.id]),
        )

        self.assertEqual(response.status_code, 200)
        self.assertEqual(response['Content-Type'], 'application/pdf')
        self.assertIn(b'%PDF', response.content[:8])
        self.assertEqual(
            response['Content-Disposition'],
            'attachment; filename="pedido_PED-TEST-001_preparacion.pdf"',
        )
        texto_pdf = '\n'.join(
            pagina.extract_text() or ''
            for pagina in PdfReader(BytesIO(response.content)).pages
        )
        self.assertIn('Detalle del Pedido', texto_pdf)
        self.assertNotIn('Lista de preparación de pedido', texto_pdf)
        self.assertIn('TOTAL UNIDADES:', texto_pdf)
        self.assertIn('PED-TEST-001', texto_pdf)
        self.assertIn('Producto de pedido', texto_pdf)
        self.assertNotIn(otro_pedido.codigo, texto_pdf)
        self.assertRegex(texto_pdf, r'(?<!\d)3(?!\d)')

    def test_almacen_puede_descargar_lista_de_preparacion_del_pedido(self):
        self.client.force_login(self.usuario_almacen)

        response = self.client.get(
            reverse('descargar_reporte_pedido', args=[self.pedido.id]),
        )

        self.assertEqual(response.status_code, 200)
        self.assertEqual(response['Content-Type'], 'application/pdf')

    def test_otro_almacen_no_puede_descargar_el_pedido(self):
        otro_almacen = Almacen.objects.create(
            nombre='Otro almacén',
            direccion='Calle 3',
            ciudad='Ciudad',
            departamento='Departamento',
        )
        otro_usuario = User.objects.create_user(username='otro_almacen_pedidos')
        PerfilUsuario.objects.create(
            usuario=otro_usuario,
            rol='almacen',
            nombre_ubicacion='Otro almacén',
            almacen=otro_almacen,
        )
        self.client.force_login(otro_usuario)

        response = self.client.get(
            reverse('descargar_reporte_pedido', args=[self.pedido.id]),
        )

        self.assertEqual(response.status_code, 403)

    def test_listado_muestra_descarga_individual_para_cada_pedido(self):
        self.client.force_login(self.usuario_almacen)

        response = self.client.get(reverse('listar_pedidos'))

        self.assertContains(
            response,
            reverse('descargar_reporte_pedido', args=[self.pedido.id]),
        )
