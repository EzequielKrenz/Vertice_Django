import re
from django import forms
from .pagamentos import LIMITES_PARCELAS

UFS = "AC AL AP AM BA CE DF ES GO MA MT MS MG PA PB PR PE PI RJ RN RS RO RR SC SP SE TO".split()


class FormaPagamento(forms.Form):
    pagamento = forms.ChoiceField(
        label="Forma de pagamento", choices=[(p, p) for p in LIMITES_PARCELAS], initial="Pix"
    )
    parcelas = forms.IntegerField(
        label="Número de parcelas", min_value=1, initial=1,
        error_messages={
            "min_value": "Informe pelo menos 1 parcela.",
            "invalid": "Informe um número inteiro de parcelas.",
        },
        help_text=(
            "Pix: 15% de desconto em 1x, 10% em 2x ou 5% em 3x. "
            "Boleto à vista. Cartão em até 24x, com acréscimo de 0,25% por parcela."
        ),
    )

    def clean(self):
        dados = super().clean()
        pagamento = dados.get("pagamento")
        parcelas = dados.get("parcelas")
        if pagamento and parcelas and parcelas > LIMITES_PARCELAS[pagamento]:
            mensagens = {
                "Pix": "O Pix permite no máximo 3 parcelas.",
                "Boleto": "Escolha uma parcela para o boleto.",
                "Cartão": "O cartão permite no máximo 24 parcelas.",
            }
            self.add_error("parcelas", mensagens[pagamento])
        return dados


class Compra(FormaPagamento):
    field_order = ["nome", "cpf", "email", "cep", "rua", "numero", "bairro", "cidade", "uf", "pagamento", "parcelas"]
    nome = forms.CharField(label="Nome completo", min_length=3, max_length=120)
    cpf = forms.CharField(label="CPF", max_length=14)
    email = forms.EmailField(
        label="E-mail", error_messages={"invalid": "Informe um endereço de e-mail válido."}
    )
    cep = forms.CharField(label="CEP", max_length=9)
    rua = forms.CharField(label="Rua ou avenida", max_length=120)
    numero = forms.CharField(label="Número", max_length=20)
    bairro = forms.CharField(max_length=120)
    cidade = forms.CharField(max_length=120)
    uf = forms.ChoiceField(label="UF", choices=[("", "Selecione")] + [(u,u) for u in UFS])

    def clean_cpf(self):
        cpf = self.cleaned_data["cpf"]
        if re.fullmatch(r"[0-9]{3}\.[0-9]{3}\.[0-9]{3}-[0-9]{2}", cpf):
            cpf = cpf.replace(".", "").replace("-", "")
        if re.fullmatch(r"[0-9]{11}", cpf) and len(set(cpf)) > 1:
            for n in (9, 10):
                soma = sum(int(cpf[i]) * (n + 1 - i) for i in range(n))
                if (soma * 10 % 11) % 10 != int(cpf[n]):
                    break
            else:
                return cpf
        raise forms.ValidationError("CPF inválido. Confira os dígitos.")

    def clean_cep(self):
        cep = self.cleaned_data["cep"]
        if not re.fullmatch(r"[0-9]{5}-?[0-9]{3}", cep):
            raise forms.ValidationError("CEP inválido. Informe 8 dígitos, com ou sem hífen.")
        return cep.replace("-", "")
