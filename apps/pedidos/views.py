from django.shortcuts import render, redirect, get_object_or_404
from django.contrib.auth.decorators import login_required
from django.contrib import messages
from django.db import transaction
from django.utils import timezone
from django.http import HttpResponse, HttpResponseForbidden, JsonResponse
from django.db.models import Q
from django.core.paginator import Paginator
from io import BytesIO
from xml.sax.saxutils import escape

from .models import Pedido, DetallePedido
from apps.productos.models import Producto
from apps.usuarios.models import PerfilUsuario
from apps.inventario.models import Inventario, MovimientoInventario


def _es_rol_permitido(user):
    if not hasattr(user, 'perfil'):
        return False
    return user.perfil.rol in ['tienda', 'almacen', 'administrador']


def _perfil_tienda_canonico(perfil):
    if not perfil:
        return None
    if perfil.rol != 'tienda':
        return perfil
    if not perfil.tienda_id:
        return perfil
    return PerfilUsuario.objects.filter(rol='tienda', tienda_id=perfil.tienda_id).order_by('id').first() or perfil


def _perfil_almacen_canonico(perfil):
    if not perfil:
        return None
    if perfil.rol != 'almacen':
        return perfil
    if not perfil.almacen_id:
        return perfil
    return PerfilUsuario.objects.filter(rol='almacen', almacen_id=perfil.almacen_id).order_by('id').first() or perfil


def _obtener_proveedor_almacen_para_tienda(perfil_tienda):
    if not perfil_tienda or perfil_tienda.rol != 'tienda' or not perfil_tienda.tienda:
        return None
    almacen_id = perfil_tienda.tienda.almacen_id
    if not almacen_id:
        return None
    return PerfilUsuario.objects.filter(rol='almacen', almacen_id=almacen_id).order_by('id').first()


def _stock_disponible_almacen(producto, perfil_almacen):
    if not perfil_almacen:
        return 0

    inventario = Inventario.objects.filter(producto=producto, ubicacion=perfil_almacen).first()
    if inventario:
        return inventario.cantidad
    return producto.stock


def _ajustar_stock(*, producto, ubicacion, delta, tipo_movimiento, referencia, comentario='', usuario=None):
    inventario, _ = Inventario.objects.get_or_create(
        producto=producto,
        ubicacion=ubicacion,
        defaults={'cantidad': producto.stock if ubicacion.rol == 'almacen' else 0}
    )

    nueva_cantidad = inventario.cantidad + delta
    if nueva_cantidad < 0:
        raise ValueError(f'Stock insuficiente para {producto.nombre}. Disponible: {inventario.cantidad}')

    if ubicacion.rol == 'almacen':
        if delta < 0:
            stock_ajustado = producto.reducir_stock(abs(delta), usuario)
        else:
            stock_ajustado = producto.aumentar_stock(delta, usuario)
        if not stock_ajustado:
            raise ValueError(f'No se pudo ajustar el stock del almacén para {producto.nombre}')

    inventario.cantidad = nueva_cantidad
    inventario.save(update_fields=['cantidad', 'fecha_actualizacion'])

    MovimientoInventario.objects.create(
        producto=producto,
        ubicacion=ubicacion,
        tipo=tipo_movimiento,
        cantidad=abs(delta),
        referencia=referencia,
        comentario=comentario or referencia,
    )


def _obtener_productos_disponibles_para_pedido(proveedor):
    productos_activos = Producto.objects.filter(activo=True).order_by('nombre')
    productos_disponibles = []
    for producto in productos_activos:
        stock = _stock_disponible_almacen(producto, proveedor)
        if stock > 0:
            productos_disponibles.append({'producto': producto, 'stock': stock})
    return productos_disponibles


def _filtrar_pedidos(pedidos, buscar, estado):
    if buscar:
        pedidos = pedidos.filter(
            Q(codigo__icontains=buscar) |
            Q(estado__icontains=buscar) |
            Q(solicitante__nombre_ubicacion__icontains=buscar) |
            Q(proveedor__nombre_ubicacion__icontains=buscar) |
            Q(solicitante__usuario__username__icontains=buscar) |
            Q(proveedor__usuario__username__icontains=buscar)
        )

    estados_validos = {estado_valido for estado_valido, _ in Pedido.ESTADOS}
    if estado in estados_validos:
        pedidos = pedidos.filter(estado=estado)

    return pedidos


