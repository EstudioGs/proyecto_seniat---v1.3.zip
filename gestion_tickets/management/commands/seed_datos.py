from datetime import timedelta

from django.contrib.auth.models import User
from django.core.management.base import BaseCommand
from django.utils import timezone

from gestion_tickets.models import Area, Equipo, PerfilUsuario, Ticket

PASSWORD = "password"


class Command(BaseCommand):
    help = "Carga datos de ejemplo: areas, usuarios, equipos y tickets historicos."

    def handle(self, *args, **options):
        self.stdout.write("Poblando base de datos...")

        areas_data = [
            "Recaudación",
            "Sujetos pasivos especiales",
            "Sumario",
            "Administración",
            "Fiscalización",
            "Atención al contribuyente",
            "Coordinación de Informática",
        ]
        areas = {}
        for nombre in areas_data:
            area, _ = Area.objects.get_or_create(nombre_area=nombre)
            areas[nombre] = area

        area_admin = areas["Administración"]

        usuarios_cfg = [
            {
                "username": "admin",
                "first_name": "Administrador",
                "last_name": "Sistema",
                "email": "admin@seniat.gob.ve",
                "cargo": "Administrador",
                "area": areas["Coordinación de Informática"],
                "is_superuser": True,
                "is_staff": True,
            },
            {
                "username": "supervisor.martinez",
                "first_name": "María",
                "last_name": "Martínez",
                "email": "m.martinez@seniat.gob.ve",
                "cargo": "Supervisor",
                "area": area_admin,
                "is_staff": True,
            },
            {
                "username": "soporte.garcia",
                "first_name": "Carlos",
                "last_name": "García",
                "email": "c.garcia@seniat.gob.ve",
                "cargo": "Soporte",
                "area": area_admin,
            },
            {
                "username": "soporte.lopez",
                "first_name": "Ana",
                "last_name": "López",
                "email": "a.lopez@seniat.gob.ve",
                "cargo": "Soporte",
                "area": area_admin,
            },
            {
                "username": "funcionario.perez",
                "first_name": "José",
                "last_name": "Pérez",
                "email": "j.perez@seniat.gob.ve",
                "cargo": "Funcionario",
                "area": areas["Recaudación"],
            },
            {
                "username": "funcionario.rodriguez",
                "first_name": "Laura",
                "last_name": "Rodríguez",
                "email": "l.rodriguez@seniat.gob.ve",
                "cargo": "Funcionario",
                "area": areas["Fiscalización"],
            },
            {
                "username": "funcionario.gonzalez",
                "first_name": "Pedro",
                "last_name": "González",
                "email": "p.gonzalez@seniat.gob.ve",
                "cargo": "Funcionario",
                "area": areas["Atención al contribuyente"],
            },
            {
                "username": "funcionario.ramos",
                "first_name": "Carmen",
                "last_name": "Ramos",
                "email": "c.ramos@seniat.gob.ve",
                "cargo": "Funcionario",
                "area": areas["Sumario"],
            },
        ]

        users = {}
        for cfg in usuarios_cfg:
            user, created = User.objects.get_or_create(
                username=cfg["username"],
                defaults={
                    "first_name": cfg["first_name"],
                    "last_name": cfg["last_name"],
                    "email": cfg["email"],
                    "is_staff": cfg.get("is_staff", False),
                    "is_superuser": cfg.get("is_superuser", False),
                },
            )
            if not created:
                user.first_name = cfg["first_name"]
                user.last_name = cfg["last_name"]
                user.email = cfg["email"]
                user.is_staff = cfg.get("is_staff", False)
                user.is_superuser = cfg.get("is_superuser", False)

            user.set_password(PASSWORD)
            user.save()

            perfil, _ = PerfilUsuario.objects.get_or_create(usuario=user)
            perfil.cargo = cfg["cargo"]
            perfil.area = cfg["area"]
            perfil.debe_cambiar_clave = False
            perfil.save()

            users[cfg["username"]] = user

        equipos_cfg = [
            ("BIEN-001", "HP", "ProBook 450", "Windows 11", "Laptop", areas["Recaudación"]),
            ("BIEN-002", "Dell", "OptiPlex 7090", "Windows 10", "Computadora", areas["Recaudación"]),
            ("BIEN-003", "Samsung", "S24F350", None, "Monitor", areas["Recaudación"]),
            ("BIEN-004", "HP", "LaserJet Pro M404", None, "Impresora", areas["Recaudación"]),
            ("BIEN-005", "Lenovo", "ThinkCentre M720", "Windows 11", "Computadora", areas["Fiscalización"]),
            ("BIEN-006", "Acer", "Aspire 5", "Windows 11", "Laptop", areas["Fiscalización"]),
            ("BIEN-007", "Epson", "L3250", None, "Impresora", areas["Fiscalización"]),
            ("BIEN-008", "Dell", "P2422H", None, "Monitor", areas["Atención al contribuyente"]),
            ("BIEN-009", "HP", "EliteDesk 800", "Windows 10", "Computadora", areas["Atención al contribuyente"]),
            ("BIEN-010", "Canon", "G6010", None, "Impresora", areas["Atención al contribuyente"]),
            ("BIEN-011", "Lenovo", "IdeaPad 3", "Windows 11", "Laptop", areas["Sumario"]),
            ("BIEN-012", "TP-Link", "Archer AX50", None, "Otros", areas["Coordinación de Informática"]),
            ("BIEN-013", "Cisco", "SG350-28", None, "Otros", areas["Coordinación de Informática"]),
            ("BIEN-014", "Dell", "Latitude 5520", "Windows 11", "Laptop", areas["Administración"]),
            ("BIEN-015", "Brother", "HL-L2350DW", None, "Impresora", areas["Sujetos pasivos especiales"]),
        ]

        equipos = {}
        for numero, marca, modelo, so, tipo, area in equipos_cfg:
            equipo, _ = Equipo.objects.update_or_create(
                numero_bien=numero,
                defaults={
                    "marca": marca,
                    "modelo": modelo,
                    "sistema_operativo": so,
                    "tipo_equipo": tipo,
                    "area": area,
                },
            )
            equipos[numero] = equipo

        now = timezone.now()
        soporte1 = users["soporte.garcia"]
        soporte2 = users["soporte.lopez"]

        tickets_cfg = [
            {
                "usuario": users["funcionario.perez"],
                "area": areas["Recaudación"],
                "equipo": equipos["BIEN-002"],
                "descripcion": "La computadora no enciende. Se escucha un pitido al presionar el botón de encendido.",
                "estado": "Cerrado",
                "prioridad": "1_Alta",
                "asignado_a": soporte1,
                "comentario": "Se reemplazó la fuente de poder dañada. Equipo operativo.",
                "dias_atras": 45,
                "dias_cierre": 43,
            },
            {
                "usuario": users["funcionario.perez"],
                "area": areas["Recaudación"],
                "equipo": equipos["BIEN-004"],
                "descripcion": "Impresora atascada con frecuencia al imprimir declaraciones.",
                "estado": "Cerrado",
                "prioridad": "2_Media",
                "asignado_a": soporte2,
                "comentario": "Limpieza de rodillos y actualización de drivers.",
                "dias_atras": 30,
                "dias_cierre": 28,
            },
            {
                "usuario": users["funcionario.rodriguez"],
                "area": areas["Fiscalización"],
                "equipo": equipos["BIEN-005"],
                "descripcion": "Pantalla azul intermitente al abrir el sistema de fiscalización.",
                "estado": "En Progreso",
                "prioridad": "1_Alta",
                "asignado_a": soporte1,
                "comentario": "Diagnóstico en curso. Posible falla de memoria RAM.",
                "dias_atras": 5,
            },
            {
                "usuario": users["funcionario.rodriguez"],
                "area": areas["Fiscalización"],
                "equipo": equipos["BIEN-006"],
                "descripcion": "Laptop muy lenta, tarda más de 10 minutos en iniciar sesión.",
                "estado": "Abierto",
                "prioridad": "3_Baja",
                "asignado_a": None,
                "comentario": None,
                "dias_atras": 2,
            },
            {
                "usuario": users["funcionario.gonzalez"],
                "area": areas["Atención al contribuyente"],
                "equipo": equipos["BIEN-009"],
                "descripcion": "No hay conexión a la red interna. Icono de red con signo de exclamación.",
                "estado": "Cerrado",
                "prioridad": "1_Alta",
                "asignado_a": soporte2,
                "comentario": "Cable de red suelto en el patch panel. Reconectado y probado.",
                "dias_atras": 20,
                "dias_cierre": 20,
            },
            {
                "usuario": users["funcionario.gonzalez"],
                "area": areas["Atención al contribuyente"],
                "equipo": equipos["BIEN-010"],
                "descripcion": "Impresora muestra error de tinta aunque los cartuchos están llenos.",
                "estado": "En Progreso",
                "prioridad": "2_Media",
                "asignado_a": soporte1,
                "comentario": "Reset de contador de chip en proceso.",
                "dias_atras": 3,
            },
            {
                "usuario": users["funcionario.ramos"],
                "area": areas["Sumario"],
                "equipo": equipos["BIEN-011"],
                "descripcion": "Tecla Enter del teclado no responde correctamente.",
                "estado": "Cerrado",
                "prioridad": "3_Baja",
                "asignado_a": soporte2,
                "comentario": "Teclado reemplazado por repuesto en inventario.",
                "dias_atras": 15,
                "dias_cierre": 14,
            },
            {
                "usuario": users["funcionario.ramos"],
                "area": areas["Sumario"],
                "equipo": equipos["BIEN-011"],
                "descripcion": "Solicitud de instalación de antivirus corporativo.",
                "estado": "Abierto",
                "prioridad": "4_Sin_Clasificar",
                "asignado_a": None,
                "comentario": None,
                "dias_atras": 1,
            },
            {
                "usuario": users["funcionario.perez"],
                "area": areas["Recaudación"],
                "equipo": equipos["BIEN-003"],
                "descripcion": "Monitor parpadea y pierde señal cada cierto tiempo.",
                "estado": "En Progreso",
                "prioridad": "2_Media",
                "asignado_a": soporte2,
                "comentario": "Se solicitó cable HDMI de repuesto.",
                "dias_atras": 7,
            },
            {
                "usuario": users["funcionario.rodriguez"],
                "area": areas["Fiscalización"],
                "equipo": equipos["BIEN-007"],
                "descripcion": "Impresora fiscal no reconoce el papel térmico.",
                "estado": "Abierto",
                "prioridad": "1_Alta",
                "asignado_a": soporte1,
                "comentario": None,
                "dias_atras": 0,
            },
            {
                "usuario": users["funcionario.gonzalez"],
                "area": areas["Atención al contribuyente"],
                "equipo": equipos["BIEN-008"],
                "descripcion": "Monitor con pixeles muertos en zona central.",
                "estado": "Cerrado",
                "prioridad": "3_Baja",
                "asignado_a": soporte1,
                "comentario": "Monitor cambiado bajo garantía del proveedor.",
                "dias_atras": 60,
                "dias_cierre": 55,
            },
            {
                "usuario": users["funcionario.perez"],
                "area": areas["Recaudación"],
                "equipo": equipos["BIEN-001"],
                "descripcion": "No carga la batería de la laptop, solo funciona conectada.",
                "estado": "Cerrado",
                "prioridad": "2_Media",
                "asignado_a": soporte2,
                "comentario": "Batería reemplazada. Autonomía verificada: 4 horas.",
                "dias_atras": 90,
                "dias_cierre": 88,
            },
        ]

        Ticket.objects.all().delete()

        for cfg in tickets_cfg:
            fecha_creacion = now - timedelta(days=cfg["dias_atras"])
            fecha_cierre = None
            if cfg.get("dias_cierre") is not None:
                fecha_cierre = now - timedelta(days=cfg["dias_cierre"])

            ticket = Ticket.objects.create(
                usuario=cfg["usuario"],
                area=cfg["area"],
                equipo=cfg["equipo"],
                descripcion_incidente=cfg["descripcion"],
                estado=cfg["estado"],
                prioridad=cfg["prioridad"],
                asignado_a=cfg.get("asignado_a"),
                comentario_tecnico=cfg.get("comentario"),
                fecha_cierre=fecha_cierre,
            )
            Ticket.objects.filter(pk=ticket.pk).update(
                fecha_creacion=fecha_creacion,
                fecha_actualizacion=fecha_cierre or fecha_creacion + timedelta(days=1),
            )

        self.stdout.write(self.style.SUCCESS("Datos cargados correctamente."))
        self.stdout.write(f"  Areas: {Area.objects.count()}")
        self.stdout.write(f"  Usuarios: {User.objects.count()}")
        self.stdout.write(f"  Equipos: {Equipo.objects.count()}")
        self.stdout.write(f"  Tickets: {Ticket.objects.count()}")
        self.stdout.write("")
        self.stdout.write("Contraseña de TODOS los usuarios: password")
        self.stdout.write("")
        self.stdout.write("Usuarios disponibles:")
        for cfg in usuarios_cfg:
            self.stdout.write(f"  - {cfg['username']} ({cfg['cargo']})")
