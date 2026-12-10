import datetime
import hmac
import os

from dotenv import load_dotenv
from flask import Flask, redirect, render_template, request, session, url_for
from werkzeug.security import check_password_hash, generate_password_hash

from conexion import conectar
from permisos import admin_requerido

load_dotenv()

app = Flask(__name__)
app.secret_key = os.getenv("SECRET_KEY")
app.config["SESSION_COOKIE_SAMESITE"] = "Lax"

if not app.secret_key:
    raise RuntimeError("Falta SECRET_KEY en el archivo .env")

RUTAS_PUBLICAS = {"inicio", "login", "static"}
PREFIJOS_HASH = ("scrypt:", "pbkdf2:")
MESES = [
    "Enero", "Febrero", "Marzo", "Abril", "Mayo", "Junio",
    "Julio", "Agosto", "Septiembre", "Octubre", "Noviembre", "Diciembre",
]


# Base de datos
def consultar(sql, parametros=(), uno=False):
    con = conectar()
    cursor = con.cursor()
    try:
        cursor.execute(sql, parametros)
        return cursor.fetchone() if uno else cursor.fetchall()
    finally:
        cursor.close()
        con.close()


def ejecutar(sql, parametros=()):
    con = conectar()
    cursor = con.cursor()
    try:
        cursor.execute(sql, parametros)
        con.commit()
        return cursor.lastrowid
    finally:
        cursor.close()
        con.close()


def preparar_tabla_usuarios():
    try:
        ejecutar("ALTER TABLE usuarios MODIFY password VARCHAR(255) NOT NULL")
    except Exception as error:
        print("[USUARIOS] No se pudo ampliar la columna password:", error)


# Sesión
def usuario_activo():
    usuario_id = session.get("usuario_id")
    existe = usuario_id and consultar(
        "SELECT 1 FROM usuarios WHERE id = %s", (usuario_id,), uno=True
    )

    if not existe:
        session.clear()

    return bool(existe)


@app.before_request
def exigir_sesion():
    if request.endpoint is None or request.endpoint in RUTAS_PUBLICAS:
        return None
    if not usuario_activo():
        return redirect(url_for("inicio"))
    return None


@app.template_filter("moneda")
def moneda(valor):
    entero = int(round(float(valor or 0)))
    return "$ " + f"{entero:,}".replace(",", ".")


@app.context_processor
def contexto_global():
    if "usuario" not in session:
        return {}

    try:
        filas = consultar("""
            SELECT p.nombre, i.cantidad_stock, i.stock_minimo
            FROM inventario i
            INNER JOIN productos p ON p.id = i.id_producto
            WHERE i.cantidad_stock <= i.stock_minimo
            ORDER BY (i.cantidad_stock - i.stock_minimo) ASC, p.nombre ASC
        """)
        alertas = [
            {"nombre": fila[0], "stock": fila[1], "minimo": fila[2]}
            for fila in filas
        ]
    except Exception as error:
        print("[ALERTA STOCK]", error)
        alertas = []

    return {
        "usuario": session["usuario"],
        "alertas_stock": alertas,
        "rol": session.get("rol"),
    }


def pagina_con_alerta(icono, titulo, texto, destino):
    return render_template(
        "alerta_redireccion.html",
        icono=icono, titulo=titulo, texto=texto, destino=destino,
    )


def clave_valida(guardada, ingresada):
    if guardada.startswith(PREFIJOS_HASH):
        return check_password_hash(guardada, ingresada)
    return hmac.compare_digest(guardada, ingresada)


# Acceso
@app.route("/")
def inicio():
    if usuario_activo():
        return redirect(url_for("index"))
    return render_template("login.html")