@login_required
def listar_pedidos(request):
    if not _es_rol_permitido(request.user):
        messages.error(request, 'No tiene permisos para acceder a pedidos')
        return redirect('dashboard')

    perfil = request.user.perfil
    pedidos_solicitados = Pedido.objects.none()
    pedidos_recibidos = Pedido.objects.none()
    proveedor = None
    productos_disponibles = []

    buscar = request.GET.get('buscar', '').strip()
    estado = request.GET.get('estado', '').strip()

    if perfil.rol == 'tienda':
        perfil_tienda = _perfil_tienda_canonico(perfil)
        pedidos_solicitados = (
            Pedido.objects.filter(solicitante=perfil_tienda)
            .select_related('solicitante', 'proveedor')
            .prefetch_related('detalles')
        )
        proveedor = _obtener_proveedor_almacen_para_tienda(perfil_tienda)
        if proveedor:
            productos_disponibles = _obtener_productos_disponibles_para_pedido(proveedor)

    elif perfil.rol == 'almacen':
        perfil_almacen = _perfil_almacen_canonico(perfil)
        pedidos_recibidos = (
            Pedido.objects.filter(proveedor=perfil_almacen)
            .select_related('solicitante', 'proveedor')
            .prefetch_related('detalles')
        )

    elif perfil.rol == 'administrador' or request.user.is_superuser:
        pedidos_solicitados = (
            Pedido.objects.all()
            .select_related('solicitante', 'proveedor')
            .prefetch_related('detalles')
        )

    pedidos_qs = pedidos_recibidos if perfil.rol == 'almacen' else pedidos_solicitados
    pedidos_qs = _filtrar_pedidos(pedidos_qs, buscar, estado)
    pedidos_qs = pedidos_qs.order_by('-fecha_solicitud')

    paginator = Paginator(pedidos_qs, 10)
    page_number = request.GET.get('page')
    page_obj = paginator.get_page(page_number)

    if perfil.rol == 'almacen':
        pedidos_recibidos = page_obj
    else:
        pedidos_solicitados = page_obj

    context = {
        'perfil': perfil,
        'pedidos_solicitados': pedidos_solicitados,
        'pedidos_recibidos': pedidos_recibidos,
        'proveedor': proveedor,
        'productos_disponibles': productos_disponibles,
        'buscar': buscar,
        'estado': estado,
        'page_obj': page_obj,
        'is_paginated': page_obj.has_other_pages(),
        'paginator': paginator,
    }
    return render(request, 'pedidos/listar.html', context)


