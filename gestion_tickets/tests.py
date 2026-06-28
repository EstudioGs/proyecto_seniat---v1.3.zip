from django.test import TestCase
from django.urls import reverse
from django.contrib.auth.models import User
from gestion_tickets.models import Area, PerfilUsuario

class CrearUsuarioViewTest(TestCase):

    def setUp(self):
        # 1. Creamos las áreas necesarias en la BD vacía de pruebas
        self.area_informatica = Area.objects.create(nombre_area="Coordinación de Informática")
        self.area_admin = Area.objects.create(nombre_area="Coordinación de Administración")

        # 2. Creamos un usuario Administrador para poder saltar el candado de la vista
        self.admin_user = User.objects.create_user(
            username='admin_test', 
            password='password123',
            first_name='Admin',
            last_name='Sistema'
        )
        # Le creamos su perfil como Administrador
        PerfilUsuario.objects.create(
            usuario=self.admin_user, 
            cargo='Administrador', 
            area=self.area_informatica
        )

        # 3. Logueamos al administrador en el cliente de prueba
        self.client.force_login(self.admin_user)
        
        # URL de la vista
        self.url = reverse('crear_usuario')

    def test_crear_usuario_soporte_reasigna_area_automatica(self):
        """Prueba que un usuario Soporte sea forzado a la Coordinación de Administración"""
        
        # Datos válidos que espera el RegistroUsuarioForm y UserCreationForm
        data = {
            'username': 'tecnico1',
            'password1': 'ContraSegura123',
            'password2': 'ContraSegura123',
            'first_name': 'Carlos',
            'last_name': 'Mendoza',
            'email': 'carlos@correo.com',
            'cargo': 'Soporte',
            'area': self.area_informatica.id  # Seleccionamos Informática a propósito
        }

        # Ejecutamos el POST
        response = self.client.post(self.url, data)

        # Verificaciones (Asserts)
        # 1. Debe redireccionar a listar_usuarios tras el éxito
        self.assertRedirects(response, reverse('listar_usuarios'))

        # 2. Comprobamos que el usuario realmente exista en auth_user
        nuevo_usuario = User.objects.get(username='tecnico1')
        self.assertEqual(nuevo_usuario.first_name, 'Carlos')

        # 3. ¡LA PRUEBA DE FUEGO!: Comprobamos que el perfil NO se duplicó (get único)
        # y que se reasignó a Administración debido a la regla de cargo 'Soporte'
        perfil = PerfilUsuario.objects.get(usuario=nuevo_usuario)
        self.assertEqual(perfil.cargo, 'Soporte')
        self.assertEqual(perfil.area, self.area_admin)  # Cambió de Informática a Administración