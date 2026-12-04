from django.contrib.auth import get_user_model
from django.test import TestCase
from .models import Pedido, Produto
from .pagamentos import prestacoes


class LojaTests(TestCase):
    @classmethod
    def setUpTestData(cls):
        cls.usuario = get_user_model().objects.create_user(username="cliente")
        cls.outro_usuario = get_user_model().objects.create_user(username="outro-cliente")

    def setUp(self):
        self.client.force_login(self.usuario)
        self.itens = [{"produtoId":1, "quantidade":2}]
        self.dados = dict(nome="Cliente Teste", email="teste@example.com", cpf="52998224725",
                          cep="89580000",rua="Rua A",numero="10",bairro="Centro",cidade="Fraiburgo",
                          uf="SC",pagamento="Pix",parcelas=1,itens=self.itens)

    def post_json(self, url, dados):
        return self.client.post(url,dados,content_type="application/json")

    def test_cadastro_busca_e_imagens(self):
        p = self.client.get("/api/produtos/1").json()
        p["nome"] = "Modelo de Teste"
        self.assertEqual(self.post_json("/api/produtos", p).status_code, 403)
        administrador = get_user_model().objects.create_user(
            username="administrador-api", is_staff=True,
        )
        self.client.force_login(administrador)
        novo = self.post_json("/api/produtos", p)
        self.assertEqual(novo.status_code,201)
        self.assertTrue(Produto.objects.filter(pk=novo.json()["id"], nome="Modelo de Teste").exists())
        self.assertEqual(len(self.client.get("/api/produtos?q=modelo+de+teste").json()),1)
        p["imagens"] = [p["imagens"][0]]*3
        self.assertEqual(self.post_json("/api/produtos",p).status_code,400)

    def test_compra_recalcula_e_persiste(self):
        self.itens[0]["preco"] = 1
        r = self.post_json("/api/carrinho",{"itens":self.itens})
        self.assertEqual(r.json()["total"],29980000)
        r = self.post_json("/api/pedidos",self.dados)
        self.assertEqual(r.status_code,201)
        pedido = Pedido.objects.get(pk=r.json()["id"])
        self.assertEqual(pedido.total,25483000)
        self.assertEqual(pedido.itens.get().quantidade,2)

    def test_recusa_dados_invalidos(self):
        for alteracao in [dict(cpf="00000000000"),dict(cep="invalido"),dict(parcelas=4),
                          dict(nome=123),dict(itens=[]),dict(itens=[{"produtoId":1,"quantidade":0}])]:
            with self.subTest(alteracao=alteracao):
                self.assertEqual(self.post_json("/api/pedidos",self.dados|alteracao).status_code,400)
        self.assertEqual(Pedido.objects.count(),0)

    def test_carrinho_html(self):
        for pk in (1, 2):
            resposta = self.client.post(
                f"/carrinho/{pk}/", {"acao": "adicionar", "quantidade": 1}, follow=True
            )
            self.assertContains(resposta, "Veículo adicionado ao carrinho.")
        resposta = self.client.post(
            "/carrinho/1/", {"acao": "atualizar", "quantidade": 2}, follow=True
        )
        self.assertContains(resposta, "Quantidade atualizada.")
        resposta = self.client.post("/carrinho/2/", {"acao": "remover"}, follow=True)
        self.assertContains(resposta, "Veículo removido do carrinho.")
        resposta = self.client.post(
            "/carrinho/1/", {"acao": "atualizar", "quantidade": 100}, follow=True
        )
        self.assertContains(resposta, 'role="alert">Informe de 1 a 99 unidades por veículo.')
        self.assertContains(self.client.get("/carrinho/"),"299.800,00")
        resposta = self.client.post("/finalizar/", self.dados, follow=True)
        self.assertContains(resposta, "Pedido criado.")
        self.assertContains(resposta, "Pix copia e cola")
        self.assertEqual(self.client.session["carrinho"],{})

    def test_busca_no_catalogo(self):
        por_nome = self.client.get("/catalogo/", {"q": " PRISMA GT "})
        self.assertEqual([p.nome for p in por_nome.context["produtos"]], ["Prisma GT"])
        por_categoria = self.client.get("/catalogo/", {"q": "seda"})
        self.assertEqual(len(por_categoria.context["produtos"]), 4)
        self.assertTrue(all(p.categoria == "Sedã" for p in por_categoria.context["produtos"]))
        for termo in ("modelo inexistente", "🚗"):
            with self.subTest(termo=termo):
                resposta = self.client.get("/catalogo/", {"q": termo})
                self.assertContains(resposta, "Nenhum veículo encontrado.")
                self.assertEqual(resposta.context["produtos"], [])

    def test_checkout_mostra_erros_sem_esvaziar_carrinho(self):
        self.client.post("/carrinho/1/", {"acao": "adicionar", "quantidade": 2})
        resposta = self.client.post("/finalizar/", self.dados | {
            "cpf": "00000000000", "cep": "123", "email": "invalido",
            "pagamento": "Cartão", "parcelas": 25,
        })
        for mensagem in (
            "CPF inválido", "CEP inválido", "Informe um endereço de e-mail válido.",
            "O cartão permite no máximo 24 parcelas.",
        ):
            self.assertContains(resposta, mensagem)
        self.assertFalse(Pedido.objects.exists())
        self.assertEqual(self.client.session["carrinho"], {"1": 2})

    def test_totais_dos_pagamentos_e_arredondamento(self):
        for metodo, parcelas, total in [
            ("Pix", 1, 12741500),
            ("Pix", 2, 13491000),
            ("Pix", 3, 14240500),
            ("Boleto", 1, 14990000),
            ("Cartão", 1, 15027475),
            ("Cartão", 24, 15889400),
        ]:
            with self.subTest(metodo=metodo, parcelas=parcelas):
                resposta = self.post_json("/api/pedidos", self.dados | {
                    "pagamento": metodo, "parcelas": parcelas,
                    "itens": [{"produtoId": 1, "quantidade": 1}],
                })
                self.assertEqual(resposta.status_code, 201)
                self.assertEqual(resposta.json()["total"], total)
                grupos = prestacoes(total, parcelas)
                self.assertEqual(sum(quantidade for quantidade, _ in grupos), parcelas)
                self.assertEqual(sum(quantidade * valor for quantidade, valor in grupos), total)

    def test_pagamentos_simulados(self):
        for metodo, parcelas, texto in [
            ("Pix", 1, "QR Code de demonstração"),
            ("Boleto", 1, "Boleto de demonstração"),
            ("Cartão", 24, "24 parcelas"),
        ]:
            with self.subTest(metodo=metodo):
                self.client.post("/carrinho/1/", {"acao": "adicionar", "quantidade": 1})
                resposta = self.client.post("/finalizar/", self.dados | {
                    "pagamento": metodo, "parcelas": parcelas,
                }, follow=True)
                self.assertContains(resposta, texto)
                pedido = Pedido.objects.latest("pk")
                self.assertContains(resposta, f"Parcela {parcelas} de {parcelas}", count=1)
                if parcelas == 24:
                    self.assertContains(resposta, "<strong>R$ 6.620,58</strong>", count=16)
                    self.assertContains(resposta, "<strong>R$ 6.620,59</strong>", count=8)
                self.assertIsNone(pedido.pagamento_confirmado_em)
                url = f"/pagamento/{pedido.pk}/"
                self.assertRedirects(self.client.get("/confirmacao/"), url)
                outro_cliente = self.client_class()
                outro_cliente.force_login(self.outro_usuario)
                self.assertEqual(outro_cliente.post(url).status_code, 404)
                imagem = self.client.get(f"{url}codigo.svg")
                if metodo == "Cartão":
                    self.assertEqual(imagem.status_code, 404)
                else:
                    self.assertContains(imagem, "<svg")
                    self.assertEqual(imagem.headers["Content-Type"], "image/svg+xml")
                self.assertContains(self.client.post(url, follow=True), "Pagamento simulado confirmado")
                pedido.refresh_from_db()
                confirmado_em = pedido.pagamento_confirmado_em
                self.assertIsNotNone(confirmado_em)
                historico = self.client.get("/pedidos/")
                self.assertIn(pedido, historico.context["pedidos"])
                self.assertContains(historico, metodo)
                self.assertRedirects(self.client.post(url), f"/pedidos/{pedido.pk}/")
                pedido.refresh_from_db()
                self.assertEqual(pedido.pagamento_confirmado_em, confirmado_em)

    def test_catalogo_ampliado(self):
        for categoria in ("Sedã", "Hatch", "SUV"):
            self.assertEqual(Produto.objects.filter(categoria=categoria).count(), 4)

    def test_pode_trocar_pagamento_do_mesmo_pedido_antes_de_confirmar(self):
        self.client.post("/carrinho/1/", {"acao": "adicionar", "quantidade": 1})
        resposta = self.client.post("/finalizar/", self.dados, follow=True)
        pedido = Pedido.objects.get()
        pagamento = f"/pagamento/{pedido.pk}/"
        alterar = f"{pagamento}alterar/"
        self.assertContains(resposta, f'href="{alterar}"')
        for pagina in (resposta, self.client.get(alterar)):
            self.assertContains(pagina, 'href="/catalogo/">Voltar ao catálogo</a>')
            self.assertContains(pagina, 'href="/carrinho/">Voltar ao carrinho</a>')
        outro_cliente = self.client_class()
        outro_cliente.force_login(self.outro_usuario)
        self.assertEqual(outro_cliente.get(alterar).status_code, 404)
        self.assertContains(self.client.get(alterar), "Escolha a forma de pagamento")
        invalido = self.client.post(alterar, {"pagamento": "Boleto", "parcelas": 3})
        self.assertContains(invalido, "Escolha uma parcela")
        invalido = self.client.post(alterar, {"pagamento": "Cartão", "parcelas": 25})
        self.assertContains(invalido, "O cartão permite no máximo 24 parcelas.")
        pedido.refresh_from_db()
        self.assertEqual((pedido.pagamento, pedido.parcelas), ("Pix", 1))
        self.assertRedirects(
            self.client.post(alterar, {"pagamento": "Cartão", "parcelas": 3}), pagamento
        )
        self.assertContains(self.client.get(pagamento), "3 parcelas")
        pedido.refresh_from_db()
        self.assertEqual(pedido.total, 15102425)
        self.assertEqual(list(self.client.get("/pedidos/").context["pedidos"]), [])
        self.assertRedirects(self.client.post(pagamento, {"selecao": "Pix:1"}), pagamento)
        self.assertRedirects(
            self.client.post(pagamento, {"selecao": "Cartão:3"}), f"/pedidos/{pedido.pk}/"
        )
        self.assertContains(self.client.get("/pedidos/"), "Cartão em 3 parcelas")
        self.assertRedirects(
            self.client.post(alterar, {"pagamento": "Boleto", "parcelas": 1}), f"/pedidos/{pedido.pk}/"
        )
        self.assertEqual(Pedido.objects.get().pagamento, "Cartão")

    def test_historico_preserva_pedidos_e_ordem_da_compra(self):
        pedidos = []
        for metodo in ("Pix", "Boleto", "Cartão"):
            self.client.post("/carrinho/1/", {"acao": "adicionar", "quantidade": 1})
            self.client.post("/finalizar/", self.dados | {"pagamento": metodo})
            pedidos.append(Pedido.objects.latest("pk"))

        primeiro, segundo, pendente = pedidos
        for pedido in (segundo, primeiro):
            resposta = self.client.post(f"/pagamento/{pedido.pk}/")
            self.assertRedirects(resposta, f"/pedidos/{pedido.pk}/")

        self.client.logout()
        self.client.force_login(self.usuario)
        resposta = self.client.get("/pedidos/")
        self.assertEqual(list(resposta.context["pedidos"]), [primeiro, segundo])
        self.assertContains(resposta, "Prisma GT")
        self.assertContains(resposta, "127.415,00")
        self.assertEqual(list(resposta.context["pendentes"]), [pendente])
        self.assertContains(resposta, f"Retomar pagamento do pedido #{pendente.pk}")
        self.assertContains(self.client.get(f"/pagamento/{pendente.pk}/"), "Confirme o pagamento")

        outro_cliente = self.client_class()
        outro_cliente.force_login(self.outro_usuario)
        self.assertContains(outro_cliente.get("/pedidos/"), "ainda não tem pedidos")
        self.assertEqual(outro_cliente.get(f"/pedidos/{primeiro.pk}/").status_code, 404)

    def test_historico_preserva_ultimo_pedido_da_versao_anterior(self):
        self.client.post("/carrinho/1/", {"acao": "adicionar", "quantidade": 1})
        self.client.post("/finalizar/", self.dados)
        antigo = Pedido.objects.latest("pk")
        self.client.post(f"/pagamento/{antigo.pk}/")
        Pedido.objects.filter(pk=antigo.pk).update(usuario=None, referencia_sessao="")
        self.assertEqual(list(self.client.get("/pedidos/").context["pedidos"]), [antigo])

        self.client.post("/carrinho/2/", {"acao": "adicionar", "quantidade": 1})
        self.client.post("/finalizar/", self.dados)
        novo = Pedido.objects.latest("pk")
        self.client.post(f"/pagamento/{novo.pk}/")
        self.assertEqual(list(self.client.get("/pedidos/").context["pedidos"]), [antigo, novo])


