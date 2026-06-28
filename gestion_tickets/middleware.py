from django.shortcuts import redirect
from django.urls import resolve

class MiddlewareCambioClaveObligatorio:
    def __init__(self, get_response):
        self.get_response = get_response

    def __call__(self, request):
        if request.user.is_authenticated:
            # 1. SI ES ADMINISTRADOR/SUPERUSUARIO, NO LE EXIGIMOS NADA (Omitir middleware)
            if request.user.is_superuser:
                return self.get_response(request)

            try:
                url_name = resolve(request.path_info).url_name
            except:
                url_name = None

            # Excepciones para usuarios normales: Permitir ir a cambiar clave o cerrar sesión
            if url_name not in ['cambiar_clave_obligatorio', 'logout']:
                perfil = getattr(request.user, 'perfilusuario', None)
                if perfil and perfil.debe_cambiar_clave:
                    return redirect('cambiar_clave_obligatorio')

        response = self.get_response(request)
        return response