@login_required
def descargar_reporte_pedido(request, id):
    if not _es_rol_permitido(request.user):
        return HttpResponseForbidden('No tiene permisos para descargar este pedido')

    perfil = request.user.perfil
    pedido = get_object_or_404(
        Pedido.objects.select_related('solicitante', 'proveedor'),
        id=id,
    )
    es_solicitante = (
        perfil.rol == 'tienda'
        and perfil.tienda_id
        and pedido.solicitante.tienda_id == perfil.tienda_id
    )
    es_proveedor = (
        perfil.rol == 'almacen'
        and perfil.almacen_id
        and pedido.proveedor.almacen_id == perfil.almacen_id
    )
    if not (es_solicitante or es_proveedor or perfil.rol == 'administrador' or request.user.is_superuser):
        return HttpResponseForbidden('No tiene permisos para descargar este pedido')

    from reportlab.lib import colors
    from reportlab.lib.enums import TA_CENTER, TA_LEFT
    from reportlab.lib.pagesizes import letter
    from reportlab.lib.styles import ParagraphStyle, getSampleStyleSheet
    from reportlab.lib.units import inch
    from reportlab.platypus import Paragraph, SimpleDocTemplate, Spacer, Table, TableStyle
    from apps.ventas.pdf_generator import _cargar_imagen_pdf_desde_file

    buffer = BytesIO()
    doc = SimpleDocTemplate(
        buffer,
        pagesize=letter,
        topMargin=0.3 * inch,
        bottomMargin=0.3 * inch,
        leftMargin=0.35 * inch,
        rightMargin=0.35 * inch,
    )
    elements = []
    styles = getSampleStyleSheet()
    azul = colors.HexColor('#1f2937')

    style_title = ParagraphStyle(
        'TituloDetallePedido',
        parent=styles['Heading2'],
        fontSize=18,
        leading=22,
        textColor=azul,
        alignment=TA_CENTER,
        fontName='Helvetica-Bold',
        spaceAfter=0,
    )
    style_info = ParagraphStyle(
        'InfoDetallePedido',
        parent=styles['Normal'],
        fontSize=10,
        textColor=colors.HexColor('#374151'),
        spaceAfter=4,
    )
    style_header_cell = ParagraphStyle(
        'HeaderDetallePedido',
        parent=styles['Normal'],
        fontName='Helvetica-Bold',
        fontSize=9,
        leading=11,
        alignment=TA_CENTER,
        textColor=colors.whitesmoke,
    )
    style_cell = ParagraphStyle(
        'CellDetallePedido',
        parent=styles['Normal'],
        fontName='Helvetica',
        fontSize=8,
        leading=10,
        alignment=TA_LEFT,
        textColor=colors.HexColor('#111827'),
    )
    style_cell_center = ParagraphStyle(
        'CellDetallePedidoCenter',
        parent=style_cell,
        alignment=TA_CENTER,
    )

    fecha_solicitud = timezone.localtime(pedido.fecha_solicitud).strftime('%d/%m/%Y %H:%M')
    info_general = (
        f'<b>Código:</b> {escape(pedido.codigo)}<br/>'
        f'<b>Fecha:</b> {fecha_solicitud}<br/>'
        f'<b>Tienda:</b> {escape(pedido.solicitante.nombre_ubicacion or "Tienda")}<br/>'
        f'<b>Almacén:</b> {escape(pedido.proveedor.nombre_ubicacion or "Almacén")}<br/>'
        f'<b>Estado:</b> {escape(pedido.get_estado_display())}'
    )
    logo_col_width = 1.4 * inch
    header_top = Table(
        [['', [Spacer(1, 0.55 * inch), Paragraph('Detalle del Pedido', style_title)], '']],
        colWidths=[logo_col_width, doc.width - (logo_col_width * 2), logo_col_width],
    )
    header_top.setStyle(TableStyle([
        ('VALIGN', (1, 0), (1, 0), 'MIDDLE'),
        ('ALIGN', (1, 0), (1, 0), 'CENTER'),
        ('TOPPADDING', (0, 0), (-1, -1), 0),
        ('BOTTOMPADDING', (0, 0), (-1, -1), 0),
    ]))
    elements.append(header_top)

    info_table = Table([[Paragraph(info_general, style_info)]], colWidths=[doc.width])
    info_table.setStyle(TableStyle([
        ('LEFTPADDING', (0, 0), (0, 0), 0),
        ('TOPPADDING', (0, 0), (0, 0), 10),
    ]))
    elements.append(info_table)
    elements.append(Spacer(1, 0.2 * inch))

    detalles_pedido = (
        DetallePedido.objects.filter(pedido=pedido)
        .select_related('producto')
        .order_by('producto__nombre', 'producto__codigo')
    )
    productos_por_id = {}
    for detalle in detalles_pedido:
        producto = productos_por_id.setdefault(
            detalle.producto_id,
            {'producto': detalle.producto, 'cantidad': 0},
        )
        producto['cantidad'] += detalle.cantidad
    productos = list(productos_por_id.values())
    total_unidades = sum(item['cantidad'] for item in productos)

    ancho_tabla = doc.width
    col_widths = [
        ancho_tabla * 0.10,
        ancho_tabla * 0.17,
        ancho_tabla * 0.58,
        ancho_tabla * 0.15,
    ]
    datos_tabla = [[
        Paragraph('Foto', style_header_cell),
        Paragraph('Código', style_header_cell),
        Paragraph('Nombre', style_header_cell),
        Paragraph('Cantidad', style_header_cell),
    ]]
    for item in productos:
        producto = item['producto']
        foto = _cargar_imagen_pdf_desde_file(
            producto.foto,
            width=0.35 * inch,
            height=0.35 * inch,
        )
        datos_tabla.append([
            foto,
            Paragraph(escape(producto.codigo or 'N/A'), style_cell),
            Paragraph(escape(producto.nombre or '-'), style_cell),
            Paragraph(str(item['cantidad']), style_cell_center),
        ])

    if not productos:
        datos_tabla.append([
            '',
            Paragraph('Este pedido no tiene productos registrados.', style_cell),
            '',
            '',
        ])

    tabla_detalles = Table(datos_tabla, colWidths=col_widths, repeatRows=1)
    estilo_tabla = [
        ('BACKGROUND', (0, 0), (-1, 0), azul),
        ('TEXTCOLOR', (0, 0), (-1, 0), colors.whitesmoke),
        ('ALIGN', (0, 0), (-1, 0), 'CENTER'),
        ('VALIGN', (0, 0), (-1, -1), 'MIDDLE'),
        ('ALIGN', (0, 1), (0, -1), 'CENTER'),
        ('ALIGN', (1, 1), (2, -1), 'LEFT'),
        ('ALIGN', (3, 1), (3, -1), 'CENTER'),
        ('TOPPADDING', (0, 0), (-1, 0), 8),
        ('BOTTOMPADDING', (0, 0), (-1, 0), 8),
        ('TOPPADDING', (0, 1), (-1, -1), 6),
        ('BOTTOMPADDING', (0, 1), (-1, -1), 6),
        ('LEFTPADDING', (1, 0), (-1, -1), 5),
        ('RIGHTPADDING', (1, 0), (-1, -1), 5),
        ('LEFTPADDING', (0, 0), (0, -1), 3),
        ('RIGHTPADDING', (0, 0), (0, -1), 3),
        ('GRID', (0, 0), (-1, -1), 0.6, colors.HexColor('#374151')),
        ('ROWBACKGROUNDS', (0, 1), (-1, -1), [colors.white, colors.HexColor('#f3f4f6')]),
    ]
    if not productos:
        estilo_tabla.append(('SPAN', (1, 1), (-1, 1)))
    tabla_detalles.setStyle(TableStyle(estilo_tabla))
    elements.append(tabla_detalles)
    elements.append(Spacer(1, 0.2 * inch))

    datos_totales = [
        ['Productos:', str(len(productos))],
        ['TOTAL UNIDADES:', str(total_unidades)],
    ]
    tabla_totales = Table(
        datos_totales,
        colWidths=[2.5 * inch, 1.3 * inch],
        hAlign='RIGHT',
    )
    tabla_totales.setStyle(TableStyle([
        ('ALIGN', (0, 0), (-1, -1), 'RIGHT'),
        ('FONTNAME', (0, 0), (-1, -1), 'Helvetica'),
        ('FONTSIZE', (0, 0), (-1, -1), 9),
        ('BACKGROUND', (0, -1), (-1, -1), azul),
        ('TEXTCOLOR', (0, -1), (-1, -1), colors.whitesmoke),
        ('FONTNAME', (0, -1), (-1, -1), 'Helvetica-Bold'),
        ('FONTSIZE', (0, -1), (-1, -1), 12),
        ('LEFTPADDING', (0, 0), (-1, -1), 8),
        ('RIGHTPADDING', (0, 0), (-1, -1), 8),
        ('TOPPADDING', (0, 0), (-1, -1), 5),
        ('BOTTOMPADDING', (0, 0), (-1, -1), 5),
    ]))
    elements.append(tabla_totales)

    comentario = (pedido.comentario or '').strip()
    if comentario:
        comentario_pdf = escape(comentario).replace('\r\n', '\n').replace('\r', '\n').replace('\n', '<br/>')
        style_comment_title = ParagraphStyle(
            'ComentarioPedidoTitle',
            parent=styles['Normal'],
            fontName='Helvetica-Bold',
            fontSize=10,
            leading=12,
            textColor=azul,
            spaceAfter=6,
        )
        style_comment_text = ParagraphStyle(
            'ComentarioPedidoText',
            parent=styles['Normal'],
            fontName='Helvetica',
            fontSize=9,
            leading=12,
            textColor=colors.HexColor('#111827'),
        )
        tabla_comentario = Table(
            [[Paragraph(comentario_pdf, style_comment_text)]],
            colWidths=[doc.width],
        )
        tabla_comentario.setStyle(TableStyle([
            ('BOX', (0, 0), (-1, -1), 0.8, colors.HexColor('#9ca3af')),
            ('BACKGROUND', (0, 0), (-1, -1), colors.HexColor('#f9fafb')),
            ('LEFTPADDING', (0, 0), (-1, -1), 8),
            ('RIGHTPADDING', (0, 0), (-1, -1), 8),
            ('TOPPADDING', (0, 0), (-1, -1), 8),
            ('BOTTOMPADDING', (0, 0), (-1, -1), 8),
        ]))
        elements.append(Spacer(1, 0.18 * inch))
        elements.append(Paragraph('Comentario', style_comment_title))
        elements.append(tabla_comentario)

    doc.build(elements)

    from apps.ventas.pdf_template import aplicar_plantilla_comprobante
    pdf_final = aplicar_plantilla_comprobante(buffer)

    response = HttpResponse(pdf_final.getvalue(), content_type='application/pdf')
    codigo_archivo = ''.join(
        caracter for caracter in pedido.codigo
        if caracter.isalnum() or caracter in '-_'
    )
    response['Content-Disposition'] = f'attachment; filename="pedido_{codigo_archivo}_preparacion.pdf"'
    return response


