from django import forms
from django.contrib.auth.models import User
from django.contrib.auth.forms import UserCreationForm, AuthenticationForm
from .models import Ticket, PerfilUsuario, Equipo, Area 
from django.core.exceptions import ValidationError  # Importación indispensable para los errores

class RegistroUsuarioForm(UserCreationForm):
    first_name = forms.CharField(label="Nombre", widget=forms.TextInput(attrs={'class': 'form-control'}))
    last_name = forms.CharField(label="Apellido", widget=forms.TextInput(attrs={'class': 'form-control'}))
    email = forms.EmailField(label="Correo", widget=forms.EmailInput(attrs={'class': 'form-control'}))
    area = forms.ModelChoiceField(queryset=Area.objects.all(), label="Coordinación", widget=forms.Select(attrs={'class': 'form-select'}))
    
    cargo = forms.ChoiceField(
        choices=[
            ('Funcionario', 'Funcionario'), 
            ('Soporte', 'Soporte Técnico'), 
            ('Supervisor', 'Supervisor de Soporte'),
            ('Administrador', 'Administrador del Sistema')
        ],
        label="Cargo", widget=forms.Select(attrs={'class': 'form-select'})
    )

    def clean_email(self):
        email = self.cleaned_data.get('email')
        
        if not email:
            raise ValidationError("El correo electrónico es obligatorio.")
            
        # Verificar si el correo ya está registrado en el sistema
        if User.objects.filter(email=email).exists():
            raise ValidationError(" Este correo electrónico ya se encuentra registrado en el sistema.")
            
        return email

class EditarUsuarioForm(forms.ModelForm):
    first_name = forms.CharField(label="Nombre", widget=forms.TextInput(attrs={'class': 'form-control'}))
    last_name = forms.CharField(label="Apellido", widget=forms.TextInput(attrs={'class': 'form-control'}))
    email = forms.EmailField(label="Correo", widget=forms.EmailInput(attrs={'class': 'form-control'}))
    area = forms.ModelChoiceField(queryset=Area.objects.all(), label="Coordinación", widget=forms.Select(attrs={'class': 'form-select'}))
    cargo = forms.ChoiceField(
        choices=[
            ('Funcionario', 'Funcionario'), 
            ('Soporte', 'Soporte Técnico'), 
            ('Supervisor', 'Supervisor de Soporte'),
            ('Administrador', 'Administrador del Sistema')
        ],
        label="Cargo", widget=forms.Select(attrs={'class': 'form-select'})
    )

    class Meta:
        model = User
        fields = ['username', 'first_name', 'last_name', 'email']
        widgets = {
            'username': forms.TextInput(attrs={'class': 'form-control'}),
        }

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.user_actual = kwargs.pop('user_actual', None)
    

    def clean_email(self):
        email = self.cleaned_data.get('email')
        if not email:
            raise ValidationError("El correo electrónico es obligatorio.")

        # Buscamos duplicados omitiendo al usuario que se está modificando en este momento
        query = User.objects.filter(email=email)
        if self.user_actual:
            query = query.exclude(pk=self.user_actual.pk)

        if query.exists():
            raise ValidationError(" Este correo electrónico ya está siendo usado por otro usuario.")

        return email


class TicketFormUsuario(forms.ModelForm):
    class Meta:
        model = Ticket
        fields = ['equipo', 'descripcion_incidente', 'usuario', 'area', 'prioridad']
        widgets = {
            'equipo': forms.Select(attrs={'class': 'form-select'}),
            'descripcion_incidente': forms.Textarea(attrs={
                'rows': 4, 
                'class': 'form-control', 
                'placeholder': 'Describa detalladamente la falla...',
            }),
            'usuario': forms.HiddenInput(),
            'area': forms.HiddenInput(),
            'prioridad': forms.HiddenInput(), # Necesario para recibir el valor oculto
        }
    
    # El __init__ se mantiene igual para filtrar los equipos por área
    def __init__(self, *args, **kwargs):
        usuario = kwargs.pop('usuario', None)
        super().__init__(*args, **kwargs)
        if usuario:
            perfil = getattr(usuario, 'perfilusuario', None)
            if perfil and perfil.area:
                self.fields['equipo'].queryset = Equipo.objects.filter(area=perfil.area).order_by('marca')
            else:
                self.fields['equipo'].queryset = Equipo.objects.none()

