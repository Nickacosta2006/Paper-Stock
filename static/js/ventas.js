const campoProducto = document.getElementById("buscarProducto");
const campoIdProducto = document.getElementById("producto");
const campoCantidad = document.getElementById("cantidad");
const campoPrecio = document.getElementById("precio");
const campoSubtotal = document.getElementById("subtotal");
const listaProductos = document.getElementById("listaProductos");
const modalEscanerEl = document.getElementById("modalEscaner");

let escanerActivo = null;
let ultimoCodigo = "";
let ultimoCodigoHora = 0;

function normalizar(valor) {
    return String(valor || "").trim().toLowerCase();
}

function formatearMoneda(valor) {
    return "$ " + Math.round(valor).toLocaleString("es-CO");
}

function opcionesDeProductos() {
    return Array.from(listaProductos.querySelectorAll("option"));
}

function calcularSubtotal(precio) {
    const cantidad = parseInt(campoCantidad.value, 10) || 0;
    campoSubtotal.value = formatearMoneda(precio * cantidad);
}

function seleccionarProducto(opcion) {
    const precio = parseFloat(opcion.dataset.precio);

    campoProducto.value = opcion.value;
    campoIdProducto.value = opcion.dataset.id;
    campoPrecio.value = formatearMoneda(precio);
    calcularSubtotal(precio);
}

function limpiarProducto() {
    campoIdProducto.value = "";
    campoPrecio.value = "";
    campoSubtotal.value = "";
}

function productoEscrito() {
    const texto = normalizar(campoProducto.value);

    return opcionesDeProductos().find((opcion) => {
        return normalizar(opcion.value) === texto
            || (texto !== "" && normalizar(opcion.dataset.sku) === texto);
    });
}

campoProducto.addEventListener("input", () => {
    const opcion = productoEscrito();

    if (opcion) {
        seleccionarProducto(opcion);
    } else {
        limpiarProducto();
    }
});

campoCantidad.addEventListener("input", () => {
    const opcion = productoEscrito();

    if (opcion) {
        calcularSubtotal(parseFloat(opcion.dataset.precio));
    }
});

function mostrarMensajeEscaner(texto, tipo) {
    const mensaje = document.getElementById("escanerMensaje");
    const clases = { ok: "text-success", error: "text-danger" };

    mensaje.textContent = texto;
    mensaje.classList.remove("text-danger", "text-success", "text-muted");
    mensaje.classList.add(clases[tipo] || "text-muted");
}

function procesarCodigo(codigo) {
    const buscado = normalizar(codigo);

    if (!buscado) {
        return false;
    }

    const opcion = opcionesDeProductos().find((item) => normalizar(item.dataset.sku) === buscado);

    if (!opcion) {
        mostrarMensajeEscaner("El código (" + codigo.trim() + ") no coincide con ningún producto disponible.", "error");
        return false;
    }

    seleccionarProducto(opcion);
    mostrarMensajeEscaner("Producto encontrado: " + opcion.value, "ok");

    if (navigator.vibrate) {
        navigator.vibrate(120);
    }

    setTimeout(() => {
        const modal = bootstrap.Modal.getInstance(modalEscanerEl);

        if (modal) {
            modal.hide();
        }

        campoCantidad.focus();
        campoCantidad.select();
    }, 700);

    return true;
}

function iniciarCamara() {
    mostrarMensajeEscaner("Apunta la cámara al código de barras del producto.");

    if (!window.isSecureContext || !navigator.mediaDevices) {
        mostrarMensajeEscaner(
            "La cámara solo funciona con conexión segura (https). Abre PaperStock con el enlace https de ngrok o escribe el código abajo.",
            "error"
        );
        return;
    }

    if (typeof Html5Qrcode === "undefined") {
        mostrarMensajeEscaner("No se pudo cargar el lector. Escribe el código abajo.", "error");
        return;
    }

    const formatos = window.Html5QrcodeSupportedFormats;
    const configuracion = {
        verbose: false,
        experimentalFeatures: { useBarCodeDetectorIfSupported: true },
    };

    if (formatos) {
        configuracion.formatsToSupport = [
            formatos.EAN_13, formatos.EAN_8, formatos.UPC_A, formatos.UPC_E,
            formatos.CODE_128, formatos.CODE_39, formatos.ITF, formatos.QR_CODE,
        ];
    }

    escanerActivo = new Html5Qrcode("lectorCodigo", configuracion);

    escanerActivo.start(
        { facingMode: "environment" },
        { fps: 10, qrbox: { width: 260, height: 120 } },
        (codigo) => {
            const ahora = Date.now();

            if (codigo === ultimoCodigo && ahora - ultimoCodigoHora < 2000) {
                return;
            }

            ultimoCodigo = codigo;
            ultimoCodigoHora = ahora;
            procesarCodigo(codigo);
        },
        () => {}
    ).catch((error) => {
        escanerActivo = null;
        mostrarMensajeEscaner("No se pudo acceder a la cámara: " + error + ". Escribe el código abajo.", "error");
    });
}

function detenerCamara() {
    const actual = escanerActivo;

    escanerActivo = null;
    ultimoCodigo = "";

    if (actual) {
        actual.stop().then(() => actual.clear()).catch(() => {});
    }

    document.getElementById("codigoManual").value = "";
}

if (modalEscanerEl) {
    const campoManual = document.getElementById("codigoManual");

    modalEscanerEl.addEventListener("shown.bs.modal", iniciarCamara);
    modalEscanerEl.addEventListener("hidden.bs.modal", detenerCamara);

    document.getElementById("btnBuscarCodigo").addEventListener("click", () => {
        procesarCodigo(campoManual.value);
    });

    campoManual.addEventListener("keydown", (evento) => {
        if (evento.key === "Enter") {
            evento.preventDefault();
            procesarCodigo(campoManual.value);
        }
    });
}