@login_required
def crear_pedido(request):
    if not hasattr(request.user, 'perfil') or request.user.perfil.rol != 'tienda':
        messages.error(request, 'Solo el personal de tienda puede crear pedidos')
        return redirect('listar_pedidos')

    if request.method != 'POST':
        return redirect('listar_pedidos')

    perfil_tienda = _perfil_tienda_canonico(request.user.perfil)
    proveedor = _obtener_proveedor_almacen_para_tienda(perfil_tienda)

    if not proveedor:
        messages.error(request, 'No se encontró almacén proveedor para su tienda')
        return redirect('listar_pedidos')

    comentario = request.POST.get('comentario', '').strip()
    productos_ids = request.POST.getlist('producto_id')
    cantidades = request.POST.getlist('cantidad')

    if not productos_ids:
        messages.error(request, 'Debe agregar al menos un producto al pedido')
        return redirect('listar_pedidos')

    try:
        with transaction.atomic():
            codigo = Pedido.generar_codigo()
            pedido = Pedido.objects.create(
                codigo=codigo,
                solicitante=perfil_tienda,
                proveedor=proveedor,
                estado='pendiente',
                comentario=comentario,
                creado_por=request.user,
            )

            items_validos = 0
            for producto_id, cantidad in zip(productos_ids, cantidades):
                if not producto_id:
                    continue
                producto = Producto.objects.filter(id=producto_id, activo=True).first()
                if not producto:
                    continue

                cantidad_int = int(cantidad)
                if cantidad_int <= 0:
                    continue

                stock_actual = _stock_disponible_almacen(producto, proveedor)
                if cantidad_int > stock_actual:
                    raise ValueError(
                        f'Cantidad inválida para {producto.nombre}. Disponible en almacén: {stock_actual}'
                    )

                DetallePedido.objects.create(
                    pedido=pedido,
                    producto=producto,
                    cantidad=cantidad_int
                )
                items_validos += 1

            if items_validos == 0:
                raise ValueError('No se agregaron productos válidos al pedido')

        messages.success(request, f'Pedido {codigo} creado exitosamente')
    except ValueError as error:
        messages.error(request, str(error))
    except Exception as error:
        messages.error(request, f'No se pudo crear el pedido: {error}')

    return redirect('listar_pedidos')

