from django.conf import settings
from django.db import migrations, models
import django.db.models.deletion


class Migration(migrations.Migration):
    dependencies = [
        ("loja", "0006_pedido_usuario"),
        migrations.swappable_dependency(settings.AUTH_USER_MODEL),
    ]

    operations = [
        migrations.AddField(
            model_name="produto",
            name="ativo",
            field=models.BooleanField(default=True, db_index=True),
        ),
        migrations.AddField(
            model_name="pedido",
            name="status",
            field=models.CharField(
                max_length=20, default="recebido",
                choices=[
                    ("recebido", "Recebido"),
                    ("preparacao", "Em preparação"),
                    ("enviado", "Enviado"),
                    ("concluido", "Concluído"),
                    ("cancelado", "Cancelado"),
                ],
            ),
        ),
        migrations.CreateModel(
            name="HistoricoStatusPedido",
            fields=[
                ("id", models.AutoField(primary_key=True, serialize=False)),
                ("status_anterior", models.CharField(max_length=20)),
                ("status_novo", models.CharField(max_length=20)),
                ("alterado_em", models.DateTimeField(auto_now_add=True)),
                ("alterado_por", models.ForeignKey(
                    on_delete=django.db.models.deletion.PROTECT,
                    related_name="alteracoes_pedidos", to=settings.AUTH_USER_MODEL,
                )),
                ("pedido", models.ForeignKey(
                    on_delete=django.db.models.deletion.CASCADE,
                    related_name="historico_status", to="loja.pedido",
                )),
            ],
            options={"ordering": ["-alterado_em", "-pk"]},
        ),
    ]
