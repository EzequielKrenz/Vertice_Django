from django.contrib import messages
from django.db.models import Q
from django.http import Http404, HttpResponse
from django.shortcuts import get_object_or_404, redirect, render
from django.utils import timezone
from django.utils.crypto import salted_hmac
from django.views.decorators.cache import never_cache
from django.views.decorators.http import require_GET, require_POST, require_http_methods
from .forms import Compra, FormaPagamento
from .models import Produto, Pedido
from .pagamentos import LIMITES_PARCELAS, codigo_demo, imagem_codigo, prestacoes, total_pagamento
from .servicos import buscar, calcular, registrar
from .templatetags.moeda import reais


@require_GET
def inicio(request):
    return render(request, "loja/inicio.html", {"produtos": Produto.objects.order_by("id")[:3]})


@require_GET
def catalogo(request):
    termo = request.GET.get("q", "")
    return render(request, "loja/catalogo.html", {"produtos": buscar(termo), "termo": termo})


@require_GET
def detalhe(request, pk):
    p = get_object_or_404(Produto, pk=pk)
    return render(request, "loja/detalhe.html", {"p": p})


@require_POST
def alterar(request, pk):
    get_object_or_404(Produto, pk=pk)
    carrinho = request.session.get("carrinho", {})
    chave = str(pk)
    acao = request.POST.get("acao")
    if acao == "remover":
        carrinho.pop(chave, None)
        aviso = "Veículo removido do carrinho."
    else:
        try:
            quantidade = int(request.POST.get("quantidade", ""))
            if quantidade < 1 or acao not in ("adicionar", "atualizar"):
                raise ValueError
            if acao == "adicionar":
                quantidade += carrinho.get(chave, 0)
            if quantidade > 99:
                raise ValueError
        except ValueError:
            messages.error(request, "Informe de 1 a 99 unidades por veículo.")
            return redirect("detalhe", pk=pk) if acao == "adicionar" else redirect("carrinho")
        carrinho[chave] = quantidade
        aviso = "Veículo adicionado ao carrinho." if acao == "adicionar" else "Quantidade atualizada."
    request.session["carrinho"] = carrinho
    messages.success(request, aviso)
    return redirect("carrinho")


def itens_sessao(request):
    return [dict(produtoId=int(pk), quantidade=q) for pk,q in request.session.get("carrinho", {}).items()]


@require_GET
def carrinho(request):
    linhas, total = calcular(itens_sessao(request))
    return render(request, "loja/carrinho.html", {"linhas": linhas, "total": total})


def opcoes_pagamento(subtotal):
    opcoes = {}
    for pagamento, limite in LIMITES_PARCELAS.items():
        for parcelas in range(1, limite + 1):
            total = total_pagamento(subtotal, pagamento, parcelas)
            valores = " + ".join(
                f"{quantidade} × {reais(valor)}" for quantidade, valor in prestacoes(total, parcelas)
            )
            opcoes[f"{pagamento}:{parcelas}"] = f"{valores} · Total {reais(total)}"
    return opcoes


@require_http_methods(["GET", "POST"])
def finalizar(request):
    itens = itens_sessao(request)
    if not itens:
        messages.info(request, "Seu carrinho está vazio.")
        return redirect("carrinho")
    form = Compra(request.POST if request.method == "POST" else None)
    if request.method == "POST" and form.is_valid():
        referencia = referencia_sessao(request)
        pedido = registrar(form.cleaned_data, itens, referencia_sessao=referencia)
        Pedido.objects.filter(
            pk=request.session.get("ultimo_pedido"), referencia_sessao=""
        ).update(referencia_sessao=referencia)
        request.session["carrinho"] = {}
        request.session["ultimo_pedido"] = pedido.pk
        messages.success(request, "Pedido criado. Confira os dados para confirmar o pagamento.")
        return redirect("pagamento", pk=pedido.pk)
    linhas, total = calcular(itens)
    return render(request, "loja/finalizar.html", {
        "form": form, "linhas": linhas, "subtotal": total, "opcoes_pagamento": opcoes_pagamento(total),
    })


