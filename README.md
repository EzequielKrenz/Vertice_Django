# Vértice Veículos em Django

Loja acadêmica de veículos com pagamento simulado. Python e Django renderizam HTML no servidor. O CSS e as fotografias são locais. A busca, os formulários e a compra funcionam com JavaScript desativado.

## Banco MySQL (obrigatório por padrão)

Configure primeiro o banco seguindo [database/README.md](database/README.md). Copie `.env.example` para `.env` e preencha a senha. O SQLite antigo pode ser selecionado explicitamente com `DB_ENGINE=sqlite`.

## Executar no Windows

Instale Python 3.12 ou 3.13, abra a pasta que contém manage.py. No terminal do VS Code, execute uma linha por vez:

```powershell
py -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
.\.venv\Scripts\python.exe manage.py migrate
.\.venv\Scripts\python.exe manage.py runserver
```

Abra http://127.0.0.1:8010/ e mantenha o terminal aberto. Ctrl+C encerra o servidor. Em outra ocasião, basta repetir o último comando. No Linux ou macOS, crie o ambiente com python3 -m venv .venv e use .venv/bin/python nos comandos seguintes.

## Fluxo de compra

A página inicial apresenta os destaques e leva ao catálogo. Pesquise por nome ou categoria, abra um modelo e clique em cada imagem para vê-la em tamanho original. Escolha a quantidade e adicione ao carrinho. No carrinho, atualize quantidades, remova itens ou siga para a finalização. A sessão do Django mantém o carrinho no banco e o navegador recebe um cookie de sessão.

O catálogo e o carrinho estão disponíveis para visitantes. Ao clicar em **Finalizar pedido**, entre com seu nome de usuário e senha ou crie uma conta. Depois da autenticação, a loja abre a finalização com os itens já adicionados.

A finalização solicita nome, CPF, e-mail, endereço e pagamento. Use dados fictícios no teste. CPF de exemplo: 529.982.247-25. Pix admite até 3 parcelas, com desconto de 15% em 1x, 10% em 2x e 5% em 3x. Boleto é à vista pelo preço original. Cartão admite até 24 parcelas, com acréscimo de 0,25% do preço original por parcela escolhida. O checkout mostra o total e os valores das prestações antes da confirmação. A entrega é gratuita. O servidor verifica o CPF, os campos obrigatórios, o CEP, a UF, os tipos e as quantidades. O preço oficial vem do banco. O pedido e seus itens são gravados em uma única transação.

## Estrutura

- config/settings.py e config/urls.py — configurações locais e rotas.
- loja/models.py e loja/migrations/ — tabelas e carga inicial do catálogo.
- loja/views.py e loja/templates/loja/ — navegação, sessão e formulários HTML.
- loja/forms.py — validação dos dados do cliente, entrega e pagamento.
- loja/servicos.py — cadastro, busca, cálculo e gravação de pedidos.
- loja/api.py — endpoints JSON para integração.
- loja/static/loja/ — apresentação responsiva e imagens locais.
- loja/tests.py — testes de cadastro, busca, compra, validação e carrinho.

## Persistência

O comando migrate cria as tabelas no MySQL configurado e carrega o catálogo inicial. O banco relaciona produtos e pedidos por meio de ItemPedido. Cada linha preserva quantidade, nome e preço unitário no momento da compra. Reiniciar o servidor mantém os registros.

## API

Envie JSON com Content-Type: application/json. Todos os preços estão em centavos.

| Método | Endpoint | Função |
|---|---|---|
| GET | /api/produtos | Lista veículos. Use ?q=seda para pesquisar por nome ou categoria. |
| GET | /api/produtos/1 | Detalhes e três caminhos de imagem. |
| POST | /api/produtos | Cadastro de veículo. Retorna 201 com o ID. |
| POST | /api/carrinho | Calcula linhas, subtotais e total. |
| POST | /api/pedidos | Valida e grava o pedido. Exige sessão autenticada e cabeçalho `X-CSRFToken` com o token da sessão do navegador. Retorna 201 com ID e total. |

### Exemplo de cadastro

Copie três arquivos de imagem para loja/static/loja/imagens/ ou use os existentes. O endpoint valida os nomes, a existência e a distinção dos três caminhos.

```json
{"nome":"Prisma Touring","descricao":"Sedã grafite com câmbio automático.","categoria":"Sedã","preco":13500000,"imagens":["/imagens/veiculo-1-1.webp","/imagens/veiculo-1-2.webp","/imagens/veiculo-1-3.webp"]}
```

### Exemplo de carrinho

```json
{"itens":[{"produtoId":1,"quantidade":2}]}
```

### Exemplo de pedido

```json
{"nome":"Cliente Teste","cpf":"529.982.247-25","email":"teste@example.com","cep":"89580-000","rua":"Rua Exemplo","numero":"10","bairro":"Centro","cidade":"Fraiburgo","uf":"SC","pagamento":"Pix","parcelas":1,"itens":[{"produtoId":1,"quantidade":2}]}
```

## Verificação

Na pasta do projeto execute .\.venv\Scripts\python.exe manage.py test. Os testes usam um banco separado. Para demonstrar a compra na interface, adicione dois Prisma GT ao carrinho, confira o total de R$ 299.800,00, experimente um CPF inválido e depois confirme com os dados fictícios.


## Projeto #2 — Backoffice administrativo

O módulo administrativo está disponível em **/backoffice/entrar/**. Acesso exclusivo a
usuários com `is_staff=True` e senha Django; os clientes continuam usando /login/.
Crie um superusuário pelo terminal:

```powershell
.\.venv\Scripts\python.exe manage.py createsuperuser
```

Antes de iniciar esta versão, execute `manage.py migrate` e instale as dependências
de `requirements.txt` (inclui Pillow para validar os uploads de imagens).

- **Painel:** `/backoffice/` reúne os acessos.
- **Produtos:** cadastro com nome, categoria, preço em reais, descrição e **três imagens**
  JPG/PNG/WebP (até 5 MB cada); edição no mesmo formulário com dados pré-preenchidos,
  sem criar outro produto. Na edição, cada imagem é opcional.
- **Ativar/ocultar:** ação POST protegida por CSRF. Um veículo oculto deixa de
  aparecer na loja, API e novas compras, permanecendo em pedidos antigos.
- **Pedidos:** pesquisa por número, nome ou data; atualização manual de status,
  histórico com data/hora e funcionário, e etiqueta de envio HTML pronta para imprimir.
  Não existe rastreamento ou gestão de entrega.
- **Métricas:** seleção mensal ou anual, quantidade de pedidos pagos, unidades vendidas,
  faturamento e ticket médio. Pedidos sem pagamento confirmado ou cancelados não são
  considerados; o período é a data de confirmação do pagamento.
- **Segurança:** o POST /api/produtos agora exige usuário autenticado da equipe e CSRF.
  O GET permanece público, somente para produtos ativos.

Imagens enviadas no painel ficam em `media/produtos/`. Em desenvolvimento, Django
serve `/media/`; em produção, configure o servidor web para entregar esses arquivos
e mantenha o diretório `media/` persistente. Não comite uploads ou senhas.
