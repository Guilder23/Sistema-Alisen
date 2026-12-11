from django.test import TestCase
from django.contrib.auth.models import User
from django.urls import reverse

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
        self.assertContains(response, 'js/devoluciones/modals/registrar_devolucion.js')