@login_required
def ver_pedido(request, id):
    messages.info(request, 'El detalle del pedido se visualiza en el modal de la lista de pedidos')
    return redirect('listar_pedidos')


@login_required
def obtener_pedido(request, id):
    pedido = get_object_or_404(Pedido.objects.prefetch_related('detalles__producto'), id=id)
    perfil = getattr(request.user, 'perfil', None)

    if not perfil:
        return JsonResponse({'error': 'No autorizado'}, status=403)

    es_solicitante = perfil.rol == 'tienda' and perfil.tienda_id and pedido.solicitante.tienda_id == perfil.tienda_id
    es_proveedor = perfil.rol == 'almacen' and perfil.almacen_id and pedido.proveedor.almacen_id == perfil.almacen_id
    es_admin = perfil.rol == 'administrador' or request.user.is_superuser

    if not (es_solicitante or es_proveedor or es_admin):
        return JsonResponse({'error': 'No autorizado'}, status=403)

    detalles = [
        {
            'codigo': detalle.producto.codigo,
            'nombre': detalle.producto.nombre,
            'cantidad': detalle.cantidad,
        }
        for detalle in pedido.detalles.all()
    ]

    return JsonResponse({
        'id': pedido.id,
        'codigo': pedido.codigo,
        'estado': pedido.estado,
        'estado_display': pedido.get_estado_display(),
        'solicitante': pedido.solicitante.nombre_ubicacion or 'Tienda',
        'proveedor': pedido.proveedor.nombre_ubicacion or 'Almacén',
        'comentario': pedido.comentario or '',
        'fecha_solicitud': timezone.localtime(pedido.fecha_solicitud).strftime('%d/%m/%Y %H:%M'),
        'detalles': detalles,
        'es_solicitante': es_solicitante,
        'es_proveedor': es_proveedor,
        'es_admin': es_admin,
        'acciones': {
            'puede_aceptar': es_proveedor and pedido.estado == 'pendiente',
            'puede_enviar': es_proveedor and pedido.estado == 'aceptado',
            'puede_recibir': es_solicitante and pedido.estado == 'enviado',
            'puede_cancelar': (es_solicitante or es_proveedor) and pedido.estado == 'pendiente',
        }
    })

