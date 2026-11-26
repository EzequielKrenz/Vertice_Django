from django.contrib import messages
from django.shortcuts import get_object_or_404, redirect, render
from django.views.decorators.http import require_GET, require_POST, require_http_methods
from .forms import Compra
from .models import Produto, Pedido
from .servicos import buscar, calcular, registrar


@require_GET
def inicio(request):
    return render(request, "inicio.html", {"produtos": Produto.objects.order_by("id")[:3]})


@require_GET
def catalogo(request):
    termo = request.GET.get("q", "")
    return render(request, "catalogo.html", {"produtos": buscar(termo), "termo": termo})


@require_GET
def detalhe(request, pk):
    p = get_object_or_404(Produto, pk=pk)
    return render(request, "detalhe.html", {"p": p})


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
    return render(request, "carrinho.html", {"linhas": linhas, "total": total})


@require_http_methods(["GET", "POST"])
def finalizar(request):
    itens = itens_sessao(request)
    if not itens:
        messages.info(request, "Seu carrinho está vazio.")
        return redirect("carrinho")
    form = Compra(request.POST if request.method == "POST" else None)
    if request.method == "POST" and form.is_valid():
        pedido = registrar(form.cleaned_data, itens)
        request.session["carrinho"] = {}
        request.session["ultimo_pedido"] = pedido.pk
        return redirect("confirmacao")
    linhas, total = calcular(itens)
    return render(request, "finalizar.html", {"form": form, "linhas": linhas, "total": total})


@require_GET
def confirmacao(request):
    pedido = get_object_or_404(Pedido, pk=request.session.get("ultimo_pedido"))
    return render(request, "confirmacao.html", {"pedido": pedido})