def referencia_sessao(request):
    chave = request.session.session_key
    if chave:
        return salted_hmac("loja.historico", chave, algorithm="sha256").hexdigest()
    return ""


def pedidos_da_sessao(request):
    referencia = referencia_sessao(request)
    if not referencia:
        return Pedido.objects.none()
    return Pedido.objects.filter(
        Q(referencia_sessao=referencia)
        | Q(referencia_sessao="", pk=request.session.get("ultimo_pedido"))
    )


@require_GET
@never_cache
def historico(request):
    pedidos = pedidos_da_sessao(request).order_by("criado_em", "pk")
    return render(request, "loja/historico.html", {
        "pedidos": pedidos.filter(pagamento_confirmado_em__isnull=False).prefetch_related("itens"),
        "pendentes": pedidos.filter(pagamento_confirmado_em__isnull=True),
    })


@require_http_methods(["GET", "POST"])
@never_cache
def pagamento(request, pk):
    pedido = get_object_or_404(pedidos_da_sessao(request), pk=pk)
    if pedido.pagamento_confirmado_em:
        return redirect("confirmacao_pedido", pk=pk)
    if request.method == "POST":
        selecao = f"{pedido.pagamento}:{pedido.parcelas}"
        if request.POST.get("selecao", selecao) == selecao:
            atualizado = Pedido.objects.filter(
                pk=pk, pagamento_confirmado_em__isnull=True,
                pagamento=pedido.pagamento, parcelas=pedido.parcelas,
            ).update(pagamento_confirmado_em=timezone.now())
            if atualizado:
                return redirect("confirmacao_pedido", pk=pk)
        messages.info(request, "Confira a forma de pagamento atual antes de confirmar.")
        return redirect("pagamento", pk=pk)
    return render(request, "loja/pagamento.html", {"pedido": pedido, "codigo": codigo_demo(pedido)})


@require_http_methods(["GET", "POST"])
@never_cache
def alterar_pagamento(request, pk):
    pedido = get_object_or_404(pedidos_da_sessao(request), pk=pk)
    if pedido.pagamento_confirmado_em:
        return redirect("confirmacao_pedido", pk=pk)
    form = FormaPagamento(
        request.POST if request.method == "POST" else None,
        initial={"pagamento": pedido.pagamento, "parcelas": pedido.parcelas},
    )
    subtotal = sum(item.quantidade * item.preco_unitario for item in pedido.itens.all())
    if form.is_valid():
        dados = form.cleaned_data
        total = total_pagamento(subtotal, dados["pagamento"], dados["parcelas"])
        atualizado = Pedido.objects.filter(pk=pk, pagamento_confirmado_em__isnull=True).update(
            **dados, total=total
        )
        if atualizado:
            messages.success(request, "Forma de pagamento atualizada.")
        return redirect("pagamento", pk=pk)
    return render(request, "loja/alterar_pagamento.html", {
        "pedido": pedido, "form": form, "subtotal": subtotal,
        "opcoes_pagamento": opcoes_pagamento(subtotal),
    })


@require_GET
def codigo_pagamento(request, pk):
    pedido = get_object_or_404(pedidos_da_sessao(request), pk=pk)
    if pedido.pagamento not in ("Pix", "Boleto"):
        raise Http404
    return HttpResponse(
        imagem_codigo(pedido),
        content_type="image/svg+xml",
        headers={"Cache-Control": "private, no-store"},
    )


@require_GET
@never_cache
def confirmacao(request, pk=None):
    pedido = get_object_or_404(
        pedidos_da_sessao(request), pk=pk if pk is not None else request.session.get("ultimo_pedido")
    )
    if not pedido.pagamento_confirmado_em:
        return redirect("pagamento", pk=pedido.pk)
    return render(request, "loja/confirmacao.html", {"pedido": pedido})