@login_required
def aceptar_pedido(request, id):
    if request.method != 'POST':
        return redirect('ver_pedido', id=id)

    pedido = get_object_or_404(Pedido.objects.prefetch_related('detalles__producto'), id=id)
    perfil = getattr(request.user, 'perfil', None)

    if not perfil or perfil.rol != 'almacen' or not perfil.almacen_id or pedido.proveedor.almacen_id != perfil.almacen_id:
        messages.error(request, 'Solo el almacén proveedor puede aceptar el pedido')
        return redirect('ver_pedido', id=id)

    if pedido.estado != 'pendiente':
        messages.error(request, 'Solo se pueden aceptar pedidos pendientes')
        return redirect('ver_pedido', id=id)

    for detalle in pedido.detalles.all():
        stock_actual = _stock_disponible_almacen(detalle.producto, pedido.proveedor)
        if detalle.cantidad > stock_actual:
            messages.error(
                request,
                f'Stock insuficiente para {detalle.producto.nombre}. Disponible en almacén: {stock_actual}'
            )
            return redirect('ver_pedido', id=id)

    pedido.estado = 'aceptado'
    pedido.fecha_actualizacion = timezone.now()
    pedido.save(update_fields=['estado', 'fecha_actualizacion'])
    messages.success(request, f'Pedido {pedido.codigo} aceptado')
    return redirect('listar_pedidos')