@app.route("/login", methods=["GET", "POST"])
def login():
    if request.method == "GET":
        return redirect(url_for("inicio"))

    correo = request.form["correo"].strip()
    password = request.form["password"]

    usuario = consultar(
        "SELECT id, nombre, password, rol FROM usuarios WHERE correo = %s",
        (correo,), uno=True,
    )

    if not usuario or not clave_valida(usuario[2], password):
        return pagina_con_alerta(
            "error", "Error", "Correo o contraseña incorrectos", url_for("inicio")
        )

    if not usuario[2].startswith(PREFIJOS_HASH):
        try:
            ejecutar(
                "UPDATE usuarios SET password = %s WHERE id = %s",
                (generate_password_hash(password), usuario[0]),
            )
        except Exception as error:
            print("[USUARIOS] No se pudo cifrar la clave:", error)

    session["usuario"] = usuario[1]
    session["usuario_id"] = usuario[0]
    session["rol"] = usuario[3]

    return pagina_con_alerta(
        "success", "Inicio de sesión correcto", "Bienvenido a PaperStock",
        url_for("index"),
    )


@app.route("/logout")
def logout():
    session.clear()
    return redirect(url_for("inicio"))


@app.route("/index")
def index():
    return render_template("index.html")


# Clientes
@app.route("/clientes")
@admin_requerido
def clientes():
    lista = consultar("""
        SELECT id, documento, nombre, empresa, telefono, correo
        FROM clientes
        ORDER BY id DESC
    """)
    return render_template(
        "clientes.html", clientes=lista, error=request.args.get("error")
    )


@app.route("/guardar_cliente", methods=["POST"])
@admin_requerido
def guardar_cliente():
    ejecutar("""
        INSERT INTO clientes (documento, nombre, empresa, telefono, correo)
        VALUES (%s, %s, %s, %s, %s)
    """, (
        request.form["documento"],
        request.form["nombre"],
        request.form.get("empresa", ""),
        request.form["telefono"],
        request.form["correo"],
    ))
    return redirect(url_for("clientes"))


@app.route("/editar_cliente/<int:id>")
@admin_requerido
def editar_cliente(id):
    cliente = consultar("""
        SELECT id, documento, nombre, empresa, telefono, correo
        FROM clientes
        WHERE id = %s
    """, (id,), uno=True)

    if not cliente:
        return redirect(url_for("clientes"))

    return render_template("editar_cliente.html", cliente=cliente)


@app.route("/actualizar_cliente", methods=["POST"])
@admin_requerido
def actualizar_cliente():
    ejecutar("""
        UPDATE clientes
        SET documento = %s, nombre = %s, empresa = %s, telefono = %s, correo = %s
        WHERE id = %s
    """, (
        request.form["documento"],
        request.form["nombre"],
        request.form.get("empresa", ""),
        request.form["telefono"],
        request.form["correo"],
        request.form["id"],
    ))
    return redirect(url_for("clientes"))


@app.route("/eliminar_cliente/<int:id>")
@admin_requerido
def eliminar_cliente(id):
    try:
        ejecutar("DELETE FROM clientes WHERE id = %s", (id,))
    except Exception as error:
        print("[ELIMINAR CLIENTE]", error)
        return redirect(url_for("clientes", error="con_ventas"))
    return redirect(url_for("clientes"))


@app.route("/historial_cliente/<int:id>")
@admin_requerido
def historial_cliente(id):
    cliente = consultar("""
        SELECT id, documento, nombre, empresa, telefono, correo
        FROM clientes
        WHERE id = %s
    """, (id,), uno=True)

    if not cliente:
        return redirect(url_for("clientes"))

    historial = consultar("""
        SELECT
            v.numero_factura,
            DATE_FORMAT(v.fecha, '%d/%m/%Y %H:%i'),
            p.nombre,
            v.cantidad,
            v.precio_unitario,
            v.total
        FROM ventas v
        INNER JOIN productos p ON v.id_producto = p.id
        WHERE v.id_cliente = %s
        ORDER BY v.fecha DESC
    """, (id,))

    resumen = consultar("""
        SELECT COUNT(DISTINCT numero_factura), COALESCE(SUM(total), 0)
        FROM ventas
        WHERE id_cliente = %s
    """, (id,), uno=True)

    return render_template(
        "historial_cliente.html",
        cliente=cliente,
        historial=historial,
        cantidad_compras=resumen[0],
        total_gastado=float(resumen[1]),
    )


