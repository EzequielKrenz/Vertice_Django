"""Telas e ações exclusivas da equipe administrativa."""
from functools import wraps
from datetime import datetime, time, timedelta
from decimal import Decimal, ROUND_HALF_UP

from django.contrib import messages
from django.contrib.auth.decorators import login_not_required
from django.contrib.auth.views import LoginView
from django.db import transaction
from django.db.models import Count, Sum
from django.shortcuts import get_object_or_404, redirect, render
from django.urls import reverse, reverse_lazy
from django.utils import timezone
from django.views.decorators.cache import never_cache
from django.views.decorators.http import require_GET, require_POST, require_http_methods
from django.utils.decorators import method_decorator
from django.contrib.auth.views import redirect_to_login

from .backoffice_forms import BuscaPedidosForm, ProdutoBackofficeForm, StatusPedidoForm
from .models import HistoricoStatusPedido, ItemPedido, Pedido, Produto


def equipe_obrigatoria(view):
    """Middleware de login geral não deve interceptar o login específico da equipe."""
    @wraps(view)
    def protegido(request, *args, **kwargs):
        if not request.user.is_authenticated:
            return redirect_to_login(request.get_full_path(), reverse("backoffice_login"))
        if not request.user.is_staff:
            return render(request, "loja/backoffice/sem_permissao.html", status=403)
        return view(request, *args, **kwargs)
    return login_not_required(protegido)


@method_decorator(login_not_required, name="dispatch")
@method_decorator(never_cache, name="dispatch")
class EntrarEquipe(LoginView):
    template_name = "loja/backoffice/login.html"
    next_page = reverse_lazy("backoffice_inicio")

    def form_valid(self, form):
        if not form.get_user().is_staff:
            form.add_error(None, "Este acesso é exclusivo de administradores.")
            return self.form_invalid(form)
        return super().form_valid(form)


@equipe_obrigatoria
@require_GET
def inicio(request):
    return render(request, "loja/backoffice/inicio.html", {
        "total_produtos": Produto.objects.count(),
        "ativos": Produto.objects.filter(ativo=True).count(),
        "pedidos": Pedido.objects.count(),
    })


@equipe_obrigatoria
@require_GET
def produtos(request):
    termo = request.GET.get("q", "").strip()
    lista = Produto.objects.order_by("-pk")
    if termo:
        lista = lista.filter(nome__icontains=termo)
    return render(request, "loja/backoffice/produtos.html", {
        "produtos": lista, "termo": termo,
    })


@equipe_obrigatoria
@require_http_methods(["GET", "POST"])
def produto_novo(request):
    formulario = ProdutoBackofficeForm(
        request.POST or None, request.FILES or None,
    )
    if request.method == "POST" and formulario.is_valid():
        formulario.save()
        messages.success(request, "Veículo cadastrado com sucesso.")
        return redirect("backoffice_produtos")
    return render(request, "loja/backoffice/produto_form.html", {
        "form": formulario, "titulo": "Cadastrar veículo", "produto": None,
    })


@equipe_obrigatoria
@require_http_methods(["GET", "POST"])
def produto_editar(request, pk):
    produto = get_object_or_404(Produto, pk=pk)
    formulario = ProdutoBackofficeForm(
        request.POST or None, request.FILES or None, instance=produto,
    )
    if request.method == "POST" and formulario.is_valid():
        formulario.save()  # UPDATE do objeto existente, sem duplicar registro
        messages.success(request, "Veículo atualizado com sucesso.")
        return redirect("backoffice_produtos")
    return render(request, "loja/backoffice/produto_form.html", {
        "form": formulario, "titulo": "Editar veículo", "produto": produto,
    })


@equipe_obrigatoria
@require_POST
def produto_alternar(request, pk):
    produto = get_object_or_404(Produto, pk=pk)
    produto.ativo = not produto.ativo
    produto.save(update_fields=["ativo"])
    messages.success(
        request, "Veículo publicado." if produto.ativo else "Veículo ocultado do catálogo.",
    )
    return redirect("backoffice_produtos")


@equipe_obrigatoria
@require_GET
def pedidos(request):
    busca = BuscaPedidosForm(request.GET or None)
    lista = Pedido.objects.select_related("usuario").prefetch_related("itens").order_by("-criado_em", "-pk")
    if busca.is_valid():
        filtros = busca.cleaned_data
        if filtros["numero"]:
            lista = lista.filter(pk=filtros["numero"])
        if filtros["nome"]:
            lista = lista.filter(nome__icontains=filtros["nome"])
        if filtros["data"]:
            inicio_dia = timezone.make_aware(datetime.combine(filtros["data"], time.min))
            fim_dia = timezone.make_aware(datetime.combine(filtros["data"] + timedelta(days=1), time.min))
            lista = lista.filter(criado_em__gte=inicio_dia, criado_em__lt=fim_dia)
    elif request.GET:
        lista = lista.none()
    return render(request, "loja/backoffice/pedidos.html", {
        "pedidos": lista, "busca": busca,
    })


