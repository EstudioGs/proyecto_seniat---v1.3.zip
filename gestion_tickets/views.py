from django.shortcuts import render, redirect, get_object_or_404
from django.contrib.auth.decorators import login_required
from django.utils import timezone
from datetime import timedelta
from django.db.models import Count, Q
from django.db.models.functions import TruncDate
from django.http import JsonResponse, HttpResponse
from django.contrib.auth.models import User
from django.contrib import messages
from django.contrib.auth.forms import SetPasswordForm
from django.core.exceptions import PermissionDenied
import io, json, os
import locale
from openpyxl import Workbook
from reportlab.pdfgen import canvas
from reportlab.lib.pagesizes import letter
from reportlab.lib import colors
from reportlab.lib.units import inch
from datetime import datetime, timedelta
from django.contrib.auth.forms import PasswordChangeForm
from django.contrib.auth import update_session_auth_hash
from django.core.paginator import Paginator, EmptyPage, PageNotAnInteger

# 🔑 ADICIÓN: Importaciones requeridas para la vista basada en clases de contraseña
from django.urls import reverse_lazy
from django.contrib.auth.views import PasswordChangeView

from .models import Ticket, Equipo, Area, PerfilUsuario
from .forms import (
    RegistroUsuarioForm, TicketFormUsuario, TicketFormSoporte, 
    EquipoForm, TicketFormSoporteCrear, AreaForm # 👈 ADICIÓN: Incluido AreaForm aquí
)

def obtener_cargo_seguro(user):
    if hasattr(user, 'perfilusuario'): return user.perfilusuario.cargo
    return 'Administrador' if user.is_superuser else 'Funcionario'

# --- AJAX ---
@login_required
def obtener_area_usuario(request):
    try:
        u = User.objects.get(pk=request.GET.get('user_id'))
        perfil = getattr(u, 'perfilusuario', None)
        area = perfil.area if perfil and perfil.area else None
        return JsonResponse({
            'area_id': area.id if area else None,
            'area_nombre': area.nombre_area if area else '',
        })
    except Exception:
        return JsonResponse({'area_id': None, 'area_nombre': ''})

@login_required
def obtener_equipos_area(request):
    area_id = request.GET.get('area_id')
    # Filtramos estrictamente por el área recibida
    equipos = Equipo.objects.filter(area_id=area_id).values('id', 'marca', 'numero_bien')
    
    # Convertimos a lista para JSON
    lista_equipos = list(equipos)
    return JsonResponse({'equipos': lista_equipos})

# --- GESTIÓN DE USUARIOS ---
@login_required
def listar_usuarios(request):

    if obtener_cargo_seguro(request.user) not in ['Administrador']:
        messages.error(request, "❌ Acceso denegado: Módulo exclusivo para Jefatura.")
        return redirect('inicio')
    
    usuarios = User.objects.select_related('perfilusuario').all().order_by('username')
    
    if not request.user.is_superuser:
        usuarios = usuarios.filter(is_superuser=False)
    
    rol_sel = request.GET.get('rol', '')
    area_sel = request.GET.get('area', '')

    if rol_sel:
        usuarios = usuarios.filter(perfilusuario__cargo=rol_sel)
    
    # 🌟 MODIFICACIÓN SEGURA: Validamos que el parámetro sea numérico antes de filtrar
    if area_sel and area_sel.isdigit():
        usuarios = usuarios.filter(perfilusuario__area_id=area_sel)

    # 📊 PAGINACIÓN: Configurada a 5 elementos por página
    paginator = Paginator(usuarios, 5)
    page_number = request.GET.get('page')
    try:
        usuarios_paginados = paginator.get_page(page_number)
    except PageNotAnInteger:
        usuarios_paginados = paginator.page(1)
    except EmptyPage:
        usuarios_paginados = paginator.page(paginator.num_pages)

    areas = Area.objects.all()
    cargos = ['Administrador', 'Supervisor', 'Soporte', 'Funcionario']

    return render(request, 'usuarios/lista_usuarios.html', {
        'usuarios': usuarios_paginados,
        'page_obj':usuarios_paginados ,  # 👈 Enviando objeto paginado
        'areas': areas,
        'cargos': cargos,
        'rol_sel': rol_sel,
        'area_sel': area_sel
    })

@login_required
def crear_usuario(request):

    if obtener_cargo_seguro(request.user) not in ['Administrador']:
        messages.error(request, "❌ Acceso denegado: No tienes permisos")
        return redirect('inicio')

    if request.method == 'POST':
        form = RegistroUsuarioForm(request.POST)
        if form.is_valid(): 
            usuario_nuevo = form.save()
            perfil, _ = PerfilUsuario.objects.get_or_create(usuario=usuario_nuevo)
            perfil.cargo = form.cleaned_data.get('cargo', 'Funcionario')
            perfil.area = form.cleaned_data.get('area')
            perfil.debe_cambiar_clave = True
            perfil.save()

            if perfil.cargo in ['Soporte', 'Supervisor']:
                area_admin = Area.objects.filter(nombre_area__icontains='Administraci').first()
                if area_admin:
                    perfil.area = area_admin
                    perfil.save(update_fields=['area'])

            messages.success(request, "✅ Usuario creado.")
            return redirect('listar_usuarios')
    else: 
        form = RegistroUsuarioForm()
    return render(request, 'usuarios/crear_usuario.html', {'form': form})

