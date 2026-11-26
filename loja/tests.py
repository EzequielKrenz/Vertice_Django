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
        p["nome"] = "Touring"
        novo = self.post_json("/api/produtos", p)
        self.assertEqual(novo.status_code,201)
        self.assertTrue(Produto.objects.filter(pk=novo.json()["id"], nome="Touring").exists())
        self.assertEqual(len(self.client.get("/api/produtos?q=touring").json()),1)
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
        self.client.post("/finalizar/",self.dados)
        self.assertContains(self.client.get("/confirmacao/"),"Pedido confirmado")
        self.assertEqual(self.client.session["carrinho"],{})
