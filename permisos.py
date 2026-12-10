from functools import wraps

from flask import redirect, session, url_for


def rol_requerido(*roles):
    def decorador(funcion):
        @wraps(funcion)
        def envoltura(*args, **kwargs):
            if session.get("rol") not in roles:
                return redirect(url_for("index"))
            return funcion(*args, **kwargs)
        return envoltura
    return decorador


admin_requerido = rol_requerido("administrador")