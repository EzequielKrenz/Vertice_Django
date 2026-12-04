# Banco MySQL separado

O servidor MySQL roda independentemente do Django. Use MySQL 8.4 local ou
um servidor compatível com Django 5.2. Não é necessário copiar o arquivo SQLite.

1. Inicie o serviço MySQL. No Workbench ou phpMyAdmin, execute
   01_criar_banco.sql como administrador, trocando a senha de exemplo.
2. Copie .env.example para .env na raiz e preencha DB_PASSWORD com a mesma senha.
   Para outro servidor, ajuste DB_HOST, DB_PORT e a conta autorizada no MySQL.
3. Instale requirements.txt e execute python manage.py migrate.
4. Execute python manage.py createsuperuser --username admin e informe sua senha.
5. Execute python manage.py runserver e abra /backoffice/entrar/.

As migrations criam auth_user, django_session, loja_produto, loja_pedido,
loja_itempedido e loja_historicostatuspedido, entre outras tabelas do Django.
As imagens ficam em media/produtos, e o banco guarda os caminhos.

## Dados anteriores
O SQLite não é apagado. Um MySQL novo recebe os produtos iniciais das migrations,
mas não importa automaticamente clientes, pedidos ou administradores antigos.
Para transferir dados de um SQLite existente, faça backup do arquivo e de media,
aplique as migrations no SQLite e use dumpdata/loaddata em um MySQL vazio de dados
de usuário (a carga inicial será substituída por IDs da origem; confira duplicidades).
Não envie o backup com dados pessoais ao GitHub.
