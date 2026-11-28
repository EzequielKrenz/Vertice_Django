from django.db import migrations


VEICULOS = [
    ("Prisma Comfort", "Sedã", 12490000, 1, "Sedã com câmbio automático e foco no conforto diário."),
    ("Prisma Touring", "Sedã", 13990000, 1, "Sedã com bancos ajustáveis e acabamento interno premium."),
    ("Prisma Executive", "Sedã", 16490000, 1, "Sedã com pacote de assistência ao motorista e interior refinado."),
    ("Brava City", "Hatch", 7490000, 2, "Hatch compacto para a cidade com direção elétrica."),
    ("Brava Style", "Hatch", 8290000, 2, "Hatch com central multimídia e bancos traseiros rebatíveis."),
    ("Brava RS", "Hatch", 9990000, 2, "Hatch com acabamento esportivo e rodas de liga leve."),
    ("Atlas Urban", "SUV", 15490000, 3, "SUV com câmera de ré e posição de dirigir elevada."),
    ("Atlas Adventure", "SUV", 18990000, 3, "SUV com barras no teto e amplo espaço para bagagens."),
    ("Atlas Premium", "SUV", 20990000, 3, "SUV com teto panorâmico e pacote de conforto para viagens."),
]


def carregar(apps, schema_editor):
    Produto = apps.get_model("loja", "Produto")
    produtos = Produto.objects.using(schema_editor.connection.alias)
    for nome, categoria, preco, linha, descricao in VEICULOS:
        produtos.get_or_create(
            nome=nome,
            categoria=categoria,
            defaults={
                "preco": preco,
                "descricao": f"{descricao} Fotos ilustrativas da linha.",
                "img1": f"/imagens/veiculo-{linha}-1.webp",
                "img2": f"/imagens/veiculo-{linha}-2.webp",
                "img3": f"/imagens/veiculo-{linha}-3.webp",
            },
        )


class Migration(migrations.Migration):
    dependencies = [("loja", "0003_pagamento_confirmado")]
    operations = [migrations.RunPython(carregar, migrations.RunPython.noop)]