# Proveedores
CAMPOS_PROVEEDOR = "id, nombre, empresa, nit, telefono, correo, direccion, ciudad"


@app.route("/proveedores")
@admin_requerido
def proveedores():
    lista = consultar(f"""
        SELECT {CAMPOS_PROVEEDOR}
        FROM proveedores
        ORDER BY empresa ASC
    """)
    return render_template("proveedores.html", proveedores=lista)


@app.route("/guardar_proveedor", methods=["POST"])
@admin_requerido
def guardar_proveedor():
    ejecutar("""
        INSERT INTO proveedores
        (nombre, empresa, nit, telefono, correo, direccion, ciudad)
        VALUES (%s, %s, %s, %s, %s, %s, %s)
    """, (
        request.form["nombre"],
        request.form["empresa"],
        request.form["nit"],
        request.form["telefono"],
        request.form["correo"],
        request.form["direccion"],
        request.form["ciudad"],
    ))
    return redirect(url_for("proveedores"))


@app.route("/eliminar_proveedor/<int:id>")
@admin_requerido
def eliminar_proveedor(id):
    ejecutar("DELETE FROM proveedores WHERE id = %s", (id,))
    return redirect(url_for("proveedores"))


@app.route("/editar_proveedor/<int:id>")
@admin_requerido
def editar_proveedor(id):
    proveedor = consultar(
        f"SELECT {CAMPOS_PROVEEDOR} FROM proveedores WHERE id = %s",
        (id,), uno=True,
    )

    if not proveedor:
        return redirect(url_for("proveedores"))

    return render_template("editar_proveedor.html", proveedor=proveedor)


@app.route("/actualizar_proveedor", methods=["POST"])
@admin_requerido
def actualizar_proveedor():
    ejecutar("""
        UPDATE proveedores
        SET nombre = %s, empresa = %s, nit = %s, telefono = %s,
            correo = %s, direccion = %s, ciudad = %s
        WHERE id = %s
    """, (
        request.form["nombre"],
        request.form["empresa"],
        request.form["nit"],
        request.form["telefono"],
        request.form["correo"],
        request.form["direccion"],
        request.form["ciudad"],
        request.form["id"],
    ))
    return redirect(url_for("proveedores"))


# Productos
@app.route("/productos")
def productos():
    buscar = request.args.get("buscar", "")

    lista = consultar("""
        SELECT id, nombre, categoria, precio
        FROM productos
        WHERE nombre LIKE %s
        ORDER BY id ASC
    """, (f"%{buscar}%",))

    return render_template(
        "productos.html",
        productos=lista,
        buscar=buscar,
        error=request.args.get("error"),
    )


@app.route("/guardar_producto", methods=["POST"])
def guardar_producto():
    sku = request.form["sku"].strip()

    if consultar("SELECT 1 FROM inventario WHERE sku = %s LIMIT 1", (sku,), uno=True):
        return redirect(url_for("productos", error="sku_duplicado"))

    con = conectar()
    cursor = con.cursor()

    try:
        cursor.execute(
            "INSERT INTO productos(nombre, categoria, precio) VALUES(%s, %s, %s)",
            (request.form["nombre"], request.form["categoria"], request.form["precio"]),
        )
        cursor.execute("""
            INSERT INTO inventario
            (id_producto, sku, cantidad_stock, stock_minimo, ubicacion)
            VALUES(%s, %s, %s, %s, %s)
        """, (
            cursor.lastrowid,
            sku,
            max(int(request.form["cantidad_stock"]), 0),
            request.form["stock_minimo"],
            request.form["ubicacion"],
        ))
        con.commit()
    except Exception:
        con.rollback()
        raise
    finally:
        cursor.close()
        con.close()

    return redirect(url_for("productos"))


