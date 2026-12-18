from django.db import models
from django.contrib.auth.models import User

class PerfilUsuario(models.Model):
    """Perfil extendido del usuario"""
    ROLES = (
        ('administrador', 'Administrador'),
        ('almacen', 'Almacén'),
        ('tienda', 'Tienda'),
        ('deposito', 'Depósito'),
        ('tienda_online', 'Tienda Online'),
    )
    
    usuario = models.OneToOneField(User, on_delete=models.SET_NULL, related_name='perfil', null=True, blank=True)
    rol = models.CharField(max_length=20, choices=ROLES)
    nombre_ubicacion = models.CharField(max_length=200, blank=True, null=True, help_text='Nombre de la tienda/almacén/depósito')
    
    # Relaciones a almacenes y tiendas
    almacen = models.ForeignKey('almacenes.Almacen', on_delete=models.SET_NULL, null=True, blank=True, related_name='usuarios')
    tienda = models.ForeignKey('tiendas.Tienda', on_delete=models.SET_NULL, null=True, blank=True, related_name='usuarios')
    deposito = models.ForeignKey(
        'depositos.Deposito',
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name='perfiles_usuario',
    )
    
    encargado = models.CharField(max_length=200, blank=True, null=True)
    telefono = models.CharField(max_length=20, blank=True, null=True)
    direccion = models.TextField(blank=True, null=True)
    comision = models.DecimalField(
        max_digits=5,
        decimal_places=2,
        default=0,
        help_text='Porcentaje de comisión sobre ventas (%)'
    )
    activo = models.BooleanField(default=True)
    creado_por = models.ForeignKey(User, on_delete=models.SET_NULL, null=True, blank=True, related_name='usuarios_creados')
    ubicacion_relacionada = models.ForeignKey(
        'self', 
        on_delete=models.SET_NULL, 
        null=True, 
        blank=True,
        help_text='Para depósitos: la tienda a la que pertenece'
    )
    fecha_creacion = models.DateTimeField(auto_now_add=True)
    fecha_actualizacion = models.DateTimeField(auto_now=True)
    
    class Meta:
        verbose_name = 'Perfil de Usuario'
        verbose_name_plural = 'Perfiles de Usuarios'
        ordering = ['nombre_ubicacion']
    
    def __str__(self):
        nombre_usuario = self.usuario.username if self.usuario else (self.nombre_ubicacion or 'Sin usuario')
        return f"{nombre_usuario} - {self.get_rol_display()}"

    @property
    def nombre_visible(self):
        """Retorna el nombre vigente de la ubicación asociada al perfil."""
        if self.rol == 'tienda' and self.tienda_id:
            return self.tienda.nombre
        if self.rol == 'almacen' and self.almacen_id:
            return self.almacen.nombre
        if self.rol == 'deposito' and self.deposito_id:
            return self.deposito.nombre
        if self.nombre_ubicacion:
            return self.nombre_ubicacion
        return self.usuario.username if self.usuario_id else 'Sin nombre'