class TicketFormSoporteCrear(forms.ModelForm):
    usuario = forms.ModelChoiceField(
        queryset=User.objects.filter(is_active=True).order_by('first_name'),
        label="Funcionario Afectado",
        widget=forms.Select(attrs={'class': 'form-select', 'id': 'id_usuario'})
    )
    area = forms.ModelChoiceField(
        queryset=Area.objects.all(),
        label="Coordinación",
        widget=forms.HiddenInput(attrs={'id': 'id_area'}),
    )
    equipo = forms.ModelChoiceField(
        queryset=Equipo.objects.all(),
        label="¿Qué equipo presenta la falla?",
        widget=forms.Select(attrs={'class': 'form-select', 'id': 'id_equipo'}) # ID correcto
    )
    class Meta:
        model = Ticket
        fields = ['descripcion_incidente', 'prioridad']
        widgets = {
            'descripcion_incidente': forms.Textarea(attrs={
                'rows': 4, 
                'class': 'form-control', 
                'placeholder': 'Describa la falla reportada...'
            }),
            'prioridad': forms.HiddenInput(),
        }

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.fields['prioridad'].initial = self.initial.get('prioridad', '4_Sin_Clasificar')
        self.fields['usuario'].queryset = User.objects.filter(is_active=True).order_by('first_name')
        self.fields['usuario'].label_from_instance = lambda u: (
            u.get_full_name().strip() or u.username
        ) + f" ({u.username})"

    def save(self, commit=True):
        ticket = super().save(commit=False)
        ticket.usuario = self.cleaned_data['usuario']
        ticket.area = self.cleaned_data['area']
        ticket.equipo = self.cleaned_data['equipo']
        if commit:
            ticket.save()
        return ticket

class TicketFormSoporte(forms.ModelForm):
    class Meta:
        model = Ticket
        fields = ['estado', 'asignado_a', 'comentario_tecnico'] 
        widgets = {
            'asignado_a': forms.Select(attrs={'class': 'form-select'}),
            'comentario_tecnico': forms.Textarea(attrs={
                'rows': 4, \
                'class': 'form-control', 
                'placeholder': 'Describa la solución técnica aplicada...'
            })
        }
        
    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.fields['comentario_tecnico'].required = False 
        self.fields['asignado_a'].required = False
        
        self.fields['asignado_a'].queryset = User.objects.filter(
            perfilusuario__cargo='Soporte'
        ).order_by('first_name')

class EquipoForm(forms.ModelForm):
    class Meta:
        model = Equipo
        fields = '__all__'
        widgets = {
            'numero_bien': forms.TextInput(attrs={'class': 'form-control'}),
            'marca': forms.TextInput(attrs={'class': 'form-control'}),
            'tipo_equipo': forms.Select(attrs={'class': 'form-select'}),
        }

class AreaForm(forms.ModelForm):
    class Meta:
        model = Area
        fields = ['nombre_area']
        widgets = {
            'nombre_area': forms.TextInput(attrs={
                'class': 'form-control',
                'placeholder': 'Ej. Coordinación de Recaudación'
            }),
        }
    def clean_nombre_area(self):
       	nombre = self.cleaned_data.get('nombre_area')
        
        # .strip() elimina espacios vacíos accidentales al inicio o final
        nombre_limpio = nombre.strip() if nombre else ""

        # Buscamos si ya existe un área con ese nombre (ignorando mayúsculas/minúsculas)
        existe = Area.objects.filter(nombre_area__iexact=nombre_limpio)

        # Si estamos editando un área existente, excluimos el registro actual de la búsqueda
        if self.instance and self.instance.pk:
            existe = existe.exclude(pk=self.instance.pk)

        if existe.exists():
            raise forms.ValidationError(f"❌ El área o coordinación '{nombre_limpio}' ya se encuentra registrada.")

        return nombre_limpio