@login_required
def editar_usuario(request, user_id):

    if obtener_cargo_seguro(request.user) not in ['Administrador']:
        messages.error(request, "❌ Acceso denegado: Módulo exclusivo para Jefatura.")
        return redirect('inicio')

    u = get_object_or_404(User, pk=user_id)
    cargo_actual = obtener_cargo_seguro(request.user)

    if request.method == 'POST':
        cargo_nuevo = request.POST.get('cargo')
        u.first_name, u.last_name, u.email = request.POST.get('first_name'), request.POST.get('last_name'), request.POST.get('email')
        u.save()
        p, _ = PerfilUsuario.objects.get_or_create(usuario=u)
        p.cargo = cargo_nuevo
        
   
        if cargo_nuevo in ['Soporte', 'Supervisor']:
            area_admin = Area.objects.filter(nombre_area__icontains='Administraci').first()
            if area_admin:
                p.area_id = area_admin.id
            else:
                p.area_id = request.POST.get('area')
        else:
            p.area_id = request.POST.get('area')
            
        p.save()
        messages.success(request, "✅ Perfil de usuario actualizado.")
        return redirect('listar_usuarios')
        
    return render(request, 'usuarios/editar_usuario.html', {
        'usuario': u, 
        'coordinaciones': Area.objects.all(),
        'cargo_actual': cargo_actual
    })

@login_required
def eliminar_usuario(request, user_id):
  
    if obtener_cargo_seguro(request.user) not in ['Administrador']:
        messages.error(request, "❌ Acceso denegado: Módulo exclusivo para Jefatura.")
        return redirect('inicio')

    u = get_object_or_404(User, pk=user_id)
    
    if request.user == u: 
        return redirect('listar_usuarios')  
  
    if hasattr(u, 'perfilusuario') and u.perfilusuario.cargo == 'Administrador' and not request.user.is_superuser:
        messages.error(request, "⛔ Acceso denegado: No tienes nivel suficiente para eliminar a un Administrador.")
        return redirect('listar_usuarios')

    if request.method == 'POST': 
        u.delete()
        messages.success(request, "🗑️ Usuario eliminado correctamente.")
        return redirect('listar_usuarios')
        
    return render(request, 'usuarios/eliminar_usuario.html', {'usuario': u})

@login_required
def cambiar_password_administrador(request, user_id):
 
    if obtener_cargo_seguro(request.user) not in ['Administrador']:
        messages.error(request, "❌ Acceso denegado: Módulo exclusivo para Jefatura.")
        return redirect('inicio')

    u = get_object_or_404(User, pk=user_id)

    if request.method == 'POST':
        form = SetPasswordForm(u, request.POST)
        if form.is_valid(): 
            form.save()
            perfil, _ = PerfilUsuario.objects.get_or_create(usuario=u)
            perfil.debe_cambiar_clave = True
            perfil.save(update_fields=['debe_cambiar_clave'])
            messages.success(request, "🔑 Contraseña del usuario actualizada exitosamente.")
            return redirect('listar_usuarios')
    else: 
        form = SetPasswordForm(u)
    return render(request, 'usuarios/cambiar_password_admin.html', {'form': form, 'usuario_objetivo': u})

@login_required
def cambiar_mi_password(request):
    if request.method == 'POST':
        form = PasswordChangeForm(request.user, request.POST)
        if form.is_valid():
            user = form.save()
            update_session_auth_hash(request, user) 
            messages.success(request, '✅ ¡Tu contraseña ha sido actualizada con éxito!')
            return redirect('mi_perfil')
        else:
            messages.error(request, '❌ Por favor corrige los errores indicados en el formulario.')
    else:
        form = PasswordChangeForm(request.user)
    
    return render(request, 'usuarios/cambiar_mi_password.html', {'form': form})

@login_required
def mi_perfil(request):
    u = request.user
    if request.method == 'POST':
        u.first_name = request.POST.get('first_name', u.first_name)
        u.last_name = request.POST.get('last_name', u.last_name)
        u.email = request.POST.get('email', u.email)
        u.save()
        messages.success(request, "✅ ¡Tus datos personales han sido actualizados!")
        return redirect('mi_perfil')
    return render(request, 'usuarios/mi_perfil.html')

# ==========================================
# ---  GESTIÓN DE ÁREAS / COORDINACIONES ---
# ==========================================

