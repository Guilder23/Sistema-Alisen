document.addEventListener('DOMContentLoaded', function() {
    if (typeof $ !== 'undefined') {
        $('#modalImprimir').on('shown.bs.modal', function() {
            inicializarVistaPreviaVentas();
        });
    } else {
        const modal = document.getElementById('modalImprimir');
        if (modal) {
            modal.addEventListener('shown.bs.modal', function() {
                inicializarVistaPreviaVentas();
            });
        }
    }

    const checkboxes = document.querySelectorAll('.columna-imprimir');
    checkboxes.forEach(chk => {
        chk.addEventListener('change', function() {
            actualizarVistaPreviaVentas();
        });
    });

    const btnOrientacion = document.getElementById('btnCambiarOrientacion');
    if (btnOrientacion) {
        btnOrientacion.addEventListener('click', function() {
            const actual = window.orientacionManualVentas || 'landscape';
            if (actual === 'landscape' || (window.orientacionManualVentas === null && esHorizontalAutoVentas())) {
                window.orientacionManualVentas = 'portrait';
            } else {
                window.orientacionManualVentas = 'landscape';
            }
            actualizarOrientacionPaginaVentas();
        });
    }
});

window.orientacionManualVentas = null;

function esHorizontalAutoVentas() {
    return document.querySelectorAll('.columna-imprimir:checked').length > 7;
}

function inicializarVistaPreviaVentas() {
    const tablaOriginal = document.getElementById('tablaVentas');
    const contenedorPreview = document.querySelector('.preview-paper .table-responsive');
    const modal = document.getElementById('modalImprimir');
    const botonImprimir = document.getElementById('btnImprimirReporteVentas');
    if (!tablaOriginal || !contenedorPreview || !modal || !botonImprimir) return;

    contenedorPreview.innerHTML = '';
    window.ventasImpresionCargada = false;
    botonImprimir.disabled = true;
    mostrarEstadoCargaImpresion('Cargando todas las ventas filtradas...', 'info');

    const tablaClonada = tablaOriginal.cloneNode(true);
    tablaClonada.id = 'tablaImpresionVentas';
    tablaClonada.classList.remove('table-hover', 'mb-0');
    tablaClonada.classList.add('table-sm', 'table-bordered');
    tablaClonada.style.width = '100%';

    const estilosAncho = tablaClonada.querySelectorAll('[style*="width:"]');
    estilosAncho.forEach(el => {
        el.style.width = '';
    });

    const iconos = tablaClonada.querySelectorAll('.fa, .fas, .far');
    iconos.forEach(icono => icono.remove());

    const botones = tablaClonada.querySelectorAll('.btn, button');
    botones.forEach(btn => btn.remove());

    contenedorPreview.appendChild(tablaClonada);

    const requestId = (window.ventasImpresionRequestId || 0) + 1;
    window.ventasImpresionRequestId = requestId;
    cargarTodasLasVentasParaImpresion(modal, tablaClonada, botonImprimir, requestId);
}

async function cargarTodasLasVentasParaImpresion(modal, tabla, botonImprimir, requestId) {
    const formulario = document.getElementById('filtrosForm');
    const tbody = tabla.querySelector('tbody');
    if (!formulario || !tbody) {
        mostrarEstadoCargaImpresion('No se pudo preparar la vista de impresión.', 'danger');
        return;
    }

    const url = new URL(modal.dataset.imprimirUrl, window.location.origin);
    url.search = new URLSearchParams(new FormData(formulario)).toString();

    try {
        const respuesta = await fetch(url, {
            headers: { 'X-Requested-With': 'XMLHttpRequest' }
        });
        if (!respuesta.ok || respuesta.redirected) {
            throw new Error(`Solicitud de impresión fallida (${respuesta.status}).`);
        }

        const filas = await respuesta.text();
        if (requestId !== window.ventasImpresionRequestId) return;
        tbody.innerHTML = filas;
        actualizarVistaPreviaVentas();
        window.ventasImpresionCargada = true;
        botonImprimir.disabled = false;
        mostrarEstadoCargaImpresion('', 'info');
    } catch (error) {
        if (requestId !== window.ventasImpresionRequestId) return;
        console.error('Error al cargar todas las ventas para imprimir:', error);
        mostrarEstadoCargaImpresion(
            'No se pudieron cargar todas las ventas. Cierre y vuelva a abrir la vista previa para intentarlo de nuevo.',
            'danger'
        );
    }
}

function mostrarEstadoCargaImpresion(mensaje, tipo) {
    const estado = document.getElementById('mensajeCargaImpresion');
    if (!estado) return;

    estado.textContent = mensaje;
    estado.className = `alert alert-${tipo}${mensaje ? '' : ' d-none'}`;
}

function actualizarVistaPreviaVentas() {
    const tabla = document.getElementById('tablaImpresionVentas');
    if (!tabla) return;

    const checkedBoxes = Array.from(document.querySelectorAll('.columna-imprimir:checked'));
    const indicesVisibles = new Set();
    checkedBoxes.forEach(chk => {
        const idx = parseInt(chk.value, 10);
        if (!isNaN(idx)) indicesVisibles.add(idx);
    });

    const filas = tabla.querySelectorAll('tr');
    filas.forEach(fila => {
        const celdas = fila.children;
        for (let i = 0; i < celdas.length; i++) {
            celdas[i].style.display = indicesVisibles.has(i) ? '' : 'none';
        }
    });

    if (window.orientacionManualVentas === null) {
        actualizarOrientacionPaginaVentas(checkedBoxes.length);
    } else {
        actualizarOrientacionPaginaVentas();
    }
}

function actualizarOrientacionPaginaVentas(numColumnas = null) {
    let horizontal = false;

    if (window.orientacionManualVentas !== null) {
        horizontal = window.orientacionManualVentas === 'landscape';
    } else {
        if (numColumnas === null) numColumnas = document.querySelectorAll('.columna-imprimir:checked').length;
        horizontal = numColumnas > 7;
    }

    const btnTexto = document.querySelector('#btnCambiarOrientacion span');
    if (btnTexto) {
        btnTexto.textContent = horizontal ? 'Cambiar a Vertical' : 'Cambiar a Horizontal';
    }

    let estilo = document.getElementById('estilo-orientacion-dinamica-ventas');
    if (!estilo) {
        estilo = document.createElement('style');
        estilo.id = 'estilo-orientacion-dinamica-ventas';
        document.head.appendChild(estilo);
    }

    if (horizontal) {
        estilo.innerHTML = '@media print { @page { size: landscape; margin: 5mm 0mm; } } .preview-paper { width: 297mm !important; min-height: 210mm !important; }';
    } else {
        estilo.innerHTML = '@media print { @page { size: portrait; margin: 5mm 0mm; } } .preview-paper { width: 210mm !important; min-height: 297mm !important; }';
    }
}

function ejecutarImpresionVentas() {
    if (!window.ventasImpresionCargada) return;
    window.print();
}
