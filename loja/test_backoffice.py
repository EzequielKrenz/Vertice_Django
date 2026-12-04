"""Testes de regressão das exigências do Projeto #2."""
from io import BytesIO
from tempfile import TemporaryDirectory

from django.contrib.auth import get_user_model
from django.core.files.uploadedfile import SimpleUploadedFile
from django.test import Client, TestCase, override_settings
from django.utils import timezone
from PIL import Image

from .models import HistoricoStatusPedido, ItemPedido, Pedido, Produto


class BackofficeTests(TestCase):
    @classmethod
    def setUpTestData(cls):
        cls.administrador = get_user_model().objects.create_user(
            username="admin-teste", password="SenhaForte!12345", is_staff=True,
        )
        cls.cliente = get_user_model().objects.create_user(
            username="cliente-teste", password="SenhaForte!12345",
        )

    def setUp(self):
        self.diretorio = TemporaryDirectory()
        self.addCleanup(self.diretorio.cleanup)
        configuracao = override_settings(MEDIA_ROOT=self.diretorio.name)
        configuracao.enable()
        self.addCleanup(configuracao.disable)

    @staticmethod
    def imagem(nome):
        buffer = BytesIO()
        Image.new("RGB", (40, 24), "red").save(buffer, format="PNG")
        return SimpleUploadedFile(
            nome, buffer.getvalue(), content_type="image/png",
        )

    def autenticar_equipe(self):
        self.client.force_login(self.administrador)

    def novo_pedido(self, *, status="recebido", confirmado=True, total=12500000):
        pedido = Pedido.objects.create(
            usuario=self.cliente, nome="Joana Souza", email="joana@example.com",
            cpf="52998224725",
            endereco={
                "cep": "89580000", "rua": "Rua Central", "numero": "9",
                "bairro": "Centro", "cidade": "Fraiburgo", "uf": "SC",
            },
            pagamento="Pix", parcelas=1, total=total, status=status,
            pagamento_confirmado_em=timezone.now() if confirmado else None,
        )
        ItemPedido.objects.create(
            pedido=pedido, produto=Produto.objects.get(pk=1),
            nome="Prisma GT", quantidade=2, preco_unitario=total // 2,
        )
        return pedido

    def test_acesso_exclusivo_e_login_admin(self):
        resposta = self.client.get("/backoffice/produtos/")
        self.assertRedirects(
            resposta, "/backoffice/entrar/?next=/backoffice/produtos/",
        )
        self.client.force_login(self.cliente)
        self.assertEqual(self.client.get("/backoffice/").status_code, 403)
        self.assertEqual(self.client.get("/backoffice/metricas/").status_code, 403)
        self.client.logout()
        invalido = self.client.post("/backoffice/entrar/", {
            "username": "cliente-teste", "password": "SenhaForte!12345",
        })
        self.assertContains(invalido, "exclusivo de administradores")
        self.assertNotIn("_auth_user_id", self.client.session)
        autorizado = self.client.post("/backoffice/entrar/", {
            "username": "admin-teste", "password": "SenhaForte!12345",
        })
        self.assertRedirects(autorizado, "/backoffice/")

    def test_cria_edita_sem_duplicar_e_oculta_reabilita(self):
        self.autenticar_equipe()
        dados = {
            "nome": "Sedã Novo", "categoria": "Sedã",
            "preco_reais": "123456.78", "descricao": "Um veículo para testes.",
            "imagem1": self.imagem("frente.png"),
            "imagem2": self.imagem("lado.png"),
            "imagem3": self.imagem("tras.png"),
        }
        quantidade = Produto.objects.count()
        resposta = self.client.post("/backoffice/produtos/novo/", dados)
        self.assertRedirects(resposta, "/backoffice/produtos/")
        self.assertEqual(Produto.objects.count(), quantidade + 1)
        produto = Produto.objects.get(nome="Sedã Novo")
        self.assertEqual(produto.preco, 12345678)
        self.assertTrue(produto.img1.startswith("/media/produtos/"))
        self.assertContains(
            self.client.get(f"/backoffice/produtos/{produto.pk}/editar/"),
            "123456",
        )
        resposta = self.client.post(
            f"/backoffice/produtos/{produto.pk}/editar/",
            {
                "nome": "Sedã Editado", "categoria": "Sedã",
                "preco_reais": "110000.00", "descricao": "Descrição atualizada.",
            },
        )
        self.assertRedirects(resposta, "/backoffice/produtos/")
        self.assertEqual(Produto.objects.count(), quantidade + 1)
        produto.refresh_from_db()
        self.assertEqual(produto.nome, "Sedã Editado")
        self.assertEqual(produto.preco, 11000000)

        alternar = f"/backoffice/produtos/{produto.pk}/alternar/"
        self.assertEqual(self.client.get(alternar).status_code, 405)
        self.client.post(alternar)
        produto.refresh_from_db()
        self.assertFalse(produto.ativo)
        self.assertEqual(self.client.get(f"/veiculos/{produto.pk}/").status_code, 404)
        self.assertEqual(self.client.get(f"/api/produtos/{produto.pk}").status_code, 404)
        self.assertFalse(any(
            item["id"] == produto.pk for item in self.client.get("/api/produtos").json()
        ))
        self.assertEqual(
            self.client.post(f"/carrinho/{produto.pk}/", {
                "acao": "adicionar", "quantidade": 1,
            }).status_code, 404,
        )
        self.client.post(alternar)
        produto.refresh_from_db()
        self.assertTrue(produto.ativo)
        self.assertEqual(self.client.get(f"/veiculos/{produto.pk}/").status_code, 200)

    def test_criacao_exige_tres_imagens(self):
        self.autenticar_equipe()
        resposta = self.client.post("/backoffice/produtos/novo/", {
            "nome": "Sem imagens", "categoria": "SUV",
            "preco_reais": "99000.00", "descricao": "Descrição válida.",
        })
        self.assertEqual(resposta.status_code, 200)
        self.assertContains(resposta, "Envie as três imagens")
        self.assertFalse(Produto.objects.filter(nome="Sem imagens").exists())

    def test_pedidos_busca_etiqueta_status_e_log(self):
        self.autenticar_equipe()
        pedido = self.novo_pedido()
        lista = self.client.get("/backoffice/pedidos/", {
            "numero": pedido.pk, "nome": "Joana",
            "data": timezone.localdate().isoformat(),
        })
        self.assertContains(lista, f"#{pedido.pk}")
        detalhe = f"/backoffice/pedidos/{pedido.pk}/"
        self.assertContains(self.client.get(detalhe), "Recebido")
        self.assertEqual(self.client.get(f"{detalhe}etiqueta/").status_code, 200)
        self.assertContains(self.client.get(f"{detalhe}etiqueta/"), "Rua Central")
        self.assertEqual(self.client.get(detalhe).status_code, 200)
        self.assertEqual(self.client.post(detalhe, {"status": "invalido"}).status_code, 200)
        self.assertFalse(HistoricoStatusPedido.objects.exists())
        self.assertRedirects(
            self.client.post(detalhe, {"status": "preparacao"}), detalhe,
        )
        pedido.refresh_from_db()
        self.assertEqual(pedido.status, "preparacao")
        log = HistoricoStatusPedido.objects.get(pedido=pedido)
        self.assertEqual(log.status_anterior, "recebido")
        self.assertEqual(log.status_novo, "preparacao")
        self.assertEqual(log.alterado_por, self.administrador)
        self.client.post(detalhe, {"status": "preparacao"})
        self.assertEqual(HistoricoStatusPedido.objects.count(), 1)

    def test_metricas_mensais_anuais_e_cancelamentos(self):
        self.autenticar_equipe()
        self.novo_pedido(total=10000000)
        self.novo_pedido(total=20000000)
        self.novo_pedido(status="cancelado", total=50000000)
        self.novo_pedido(confirmado=False, total=50000000)
        agora = timezone.localdate()
        for periodo in ("mensal", "anual"):
            resposta = self.client.get("/backoffice/metricas/", {
                "periodo": periodo, "ano": agora.year, "mes": agora.month,
            })
            self.assertEqual(resposta.status_code, 200)
            self.assertEqual(resposta.context["quantidade_pedidos"], 2)
            self.assertEqual(resposta.context["itens_vendidos"], 4)
            self.assertEqual(resposta.context["faturamento"], 30000000)
            self.assertEqual(resposta.context["ticket_medio"], 15000000)

    def test_api_de_cadastro_exige_admin_e_csrf(self):
        produto = Produto.objects.get(pk=1)
        dados = {
            "nome": "Teste API", "categoria": produto.categoria,
            "descricao": produto.descricao, "preco": produto.preco,
            "imagens": produto.imagens,
        }
        import json
        resposta = self.client.post(
            "/api/produtos", data=json.dumps(dados), content_type="application/json",
        )
        self.assertEqual(resposta.status_code, 403)
        self.client.force_login(self.cliente)
        resposta = self.client.post(
            "/api/produtos", data=json.dumps(dados), content_type="application/json",
        )
        self.assertEqual(resposta.status_code, 403)
        cliente_csrf = Client(enforce_csrf_checks=True)
        cliente_csrf.force_login(self.administrador)
        resposta = cliente_csrf.post(
            "/api/produtos", data=json.dumps(dados), content_type="application/json",
        )
        self.assertEqual(resposta.status_code, 403)