@app.route("/editar_producto/<int:id>", methods=["GET", "POST"])
@admin_requerido
def editar_producto(id):
    if request.method == "POST":
        sku = request.form["sku"].strip()

        duplicado = consultar(
            "SELECT 1 FROM inventario WHERE sku = %s AND id_producto <> %s LIMIT 1",
            (sku, id), uno=True,
        )

        if duplicado:
            return redirect(url_for("editar_producto", id=id, error="sku_duplicado"))

        con = conectar()
        cursor = con.cursor()

        try:
            cursor.execute("""
                UPDATE productos
                SET nombre = %s, categoria = %s, precio = %s
                WHERE id = %s
            """, (
                request.form["nombre"],
                request.form["categoria"],
                request.form["precio"],
                id,
            ))
            cursor.execute("""
                UPDATE inventario
                SET sku = %s, cantidad_stock = %s, stock_minimo = %s, ubicacion = %s
                WHERE id_producto = %s
            """, (
                sku,
                max(int(request.form["cantidad_stock"]), 0),
                request.form["stock_minimo"],
                request.form["ubicacion"],
                id,
            ))
            con.commit()
        except Exception:
            con.rollback()
            raise
        finally:
            cursor.close()
            con.close()

        return redirect(url_for("productos"))

    producto = consultar("""
        SELECT p.id, p.nombre, p.categoria, p.precio,
               i.sku, i.cantidad_stock, i.stock_minimo, i.ubicacion
        FROM productos p
        INNER JOIN inventario i ON p.id = i.id_producto
        WHERE p.id = %s
    """, (id,), uno=True)

    if not producto:
        return redirect(url_for("productos"))

    return render_template(
        "editar_producto.html", producto=producto, error=request.args.get("error")
    )


@app.route("/eliminar_producto/<int:id>")
@admin_requerido
def eliminar_producto(id):
    con = conectar()
    cursor = con.cursor()

    try:
        cursor.execute("DELETE FROM inventario WHERE id_producto = %s", (id,))
        cursor.execute("DELETE FROM productos WHERE id = %s", (id,))
        con.commit()
    except Exception as error:
        con.rollback()
        print("[ELIMINAR PRODUCTO]", error)
        return redirect(url_for("productos", error="con_ventas"))
    finally:
        cursor.close()
        con.close()

    return redirect(url_for("productos"))


# Inventario
@app.route("/inventario")
def inventario():
    buscar = request.args.get("buscar", "")
    categoria = request.args.get("categoria", "")
    stock_bajo = request.args.get("stock_bajo", "")

    sql = """
        SELECT p.id, p.nombre, p.categoria, i.sku, i.cantidad_stock,
               i.stock_minimo, i.ubicacion, p.precio
        FROM productos p
        INNER JOIN inventario i ON p.id = i.id_producto
        WHERE 1 = 1
    """
    parametros = []

    if buscar:
        sql += " AND p.nombre LIKE %s"
        parametros.append(f"%{buscar}%")

    if categoria:
        sql += " AND p.categoria = %s"
        parametros.append(categoria)

    if stock_bajo:
        sql += " AND i.cantidad_stock <= i.stock_minimo"

    sql += " ORDER BY p.nombre ASC"

    total_bajo = consultar(
        "SELECT COUNT(*) FROM inventario WHERE cantidad_stock <= stock_minimo",
        uno=True,
    )[0]

    return render_template(
        "inventario.html",
        inventario=consultar(sql, parametros),
        buscar=buscar,
        categoria=categoria,
        stock_bajo_total=total_bajo,
    )


