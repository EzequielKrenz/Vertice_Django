from io import BytesIO

import qrcode
from barcode import Code128
from barcode.writer import SVGWriter
from qrcode.image.svg import SvgPathFillImage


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
