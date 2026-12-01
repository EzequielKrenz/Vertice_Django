from io import BytesIO

import qrcode
from barcode import Code128
from barcode.writer import SVGWriter
from qrcode.image.svg import SvgPathFillImage


LIMITES_PARCELAS = {"Pix": 3, "Boleto": 1, "Cartão": 24}
DESCONTOS_PIX = {1: 15, 2: 10, 3: 5}


def total_pagamento(subtotal, pagamento, parcelas):
    fator = 10_000
    if pagamento == "Pix":
        fator -= DESCONTOS_PIX[parcelas] * 100
    elif pagamento == "Cartão":
        fator += 25 * parcelas
    return (subtotal * fator + 5_000) // 10_000


def prestacoes(total, parcelas):
    valor, resto = divmod(total, parcelas)
    grupos = []
    if parcelas > resto:
        grupos.append((parcelas - resto, valor))
    if resto:
        grupos.append((resto, valor + 1))
    return grupos


def codigo_demo(pedido):
    if pedido.pagamento in ("Pix", "Boleto"):
        return f"DEMO-{pedido.pagamento.upper()}-{pedido.pk}-{pedido.total}"
    return ""


def imagem_codigo(pedido):
    codigo = codigo_demo(pedido)
    imagem = BytesIO()
    if pedido.pagamento == "Pix":
        qrcode.make(codigo, image_factory=SvgPathFillImage).save(imagem)
    else:
        Code128(codigo, writer=SVGWriter()).write(imagem, {"write_text": False})
    return imagem.getvalue()