@equipe_obrigatoria
@never_cache
@require_http_methods(["GET", "POST"])
def pedido_detalhe(request, pk):
    pedido = get_object_or_404(
        Pedido.objects.prefetch_related("itens", "historico_status__alterado_por"),
        pk=pk,
    )
    form = StatusPedidoForm(
        request.POST or None, initial={"status": pedido.status},
    )
    if request.method == "POST" and form.is_valid():
        with transaction.atomic():
            bloqueado = get_object_or_404(Pedido.objects.select_for_update(), pk=pk)
            anterior = bloqueado.status
            novo = form.cleaned_data["status"]
            if novo != anterior:
                bloqueado.status = novo
                bloqueado.save(update_fields=["status"])
                HistoricoStatusPedido.objects.create(
                    pedido=bloqueado, status_anterior=anterior,
                    status_novo=novo, alterado_por=request.user,
                )
                messages.success(request, "Status atualizado e registrado no histórico.")
            else:
                messages.info(request, "O pedido já estava nesse status.")
        return redirect("backoffice_pedido", pk=pk)
    return render(request, "loja/backoffice/pedido_detalhe.html", {
        "pedido": pedido, "form": form,
    })


@equipe_obrigatoria
@require_GET
def etiqueta(request, pk):
    pedido = get_object_or_404(Pedido.objects.prefetch_related("itens"), pk=pk)
    return render(request, "loja/backoffice/etiqueta.html", {"pedido": pedido})


MESES = (
    (1, "Janeiro"), (2, "Fevereiro"), (3, "Março"), (4, "Abril"),
    (5, "Maio"), (6, "Junho"), (7, "Julho"), (8, "Agosto"),
    (9, "Setembro"), (10, "Outubro"), (11, "Novembro"), (12, "Dezembro"),
)


@equipe_obrigatoria
@require_GET
def metricas(request):
    agora = timezone.localtime()
    try:
        ano = int(request.GET.get("ano", agora.year))
        mes = int(request.GET.get("mes", agora.month))
    except (TypeError, ValueError):
        ano, mes = agora.year, agora.month
    if not 2000 <= ano <= 2100:
        ano = agora.year
    if not 1 <= mes <= 12:
        mes = agora.month
    periodo = request.GET.get("periodo", "mensal")
    if periodo not in ("mensal", "anual"):
        periodo = "mensal"

    # Receita e quantidade vendida incluem somente pagamentos confirmados e não cancelados.
    # Intervalos locais convertidos pelo Django para UTC, sem CONVERT_TZ no MySQL.
    primeiro_mes = mes if periodo == "mensal" else 1
    inicio_periodo = timezone.make_aware(datetime(ano, primeiro_mes, 1))
    if periodo == "anual" or mes == 12:
        fim_periodo = timezone.make_aware(datetime(ano + 1, 1, 1))
    else:
        fim_periodo = timezone.make_aware(datetime(ano, mes + 1, 1))
    vendas = Pedido.objects.filter(
        pagamento_confirmado_em__gte=inicio_periodo,
        pagamento_confirmado_em__lt=fim_periodo,
    ).exclude(status="cancelado")
    totais = vendas.aggregate(
        quantidade_pedidos=Count("pk"), faturamento=Sum("total"),
    )
    quantidade_pedidos = totais["quantidade_pedidos"]
    faturamento = int(totais["faturamento"] or 0)
    itens_vendidos = (
        ItemPedido.objects.filter(pedido__in=vendas).aggregate(
            quantidade=Sum("quantidade"),
        )["quantidade"] or 0
    )
    ticket_medio = int((Decimal(faturamento) / quantidade_pedidos).quantize(Decimal("1"), rounding=ROUND_HALF_UP)) if quantidade_pedidos else 0
    return render(request, "loja/backoffice/metricas.html", {
        "periodo": periodo, "ano": ano, "mes": mes,
        "anos": range(agora.year - 4, agora.year + 2), "meses": MESES,
        "quantidade_pedidos": quantidade_pedidos,
        "itens_vendidos": itens_vendidos,
        "faturamento": faturamento, "ticket_medio": ticket_medio,
    })
