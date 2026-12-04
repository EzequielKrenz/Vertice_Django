import re
import unicodedata
from django.conf import settings
from django.db import transaction
from .models import Produto, Pedido, ItemPedido
from .pagamentos import total_pagamento


def buscar(termo):
    def chave(s):
        return "".join(
            caractere for caractere in unicodedata.normalize("NFKD", s)
            if not unicodedata.combining(caractere)
        ).casefold()
    termo = chave(termo.strip())
    return [p for p in Produto.objects.filter(ativo=True).order_by("id") if termo in chave(f"{p.nome} {p.categoria}")]


def dados_produto(p):
    return dict(id=p.pk, nome=p.nome, categoria=p.categoria, descricao=p.descricao, preco=p.preco, imagens=p.imagens)


def cadastrar(d):
    campos = {}
    for nome, minimo, limite in [("nome",2,120), ("descricao",5,1500), ("categoria",2,50)]:
        valor = d.get(nome)
        if not isinstance(valor, str) or not minimo <= len(valor.strip()) <= limite:
            raise ValueError(f"Confira o campo {nome}.")
        campos[nome] = valor.strip()
    preco = d.get("preco")
    if type(preco) is not int or not 1 <= preco <= 1000000000:
        raise ValueError("Informe o preço em centavos inteiros.")
    imagens = d.get("imagens")
    if not isinstance(imagens, list) or len(imagens) != 3:
        raise ValueError("Informe três imagens locais diferentes.")
    for caminho in imagens:
        if not isinstance(caminho, str) or not re.fullmatch(r"/imagens/[\w-]+\.(webp|png|jpe?g)", caminho, re.I) or not (settings.IMAGENS_DIR / caminho.removeprefix("/imagens/")).is_file():
            raise ValueError("Imagem local inválida.")
    if len(set(imagens)) != 3:
        raise ValueError("As imagens devem ser diferentes.")
    return Produto.objects.create(**campos, preco=preco, img1=imagens[0], img2=imagens[1], img3=imagens[2])


def calcular(itens):
    if not isinstance(itens, list) or len(itens) > 100:
        raise ValueError("Carrinho inválido.")
    quantidades = {}
    for item in itens:
        if not isinstance(item, dict):
            raise ValueError("Item inválido.")
        pk, qtd = item.get("produtoId"), item.get("quantidade")
        if type(pk) is not int or not 1 <= pk <= 2**63-1 or pk in quantidades:
            raise ValueError("Produto inválido ou repetido.")
        if type(qtd) is not int or not 1 <= qtd <= 99:
            raise ValueError("A quantidade deve estar entre 1 e 99.")
        quantidades[pk] = qtd
    produtos = Produto.objects.filter(ativo=True).in_bulk(quantidades)
    linhas = []
    for pk, qtd in quantidades.items():
        if pk not in produtos:
            raise ValueError("Veículo não encontrado.")
        produto = produtos[pk]
        linhas.append(dict(produto=produto, quantidade=qtd, subtotal=produto.preco*qtd))
    return linhas, sum(l["subtotal"] for l in linhas)


@transaction.atomic
def registrar(dados, itens, *, usuario):
    linhas, total = calcular(itens)
    if not linhas:
        raise ValueError("Seu carrinho está vazio.")
    endereco = {k:dados[k] for k in ("cep","rua","numero","bairro","cidade","uf")}
    cliente = {k:dados[k] for k in ("nome","email","cpf","pagamento","parcelas")}
    pedido = Pedido.objects.create(
        **cliente, endereco=endereco,
        total=total_pagamento(total, cliente["pagamento"], cliente["parcelas"]),
        usuario=usuario,
    )
    ItemPedido.objects.bulk_create([
        ItemPedido(pedido=pedido, produto=l["produto"], nome=l["produto"].nome,
                   quantidade=l["quantidade"], preco_unitario=l["produto"].preco) for l in linhas
    ])
    return pedido
