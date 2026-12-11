from django.contrib.auth.models import User
from django.core.files.uploadedfile import SimpleUploadedFile
from django.test import TestCase
from django.urls import reverse

from apps.inventario.models import Inventario, MovimientoInventario
from apps.usuarios.models import PerfilUsuario

from .models import Categoria, Producto, ProductoDanado


class CategoriaProductoOfertaTests(TestCase):
    def test_categoria_puede_guardar_foto(self):
        foto = SimpleUploadedFile(
            'categoria.jpg',
            b'fake-image-content',
            content_type='image/jpeg'
        )

        categoria = Categoria.objects.create(nombre='Accesorios', descripcion='Categoría de prueba', foto=foto)

        self.assertTrue(categoria.foto)
        self.assertIn('categoria', categoria.foto.name.lower())

    def test_productos_en_oferta_se_pueden_filtrar(self):
        Producto.objects.create(codigo='P-001', nombre='Producto oferta', precio_unidad=10, activo=True, publicado=True, en_oferta=True)
        Producto.objects.create(codigo='P-002', nombre='Producto normal', precio_unidad=20, activo=True, publicado=True, en_oferta=False)

        productos_oferta = Producto.objects.filter(activo=True, publicado=True, en_oferta=True)

        self.assertEqual(productos_oferta.count(), 1)
        self.assertEqual(productos_oferta.first().codigo, 'P-001')

    def test_crear_categoria_desde_vista_con_usuario_almacen(self):
        user = User.objects.create_user(username='almacen', password='12345678')
        PerfilUsuario.objects.create(usuario=user, rol='almacen', nombre_ubicacion='Almacén principal')

        self.client.force_login(user)
        response = self.client.post(
            reverse('crear_categoria'),
            {
                'nombre': 'Nueva categoría',
                'descripcion': 'Descripción de prueba',
                'activo': 'on',
            },
            follow=True,
        )

        self.assertEqual(response.status_code, 200)
        self.assertTrue(Categoria.objects.filter(nombre='Nueva categoría').exists())


class ProductoDanadoTests(TestCase):
    def setUp(self):
        self.usuario = User.objects.create_user(username='tienda_danados', password='test-password')
        self.perfil = PerfilUsuario.objects.create(
            usuario=self.usuario,
            rol='tienda',
            nombre_ubicacion='Tienda de prueba',
        )
        self.producto = Producto.objects.create(
            codigo='DAN-001',
            nombre='Anillo de oro',
            activo=True,
        )
        self.inventario = Inventario.objects.create(
            producto=self.producto,
            ubicacion=self.perfil,
            cantidad=5,
        )
        self.danado = ProductoDanado.objects.create(
            producto=self.producto,
            ubicacion=self.perfil,
            cantidad=3,
            registrado_por=self.usuario,
        )
        self.client.force_login(self.usuario)

    def test_modal_registrar_danado_muestra_opciones_de_busqueda_de_productos(self):
        response = self.client.get(reverse('listar_danados'))

        self.assertEqual(response.status_code, 200)
        self.assertContains(response, 'id="productoDanadoBuscar"')
        self.assertContains(response, 'id="opcionesProductosDanados"')
        self.assertContains(response, 'DAN-001 - Anillo de oro (Stock: 5)')
        self.assertContains(response, 'data-search="DAN-001 Anillo de oro (Stock: 5)"')
        self.assertContains(response, f'data-producto-id="{self.producto.id}"')

    def test_reponer_danado_aumenta_inventario_de_la_tienda(self):
        response = self.client.post(
            reverse('reponer_stock_danado', args=[self.danado.id]),
            {'cantidad': 2},
        )

        self.assertRedirects(response, reverse('listar_danados'))
        self.inventario.refresh_from_db()
        self.danado.refresh_from_db()
        movimiento = MovimientoInventario.objects.get(referencia=f'DAN-{self.danado.id}')

        self.assertEqual(self.inventario.cantidad, 7)
        self.assertEqual(self.danado.cantidad_repuesta, 2)
        self.assertEqual(self.danado.cantidad_pendiente, 1)
        self.assertEqual(movimiento.tipo, 'entrada')
        self.assertEqual(movimiento.cantidad, 2)
