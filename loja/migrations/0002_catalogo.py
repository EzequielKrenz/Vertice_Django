from django.db import migrations

def carregar(apps, schema_editor):
    Produto = apps.get_model("loja", "Produto")
    for i, (nome, categoria, preco, descricao) in enumerate([
        ("Prisma GT","Sedã",14990000,"Sedã de perfil esportivo com acabamento grafite, câmbio automático e espaço para cinco pessoas."),
        ("Brava Sport","Hatch",8990000,"Hatch compacto em laranja metálico, com direção elétrica e bancos traseiros rebatíveis."),
        ("Atlas Cross","SUV",17990000,"SUV branco com posição de dirigir elevada, câmbio automático e amplo porta-malas.")
    ], 1):
        imagens = {f"img{n}":f"/imagens/veiculo-{i}-{n}.webp" for n in (1,2,3)}
        Produto.objects.create(nome=nome, categoria=categoria, preco=preco, descricao=descricao, **imagens)

class Migration(migrations.Migration):
    dependencies = [("loja", "0001_initial")]
    operations = [migrations.RunPython(carregar, migrations.RunPython.noop)]
