document.addEventListener('DOMContentLoaded', () => {
    const modal = document.getElementById('administrarPaginaModal');
    if (!modal) return;

    modal.addEventListener('admin-modal-content-loaded', () => {
        const editor = modal.querySelector('[data-banner-crop-editor="editar"]');
        if (editor) window.inicializarEditorRecorteBanner(editor);
    });
});