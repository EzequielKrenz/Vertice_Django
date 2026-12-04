from django.contrib import messages
from django.contrib.auth import login
from django.contrib.auth.decorators import login_not_required
from django.contrib.auth.forms import UserCreationForm
from django.contrib.auth.views import LoginView, RedirectURLMixin
from django.db.models import Q
from django.http import Http404, HttpResponse
from django.shortcuts import get_object_or_404, redirect, render
from django.utils import timezone
from django.utils.crypto import salted_hmac
from django.views.decorators.cache import never_cache
from django.views.decorators.http import require_GET, require_POST, require_http_methods
from django.views.generic.edit import FormView
from django.urls import reverse_lazy
from django.utils.decorators import method_decorator
from .forms import Compra, FormaPagamento
from .models import Produto, Pedido
from .pagamentos import LIMITES_PARCELAS, codigo_demo, imagem_codigo, prestacoes, total_pagamento
from .servicos import buscar, calcular, registrar
from .templatetags.moeda import reais


class Entrar(LoginView):
    def form_valid(self, form):
        vincular_pedidos_da_sessao(self.request, form.get_user())
        return super().form_valid(form)


@method_decorator(login_not_required, name="dispatch")
@method_decorator(never_cache, name="dispatch")
class Cadastro(RedirectURLMixin, FormView):
    template_name = "loja/cadastro.html"
    form_class = UserCreationForm
    next_page = reverse_lazy("inicio")

    def dispatch(self, request, *args, **kwargs):
        if request.user.is_authenticated:
            return redirect(self.get_success_url())
        return super().dispatch(request, *args, **kwargs)

    def get_context_data(self, **kwargs):
        return super().get_context_data(next=self.get_redirect_url(), **kwargs)

    def form_valid(self, form):
        usuario = form.save()
        vincular_pedidos_da_sessao(self.request, usuario)
        login(self.request, usuario)
        return super().form_valid(form)


@login_not_required
@require_GET
def inicio(request):
    return render(request, "loja/inicio.html", {"produtos": Produto.objects.filter(ativo=True).order_by("id")[:3]})


@login_not_required
@require_GET
def catalogo(request):
    termo = request.GET.get("q", "")
    return render(request, "loja/catalogo.html", {"produtos": buscar(termo), "termo": termo})


@login_not_required
@require_GET
def detalhe(request, pk):
    p = get_object_or_404(Produto, pk=pk, ativo=True)
    return render(request, "loja/detalhe.html", {"p": p})


@login_not_required
@require_POST
def alterar(request, pk):
    get_object_or_404(Produto, pk=pk, ativo=True)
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
    carrinho = request.session.get("carrinho", {})
    ids = [int(pk) for pk in carrinho if str(pk).isdigit()]
    ativos = set(Produto.objects.filter(ativo=True, pk__in=ids).values_list("pk", flat=True))
    validos = {
        str(pk): qtd for pk, qtd in carrinho.items()
        if str(pk).isdigit() and int(pk) in ativos and type(qtd) is int and 1 <= qtd <= 99
    }
    if validos != carrinho:
        request.session["carrinho"] = validos
        messages.info(request, "Itens indisponíveis foram removidos do carrinho.")
    return [dict(produtoId=int(pk), quantidade=qtd) for pk, qtd in validos.items()]


@login_not_required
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
        vincular_pedidos_da_sessao(request, request.user)
        pedido = registrar(form.cleaned_data, itens, usuario=request.user)
        request.session["carrinho"] = {}
        request.session["ultimo_pedido"] = pedido.pk
        messages.success(request, "Pedido criado. Confira os dados para confirmar o pagamento.")
        return redirect("pagamento", pk=pedido.pk)
    linhas, total = calcular(itens)
    return render(request, "loja/finalizar.html", {
        "form": form, "linhas": linhas, "subtotal": total, "opcoes_pagamento": opcoes_pagamento(total),
    })


def vincular_pedidos_da_sessao(request, usuario):
    chave = request.session.session_key
    if not chave:
        return
    referencia = salted_hmac("loja.historico", chave, algorithm="sha256").hexdigest()
    Pedido.objects.filter(usuario__isnull=True).filter(
        Q(referencia_sessao=referencia)
        | Q(referencia_sessao="", pk=request.session.get("ultimo_pedido"))
    ).update(usuario=usuario, referencia_sessao="")


def pedidos_do_usuario(request):
    vincular_pedidos_da_sessao(request, request.user)
    return request.user.pedidos.all()


@require_GET
@never_cache
def historico(request):
    pedidos = pedidos_do_usuario(request).order_by("criado_em", "pk").prefetch_related("itens")
    return render(request, "loja/historico.html", {
        "pedidos": pedidos.filter(pagamento_confirmado_em__isnull=False),
        "pendentes": pedidos.filter(pagamento_confirmado_em__isnull=True),
    })


@require_http_methods(["GET", "POST"])
@never_cache
def pagamento(request, pk):
    pedido = get_object_or_404(pedidos_do_usuario(request), pk=pk)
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
    valores_parcelas = [
        valor for quantidade, valor in pedido.prestacoes for _ in range(quantidade)
    ]
    return render(request, "loja/pagamento.html", {
        "pedido": pedido, "codigo": codigo_demo(pedido), "valores_parcelas": valores_parcelas,
    })


@require_http_methods(["GET", "POST"])
@never_cache
def alterar_pagamento(request, pk):
    pedido = get_object_or_404(pedidos_do_usuario(request), pk=pk)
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
    pedido = get_object_or_404(pedidos_do_usuario(request), pk=pk)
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
        pedidos_do_usuario(request), pk=pk if pk is not None else request.session.get("ultimo_pedido")
    )
    if not pedido.pagamento_confirmado_em:
        return redirect("pagamento", pk=pedido.pk)
    return render(request, "loja/confirmacao.html", {"pedido": pedido})
