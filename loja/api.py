import json
from django.http import JsonResponse
from django.views.decorators.csrf import csrf_exempt
from django.views.decorators.http import require_GET, require_http_methods, require_POST
from .forms import Compra
from .models import Produto
from .servicos import buscar, cadastrar, calcular, dados_produto, registrar


def objeto(request):
    if request.content_type != "application/json":
        raise ValueError("Envie o corpo em application/json.")
    try:
        dados = json.loads(request.body)
    except (ValueError, UnicodeError):
        raise ValueError("JSON inválido.")
    if not isinstance(dados, dict):
        raise ValueError("Envie um objeto JSON.")
    return dados


# Consulta pública; cadastro exclusivo da equipe e protegido contra CSRF.
@require_http_methods(["GET","POST"])
def produtos(request):
    if request.method == "GET":
        return JsonResponse([dados_produto(p) for p in buscar(request.GET.get("q", ""))], safe=False)
    if not request.user.is_authenticated or not request.user.is_staff:
        return JsonResponse({"erro": "Somente administradores podem cadastrar veículos."}, status=403)
    try:
        return JsonResponse(dados_produto(cadastrar(objeto(request))), status=201)
    except ValueError as erro:
        return JsonResponse({"erro": str(erro)}, status=400)


@require_GET
def produto(request, pk):
    p = Produto.objects.filter(pk=pk, ativo=True).first()
    if p is None:
        return JsonResponse({"erro":"Veículo não encontrado."}, status=404)
    return JsonResponse(dados_produto(p))


@csrf_exempt
@require_POST
def carrinho(request):
    try:
        linhas, total = calcular(objeto(request).get("itens"))
        return JsonResponse({"itens": [{**l, "produto": dados_produto(l["produto"])} for l in linhas], "total": total})
    except ValueError as erro:
        return JsonResponse({"erro": str(erro)}, status=400)


@require_POST
def pedidos(request):
    try:
        dados = objeto(request)
        for campo in Compra.base_fields:
            if campo != "parcelas" and not isinstance(dados.get(campo), str):
                raise ValueError(f"Confira o campo {campo}.")
        if type(dados.get("parcelas")) is not int:
            raise ValueError("Informe um número inteiro de parcelas.")
        form = Compra(dados)
        if not form.is_valid():
            return JsonResponse({"erro":next(iter(form.errors.values()))[0], "campos":form.errors.get_json_data()},status=400)
        pedido = registrar(form.cleaned_data, dados.get("itens"), usuario=request.user)
        return JsonResponse({"id":pedido.pk, "total":pedido.total}, status=201)
    except ValueError as erro:
        return JsonResponse({"erro": str(erro)}, status=400)