@login_required
def enviar_pedido(request, id):
    if request.method != 'POST':
        return redirect('ver_pedido', id=id)

    pedido = get_object_or_404(Pedido.objects.prefetch_related('detalles__producto'), id=id)
    perfil = getattr(request.user, 'perfil', None)

    if not perfil or perfil.rol != 'almacen' or not perfil.almacen_id or pedido.proveedor.almacen_id != perfil.almacen_id:
        messages.error(request, 'Solo el almacén proveedor puede enviar el pedido')
        return redirect('ver_pedido', id=id)

    if pedido.estado != 'aceptado':
        messages.error(request, 'Solo se pueden enviar pedidos aceptados')
        return redirect('ver_pedido', id=id)

    try:
        with transaction.atomic():
            for detalle in pedido.detalles.all():
                stock_actual = _stock_disponible_almacen(detalle.producto, pedido.proveedor)
                if detalle.cantidad > stock_actual:
                    raise ValueError(
                        f'Stock insuficiente para {detalle.producto.nombre}. Disponible en almacén: {stock_actual}'
                    )

            for detalle in pedido.detalles.all():
                _ajustar_stock(
                    producto=detalle.producto,
                    ubicacion=pedido.proveedor,
                    delta=-detalle.cantidad,
                    tipo_movimiento='salida',
                    referencia=pedido.codigo,
                    comentario=f'Pedido enviado a {pedido.solicitante.nombre_ubicacion}',
                    usuario=request.user,
                )

            pedido.estado = 'enviado'
            pedido.save(update_fields=['estado', 'fecha_actualizacion'])

        messages.success(request, f'Pedido {pedido.codigo} enviado correctamente')
    except ValueError as error:
        messages.error(request, str(error))
    except Exception as error:
        messages.error(request, f'No se pudo enviar el pedido: {error}')

    return redirect('ver_pedido', id=id)


@login_required
def recibir_pedido(request, id):
    if request.method != 'POST':
        return redirect('ver_pedido', id=id)

    pedido = get_object_or_404(Pedido.objects.prefetch_related('detalles__producto'), id=id)
    perfil = getattr(request.user, 'perfil', None)

    if not perfil or perfil.rol != 'tienda' or not perfil.tienda_id or pedido.solicitante.tienda_id != perfil.tienda_id:
        messages.error(request, 'Solo la tienda solicitante puede recibir el pedido')
        return redirect('ver_pedido', id=id)

    if pedido.estado != 'enviado':
        messages.error(request, 'Solo se pueden recibir pedidos enviados')
        return redirect('ver_pedido', id=id)

    try:
        with transaction.atomic():
            for detalle in pedido.detalles.all():
                _ajustar_stock(
                    producto=detalle.producto,
                    ubicacion=pedido.solicitante,
                    delta=detalle.cantidad,
                    tipo_movimiento='entrada',
                    referencia=pedido.codigo,
                    comentario=f'Pedido recibido desde {pedido.proveedor.nombre_ubicacion}',
                    usuario=request.user,
                )

            pedido.estado = 'recibido'
            pedido.save(update_fields=['estado', 'fecha_actualizacion'])

        messages.success(request, f'Pedido {pedido.codigo} recibido correctamente')
    except Exception as error:
        messages.error(request, f'No se pudo recibir el pedido: {error}')

    return redirect('ver_pedido', id=id)

@login_required
def cancelar_pedido(request, id):
    if request.method != 'POST':
        return redirect('ver_pedido', id=id)

    pedido = get_object_or_404(Pedido, id=id)
    perfil = getattr(request.user, 'perfil', None)

    if not perfil:
        messages.error(request, 'No tiene permisos para cancelar este pedido')
        return redirect('ver_pedido', id=id)

    es_tienda_dueña = perfil.rol == 'tienda' and perfil.tienda_id and pedido.solicitante.tienda_id == perfil.tienda_id
    es_almacen_proveedor = perfil.rol == 'almacen' and perfil.almacen_id and pedido.proveedor.almacen_id == perfil.almacen_id

    if not (es_tienda_dueña or es_almacen_proveedor):
        messages.error(request, 'No tiene permisos para cancelar este pedido')
        return redirect('ver_pedido', id=id)

    if pedido.estado != 'pendiente':
        messages.error(request, 'Solo se pueden cancelar pedidos pendientes')
        return redirect('ver_pedido', id=id)

    pedido.estado = 'cancelado'
    pedido.save(update_fields=['estado', 'fecha_actualizacion'])
    messages.warning(request, f'Pedido {pedido.codigo} cancelado')
    return redirect('listar_pedidos')