# Ventas
@app.route("/ventas")
def ventas():
    productos_disponibles = consultar("""
        SELECT p.id, p.nombre, p.precio, i.sku
        FROM productos p
        INNER JOIN inventario i ON p.id = i.id_producto
        WHERE i.cantidad_stock > 0
        ORDER BY p.nombre
    """)

    historial = consultar("""
        SELECT v.id, v.numero_factura, p.nombre, v.cantidad,
               v.precio_unitario, v.total,
               DATE_FORMAT(v.fecha, '%d/%m/%Y %H:%i'), c.nombre
        FROM ventas v
        INNER JOIN productos p ON v.id_producto = p.id
        LEFT JOIN clientes c ON v.id_cliente = c.id
        ORDER BY v.id DESC
    """)

    clientes_frecuentes = consultar("""
        SELECT id, documento, nombre, empresa
        FROM clientes
        ORDER BY nombre ASC
    """)

    return render_template(
        "ventas.html",
        productos=productos_disponibles,
        ventas=historial,
        carrito=session.get("carrito_venta", []),
        clientes=clientes_frecuentes,
        error=request.args.get("error"),
    )


@app.route("/agregar_carrito", methods=["POST"])
def agregar_carrito():
    id_producto = int(request.form["id_producto"])
    cantidad = int(request.form["cantidad"])
    id_cliente = request.form.get("id_cliente", "")

    session["id_cliente_venta"] = int(id_cliente) if id_cliente else None

    if cantidad <= 0:
        return redirect(url_for("ventas", error="cantidad"))

    producto = consultar(
        "SELECT id, nombre, precio FROM productos WHERE id = %s",
        (id_producto,), uno=True,
    )

    if not producto:
        return redirect(url_for("ventas", error="producto"))

    stock = consultar(
        "SELECT cantidad_stock FROM inventario WHERE id_producto = %s",
        (id_producto,), uno=True,
    )

    if not stock:
        return redirect(url_for("ventas", error="stock"))

    stock_disponible = int(stock[0])
    carrito = session.get("carrito_venta", [])
    item = next((i for i in carrito if i["id"] == id_producto), None)

    if item:
        nueva_cantidad = item["cantidad"] + cantidad

        if nueva_cantidad > stock_disponible:
            return redirect(url_for("ventas", error="stock"))

        item["cantidad"] = nueva_cantidad
        item["subtotal"] = nueva_cantidad * item["precio"]
    else:
        if cantidad > stock_disponible:
            return redirect(url_for("ventas", error="stock"))

        carrito.append({
            "id": producto[0],
            "nombre": producto[1],
            "precio": float(producto[2]),
            "cantidad": cantidad,
            "subtotal": float(producto[2]) * cantidad,
        })

    session["carrito_venta"] = carrito
    return redirect(url_for("ventas"))


@app.route("/quitar_carrito/<int:id>")
def quitar_carrito(id):
    carrito = session.get("carrito_venta", [])
    session["carrito_venta"] = [item for item in carrito if item["id"] != id]
    return redirect(url_for("ventas"))


@app.route("/vaciar_carrito")
def vaciar_carrito():
    session.pop("carrito_venta", None)
    session.pop("id_cliente_venta", None)
    return redirect(url_for("ventas"))


