from django import template
register = template.Library()

@register.filter
def reais(centavos):
    inteiro, resto = divmod(centavos, 100)
    return "R$ " + f"{inteiro:,}".replace(",", ".") + f",{resto:02d}"
