from django.test import TestCase
from .models import Pedido, Produto


class LojaTests(TestCase):
    def setUp(self):
        self.itens = [{"produtoId":1, "quantidade":2}]
        self.dados = dict(nome="Cliente Teste", email="teste@example.com", cpf="52998224725",
                          cep="89580000",rua="Rua A",numero="10",bairro="Centro",cidade="Fraiburgo",
                          uf="SC",pagamento="Pix",parcelas=1,itens=self.itens)

    def post_json(self, url, dados):
        return self.client.post(url,dados,content_type="application/json")

    def test_cadastro_busca_e_imagens(self):
        p = self.client.get("/api/produtos/1").json()
        p["nome"] = "Modelo de Teste"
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
        self.assertEqual(pedido.total,29980000)
        self.assertEqual(pedido.itens.get().quantidade,2)

    def test_recusa_dados_invalidos(self):
        for alteracao in [dict(cpf="00000000000"),dict(cep="invalido"),dict(parcelas=2),
                          dict(nome=123),dict(itens=[]),dict(itens=[{"produtoId":1,"quantidade":0}])]:
            with self.subTest(alteracao=alteracao):
                self.assertEqual(self.post_json("/api/pedidos",self.dados|alteracao).status_code,400)
        self.assertEqual(Pedido.objects.count(),0)

    def test_carrinho_html(self):
        for pk in (1,2):
            self.client.post(f"/carrinho/{pk}/", {"acao":"adicionar","quantidade":1})
        self.client.post("/carrinho/1/",{"acao":"atualizar","quantidade":2})
        self.client.post("/carrinho/2/",{"acao":"remover"})
        self.assertContains(self.client.get("/carrinho/"),"299.800,00")
        resposta = self.client.post("/finalizar/", self.dados, follow=True)
        self.assertContains(resposta, "Pix copia e cola")
        self.assertEqual(self.client.session["carrinho"],{})

    def test_pagamentos_simulados(self):
        for metodo, parcelas, texto in [
            ("Pix", 1, "QR Code de demonstração"),
            ("Boleto", 1, "Boleto de demonstração"),
            ("Cartão", 3, "3 parcelas sem juros"),
        ]:
            with self.subTest(metodo=metodo):
                self.client.post("/carrinho/1/", {"acao": "adicionar", "quantidade": 1})
                resposta = self.client.post("/finalizar/", self.dados | {
                    "pagamento": metodo, "parcelas": parcelas,
                }, follow=True)
                self.assertContains(resposta, texto)
                pedido = Pedido.objects.latest("pk")
                self.assertIsNone(pedido.pagamento_confirmado_em)
                url = f"/pagamento/{pedido.pk}/"
                self.assertRedirects(self.client.get("/confirmacao/"), url)
                self.assertEqual(self.client_class().post(url).status_code, 404)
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
        self.assertEqual(self.client_class().get(alterar).status_code, 404)
        self.assertContains(self.client.get(alterar), "Escolha a forma de pagamento")
        invalido = self.client.post(alterar, {"pagamento": "Boleto", "parcelas": 3})
        self.assertContains(invalido, "Escolha uma parcela")
        self.assertRedirects(
            self.client.post(alterar, {"pagamento": "Cartão", "parcelas": 3}), pagamento
        )
        self.assertContains(self.client.get(pagamento), "3 parcelas sem juros")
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

        resposta = self.client.get("/pedidos/")
        self.assertEqual(list(resposta.context["pedidos"]), [primeiro, segundo])
        self.assertContains(resposta, "Prisma GT")
        self.assertContains(resposta, "149.900,00")
        self.assertEqual(list(resposta.context["pendentes"]), [pendente])
        self.assertContains(resposta, f"Retomar pagamento do pedido #{pendente.pk}")
        self.assertContains(self.client.get(f"/pagamento/{pendente.pk}/"), "Confirme o pagamento")

        outro_cliente = self.client_class()
        self.assertContains(outro_cliente.get("/pedidos/"), "ainda não tem compras confirmadas")
        self.assertEqual(outro_cliente.get(f"/pedidos/{primeiro.pk}/").status_code, 404)

    def test_historico_preserva_ultimo_pedido_da_versao_anterior(self):
        self.client.post("/carrinho/1/", {"acao": "adicionar", "quantidade": 1})
        self.client.post("/finalizar/", self.dados)
        antigo = Pedido.objects.latest("pk")
        self.client.post(f"/pagamento/{antigo.pk}/")
        Pedido.objects.filter(pk=antigo.pk).update(referencia_sessao="")
        self.assertEqual(list(self.client.get("/pedidos/").context["pedidos"]), [antigo])

        self.client.post("/carrinho/2/", {"acao": "adicionar", "quantidade": 1})
        self.client.post("/finalizar/", self.dados)
        novo = Pedido.objects.latest("pk")
        self.client.post(f"/pagamento/{novo.pk}/")
        self.assertEqual(list(self.client.get("/pedidos/").context["pedidos"]), [antigo, novo])