@login_required
def lista_areas(request):
    if obtener_cargo_seguro(request.user) not in ['Administrador', 'Supervisor']:
        messages.error(request, "❌ Acceso denegado: Módulo restringido.")
        return redirect('inicio')
        
    areas = Area.objects.all().order_by('nombre_area')

    # 📊 PAGINACIÓN: Configurada a 5 elementos por página
    paginator = Paginator(areas, 5)
    page_number = request.GET.get('page')
    try:
        areas_paginadas = paginator.get_page(page_number)
    except PageNotAnInteger:
        areas_paginadas = paginator.page(1)
    except EmptyPage:
        areas_paginadas = paginator.page(paginator.num_pages)

    return render(request, 'areas/lista_areas.html', {'areas': areas_paginadas ,'page_obj': areas_paginadas})


@login_required
def crear_area(request):
    if obtener_cargo_seguro(request.user) not in ['Administrador', 'Supervisor']:
        messages.error(request, "❌ Acceso denegado.")
        return redirect('inicio')

    if request.method == 'POST':
        form = AreaForm(request.POST)
        if form.is_valid():
            form.save()
            messages.success(request, "✅ Área/Coordinación registrada exitosamente.")
            return redirect('lista_areas')
    else:
        form = AreaForm()
        
    return render(request, 'areas/crear_area.html', {'form': form, 'editando': False})


@login_required
def editar_area(request, pk):
    if obtener_cargo_seguro(request.user) not in ['Administrador', 'Supervisor']:
        messages.error(request, "❌ Acceso denegado.")
        return redirect('inicio')

    area = get_object_or_404(Area, pk=pk)
    
    if request.method == 'POST':
        form = AreaForm(request.POST, instance=area)
        if form.is_valid():
            form.save()
            messages.success(request, "✅ Área actualizada correctamente.")
            return redirect('lista_areas')
    else:
        form = AreaForm(instance=area)
        
    return render(request, 'areas/crear_area.html', {'form': form, 'editando': True, 'area': area})


@login_required
def eliminar_area(request, pk):
    if obtener_cargo_seguro(request.user) not in ['Administrador']:
        messages.error(request, "❌ Acceso denegado: Solo la Jefatura/Administrador puede eliminar áreas.")
        return redirect('lista_areas')

    area = get_object_or_404(Area, pk=pk)
    
    if area.equipo_set.exists() or area.perfilusuario_set.exists():
        messages.error(request, f"⛔ No se puede eliminar '{area.nombre_area}' porque tiene usuarios o equipos asociados.")
        return redirect('lista_areas')

    if request.method == 'POST':
        area.delete()
        messages.success(request, "🗑️ Área Comiciliada eliminada correctamente.")
        return redirect('lista_areas')
        
    # 🎯 CORREGIDO: Apuntando al archivo exacto con extensión .html
    return render(request, 'areas/eliminar_area.html', {'area': area})


# ==========================================
# ---  VISTAS DE SEGURIDAD (CONTRASENAS) ---
# ==========================================

class CambiarClaveObligatorioView(PasswordChangeView):
    template_name = 'usuarios/cambiar_clave_obligatorio.html'
    success_url = reverse_lazy('inicio')

    def form_valid(self, form):
        response = super().form_valid(form)
        perfil = getattr(self.request.user, 'perfilusuario', None)
        if perfil:
            perfil.debe_cambiar_clave = False
            perfil.save(update_fields=['debe_cambiar_clave'])
        messages.success(
            self.request,
            "🔒 Contraseña actualizada. Ya puede usar el sistema con normalidad.",
        )
        return response

