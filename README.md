# Vértice Veículos em Django

Loja acadêmica de veículos com pagamento simulado. Python e Django renderizam HTML no servidor. O CSS e as fotografias são locais. A busca, os formulários e a compra funcionam com JavaScript desativado.

## Executar no Windows

Instale Python 3.12 ou 3.13, extraia o ZIP e abra a pasta que contém manage.py. No terminal do VS Code, execute uma linha por vez:

```powershell
py -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
.\.venv\Scripts\python.exe manage.py migrate
.\.venv\Scripts\python.exe manage.py runserver
```

Abra http://127.0.0.1:8000/ e mantenha o terminal aberto. Ctrl+C encerra o servidor. Em outra ocasião, basta repetir o último comando. No Linux ou macOS, crie o ambiente com python3 -m venv .venv e use .venv/bin/python nos comandos seguintes.

## Fluxo de compra

A página inicial apresenta os destaques e leva ao catálogo. Pesquise por nome ou categoria, abra um modelo e clique em cada imagem para vê-la em tamanho original. Escolha a quantidade e adicione ao carrinho. No carrinho, atualize quantidades, remova itens ou siga para a finalização. A sessão do Django mantém o carrinho no banco e o navegador recebe um cookie de sessão.

A finalização solicita nome, CPF, e-mail, endereço e pagamento. Use dados fictícios no teste. CPF de exemplo: 529.982.247-25. Pix e boleto são à vista. Cartão admite de 1 a 12 parcelas simuladas. A entrega é gratuita. O servidor verifica o CPF, os campos obrigatórios, o CEP, a UF, os tipos e as quantidades. O preço oficial vem do banco. O pedido e seus itens são gravados em uma única transação.

## Enviar apenas o frontend

A pasta `frontend/` reúne os templates, o CSS e as imagens. O backend Django fica em `config/` e `loja/`, com o banco SQLite na raiz.

Com o banco já migrado, execute `py manage.py exportar_frontend` na raiz. Envie somente o arquivo `frontend.zip`. Quem receber pode extrair o ZIP e abrir `index.html` diretamente no navegador, sem instalar Python.

O ZIP contém a página inicial, o catálogo e as páginas dos veículos com suas imagens. Busca, carrinho e checkout continuam disponíveis na aplicação Django. O pacote inclui os dados públicos do catálogo no momento da exportação.

## Estrutura

- config/settings.py e config/urls.py — configurações locais e rotas.
- loja/models.py e loja/migrations/ — tabelas e carga inicial do catálogo.
- loja/views.py e frontend/templates/ — navegação, sessão e formulários HTML.
- loja/forms.py — validação dos dados do cliente, entrega e pagamento.
- loja/servicos.py — cadastro, busca, cálculo e gravação de pedidos.
- loja/api.py — endpoints JSON para integração.
- frontend/static/estilo.css e frontend/imagens/ — apresentação responsiva e imagens locais.
- loja/tests.py — testes de cadastro, busca, compra, validação e carrinho.

## Persistência

O comando migrate cria loja.sqlite3 na raiz e carrega três modelos com três imagens cada. O SQLite relaciona produtos e pedidos por meio de ItemPedido. Cada linha preserva quantidade, nome e preço unitário no momento da compra. Reiniciar o servidor mantém os registros. O ZIP inicia um banco novo e não contém dados de clientes nem pedidos de teste.

## API

Envie JSON com Content-Type: application/json. Todos os preços estão em centavos.

| Método | Endpoint | Função |
|---|---|---|
| GET | /api/produtos | Lista veículos. Use ?q=seda para pesquisar por nome ou categoria. |
| GET | /api/produtos/1 | Detalhes e três caminhos de imagem. |
| POST | /api/produtos | Cadastro de veículo. Retorna 201 com o ID. |
| POST | /api/carrinho | Calcula linhas, subtotais e total. |
| POST | /api/pedidos | Valida e grava o pedido. Retorna 201 com ID e total. |

### Exemplo de cadastro

Copie três arquivos de imagem para frontend/imagens/ ou use os existentes. O endpoint valida os nomes, a existência e a distinção dos três caminhos.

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
