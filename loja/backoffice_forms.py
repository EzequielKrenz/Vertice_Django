"""Formulários do backoffice; valores monetários no banco permanecem em centavos."""
from decimal import Decimal
from uuid import uuid4

from django import forms
from django.conf import settings
from django.core.files.storage import default_storage
from django.db import transaction

from .models import Pedido, Produto


class ProdutoBackofficeForm(forms.ModelForm):
    preco_reais = forms.DecimalField(
        label="Preço (R$)", min_value=Decimal("0.01"),
        max_value=Decimal("10000000.00"), max_digits=10, decimal_places=2,
        widget=forms.NumberInput(attrs={"step": "0.01", "min": "0.01"}),
    )
    imagem1 = forms.ImageField(label="Imagem principal", required=False)
    imagem2 = forms.ImageField(label="Segunda imagem", required=False)
    imagem3 = forms.ImageField(label="Terceira imagem", required=False)

    class Meta:
        model = Produto
        fields = ["nome", "categoria", "descricao"]
        widgets = {"descricao": forms.Textarea(attrs={"rows": 5})}

    field_order = [
        "nome", "categoria", "preco_reais", "descricao",
        "imagem1", "imagem2", "imagem3",
    ]

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        if self.instance.pk:
            self.fields["preco_reais"].initial = Decimal(self.instance.preco) / 100

    def clean(self):
        dados = super().clean()
        extensoes = {"JPEG": "jpg", "PNG": "png", "WEBP": "webp"}
        for numero in (1, 2, 3):
            imagem = dados.get(f"imagem{numero}")
            if not imagem:
                if not self.instance.pk:
                    self.add_error(f"imagem{numero}", "Envie as três imagens do veículo.")
                continue
            if imagem.size > 5 * 1024 * 1024:
                self.add_error(f"imagem{numero}", "A imagem deve ter até 5 MB.")
            elif not getattr(imagem, "image", None) or imagem.image.format not in extensoes:
                self.add_error(f"imagem{numero}", "Use JPG, PNG ou WebP.")
        return dados

    @transaction.atomic
    def save(self, commit=True):
        produto = super().save(commit=False)
        produto.preco = int(self.cleaned_data["preco_reais"] * 100)
        if not commit:
            return produto
        salvos = []
        extensoes = {"JPEG": "jpg", "PNG": "png", "WEBP": "webp"}
        try:
            for numero in (1, 2, 3):
                imagem = self.cleaned_data.get(f"imagem{numero}")
                if imagem:
                    extensao = extensoes[imagem.image.format]
                    caminho = default_storage.save(
                        f"produtos/{uuid4().hex}.{extensao}", imagem,
                    )
                    salvos.append(caminho)
                    setattr(produto, f"img{numero}", f"{settings.MEDIA_URL}{caminho}")
            produto.save()
            self.save_m2m()
            return produto
        except Exception:
            for caminho in salvos:
                default_storage.delete(caminho)
            raise


class BuscaPedidosForm(forms.Form):
    numero = forms.IntegerField(label="Número", min_value=1, required=False)
    nome = forms.CharField(label="Nome do cliente", max_length=120, required=False)
    data = forms.DateField(
        label="Data do pedido", required=False,
        input_formats=["%Y-%m-%d"], widget=forms.DateInput(attrs={"type": "date"}),
    )


class StatusPedidoForm(forms.Form):
    status = forms.ChoiceField(label="Novo status", choices=Pedido.STATUS_CHOICES)