# --- GESTIÓN DE TICKETS ---
@login_required
def lista_tickets(request):
    cargo = obtener_cargo_seguro(request.user)
    filtro_actual = request.GET.get('filtro', 'mis_tickets') 
    
    query = request.GET.get('q', '').strip()

    # 🌟 MODIFICACIÓN COMPATIBLE: Si el rol es Administrador o es superuser, saltamos restricciones y traemos todo (.all())
    if cargo == 'Administrador' or request.user.is_superuser:
        tickets = Ticket.objects.all()
    elif cargo == 'Soporte':
        if filtro_actual == 'sin_asignar':
            tickets = Ticket.objects.filter(asignado_a__isnull=True).exclude(estado='Cerrado')
        elif filtro_actual == 'todos':
            tickets = Ticket.objects.all()
        else:
            tickets = Ticket.objects.filter(asignado_a=request.user).exclude(estado='Cerrado')
    elif cargo == 'Supervisor':
        tickets = Ticket.objects.all()
    else:
        tickets = Ticket.objects.filter(usuario=request.user)

    if query:
        tickets = tickets.filter(
            Q(id__icontains=query) | 
            Q(usuario__first_name__icontains=query) | 
            Q(usuario__last_name__icontains=query) |
            Q(equipo__numero_bien__icontains=query)
        )

    area_id = request.GET.get('area')
    prio_id = request.GET.get('prioridad')
    est_id = request.GET.get('estado')
    fecha_desde = request.GET.get('desde')
    fecha_hasta = request.GET.get('hasta')

    if area_id and area_id.isdigit(): tickets = tickets.filter(area_id=area_id)
    if prio_id: tickets = tickets.filter(prioridad=prio_id) 
    if est_id: tickets = tickets.filter(estado=est_id) 

    if fecha_desde and fecha_hasta:
        try:
            inicio = timezone.make_aware(datetime.strptime(fecha_desde, '%Y-%m-%d'))
            fin = timezone.make_aware(datetime.strptime(fecha_hasta, '%Y-%m-%d')).replace(hour=23, minute=59, second=59)
            tickets = tickets.filter(fecha_creacion__range=(inicio, fin))
        except ValueError:
            pass 

    # Ordenamiento final
    tickets_ordenados = tickets.order_by('-fecha_creacion')

    # 📊 PAGINACIÓN: Configurada a 5 elementos por página
    paginator = Paginator(tickets_ordenados, 5)
    page_number = request.GET.get('page')
    try:
        tickets_paginados = paginator.get_page(page_number)
    except PageNotAnInteger:
        tickets_paginados = paginator.page(1)
    except EmptyPage:
        tickets_paginados = paginator.page(paginator.num_pages)

    return render(request, 'lista_tickets.html', {
        'tickets': tickets_paginados,  
        'page_obj':tickets_paginados, 
        'areas': Area.objects.all(), 
        'cargo_usuario': cargo,
        'estados': [{'id': e[0], 'nombre_estado': e[1]} for e in Ticket.ESTADOS],
        'area_sel': area_id, 
        'prio_sel': prio_id, 
        'est_sel': est_id,
        'fecha_desde_val': fecha_desde,
        'fecha_hasta_val': fecha_hasta,
        'filtro_actual': filtro_actual,
        'q': query 
    })

@login_required
def crear_ticket(request):
    cargo = obtener_cargo_seguro(request.user)
    f_class = TicketFormSoporteCrear if (cargo in ['Soporte', 'Administrador', 'Supervisor']) else TicketFormUsuario
    
    if request.method == 'POST':
        form = f_class(request.POST)
        if form.is_valid():
            t = form.save(commit=False)
            if cargo == 'Funcionario':
                t.usuario = request.user
                if hasattr(request.user, 'perfilusuario'): 
                    t.area = request.user.perfilusuario.area
                # Asignación correcta dentro del flujo
                t.prioridad = '3_Baja'
            t.save()
            messages.success(request, "✅ Reporte enviado exitosamente.")
            return redirect('lista_tickets')
        messages.error(request, "❌ No se pudo enviar el reporte. Revise los campos marcados.")
    else:
        initial_data = {}
        if cargo == 'Funcionario':
            initial_data = {
                'usuario': request.user.id,
                'area': request.user.perfilusuario.area.id if hasattr(request.user, 'perfilusuario') else None,
                'prioridad': '3_Baja'
            }
        form = f_class(initial=initial_data)

    return render(request, 'crear_ticket.html', {'form': form, 'cargo': cargo})
@login_required
def atender_ticket(request, ticket_id):
    ticket = get_object_or_404(Ticket, pk=ticket_id)
    cargo = obtener_cargo_seguro(request.user)
    
    es_tecnico = (cargo in ['Soporte', 'Administrador', 'Supervisor'] or request.user.is_superuser)
    if not (ticket.usuario == request.user or es_tecnico): 
        raise PermissionDenied
        
    es_su_ticket = (ticket.asignado_a == request.user)
    ticket_sin_asignar = (ticket.asignado_a is None)
    
    if cargo == 'Soporte' and not (es_su_ticket or ticket_sin_asignar):
        messages.error(request, f"🔒 Acceso denegado: El ticket #{ticket.id} está siendo atendido por {ticket.asignado_a.get_full_name()}.")
        return redirect('lista_tickets')

    solo_lectura = not es_tecnico

    if request.method == 'POST' and es_tecnico:
        accion = request.POST.get('action')
        form = TicketFormSoporte(request.POST, instance=ticket)

        if cargo == 'Soporte':
            form.fields['asignado_a'].queryset = User.objects.filter(id=request.user.id)
            form.fields['asignado_a'].empty_label = None

        if accion == 'clasificar':
            if form.is_valid():
                ticket_guardado = form.save()
                messages.success(request, "💾 El progreso y las últimas actualizaciones del ticket se han guardado correctamente.")
                
                if cargo == 'Soporte' and ticket_guardado.asignado_a != request.user:
                    return redirect('lista_tickets')
                
                return redirect('atender_ticket', ticket_id=ticket.id)
            else:
                messages.error(request, "❌ Error: Revisa los campos ingresados.")

        elif accion == 'cerrar':
            if form.is_valid():
                if not form.cleaned_data.get('comentario_tecnico'):
                    messages.warning(request, "⚠️ Para cerrar, el informe es obligatorio.")
                else:
                    t = form.save(commit=False)
                    t.estado = 'Cerrado' 
                    t.save()
                    messages.success(request, "✅ Ticket cerrado exitosamente.")
                    return redirect('lista_tickets')
            else:
                messages.error(request, "❌ No se pudo guardar. Revisa que no falten campos.")
    else:
        form = TicketFormSoporte(instance=ticket)
        if cargo == 'Soporte':
            form.fields['asignado_a'].queryset = User.objects.filter(id=request.user.id)
            form.fields['asignado_a'].empty_label = None
        
    return render(request, 'atender_ticket.html', {
        'ticket': ticket, 
        'form': form, 
        'solo_lectura': solo_lectura, 
        'cargo': cargo
    })