class AcessoTests(TestCase):
    def adicionar_veiculo(self):
        self.client.post("/carrinho/1/", {"acao": "adicionar", "quantidade": 2})

    def test_visitante_pode_navegar_mas_precisa_de_conta_para_finalizar(self):
        for url in ("/", "/catalogo/", "/veiculos/1/"):
            self.assertEqual(self.client.get(url).status_code, 200)
        self.adicionar_veiculo()
        self.assertContains(self.client.get("/carrinho/"), 'href="/finalizar/"')
        resposta = self.client.get("/finalizar/", follow=True)
        self.assertContains(resposta, "Entre para finalizar seu pedido")
        self.assertContains(resposta, "/cadastro/?next=%2Ffinalizar%2F")
        self.assertRedirects(self.client.post("/finalizar/"), "/login/?next=/finalizar/")
        self.assertRedirects(
            self.client.post("/api/pedidos", {}, content_type="application/json"),
            "/login/?next=/api/pedidos", fetch_redirect_response=False,
        )
        self.assertFalse(Pedido.objects.exists())

    def test_cadastro_preserva_carrinho_e_volta_para_finalizacao(self):
        self.adicionar_veiculo()
        senha = "V3rtice!Compra-17"
        resposta = self.client.post("/cadastro/", {
            "username": "nova-cliente", "password1": senha, "password2": senha,
            "next": "/finalizar/",
        })
        self.assertRedirects(resposta, "/finalizar/")
        self.assertEqual(self.client.session["carrinho"], {"1": 2})
        usuario = get_user_model().objects.get(username="nova-cliente")
        self.assertTrue(usuario.check_password(senha))

    def test_login_preserva_carrinho_e_permite_criar_pedido(self):
        senha = "V3rtice!Compra-17"
        usuario = get_user_model().objects.create_user(username="cliente", password=senha)
        self.adicionar_veiculo()
        credenciais = {"username": usuario.username, "next": "/finalizar/"}
        resposta = self.client.post("/login/", credenciais | {"password": "senha-errada"})
        self.assertTrue(resposta.context["form"].non_field_errors())
        self.assertRedirects(self.client.get("/finalizar/"), "/login/?next=/finalizar/")
        resposta = self.client.post("/login/", credenciais | {"password": senha})
        self.assertRedirects(resposta, "/finalizar/")
        resposta = self.client.post("/finalizar/", {
            "nome": "Cliente Teste", "email": "teste@example.com", "cpf": "52998224725",
            "cep": "89580000", "rua": "Rua A", "numero": "10", "bairro": "Centro",
            "cidade": "Fraiburgo", "uf": "SC", "pagamento": "Pix", "parcelas": 1,
        })
        pedido = Pedido.objects.get()
        self.assertEqual(pedido.itens.get().quantidade, 2)
        self.assertRedirects(resposta, f"/pagamento/{pedido.pk}/")

        self.assertEqual(self.client.get("/sair/").status_code, 405)
        self.assertRedirects(self.client.post("/sair/"), "/login/")
        self.assertRedirects(self.client.get("/pedidos/"), "/login/?next=/pedidos/")
        resposta = self.client.post("/login/", {
            "username": usuario.username, "password": senha, "next": "https://example.com/",
        })
        self.assertRedirects(resposta, "/")

    def test_cadastro_recusa_senhas_diferentes(self):
        resposta = self.client.post("/cadastro/", {
            "username": "nova-cliente", "password1": "V3rtice!Compra-17", "password2": "diferente",
        })
        self.assertTrue(resposta.context["form"]["password2"].errors)
        self.assertFalse(get_user_model().objects.exists())