@app.route("/finalizar_venta", methods=["POST"])
def finalizar_venta():
    carrito = session.get("carrito_venta", [])
    id_cliente = session.get("id_cliente_venta")
    id_usuario = session.get("usuario_id")

    if not carrito:
        return redirect(url_for("ventas", error="vacio"))

    numero_factura = "FAC-" + datetime.datetime.now().strftime("%Y%m%d%H%M%S")

    con = conectar()
    cursor = con.cursor()

    try:
        for item in carrito:
            cursor.execute(
                "SELECT cantidad_stock FROM inventario WHERE id_producto = %s",
                (item["id"],),
            )
            stock = cursor.fetchone()

            if not stock or stock[0] < item["cantidad"]:
                con.rollback()
                return redirect(url_for("ventas", error="stock"))

        for item in carrito:
            cursor.execute("""
                INSERT INTO ventas
                (numero_factura, id_producto, id_cliente, id_usuario, cantidad,
                 precio_unitario, total)
                VALUES(%s, %s, %s, %s, %s, %s, %s)
            """, (
                numero_factura,
                item["id"],
                id_cliente,
                id_usuario,
                item["cantidad"],
                item["precio"],
                item["subtotal"],
            ))
            cursor.execute("""
                UPDATE inventario
                SET cantidad_stock = cantidad_stock - %s
                WHERE id_producto = %s
            """, (item["cantidad"], item["id"]))

        con.commit()
    except Exception as error:
        con.rollback()
        print("[FINALIZAR VENTA]", error)
        return redirect(url_for("ventas", error="error"))
    finally:
        cursor.close()
        con.close()

    session.pop("carrito_venta", None)
    session.pop("id_cliente_venta", None)

    return redirect(url_for("factura", numero_factura=numero_factura))


@app.route("/factura/<numero_factura>")
def factura(numero_factura):
    productos_factura = consultar("""
        SELECT v.numero_factura, p.nombre, v.cantidad, v.precio_unitario,
               v.total, DATE_FORMAT(v.fecha, '%d/%m/%Y %H:%i')
        FROM ventas v
        INNER JOIN productos p ON v.id_producto = p.id
        WHERE v.numero_factura = %s
        ORDER BY v.id
    """, (numero_factura,))

    if not productos_factura:
        return redirect(url_for("ventas"))

    vendedor = consultar("""
        SELECT COALESCE(u.nombre, 'Sin registrar')
        FROM ventas v
        LEFT JOIN usuarios u ON v.id_usuario = u.id
        WHERE v.numero_factura = %s
        LIMIT 1
    """, (numero_factura,), uno=True)[0]

    return render_template(
        "factura.html",
        productos=productos_factura,
        total=sum(float(fila[4]) for fila in productos_factura),
        numero_factura=numero_factura,
        vendedor=vendedor,
    )


# Usuarios
@app.route("/usuarios")
@admin_requerido
def usuarios():
    lista = consultar("""
        SELECT u.id, u.nombre, u.correo, u.rol,
               COUNT(DISTINCT v.numero_factura),
               COALESCE(SUM(v.total), 0),
               u.activo
        FROM usuarios u
        LEFT JOIN ventas v ON v.id_usuario = u.id
        GROUP BY u.id, u.nombre, u.correo, u.rol, u.activo
        ORDER BY u.rol, u.nombre
    """)
    return render_template(
        "usuarios.html",
        usuarios=lista,
        error=request.args.get("error"),
        mi_id=session["usuario_id"],
    )

@app.route("/cambiar_estado_usuario/<int:id>")
@admin_requerido
def cambiar_estado_usuario(id):
    if id != session.get("usuario_id"):
        ejecutar("UPDATE usuarios SET activo = 1 - activo WHERE id = %s", (id,))
    return redirect(url_for("usuarios"))




@app.route("/crear_usuario", methods=["POST"])
@admin_requerido
def crear_usuario():
    nombre = request.form["nombre"].strip()
    correo = request.form["correo"].strip()
    password = request.form["password"]
    rol = request.form.get("rol", "encargado")
    if rol not in ("administrador", "encargado"):
        rol = "encargado"

    if not nombre or not correo or len(password) < 6:
        return pagina_con_alerta(
            "error", "Datos incompletos",
            "Completa todos los campos. La contraseña debe tener mínimo 6 caracteres.",
            url_for("usuarios"),
        )

    if consultar("SELECT 1 FROM usuarios WHERE correo = %s", (correo,), uno=True):
        return pagina_con_alerta(
            "error", "Correo ya registrado",
            "Ya existe un usuario con ese correo.", url_for("usuarios"),
        )

    ejecutar(
        "INSERT INTO usuarios(nombre, correo, password, rol) VALUES(%s, %s, %s, %s)",
        (nombre, correo, generate_password_hash(password), rol),
    )
    return redirect(url_for("usuarios"))