@login_required
def eliminar_ticket(request, ticket_id):
    t = get_object_or_404(Ticket, pk=ticket_id)
    if request.method == 'POST': t.delete(); messages.success(request, "🗑️ Ticket borrado."); return redirect('lista_tickets')
    return render(request, 'eliminar_ticket.html', {'ticket': t})

@login_required
def inicio(request):
    cargo = obtener_cargo_seguro(request.user)
    
    if cargo == 'Soporte':
        pendientes = Ticket.objects.filter(asignado_a=request.user).exclude(estado='Cerrado').count()
        if pendientes > 0 and request.session.get('notificado_soporte') != pendientes:
            messages.warning(request, f"🔔 ¡Hola {request.user.first_name}! Tienes {pendientes} ticket(s) asignado(s) por resolver.")
            request.session['notificado_soporte'] = pendientes

    elif cargo == 'Funcionario':
        resueltos = Ticket.objects.filter(usuario=request.user, estado='Cerrado').count()
        if resueltos > 0 and request.session.get('notificado_funcionario') != resueltos:
            messages.success(request, f"✅ ¡Notificación! Tienes {resueltos} reporte(s) solucionado(s) y cerrado(s).")
            request.session['notificado_funcionario'] = resueltos

    abiertos_count = Ticket.objects.filter(estado='Abierto').count()
    en_proceso_count = Ticket.objects.filter(estado='En Proceso').count()
    cerrados_count = Ticket.objects.filter(estado='Cerrado').count()
    
    return render(request, 'inicio.html', {
        'tickets_nuevos_count': abiertos_count,
        'abiertos': abiertos_count,
        'proceso': en_proceso_count,
        'cerrados': cerrados_count,
    })

# --- GESTIÓN DE EQUIPOS  ---
@login_required
def listar_equipos(request):
    equipos = Equipo.objects.all().order_by('-id')
    
    q = request.GET.get('q', '').strip()
    tipo_sel = request.GET.get('tipo', '').strip()

    if q == 'None': q = ''
    if tipo_sel == 'None': tipo_sel = ''

    if q:
        if q.isdigit():
            equipos = equipos.filter(
                Q(numero_bien__icontains=q) | 
                Q(marca__icontains=q) |
                Q(modelo__icontains=q)
            )
        else:
            equipos = equipos.filter(
                Q(marca__icontains=q) | 
                Q(modelo__icontains=q)
            )

    if tipo_sel:
        equipos = equipos.filter(tipo_equipo=tipo_sel)

    # 📊 PAGINACIÓN: Configurada a 5 elementos por página
    paginator = Paginator(equipos, 5)
    page_number = request.GET.get('page')
    try:
        equipos_paginados = paginator.get_page(page_number)
    except PageNotAnInteger:
        equipos_paginados = paginator.page(1)
    except EmptyPage:
        equipos_paginados = paginator.page(paginator.num_pages)

    tipos_disponibles = Equipo.objects.exclude(tipo_equipo__isnull=True).exclude(tipo_equipo__exact='').values_list('tipo_equipo', flat=True).distinct()

    return render(request, 'equipos/lista_equipos.html', {
        'equipos': equipos_paginados,  
        'page_obj': equipos_paginados, 
        'q': q,
        'tipo_sel': tipo_sel,
        'tipos': tipos_disponibles
    })

@login_required
def crear_equipo(request):
    if request.method == 'POST':
        form = EquipoForm(request.POST)
        if form.is_valid(): form.save(); messages.success(request, "✅ Equipo registrado."); return redirect('listar_equipos')
    else: form = EquipoForm()
    return render(request, 'equipos/crear_equipo.html', {'form': form})

@login_required
def editar_equipo(request, equipo_id):
    e = get_object_or_404(Equipo, pk=equipo_id)
    if request.method == 'POST':
        form = EquipoForm(request.POST, instance=e)
        if form.is_valid(): form.save(); messages.success(request, "✅ Equipo actualizado."); return redirect('listar_equipos')
    else: form = EquipoForm(instance=e)
    return render(request, 'equipos/crear_equipo.html', {'form': form, 'editando': True, 'equipo': e})

@login_required
def eliminar_equipo(request, equipo_id):
    e = get_object_or_404(Equipo, pk=equipo_id)
    if request.method == 'POST': e.delete(); messages.success(request, "🗑️ Equipo borrado."); return redirect('listar_equipos')
    return render(request, 'equipos/eliminar_equipo.html', {'equipo': e})

