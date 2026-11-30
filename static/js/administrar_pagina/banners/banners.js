window.inicializarEditorRecorteBanner = (editor) => {
    const form = editor.closest('form');
    const fileInput = form?.querySelector('input[type="file"][name="imagen"]');
    const cropXInput = form?.querySelector('[name="recorte_x"]');
    const cropYInput = form?.querySelector('[name="recorte_y"]');
    const stage = editor.querySelector('[data-banner-crop-stage]');
    const canvas = editor.querySelector('[data-banner-crop-canvas]');
    const resetButton = editor.querySelector('[data-banner-crop-reset]');
    const status = editor.querySelector('[data-banner-crop-status]');
    const modal = editor.closest('#administrarPaginaModal');

    if (!form || !fileInput || !cropXInput || !cropYInput || !stage || !canvas || !resetButton || !status) {
        return;
    }

    modal?._bannerCropCleanup?.();

    const aspectRatio = 1024 / 240;
    const image = new Image();
    let imageLoaded = false;
    let imageObjectUrl = null;
    let positionX = Math.min(1, Math.max(0, Number(editor.dataset.cropX) / 100));
    let positionY = Math.min(1, Math.max(0, Number(editor.dataset.cropY) / 100));
    let displayScale = 1;
    let dragStart = null;

    if (!Number.isFinite(positionX)) positionX = 0.5;
    if (!Number.isFinite(positionY)) positionY = 0.5;

    const setStatus = (message, isError = false) => {
        status.textContent = message;
        status.classList.toggle('text-danger', isError);
        status.classList.toggle('text-muted', !isError);
    };

    const syncPositionFields = () => {
        cropXInput.value = (positionX * 100).toFixed(2);
        cropYInput.value = (positionY * 100).toFixed(2);
    };

    const getCrop = () => {
        const ratio = image.naturalWidth / image.naturalHeight;
        const width = ratio > aspectRatio ? image.naturalHeight * aspectRatio : image.naturalWidth;
        const height = ratio > aspectRatio ? image.naturalHeight : image.naturalWidth / aspectRatio;
        return {
            x: (image.naturalWidth - width) * positionX,
            y: (image.naturalHeight - height) * positionY,
            width,
            height,
        };
    };

    const renderPreview = () => {
        if (!imageLoaded || !image.naturalWidth || !stage.clientWidth) return false;

        const maxWidth = Math.max(1, stage.clientWidth - 2);
        const maxHeight = 280;
        displayScale = Math.min(maxWidth / image.naturalWidth, maxHeight / image.naturalHeight);
        const displayWidth = Math.max(1, Math.round(image.naturalWidth * displayScale));
        const displayHeight = Math.max(1, Math.round(image.naturalHeight * displayScale));
        const pixelRatio = Math.min(2, window.devicePixelRatio || 1);
        canvas.width = Math.round(displayWidth * pixelRatio);
        canvas.height = Math.round(displayHeight * pixelRatio);
        canvas.style.width = `${displayWidth}px`;
        canvas.style.height = `${displayHeight}px`;

        const context = canvas.getContext('2d');
        if (!context) {
            setStatus('No se pudo generar la vista previa del encuadre.', true);
            return false;
        }

        context.setTransform(pixelRatio, 0, 0, pixelRatio, 0, 0);
        context.clearRect(0, 0, displayWidth, displayHeight);
        context.drawImage(image, 0, 0, displayWidth, displayHeight);
        context.fillStyle = 'rgba(15, 23, 42, 0.58)';
        context.fillRect(0, 0, displayWidth, displayHeight);

        const crop = getCrop();
        const frameX = crop.x * displayScale;
        const frameY = crop.y * displayScale;
        const frameWidth = crop.width * displayScale;
        const frameHeight = crop.height * displayScale;
        context.drawImage(
            image,
            crop.x,
            crop.y,
            crop.width,
            crop.height,
            frameX,
            frameY,
            frameWidth,
            frameHeight
        );

        context.save();
        context.beginPath();
        context.rect(frameX, frameY, frameWidth, frameHeight);
        context.clip();
        context.strokeStyle = 'rgba(255, 255, 255, 0.55)';
        context.lineWidth = 1;
        context.beginPath();
        context.moveTo(frameX + frameWidth / 3, frameY);
        context.lineTo(frameX + frameWidth / 3, frameY + frameHeight);
        context.moveTo(frameX + frameWidth * 2 / 3, frameY);
        context.lineTo(frameX + frameWidth * 2 / 3, frameY + frameHeight);
        context.stroke();
        context.restore();

        context.setLineDash([6, 4]);
        context.strokeStyle = '#ffffff';
        context.lineWidth = 2;
        context.strokeRect(frameX + 1, frameY + 1, frameWidth - 2, frameHeight - 2);
        context.setLineDash([]);

        syncPositionFields();
        stage.classList.add('has-image');
        resetButton.disabled = false;
        return true;
    };

    const renderWhenVisible = () => {
        const previewWasVisible = stage.classList.contains('has-image');
        if (renderPreview() && !previewWasVisible) {
            setStatus('La zona clara se verá en el carrusel. Arrastra para ajustar el encuadre.');
        }
    };

    const loadImage = (source, initialX = 50, initialY = 50) => {
        imageLoaded = false;
        stage.classList.remove('has-image');
        resetButton.disabled = true;
        positionX = Math.min(1, Math.max(0, Number(initialX) / 100));
        positionY = Math.min(1, Math.max(0, Number(initialY) / 100));
        if (!Number.isFinite(positionX)) positionX = 0.5;
        if (!Number.isFinite(positionY)) positionY = 0.5;
        syncPositionFields();

        image.onload = () => {
            imageLoaded = true;
            renderWhenVisible();
        };
        image.onerror = () => {
            imageLoaded = false;
            setStatus('No se pudo cargar la imagen para la vista previa.', true);
        };
        image.src = source;
    };

    fileInput.addEventListener('change', () => {
        const file = fileInput.files?.[0];
        if (!file) return;
        if (imageObjectUrl) URL.revokeObjectURL(imageObjectUrl);
        imageObjectUrl = URL.createObjectURL(file);
        loadImage(imageObjectUrl);
    });

    canvas.addEventListener('pointerdown', (event) => {
        if (!imageLoaded || (event.pointerType === 'mouse' && event.button !== 0)) return;
        event.preventDefault();
        const crop = getCrop();
        dragStart = {
            x: event.clientX,
            y: event.clientY,
            positionX,
            positionY,
            overflowX: (image.naturalWidth - crop.width) * displayScale,
            overflowY: (image.naturalHeight - crop.height) * displayScale,
        };
        stage.classList.add('is-dragging');
        canvas.setPointerCapture(event.pointerId);
    });

    canvas.addEventListener('pointermove', (event) => {
        if (!dragStart) return;
        positionX = dragStart.overflowX
            ? Math.min(1, Math.max(0, dragStart.positionX + (event.clientX - dragStart.x) / dragStart.overflowX))
            : 0.5;
        positionY = dragStart.overflowY
            ? Math.min(1, Math.max(0, dragStart.positionY + (event.clientY - dragStart.y) / dragStart.overflowY))
            : 0.5;
        renderPreview();
    });

    const stopDragging = (event) => {
        if (!dragStart) return;
        dragStart = null;
        stage.classList.remove('is-dragging');
        if (canvas.hasPointerCapture(event.pointerId)) canvas.releasePointerCapture(event.pointerId);
    };
    canvas.addEventListener('pointerup', stopDragging);
    canvas.addEventListener('pointercancel', stopDragging);

    resetButton.addEventListener('click', () => {
        positionX = 0.5;
        positionY = 0.5;
        renderPreview();
        setStatus('Encuadre centrado. La imagen original permanece intacta.');
    });

    const resizeObserver = typeof ResizeObserver === 'undefined'
        ? null
        : new ResizeObserver(renderWhenVisible);
    resizeObserver?.observe(stage);
    window.addEventListener('resize', renderWhenVisible);
    const initialSource = editor.dataset.initialSrc;
    if (initialSource) loadImage(initialSource, editor.dataset.cropX, editor.dataset.cropY);

    if (modal) {
        modal._bannerCropCleanup = () => {
            window.removeEventListener('resize', renderWhenVisible);
            resizeObserver?.disconnect();
            if (imageObjectUrl) URL.revokeObjectURL(imageObjectUrl);
            modal._bannerCropCleanup = null;
        };
    }
};

