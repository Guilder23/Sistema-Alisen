/* ============================================================================
   DETALLE_PRODUCTO_MAYORISTA.JS - Lógica de detalle de producto mayorista
   ============================================================================ */

document.addEventListener('DOMContentLoaded', () => {
    const key = 'alicen_cart_mayorista';
    const detailForm = document.getElementById('detailMayoristaForm');
    const quantityInput = document.getElementById('detailMayoristaQuantity');
    const btnMayoristaQtyMinus = document.getElementById('btnMayoristaQtyMinus');
    const btnMayoristaQtyPlus = document.getElementById('btnMayoristaQtyPlus');
    const productId = document.getElementById('detailMayoristaProductId')?.value;
    const productName = document.getElementById('detailMayoristaProductName')?.value;
    const productPrice = parseFloat(document.getElementById('detailMayoristaProductPrice')?.value || '0');
    const productImage = document.getElementById('detailMayoristaProductImage')?.value;
    const minimum = parseInt(document.getElementById('detailMayoristaMinimum')?.value || '1', 10);
    const parsedStock = parseInt(document.getElementById('detailMayoristaStock')?.value, 10);
    const defaultStock = (Number.isFinite(parsedStock) && parsedStock > 0) ? parsedStock : 9999;
    const whatsappButton = document.getElementById('detailMayoristaWhatsappButton');

    // Stepper de Cantidad Mayorista por lote
    if (btnMayoristaQtyMinus && quantityInput) {
        btnMayoristaQtyMinus.addEventListener('click', () => {
            let val = parseInt(quantityInput.value, 10) || minimum;
            if (val - minimum >= minimum) {
                quantityInput.value = val - minimum;
            } else {
                quantityInput.value = minimum;
            }
        });
    }

    if (btnMayoristaQtyPlus && quantityInput) {
        btnMayoristaQtyPlus.addEventListener('click', () => {
            let val = parseInt(quantityInput.value, 10) || minimum;
            if (val + minimum <= defaultStock) {
                quantityInput.value = val + minimum;
            }
        });
    }

    const getCart = () => {
        try { return JSON.parse(localStorage.getItem(key) || '{}'); } catch { return {}; }
    };

    const saveCart = (cart) => {
        localStorage.setItem(key, JSON.stringify(cart));
        window.dispatchEvent(new Event('cartUpdated'));
    };

    const mostrarToast = (mensaje, tipo = 'success', titulo = '') => {
        const toast = document.createElement('div');
        toast.className = `toast-notification toast-${tipo}`;
        const iconClass = tipo === 'success' ? 'fa-check' : 'fa-exclamation-triangle';
        const titleText = titulo || (tipo === 'success' ? '¡Mayorista Agregado!' : 'Atención');
        toast.innerHTML = `
            <div class="toast-icon"><i class="fas ${iconClass}"></i></div>
            <div class="toast-text">
                <strong>${titleText}</strong>
                <small>${mensaje}</small>
            </div>
        `;
        document.body.appendChild(toast);
        setTimeout(() => {
            toast.classList.add('toast-hide');
            setTimeout(() => toast.remove(), 350);
        }, 2800);
    };

    const addToCart = (quantity) => {
        if (!productId || !productName || !productPrice || quantity < minimum) return;
        const cart = getCart();
        const itemKey = String(productId);
        const existing = cart[itemKey] || {};
        const newQuantity = Math.min(defaultStock, (existing.cantidad || 0) + quantity);

        cart[itemKey] = {
            id: productId,
            nombre: productName,
            precio: productPrice,
            cantidad: newQuantity,
            foto: productImage,
            unidades_por_mayor: minimum,
            stock: defaultStock
        };

        saveCart(cart);
        mostrarToast(`Se agregaron ${quantity} unidades de "${productName}" al carrito mayorista.`, 'success', '¡Mayorista!');
    };

    detailForm?.addEventListener('submit', (e) => {
        e.preventDefault();
        const quantity = parseInt(quantityInput?.value || String(minimum), 10);
        if (isNaN(quantity) || quantity < minimum) {
            mostrarToast(`La cantidad mínima para este producto es de ${minimum} unidades.`, 'error', 'Mínimo requerido');
            return;
        }
        addToCart(quantity);
    });

    whatsappButton?.addEventListener('click', () => {
        const quantity = parseInt(quantityInput?.value || String(minimum), 10);
        if (isNaN(quantity) || quantity < minimum) {
            mostrarToast(`La cantidad mínima para este producto es de ${minimum} unidades.`, 'error', 'Mínimo requerido');
            return;
        }
        const total = (quantity * productPrice).toFixed(2);
        const message = encodeURIComponent(
            `Hola 👋, deseo realizar un pedido MAYORISTA del siguiente producto:\n\n` +
            `📦 *Producto:* ${productName}\n` +
            `🔢 *Cantidad:* ${quantity} unidades (Mínimo: ${minimum})\n` +
            `💰 *Precio mayorista:* Bs ${productPrice.toFixed(2)} c/u\n` +
            `💵 *Total mayorista:* Bs ${total}\n\n` +
            `Por favor, ¿me confirman disponibilidad de stock y coordinación de despacho?`
        );
        window.open(`https://wa.me/59168504229?text=${message}`, '_blank');
    });

    // Acordeón de Descripción
    const descToggle = document.querySelector('.description-toggle-btn');
    const descBody = document.querySelector('.description-body-content');
    if (descToggle && descBody) {
        descToggle.addEventListener('click', () => {
            const isOpen = descBody.classList.contains('open');
            descToggle.classList.toggle('active', !isOpen);
            descBody.classList.toggle('open', !isOpen);
            descToggle.setAttribute('aria-expanded', !isOpen);
        });
    }

    // Galería
    const galleryMainMedia = document.getElementById('galleryMainMedia');
    const galleryThumbs = document.getElementById('galleryThumbs');
    const thumbsRail = galleryThumbs?.closest('.gallery-thumbs-rail');
    const scrollUpButton = thumbsRail?.querySelector('[data-gallery-scroll="up"]');
    const scrollDownButton = thumbsRail?.querySelector('[data-gallery-scroll="down"]');
    let pointerOffset = null;

    const updatePointerScrollControls = () => {
        if (!galleryThumbs || !thumbsRail) return;
        const canScroll = thumbsRail.classList.contains('has-overflow') && pointerOffset !== null;
        const canScrollUp = canScroll && galleryThumbs.scrollTop > 1;
        const canScrollDown = canScroll
            && galleryThumbs.scrollTop + galleryThumbs.clientHeight < galleryThumbs.scrollHeight - 1;
        thumbsRail.classList.toggle('show-scroll-up', canScrollUp && pointerOffset <= 64);
        thumbsRail.classList.toggle('show-scroll-down', canScrollDown && pointerOffset >= thumbsRail.clientHeight - 64);
    };

    const updateThumbScrollControls = () => {
        if (!galleryThumbs || !thumbsRail) return;
        const hasOverflow = window.matchMedia('(min-width: 1200px)').matches
            && galleryThumbs.scrollHeight > galleryThumbs.clientHeight + 1;
        thumbsRail.classList.toggle('has-overflow', hasOverflow);
        if (scrollUpButton) {
            scrollUpButton.disabled = !hasOverflow || galleryThumbs.scrollTop <= 1;
        }
        if (scrollDownButton) {
            scrollDownButton.disabled = !hasOverflow
                || galleryThumbs.scrollTop + galleryThumbs.clientHeight >= galleryThumbs.scrollHeight - 1;
        }
        updatePointerScrollControls();
    };

    thumbsRail?.addEventListener('pointermove', (event) => {
        if (event.pointerType === 'touch') return;
        pointerOffset = event.clientY - thumbsRail.getBoundingClientRect().top;
        updatePointerScrollControls();
    });
    thumbsRail?.addEventListener('pointerleave', () => {
        pointerOffset = null;
        updatePointerScrollControls();
    });
    scrollUpButton?.addEventListener('click', () => {
        galleryThumbs.scrollBy({ top: -Math.max(120, galleryThumbs.clientHeight * 0.75), behavior: 'smooth' });
    });
    scrollDownButton?.addEventListener('click', () => {
        galleryThumbs.scrollBy({ top: Math.max(120, galleryThumbs.clientHeight * 0.75), behavior: 'smooth' });
    });
    galleryThumbs?.addEventListener('scroll', updateThumbScrollControls, { passive: true });
    window.addEventListener('resize', updateThumbScrollControls);
    updateThumbScrollControls();

    const showImage = (src, alt) => {
        if (!galleryMainMedia) return;
        galleryMainMedia.innerHTML = `<img src="${src}" alt="${alt || 'Producto Mayorista'}" id="galleryMainImage" class="gallery-main-img">`;
    };

    const showVideo = (src) => {
        if (!galleryMainMedia) return;
        const sep = src.includes('?') ? '&' : '?';
        galleryMainMedia.innerHTML = `<iframe src="${src}${sep}rel=0&autoplay=1" style="width:100%; aspect-ratio:16/9; border:0; border-radius:12px;" allow="accelerometer; autoplay; clipboard-write; encrypted-media; gyroscope; picture-in-picture" allowfullscreen loading="lazy" referrerpolicy="strict-origin-when-cross-origin" title="Video mayorista"></iframe>`;
    };

    galleryThumbs?.querySelectorAll('.gallery-thumb-item').forEach((thumb) => {
        thumb.addEventListener('click', () => {
            galleryThumbs.querySelectorAll('.gallery-thumb-item').forEach(t => t.classList.remove('active'));
            thumb.classList.add('active');
            const type = thumb.dataset.type;
            const src = thumb.dataset.src;
            if (type === 'video') {
                showVideo(src);
            } else {
                showImage(src, thumb.querySelector('img')?.alt);
            }
        });
    });

    // Zoom de la imagen principal: hover en PC, toque y arrastre en celular
    (function initProductZoom() {
    const wrap = document.getElementById('galleryMainWrap');
    if (!wrap) return;

    const getImage = () => wrap.querySelector('.gallery-main-img');
    const setOrigin = (img, clientX, clientY) => {
        const rect = wrap.getBoundingClientRect();
        const x = Math.min(100, Math.max(0, ((clientX - rect.left) / rect.width) * 100));
        const y = Math.min(100, Math.max(0, ((clientY - rect.top) / rect.height) * 100));
        img.style.transformOrigin = `${x}% ${y}%`;
    };
    const resetZoom = () => {
        wrap.classList.remove('is-zoomed', 'is-panning');
        const img = getImage();
        if (img) img.style.transformOrigin = '50% 50%';
    };

    // En escritorio, el zoom se activa al hacer clic para evitar ampliaciones accidentales.
    wrap.addEventListener('click', (e) => {
        if (e.pointerType !== 'mouse' || !e.target.closest('.gallery-main-img')) return;
        const img = getImage();
        if (!img) return;
        if (wrap.classList.contains('is-zoomed')) {
            resetZoom();
        } else {
            setOrigin(img, e.clientX, e.clientY);
            wrap.classList.add('is-zoomed');
        }
    });

    // Táctil (celular): tocar alterna el zoom y arrastrar mueve la imagen ampliada
    let moved = false;
    wrap.addEventListener('touchstart', (e) => {
        moved = false;
        if (wrap.classList.contains('is-zoomed') && e.touches.length === 1) {
            wrap.classList.add('is-panning');
        }
    }, { passive: true });
    wrap.addEventListener('touchmove', (e) => {
        const img = getImage();
        if (!img || !wrap.classList.contains('is-zoomed') || e.touches.length !== 1) return;
        moved = true;
        setOrigin(img, e.touches[0].clientX, e.touches[0].clientY);
        e.preventDefault();
    }, { passive: false });
    wrap.addEventListener('touchend', (e) => {
        wrap.classList.remove('is-panning');
        const img = getImage();
        if (moved || !img || !e.target.closest('.gallery-main-img')) return;
        e.preventDefault();
        if (wrap.classList.contains('is-zoomed')) {
            resetZoom();
        } else {
            const touch = e.changedTouches[0];
            setOrigin(img, touch.clientX, touch.clientY);
            wrap.classList.add('is-zoomed');
        }
    });

    // Al cambiar de miniatura se reinicia el zoom
    const thumbs = document.getElementById('galleryThumbs');
    thumbs?.addEventListener('click', resetZoom);
    })();
});