# --- HISTORIAL Y EQUIPOS CON FALLA ---
@login_required
def historial_equipo(request, equipo_id):
    equipo = get_object_or_404(Equipo, pk=equipo_id)
    fallas = Ticket.objects.filter(equipo=equipo).order_by('-fecha_creacion')
    return render(request, 'equipos/historial.html', {'equipo': equipo, 'fallas': fallas})

# --- REPORTES Y EXPORTACIÓN ---
@login_required
def dashboard_reportes(request):
    if obtener_cargo_seguro(request.user) not in ['Administrador', 'Supervisor']: 
        raise PermissionDenied

    fecha_desde = request.GET.get('desde')
    fecha_hasta = request.GET.get('hasta')
    rango = request.GET.get('rango', 'mes')
    hoy = timezone.now()
    
    meses_es = {1: 'Enero', 2: 'Febrero', 3: 'Marzo', 4: 'Abril', 5: 'Mayo', 6: 'Junio',
                7: 'Julio', 8: 'Agosto', 9: 'Septiembre', 10: 'Octubre', 11: 'Noviembre', 12: 'Diciembre'}

    if fecha_desde and fecha_hasta:
        try:
            inicio = timezone.make_aware(datetime.strptime(fecha_desde, '%Y-%m-%d'))
            fin = timezone.make_aware(datetime.strptime(fecha_hasta, '%Y-%m-%d')).replace(hour=23, minute=59, second=59)
            periodo_nombre = "Periodo Personalizado"
        except ValueError:
            inicio = hoy.replace(day=1, hour=0, minute=0)
            fin = hoy
            periodo_nombre = f"{meses_es[hoy.month]} {hoy.year}"
    else:
        fin = hoy
        if rango == 'semana':
            inicio = hoy - timedelta(days=7)
            periodo_nombre = f"Semana del {inicio.strftime('%d/%m')} al {hoy.strftime('%d/%m')}"
        elif rango == 'año':
            inicio = hoy.replace(month=1, day=1, hour=0, minute=0)
            periodo_nombre = f"Año Fiscal {hoy.year}"
        else: 
            inicio = hoy.replace(day=1, hour=0, minute=0)
            periodo_nombre = f"{meses_es[hoy.month]} {hoy.year}"

    fa = Area.objects.annotate(
        total=Count('ticket', filter=Q(ticket__fecha_creacion__gte=inicio, ticket__fecha_creacion__lte=fin))
    ).filter(total__gt=0).order_by('-total')[:5]

    equipos_top = Equipo.objects.annotate(
        total=Count('ticket', filter=Q(ticket__fecha_creacion__gte=inicio, ticket__fecha_creacion__lte=fin))
    ).filter(total__gt=0).order_by('-total')[:5]

    tickets_periodo = Ticket.objects.filter(
        fecha_creacion__gte=inicio,
        fecha_creacion__lte=fin,
    )

    total_periodo = tickets_periodo.count()
    abiertos = tickets_periodo.filter(estado='Abierto').count()
    en_progreso = tickets_periodo.filter(estado='En Progreso').count()
    cerrados = tickets_periodo.filter(estado='Cerrado').count()

    estados_orden = ['Abierto', 'En Progreso', 'Cerrado']
    estados_raw = dict(
        tickets_periodo.values('estado').annotate(total=Count('id')).values_list('estado', 'total')
    )
    labels_estados = [e for e in estados_orden if estados_raw.get(e, 0) > 0]
    data_estados = [estados_raw[e] for e in labels_estados]

    prioridad_labels = {
        '1_Alta': 'Alta',
        '2_Media': 'Media',
        '3_Baja': 'Baja',
        '4_Sin_Clasificar': 'Sin Clasificar',
    }
    prioridad_orden = ['1_Alta', '2_Media', '3_Baja', '4_Sin_Clasificar']
    prioridades_raw = dict(
        tickets_periodo.values('prioridad').annotate(total=Count('id')).values_list('prioridad', 'total')
    )
    labels_prioridad = [prioridad_labels[p] for p in prioridad_orden if prioridades_raw.get(p, 0) > 0]
    data_prioridad = [prioridades_raw[p] for p in prioridad_orden if prioridades_raw.get(p, 0) > 0]

    tipos_equipo = Equipo.objects.annotate(
        total=Count('ticket', filter=Q(ticket__fecha_creacion__gte=inicio, ticket__fecha_creacion__lte=fin))
    ).filter(total__gt=0).order_by('-total')

    tecnicos = User.objects.filter(
        perfilusuario__cargo='Soporte',
    ).annotate(
        total=Count(
            'tickets_asignados',
            filter=Q(
                tickets_asignados__fecha_creacion__gte=inicio,
                tickets_asignados__fecha_creacion__lte=fin,
            ),
        )
    ).filter(total__gt=0).order_by('-total')[:5]

    tendencia_qs = (
        tickets_periodo.annotate(dia=TruncDate('fecha_creacion'))
        .values('dia')
        .annotate(total=Count('id'))
        .order_by('dia')
    )
    labels_tendencia = [t['dia'].strftime('%d/%m') for t in tendencia_qs]
    data_tendencia = [t['total'] for t in tendencia_qs]

    hay_datos_areas = fa.exists()
    hay_datos_equipos = equipos_top.exists()
    hay_datos_estados = bool(labels_estados)
    hay_datos_prioridad = bool(labels_prioridad)
    hay_datos_tipos = tipos_equipo.exists()
    hay_datos_tecnicos = tecnicos.exists()
    hay_datos_tendencia = bool(labels_tendencia)

    return render(request, 'soporte/dashboard.html', {
        'fallas_por_area': fa,
        'rango_sel': rango,
        'periodo_nombre': periodo_nombre,
        'fecha_inicio': inicio,
        'hoy': fin,
        'fecha_desde_val': fecha_desde,
        'fecha_hasta_val': fecha_hasta,
        'total_periodo': total_periodo,
        'abiertos': abiertos,
        'en_progreso': en_progreso,
        'cerrados': cerrados,
        'hay_datos_areas': hay_datos_areas,
        'hay_datos_equipos': hay_datos_equipos,
        'hay_datos_estados': hay_datos_estados,
        'hay_datos_prioridad': hay_datos_prioridad,
        'hay_datos_tipos': hay_datos_tipos,
        'hay_datos_tecnicos': hay_datos_tecnicos,
        'hay_datos_tendencia': hay_datos_tendencia,
        'labels_areas': json.dumps([a.nombre_area for a in fa]),
        'data_areas': json.dumps([a.total for a in fa]),
        'labels_equipos': json.dumps([f"{e.marca} ({e.numero_bien})" for e in equipos_top]),
        'data_equipos': json.dumps([e.total for e in equipos_top]),
        'labels_estados': json.dumps(labels_estados),
        'data_estados': json.dumps(data_estados),
        'labels_prioridad': json.dumps(labels_prioridad),
        'data_prioridad': json.dumps(data_prioridad),
        'labels_tipos': json.dumps([t.tipo_equipo for t in tipos_equipo]),
        'data_tipos': json.dumps([t.total for t in tipos_equipo]),
        'labels_tecnicos': json.dumps([
            (u.get_full_name().strip() or u.username) for u in tecnicos
        ]),
        'data_tecnicos': json.dumps([u.total for u in tecnicos]),
        'labels_tendencia': json.dumps(labels_tendencia),
        'data_tendencia': json.dumps(data_tendencia),
    })

