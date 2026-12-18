import json

from django.contrib.auth.models import User
from django.test import TestCase
from django.urls import reverse

from apps.almacenes.models import Almacen
from apps.depositos.models import Deposito
from apps.tiendas.models import Tienda
from apps.usuarios.models import PerfilUsuario
from .models import Traspaso


class TraspasoCodigoTests(TestCase):
	def test_generar_codigo_es_corto_y_con_formato_esperado(self):
		codigo = Traspaso.generar_codigo()

		self.assertRegex(codigo, r"^TRP-\d{6}-[A-F0-9]{6}$")
		self.assertEqual(len(codigo), 17)


class TraspasoUbicacionTests(TestCase):
    def setUp(self):
        self.usuario = User.objects.create_user(username='almacen_traspasos', password='test')
        self.almacen = Almacen.objects.create(
            nombre='Almacén Principal',
            direccion='Calle 1',
            ciudad='Bogotá',
            departamento='Cundinamarca',
            creado_por=self.usuario,
        )
        self.tienda = Tienda.objects.create(
            nombre='Tienda Antigua',
            almacen=self.almacen,
            direccion='Calle 2',
            ciudad='Bogotá',
            departamento='Cundinamarca',
            creado_por=self.usuario,
        )
        self.perfil_almacen = PerfilUsuario.objects.create(
            usuario=self.usuario,
            rol='almacen',
            almacen=self.almacen,
            nombre_ubicacion=self.almacen.nombre,
        )
        self.perfil_tienda = PerfilUsuario.objects.create(
            rol='tienda',
            tienda=self.tienda,
            nombre_ubicacion=self.tienda.nombre,
        )
        self.deposito = Deposito.objects.create(
            nombre='Depósito Antiguo',
            tienda=self.tienda,
            direccion='Calle 3',
            ciudad='Bogotá',
            departamento='Cundinamarca',
            creado_por=self.usuario,
        )
        self.perfil_deposito = PerfilUsuario.objects.create(
            rol='deposito',
            tienda=self.tienda,
            deposito=self.deposito,
            nombre_ubicacion=self.deposito.nombre,
        )

        self.otro_almacen = Almacen.objects.create(
            nombre='Otro Almacén',
            direccion='Calle 4',
            ciudad='Bogotá',
            departamento='Cundinamarca',
            creado_por=self.usuario,
        )
        self.otra_tienda = Tienda.objects.create(
            nombre='Tienda Ajena',
            almacen=self.otro_almacen,
            direccion='Calle 5',
            ciudad='Bogotá',
            departamento='Cundinamarca',
            creado_por=self.usuario,
        )
        otro_deposito = Deposito.objects.create(
            nombre='Depósito Ajeno',
            tienda=self.otra_tienda,
            direccion='Calle 6',
            ciudad='Bogotá',
            departamento='Cundinamarca',
            creado_por=self.usuario,
        )
        PerfilUsuario.objects.create(
            rol='tienda',
            tienda=self.otra_tienda,
            nombre_ubicacion=self.otra_tienda.nombre,
        )
        PerfilUsuario.objects.create(
            rol='deposito',
            tienda=self.otra_tienda,
            deposito=otro_deposito,
            nombre_ubicacion=otro_deposito.nombre,
        )
        self.client.force_login(self.usuario)

    def test_renombrar_tienda_y_deposito_actualiza_traspasos_y_destinos(self):
        traspaso_tienda = Traspaso.objects.create(
            codigo='TRP-TIENDA-1',
            origen=self.perfil_almacen,
            destino=self.perfil_tienda,
        )
        traspaso_deposito = Traspaso.objects.create(
            codigo='TRP-DEPOSITO-1',
            origen=self.perfil_almacen,
            destino=self.perfil_deposito,
        )

        self.tienda.nombre = 'Tienda Nueva'
        self.tienda.save()
        self.deposito.nombre = 'Depósito Nuevo'
        self.deposito.save()

        response = self.client.get(reverse('listar_traspasos'))

        self.assertContains(response, 'Tienda Nueva')
        self.assertContains(response, 'Depósito Nuevo')
        self.assertNotContains(response, 'Tienda Antigua')
        self.assertNotContains(response, 'Depósito Antiguo')

        self.perfil_deposito.refresh_from_db()
        self.assertEqual(self.perfil_deposito.deposito_id, self.deposito.id)
        self.assertEqual(self.perfil_deposito.nombre_ubicacion, 'Depósito Nuevo')
        self.assertEqual(traspaso_tienda.destino.nombre_visible, 'Tienda Nueva')
        self.assertEqual(traspaso_deposito.destino.nombre_visible, 'Depósito Nuevo')
        self.assertEqual(
            PerfilUsuario.objects.filter(rol='deposito', tienda=self.tienda).count(),
            1,
        )

        destinos_response = self.client.get(
            reverse('obtener_destinos_traspaso'),
            {'origen_id': self.perfil_almacen.id},
        )
        destinos = destinos_response.json()
        self.assertEqual(
            {destino['rol'] for destino in destinos},
            {'tienda', 'deposito'},
        )
        self.assertEqual(
            {destino['nombre_ubicacion'] for destino in destinos},
            {'Tienda Nueva', 'Depósito Nuevo'},
        )
        self.assertNotIn('Tienda Ajena', {destino['nombre_ubicacion'] for destino in destinos})
        self.assertNotIn('Depósito Ajeno', {destino['nombre_ubicacion'] for destino in destinos})

    def test_no_permite_un_destino_cuyo_rol_no_coincide_con_el_filtro(self):
        response = self.client.post(
            reverse('crear_traspaso'),
            data=json.dumps({
                'tipo': 'normal',
                'origen': self.perfil_almacen.id,
                'destino': self.perfil_tienda.id,
                'tipo_destino': 'deposito',
                'productos': [{'id': 999999, 'cantidad': 1}],
            }),
            content_type='application/json',
        )

        self.assertEqual(response.status_code, 400)
        self.assertIn('no corresponde al tipo', response.json()['message'])
