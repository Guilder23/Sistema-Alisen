import tempfile

from django.test import TestCase
from django.test import override_settings
from django.contrib.auth.models import User
from django.core.files.uploadedfile import SimpleUploadedFile
from django.urls import reverse

from apps.devoluciones.models import Devolucion
from apps.inventario.models import Inventario
from apps.productos.models import Producto
from apps.usuarios.models import PerfilUsuario


class DevolucionTests(TestCase):
    def test_modal_registrar_devolucion_muestra_busqueda_de_productos(self):
        usuario = User.objects.create_user(username='tienda_devoluciones', password='test-password')
        perfil = PerfilUsuario.objects.create(
            usuario=usuario,
            rol='tienda',
            nombre_ubicacion='Tienda de prueba',
        )
        producto = Producto.objects.create(
            codigo='DEV-001',
            nombre='Billetera',
            activo=True,
        )
        Inventario.objects.create(
            producto=producto,
            ubicacion=perfil,
            cantidad=3,
        )
        self.client.force_login(usuario)

        response = self.client.get(reverse('devoluciones:listar'))

        self.assertEqual(response.status_code, 200)
        self.assertContains(response, 'id="productoDevolucionBuscar"')
        self.assertContains(response, 'id="opcionesProductosDevolucion"')
        self.assertContains(response, 'DEV-001 - Billetera (Stock: 3)')
        self.assertContains(response, 'data-search="DEV-001 Billetera (Stock: 3)"')
        self.assertContains(response, f'data-producto-id="{producto.id}"')
        self.assertContains(response, 'name="foto" id="fotoDevolucion" accept="image/*"')
        self.assertContains(response, 'id="imgPreviewDevolucion"')
        self.assertContains(response, 'js/devoluciones/modals/registrar_devolucion.js')

    def test_registrar_devolucion_guarda_y_expone_foto(self):
        usuario = User.objects.create_user(username='tienda_devoluciones_foto', password='test-password')
        perfil = PerfilUsuario.objects.create(
            usuario=usuario,
            rol='tienda',
            nombre_ubicacion='Tienda de prueba',
        )
        producto = Producto.objects.create(
            codigo='DEV-002',
            nombre='Cartera',
            activo=True,
        )
        self.client.force_login(usuario)
        foto = SimpleUploadedFile('evidencia.jpg', b'contenido de imagen', content_type='image/jpeg')

        with tempfile.TemporaryDirectory() as media_root:
            with override_settings(MEDIA_ROOT=media_root):
                response = self.client.post(
                    reverse('devoluciones:registrar'),
                    {
                        'producto': producto.id,
                        'cantidad': 1,
                        'comentario': 'Empaque abierto',
                        'foto': foto,
                    },
                )

                self.assertEqual(response.status_code, 302)
                devolucion = Devolucion.objects.get(ubicacion=perfil, producto=producto)
                self.assertTrue(devolucion.foto.name.startswith('devoluciones/'))

                response = self.client.get(reverse('devoluciones:obtener', args=[devolucion.id]))

                self.assertEqual(response.status_code, 200)
                self.assertEqual(response.json()['devolucion']['foto'], devolucion.foto.url)