@login_required
def exportar_excel_fallas(request):
    if obtener_cargo_seguro(request.user) not in ['Administrador', 'Supervisor']: 
        raise PermissionDenied

    fecha_desde = request.GET.get('desde')
    fecha_hasta = request.GET.get('hasta')
    rango = request.GET.get('rango', 'mes')
    hoy = timezone.now()

    if fecha_desde in ['None', '']: fecha_desde = None
    if fecha_hasta in ['None', '']: fecha_hasta = None

    if fecha_desde and fecha_hasta:
        inicio = timezone.make_aware(datetime.strptime(fecha_desde, '%Y-%m-%d'))
        fin = timezone.make_aware(datetime.strptime(fecha_hasta, '%Y-%m-%d')).replace(hour=23, minute=59, second=59)
    else:
        fin = hoy
        if rango == 'semana':
            inicio = hoy - timedelta(days=7)
        elif rango == 'año':
            inicio = hoy.replace(month=1, day=1, hour=0, minute=0)
        else: 
            inicio = hoy.replace(day=1, hour=0, minute=0)

    tickets = Ticket.objects.filter(
        fecha_creacion__range=(inicio, fin),
        estado='Cerrado'
    ).order_by('-fecha_actualizacion')

    wb = Workbook()
    ws = wb.active
    ws.title = "Casos Resueltos"

    headers = ['ID', 'Fecha Reporte', 'Fecha Cierre', 'Funcionario', 'Coordinación', 'Equipo Afectado', 'N° Bien', 'Diagnóstico / Solución', 'Técnico']
    for col_num, header in enumerate(headers, 1):
        ws.cell(row=1, column=col_num, value=header)

    row_num = 2
    for t in tickets:
        fecha_rep = t.fecha_creacion.strftime("%d/%m/%Y") if t.fecha_creacion else "N/A"
        fecha_cierre = t.fecha_actualizacion.strftime("%d/%m/%Y") if t.fecha_actualizacion else "N/A"
        funcionario = t.usuario.get_full_name() or t.usuario.username
        tecnico = t.asignado_a.get_full_name() if t.asignado_a else "N/A"
        
        ws.cell(row=row_num, column=1, value=t.id)
        ws.cell(row=row_num, column=2, value=fecha_rep)
        ws.cell(row=row_num, column=3, value=fecha_cierre)
        ws.cell(row=row_num, column=4, value=funcionario)
        ws.cell(row=row_num, column=5, value=t.area.nombre_area)
        ws.cell(row=row_num, column=6, value=t.equipo.marca)
        ws.cell(row=row_num, column=7, value=t.equipo.numero_bien)
        ws.cell(row=row_num, column=8, value=t.comentario_tecnico or "Sin informe detallado")
        ws.cell(row=row_num, column=9, value=tecnico)
        
        row_num += 1

    response = HttpResponse(content_type='application/vnd.openxmlformats-officedocument.spreadsheetml.sheet')
    response['Content-Disposition'] = f'attachment; filename=Tickets_Resueltos_{inicio.strftime("%d%m%Y")}.xlsx'
    wb.save(response)
    return response