document.addEventListener('DOMContentLoaded', function () {
    const modalElement = document.getElementById('administrarPaginaModal');
    if (!modalElement) {
        return;
    }
    modalElement.addEventListener('admin-modal-content-loaded', () => {
        if (!modalElement.querySelector('[data-banner-crop-editor]')) {
            modalElement._bannerCropCleanup?.();
        }
    });
    jQuery(modalElement).on('hidden.bs.modal', () => modalElement._bannerCropCleanup?.());

    const modal = jQuery(modalElement);
    const modalContent = modalElement.querySelector('.modal-content');

    async function loadModal(url, show = true) {
        modalContent.innerHTML = '<div class="modal-body text-center py-5"><span class="spinner-border text-primary" role="status"></span></div>';
        if (show) {
            modal.modal('show');
        }

        const response = await fetch(url, {
            headers: {'X-Requested-With': 'XMLHttpRequest'},
        });
        if (!response.ok) {
            throw new Error('No se pudo cargar el formulario solicitado.');
        }
        modalContent.innerHTML = await response.text();
        modalElement.dispatchEvent(new CustomEvent('admin-modal-content-loaded'));
    }

    document.addEventListener('click', function (event) {
        const trigger = event.target.closest('[data-modal-url]');
        if (!trigger) {
            return;
        }
        event.preventDefault();
        loadModal(trigger.dataset.modalUrl).catch((error) => {
            modalContent.innerHTML = `<div class="modal-body"><div class="alert alert-danger mb-0">${error.message}</div></div>`;
            modal.modal('show');
        });
    });

    modalElement.addEventListener('submit', async function (event) {
        const form = event.target.closest('[data-modal-form]');
        if (!form) {
            return;
        }
        event.preventDefault();
        if (form.dataset.confirm && !window.confirm(form.dataset.confirm)) {
            return;
        }

        const submitButton = form.querySelector('[type="submit"]');
        if (submitButton) {
            submitButton.disabled = true;
        }
        try {
            const response = await fetch(form.action, {
                method: 'POST',
                body: new FormData(form),
                headers: {'X-Requested-With': 'XMLHttpRequest'},
            });
            const contentType = response.headers.get('content-type') || '';
            if (contentType.includes('application/json')) {
                const result = await response.json();
                if (!response.ok || !result.ok) {
                    throw new Error('No se pudo guardar el banner.');
                }
                window.location.assign(result.redirect_url);
                return;
            }

            modalContent.innerHTML = await response.text();
            modalElement.dispatchEvent(new CustomEvent('admin-modal-content-loaded'));
        } catch (error) {
            const errorBox = document.createElement('div');
            errorBox.className = 'alert alert-danger m-3';
            errorBox.textContent = error.message;
            modalContent.prepend(errorBox);
        } finally {
            if (submitButton && document.contains(submitButton)) {
                submitButton.disabled = false;
            }
        }
    });
});
