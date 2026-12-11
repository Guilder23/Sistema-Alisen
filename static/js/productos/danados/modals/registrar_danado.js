document.addEventListener('DOMContentLoaded', function () {
    inicializarModalRegistrarDanado();
});

function inicializarModalRegistrarDanado() {
    const form = document.querySelector('#modalRegistrarDanado form');
    const buscarProducto = document.getElementById('productoDanadoBuscar');
    const productoSeleccionado = document.getElementById('productoDanadoSeleccionado');
    const inputFoto = document.getElementById('fotoDanado');
    const imgPreview = document.getElementById('imgPreviewDanado');
    const previewContainer = document.getElementById('previewFotoDanado');
    const placeholder = document.getElementById('placeholderFotoDanado');
    const modal = document.getElementById('modalRegistrarDanado');

    inicializarBuscadorProductoDanado(form, buscarProducto, productoSeleccionado);

    // Previsualización de imagen
    if (inputFoto) {
        inputFoto.addEventListener('change', function() {
            if (this.files && this.files[0]) {
                const reader = new FileReader();
                
                reader.onload = function(e) {
                    imgPreview.src = e.target.result;
                    previewContainer.style.display = 'block';
                    placeholder.style.display = 'none';
                };
                
                reader.readAsDataURL(this.files[0]);
            } else {
                // No hay archivo seleccionado, mostrar placeholder
                previewContainer.style.display = 'none';
                placeholder.style.display = 'flex';
            }
        });
    }

    // Limpiar formulario y preview al cerrar el modal
    if (modal) {
        $(modal).on('hidden.bs.modal', function () {
            const form = modal.querySelector('form');
            if (form) {
                form.reset();
            }
            if (buscarProducto) {
                buscarProducto.setCustomValidity('');
            }
            
            // Restablecer preview
            if (imgPreview) imgPreview.src = '';
            if (previewContainer) previewContainer.style.display = 'none';
            if (placeholder) placeholder.style.display = 'flex';
        });
    }
}

function inicializarBuscadorProductoDanado(form, buscarProducto, productoSeleccionado) {
    const contenedor = document.getElementById('buscadorProductoDanado');
    const lista = document.getElementById('opcionesProductosDanados');
    if (!form || !buscarProducto || !productoSeleccionado || !contenedor || !lista) return;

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