@login_required
def exportar_pdf_fallas(request):
    if obtener_cargo_seguro(request.user) not in ['Administrador', 'Supervisor']: 
        raise PermissionDenied

    fecha_desde = request.GET.get('desde')
    fecha_hasta = request.GET.get('hasta')
    rango = request.GET.get('rango', 'mes')
    hoy = timezone.now()

    if fecha_desde in ['None', '']: fecha_desde = None
    if fecha_hasta in ['None', '']: fecha_hasta = None

    if fecha_desde and fecha_hasta:
        inicio = timezone.make_aware(datetime.strptime(fecha_desde, '%Y-%m-%d'))
        fin = timezone.make_aware(datetime.strptime(fecha_hasta, '%Y-%m-%d')).replace(hour=23, minute=59, second=59)
        etiqueta_periodo = f"Del {inicio.strftime('%d/%m/%Y')} al {fin.strftime('%d/%m/%Y')}"
    else:
        fin = hoy
        if rango == 'semana':
            inicio = hoy - timedelta(days=7)
            etiqueta_periodo = "Últimos 7 días"
        elif rango == 'año':
            inicio = hoy.replace(month=1, day=1, hour=0, minute=0)
            etiqueta_periodo = f"Año Fiscal {hoy.year}"
        else: 
            inicio = hoy.replace(day=1, hour=0, minute=0)
            etiqueta_periodo = f"Mes de {hoy.strftime('%B %Y')}"

    tickets = Ticket.objects.filter(
        fecha_creacion__range=(inicio, fin),
        estado='Cerrado'
    ).order_by('-fecha_actualizacion')

    response = HttpResponse(content_type='application/pdf')
    response['Content-Disposition'] = f'attachment; filename=Reporte_Fallas_{inicio.strftime("%d%m%Y")}.pdf'

    p = canvas.Canvas(response, pagesize=letter)
    width, height = letter
    
    p.setFont("Helvetica-Bold", 14)
    p.setFillColor(colors.HexColor("#020117"))
    p.drawString(0.5*inch, height - 1*inch, "SENIF - SENIAT")
    
    p.setFont("Helvetica-Bold", 11)
    p.setFillColor(colors.black)
    p.drawString(0.5*inch, height - 1.3*inch, "Reporte de Casos Técnicos Resueltos")
    
    p.setFont("Helvetica", 9)
    p.drawString(0.5*inch, height - 1.55*inch, f"Periodo: {etiqueta_periodo}")
    p.drawString(0.5*inch, height - 1.7*inch, f"Generado por: {request.user.get_full_name() or request.user.username}")

    y = height - 2.1*inch
    p.setFont("Helvetica-Bold", 8)
    p.setFillColor(colors.HexColor("#f4f6f8"))
    p.rect(0.4*inch, y - 5, 7.2*inch, 18, fill=1)
    
    p.setFillColor(colors.black)
    p.drawString(0.5*inch, y, "ID")
    p.drawString(0.9*inch, y, "FECHA CIERRE")
    p.drawString(1.9*inch, y, "COORDINACIÓN")
    p.drawString(3.6*inch, y, "EQUIPO (BIEN NAT.)")
    p.drawString(6.2*inch, y, "TÉCNICO")
    
    y -= 25
    p.setFont("Helvetica", 8)
    
    for t in tickets:
        if y < 1*inch: 
            p.showPage()
            y = height - 1*inch
            p.setFont("Helvetica", 8)

        fecha_cierre = t.fecha_actualizacion.strftime("%d/%m/%Y") if t.fecha_actualizacion else "N/A"
        coordinacion = str(t.area.nombre_area)[:25] + "..." if len(str(t.area.nombre_area)) > 25 else str(t.area.nombre_area)
        equipo_info = f"{t.equipo.marca} ({t.equipo.numero_bien})"
        tecnico = t.asignado_a.first_name if t.asignado_a else "N/A"

        p.drawString(0.5*inch, y, f"#{t.id}")
        p.drawString(0.9*inch, y, fecha_cierre)
        p.drawString(1.9*inch, y, coordinacion)
        p.drawString(3.6*inch, y, str(equipo_info)[:40])
        p.drawString(6.2*inch, y, tecnico)
        
        y -= 20 
    p.save()
    return response