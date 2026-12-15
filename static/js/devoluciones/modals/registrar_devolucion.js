document.addEventListener('DOMContentLoaded', function() {
    inicializarBuscadorProductoDevolucion();
    inicializarPreviewFotoDevolucion();
});

function inicializarPreviewFotoDevolucion() {
    const form = document.querySelector('#modalRegistrarDevolucion form');
    const modal = document.getElementById('modalRegistrarDevolucion');
    const inputFoto = document.getElementById('fotoDevolucion');
    const imgPreview = document.getElementById('imgPreviewDevolucion');
    const previewContainer = document.getElementById('previewFotoDevolucion');
    const placeholder = document.getElementById('placeholderFotoDevolucion');
    if (!form || !modal || !inputFoto || !imgPreview || !previewContainer || !placeholder) return;

    const limpiarPreview = () => {
        imgPreview.src = '';
        previewContainer.style.display = 'none';
        placeholder.style.display = 'flex';
    };

    inputFoto.addEventListener('change', function() {
        if (!this.files || !this.files[0]) {
            limpiarPreview();
            return;
        }

        const reader = new FileReader();
        reader.onload = function(event) {
            imgPreview.src = event.target.result;
            previewContainer.style.display = 'block';
            placeholder.style.display = 'none';
        };
        reader.readAsDataURL(this.files[0]);
    });

    form.addEventListener('reset', limpiarPreview);
    $(modal).on('hidden.bs.modal', function() {
        form.reset();
    });
}

function inicializarBuscadorProductoDevolucion() {
    const form = document.querySelector('#modalRegistrarDevolucion form');
    const contenedor = document.getElementById('buscadorProductoDevolucion');
    const buscarProducto = document.getElementById('productoDevolucionBuscar');
    const productoSeleccionado = document.getElementById('productoDevolucionSeleccionado');
    const lista = document.getElementById('opcionesProductosDevolucion');
    if (!form || !contenedor || !buscarProducto || !productoSeleccionado || !lista) return;

    const opciones = Array.from(lista.querySelectorAll('.producto-buscador-opcion'));
    const mensajeVacio = lista.querySelector('.producto-buscador-sin-opciones');
    const normalizar = (texto) => texto
        .normalize('NFD')
        .replace(/[\u0300-\u036f]/g, '')
        .toLocaleLowerCase('es');

    const cerrarLista = () => {
        lista.hidden = true;
        buscarProducto.setAttribute('aria-expanded', 'false');
    };

    const filtrarOpciones = (mostrarLista) => {
        const consulta = normalizar(buscarProducto.value.trim());
        let coincidencias = 0;

        opciones.forEach((opcion) => {
            const coincide = normalizar(opcion.dataset.search || '').includes(consulta);
            opcion.hidden = !coincide;
            if (coincide) coincidencias += 1;
        });

        if (mensajeVacio) {
            mensajeVacio.textContent = opciones.length
                ? 'No se encontraron productos.'
                : 'No hay productos disponibles.';
            mensajeVacio.hidden = coincidencias > 0;
        }

        lista.hidden = !mostrarLista;
        buscarProducto.setAttribute('aria-expanded', String(mostrarLista));
    };

    const seleccionarOpcion = (opcion) => {
        buscarProducto.value = opcion.dataset.label || opcion.textContent.trim();
        productoSeleccionado.value = opcion.dataset.productoId;
        buscarProducto.setCustomValidity('');
        buscarProducto.focus();
        cerrarLista();
    };

    buscarProducto.addEventListener('focus', () => filtrarOpciones(true));
    buscarProducto.addEventListener('input', () => {
        productoSeleccionado.value = '';
        buscarProducto.setCustomValidity('');
        filtrarOpciones(true);
    });

    buscarProducto.addEventListener('keydown', (event) => {
        if (event.key === 'ArrowDown' && !lista.hidden) {
            const primeraOpcion = opciones.find((opcion) => !opcion.hidden);
            if (primeraOpcion) {
                event.preventDefault();
                primeraOpcion.focus();
            }
        } else if (event.key === 'Escape') {
            cerrarLista();
        }
    });

    lista.addEventListener('click', (event) => {
        const opcion = event.target.closest('.producto-buscador-opcion');
        if (opcion) seleccionarOpcion(opcion);
    });

    lista.addEventListener('keydown', (event) => {
        const visibles = opciones.filter((opcion) => !opcion.hidden);
        const indice = visibles.indexOf(document.activeElement);
        if (event.key === 'ArrowDown' && indice < visibles.length - 1) {
            event.preventDefault();
            visibles[indice + 1].focus();
        } else if (event.key === 'ArrowUp') {
            event.preventDefault();
            if (indice > 0) visibles[indice - 1].focus();
            else buscarProducto.focus();
        } else if (event.key === 'Escape') {
            buscarProducto.focus();
            cerrarLista();
        }
    });

    document.addEventListener('click', (event) => {
        if (!contenedor.contains(event.target)) cerrarLista();
    });

    form.addEventListener('submit', (event) => {
        if (!productoSeleccionado.value) {
            event.preventDefault();
            buscarProducto.setCustomValidity('Selecciona un producto de las opciones.');
            buscarProducto.reportValidity();
        }
    });

    form.addEventListener('reset', () => {
        window.setTimeout(() => {
            productoSeleccionado.value = '';
            buscarProducto.setCustomValidity('');
            cerrarLista();
        }, 0);
    });
}
