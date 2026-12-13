from django.db import migrations

# Agrega el permiso del módulo «Metas por funcionario» a los roles base existentes
# (Coordinador y Delegado), sin tocar los permisos personalizados.


def actualizar(apps, schema_editor):
    from core.permisos import ROLES_BASE

    Rol = apps.get_model("cuentas", "Rol")
    for datos in ROLES_BASE.values():
        rol = Rol.objects.filter(nombre=datos["nombre"]).first()
        if rol is None:
            continue
        nuevos = [p for p in datos["permisos"] if p.startswith("metas_funcionario.")]
        permisos = list(rol.permisos or [])
        rol.permisos = permisos + [p for p in nuevos if p not in permisos]
        rol.save(update_fields=["permisos"])


class Migration(migrations.Migration):
    dependencies = [("matriz", "0003_metas_funcionario"), ("matriz", "0002_permisos_roles")]
    operations = [migrations.RunPython(actualizar, migrations.RunPython.noop)]
