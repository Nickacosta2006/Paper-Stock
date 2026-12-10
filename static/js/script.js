const CLAVE_MODO = "modo";

function leerModo() {
    try {
        return localStorage.getItem(CLAVE_MODO) === "oscuro";
    } catch (error) {
        return false;
    }
}

function guardarModo(oscuro) {
    try {
        localStorage.setItem(CLAVE_MODO, oscuro ? "oscuro" : "claro");
    } catch (error) {
        return;
    }
}

function aplicarModo(oscuro) {
    if (oscuro) {
        document.documentElement.setAttribute("data-bs-theme", "dark");
    } else {
        document.documentElement.removeAttribute("data-bs-theme");
    }

    document.querySelectorAll(".boton-modo i").forEach((icono) => {
        icono.className = oscuro ? "bi bi-sun-fill" : "bi bi-moon-stars-fill";
    });
}

function iniciarModoOscuro() {
    aplicarModo(leerModo());

    document.querySelectorAll(".boton-modo").forEach((boton) => {
        boton.addEventListener("click", () => {
            const oscuro = document.documentElement.getAttribute("data-bs-theme") !== "dark";
            guardarModo(oscuro);
            aplicarModo(oscuro);
        });
    });

    window.addEventListener("beforeprint", () => {
        document.documentElement.removeAttribute("data-bs-theme");
    });

    window.addEventListener("afterprint", () => aplicarModo(leerModo()));
}

function actualizarHora() {
    const reloj = document.getElementById("hora");

    if (reloj) {
        reloj.textContent = new Date().toLocaleTimeString("es-CO");
    }
}

function iniciarReloj() {
    actualizarHora();
    setInterval(actualizarHora, 1000);
}

function activarFiltro(idCampo, selectorElementos) {
    const campo = document.getElementById(idCampo);

    if (!campo) {
        return;
    }

    campo.addEventListener("input", () => {
        const texto = campo.value.toLowerCase();

        document.querySelectorAll(selectorElementos).forEach((elemento) => {
            const coincide = elemento.textContent.toLowerCase().includes(texto);
            elemento.style.display = coincide ? "" : "none";
        });
    });
}

function confirmarEliminacion(url, titulo) {
    Swal.fire({
        title: titulo,
        text: "Esta acción no se puede deshacer.",
        icon: "warning",
        showCancelButton: true,
        confirmButtonColor: "#dc3545",
        cancelButtonColor: "#6c757d",
        confirmButtonText: "Sí, eliminar",
        cancelButtonText: "Cancelar",
    }).then((resultado) => {
        if (resultado.isConfirmed) {
            window.location.href = url;
        }
    });
}

document.addEventListener("DOMContentLoaded", () => {
    iniciarModoOscuro();
    iniciarReloj();
    activarFiltro("busqueda", ".modulo");
});

document.addEventListener("DOMContentLoaded", () => {
    const POR_PAGINA = 10;

    document.querySelectorAll("table[data-paginar]").forEach((tabla) => {
        const cuerpo = tabla.tBodies[0];
        const filas = Array.from(cuerpo.rows).filter(
            (fila) => !(fila.cells.length === 1 && fila.cells[0].colSpan > 1)
        );
        const paginas = Math.ceil(filas.length / POR_PAGINA);

        if (paginas <= 1) return;

        const nav = document.createElement("nav");
        nav.className = "mt-4";
        const lista = document.createElement("ul");
        lista.className = "pagination justify-content-center mb-0";
        nav.appendChild(lista);
        (tabla.closest(".table-responsive") || tabla).insertAdjacentElement("afterend", nav);

        let actual = 1;

        const boton = (texto, pagina, deshabilitado, activo) => {
            const li = document.createElement("li");
            li.className = "page-item" + (deshabilitado ? " disabled" : "") + (activo ? " active" : "");
            const enlace = document.createElement("a");
            enlace.className = "page-link";
            enlace.href = "#";
            enlace.textContent = texto;
            enlace.addEventListener("click", (evento) => {
                evento.preventDefault();
                if (!deshabilitado) mostrar(pagina);
            });
            li.appendChild(enlace);
            return li;
        };

        const dibujar = () => {
            lista.replaceChildren();
            lista.appendChild(boton("Anterior", actual - 1, actual === 1, false));
            for (let n = 1; n <= paginas; n++) {
                lista.appendChild(boton(String(n), n, false, n === actual));
            }
            lista.appendChild(boton("Siguiente", actual + 1, actual === paginas, false));
        };

        const mostrar = (pagina) => {
            actual = pagina;
            filas.forEach((fila, i) => {
                fila.hidden = Math.floor(i / POR_PAGINA) + 1 !== actual;
            });
            dibujar();
        };

        mostrar(1);
    });
});