@app.route("/eliminar_usuario/<int:id>")
@admin_requerido
def eliminar_usuario(id):
    if consultar("SELECT 1 FROM ventas WHERE id_usuario = %s LIMIT 1", (id,), uno=True):
        return redirect(url_for("usuarios", error="con_ventas"))

    ejecutar("DELETE FROM usuarios WHERE id = %s AND rol = 'encargado'", (id,))
    return redirect(url_for("usuarios"))

@app.route("/editar_usuario/<int:id>")
@admin_requerido
def editar_usuario(id):
    persona = consultar(
        "SELECT id, nombre, correo, rol FROM usuarios WHERE id = %s",
        (id,), uno=True,
    )

    if not persona:
        return redirect(url_for("usuarios"))

    return render_template("editar_usuario.html", persona=persona)


@app.route("/actualizar_usuario", methods=["POST"])
@admin_requerido
def actualizar_usuario():
    id = int(request.form["id"])
    nombre = request.form["nombre"].strip()
    correo = request.form["correo"].strip()
    password = request.form.get("password", "")

    if not nombre or not correo or (password and len(password) < 6):
        return pagina_con_alerta(
            "error", "Datos incompletos",
            "Completa nombre y correo. La contraseña nueva, si la escribes, debe tener mínimo 6 caracteres.",
            url_for("editar_usuario", id=id),
        )

    if consultar(
        "SELECT 1 FROM usuarios WHERE correo = %s AND id <> %s", (correo, id), uno=True
    ):
        return pagina_con_alerta(
            "error", "Correo ya registrado",
            "Ya existe otro usuario con ese correo.", url_for("editar_usuario", id=id),
        )

    if password:
        ejecutar(
            "UPDATE usuarios SET nombre = %s, correo = %s, password = %s WHERE id = %s",
            (nombre, correo, generate_password_hash(password), id),
        )
    else:
        ejecutar(
            "UPDATE usuarios SET nombre = %s, correo = %s WHERE id = %s",
            (nombre, correo, id),
        )

    if id == session.get("usuario_id"):
        session["usuario"] = nombre

    return redirect(url_for("usuarios"))


@app.route("/historial_usuario/<int:id>")
@admin_requerido
def historial_usuario(id):
    persona = consultar(
        "SELECT id, nombre, correo, rol FROM usuarios WHERE id = %s",
        (id,), uno=True,
    )

    if not persona:
        return redirect(url_for("usuarios"))

    historial = consultar("""
        SELECT
            v.numero_factura,
            DATE_FORMAT(v.fecha, '%d/%m/%Y %H:%i'),
            p.nombre,
            v.cantidad,
            v.precio_unitario,
            v.total,
            COALESCE(c.nombre, 'Sin cliente')
        FROM ventas v
        INNER JOIN productos p ON v.id_producto = p.id
        LEFT JOIN clientes c ON v.id_cliente = c.id
        WHERE v.id_usuario = %s
        ORDER BY v.fecha DESC, v.id DESC
    """, (id,))

    resumen = consultar("""
        SELECT COUNT(DISTINCT numero_factura), COALESCE(SUM(total), 0)
        FROM ventas
        WHERE id_usuario = %s
    """, (id,), uno=True)

    return render_template(
        "historial_usuario.html",
        persona=persona,
        historial=historial,
        cantidad_facturas=resumen[0],
        total_vendido=float(resumen[1]),
    )


# Reportes
def leer_fecha(texto):
    try:
        return datetime.date.fromisoformat(texto)
    except (TypeError, ValueError):
        return datetime.date.today()


