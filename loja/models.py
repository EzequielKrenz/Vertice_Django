from django.conf import settings
from django.db import models
from .pagamentos import prestacoes


class Produto(models.Model):
    nome = models.CharField(max_length=120)
    descricao = models.TextField()
    categoria = models.CharField(max_length=50)
    preco = models.PositiveBigIntegerField()  # Centavos
    img1 = models.CharField(max_length=200)
    img2 = models.CharField(max_length=200)
    img3 = models.CharField(max_length=200)
    ativo = models.BooleanField(default=True, db_index=True)

    @property
    def imagens(self):
        return [self.img1, self.img2, self.img3]


class Pedido(models.Model):
    STATUS_CHOICES = [
        ("recebido", "Recebido"),
        ("preparacao", "Em preparação"),
        ("enviado", "Enviado"),
        ("concluido", "Concluído"),
        ("cancelado", "Cancelado"),
    ]
    status = models.CharField(max_length=20, choices=STATUS_CHOICES, default="recebido")
    usuario = models.ForeignKey(
        settings.AUTH_USER_MODEL, null=True, blank=True,
        on_delete=models.SET_NULL, related_name="pedidos",
    )
    criado_em = models.DateTimeField(auto_now_add=True)
    nome = models.CharField(max_length=120)
    email = models.EmailField()
    cpf = models.CharField(max_length=11)
    endereco = models.JSONField()
    pagamento = models.CharField(max_length=10)
    parcelas = models.PositiveSmallIntegerField()
    total = models.PositiveBigIntegerField()
    pagamento_confirmado_em = models.DateTimeField(null=True, blank=True)
    referencia_sessao = models.CharField(max_length=64, blank=True, db_index=True)

    @property
    def prestacoes(self):
        return prestacoes(self.total, self.parcelas)


class ItemPedido(models.Model):
    pedido = models.ForeignKey(Pedido, related_name="itens", on_delete=models.CASCADE)
    produto = models.ForeignKey(Produto, on_delete=models.PROTECT)
    nome = models.CharField(max_length=120)
    quantidade = models.PositiveSmallIntegerField()
    preco_unitario = models.PositiveBigIntegerField()

    class Meta:
        constraints = [models.UniqueConstraint(fields=["pedido", "produto"], name="um_produto_por_pedido")]


class HistoricoStatusPedido(models.Model):
    id = models.AutoField(primary_key=True)
    pedido = models.ForeignKey(
        Pedido, related_name="historico_status", on_delete=models.CASCADE,
    )
    status_anterior = models.CharField(max_length=20)
    status_novo = models.CharField(max_length=20)
    alterado_por = models.ForeignKey(
        settings.AUTH_USER_MODEL, related_name="alteracoes_pedidos", on_delete=models.PROTECT,
    )
    alterado_em = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["-alterado_em", "-pk"]
