function iniciarAjusteDeStock() {
    const campo = document.getElementById("cantidadStock");
    const subir = document.getElementById("stockSubir");
    const bajar = document.getElementById("stockBajar");
    const cambio = document.getElementById("stockCambio");

    if (!campo) {
        return;
    }

    const original = parseInt(campo.value, 10) || 0;
    let temporizador = null;

    function mostrarCambio() {
        const diferencia = parseInt(campo.value, 10) - original;

        cambio.textContent = diferencia > 0 ? "+" + diferencia : String(diferencia);
        cambio.className = "stock-cambio badge " + (
            diferencia > 0 ? "bg-success" : diferencia < 0 ? "bg-danger" : "bg-secondary"
        );
    }

    function mover(paso) {
        campo.value = Math.max(0, (parseInt(campo.value, 10) || 0) + paso);
        mostrarCambio();
    }

    function detener() {
        clearTimeout(temporizador);
        clearInterval(temporizador);
    }

    function mantener(boton, paso) {
        boton.addEventListener("pointerdown", (evento) => {
            evento.preventDefault();
            mover(paso);
            temporizador = setTimeout(() => {
                temporizador = setInterval(() => mover(paso), 70);
            }, 450);
        });

        ["pointerup", "pointerleave", "pointercancel"].forEach((tipo) => {
            boton.addEventListener(tipo, detener);
        });

        boton.addEventListener("keydown", (evento) => {
            if (evento.key === "Enter" || evento.key === " ") {
                evento.preventDefault();
                mover(paso);
            }
        });
    }

    mantener(subir, 1);
    mantener(bajar, -1);
    mostrarCambio();
}

document.addEventListener("DOMContentLoaded", iniciarAjusteDeStock);