def rango_del_periodo(periodo, referencia):
    if periodo == "semana":
        inicio = referencia - datetime.timedelta(days=referencia.weekday())
        fin = inicio + datetime.timedelta(days=6)
    elif periodo == "mes":
        inicio = referencia.replace(day=1)
        fin = (inicio + datetime.timedelta(days=32)).replace(day=1) - datetime.timedelta(days=1)
    else:
        inicio = fin = referencia
    return inicio, fin


def titulo_del_periodo(periodo, inicio, fin):
    if periodo == "semana":
        return f"Reporte semanal · {inicio:%d/%m/%Y} al {fin:%d/%m/%Y}"
    if periodo == "mes":
        return f"Reporte mensual · {MESES[inicio.month - 1]} {inicio.year}"
    return f"Reporte diario · {inicio:%d/%m/%Y}"


def totales_del_rango(inicio, fin):
    limite = fin + datetime.timedelta(days=1)
    facturas, unidades, total = consultar("""
        SELECT COUNT(DISTINCT numero_factura),
               COALESCE(SUM(cantidad), 0),
               COALESCE(SUM(total), 0)
        FROM ventas
        WHERE fecha >= %s AND fecha < %s
    """, (inicio, limite), uno=True)
    return {"facturas": facturas, "unidades": int(unidades), "total": float(total)}


def detalle_por_producto(inicio, fin):
    limite = fin + datetime.timedelta(days=1)
    return consultar("""
        SELECT p.nombre, SUM(v.cantidad), SUM(v.total)
        FROM ventas v
        INNER JOIN productos p ON v.id_producto = p.id
        WHERE v.fecha >= %s AND v.fecha < %s
        GROUP BY p.id, p.nombre
        ORDER BY SUM(v.total) DESC
    """, (inicio, limite))


def detalle_por_factura(inicio, fin):
    limite = fin + datetime.timedelta(days=1)
    return consultar("""
        SELECT v.numero_factura,
               DATE_FORMAT(MIN(v.fecha), '%d/%m/%Y %H:%i'),
               COALESCE(c.nombre, 'Sin cliente'),
               SUM(v.cantidad),
               SUM(v.total),
               COALESCE(u.nombre, 'Sin registrar')
        FROM ventas v
        LEFT JOIN clientes c ON v.id_cliente = c.id
        LEFT JOIN usuarios u ON v.id_usuario = u.id
        WHERE v.fecha >= %s AND v.fecha < %s
        GROUP BY v.numero_factura, c.nombre, u.nombre
        ORDER BY MIN(v.fecha) DESC
    """, (inicio, limite))


def armar_reporte():
    periodo = request.args.get("periodo", "dia")
    if periodo not in ("dia", "semana", "mes"):
        periodo = "dia"

    detalle = request.args.get("detalle", "productos")
    if detalle not in ("productos", "facturas"):
        detalle = "productos"

    referencia = leer_fecha(request.args.get("fecha"))
    inicio, fin = rango_del_periodo(periodo, referencia)

    filas = (
        detalle_por_factura(inicio, fin)
        if detalle == "facturas"
        else detalle_por_producto(inicio, fin)
    )

    return {
        "periodo": periodo,
        "detalle": detalle,
        "fecha": referencia.isoformat(),
        "titulo": titulo_del_periodo(periodo, inicio, fin),
        "resumen": totales_del_rango(inicio, fin),
        "filas": filas,
    }


@app.route("/reportes")
@admin_requerido
def reportes():
    hoy = totales_del_rango(datetime.date.today(), datetime.date.today())
    return render_template("reportes.html", hoy=hoy, **armar_reporte())


@app.route("/reportes/imprimir")
@admin_requerido
def reporte_imprimir():
    return render_template(
        "reporte_hoja.html",
        generado=datetime.datetime.now().strftime("%d/%m/%Y %H:%M"),
        **armar_reporte(),
    )


preparar_tabla_usuarios()

if __name__ == "__main__":
    app.run(debug=True)