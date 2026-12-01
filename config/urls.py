from django.conf import settings
from django.conf.urls.static import static
from django.contrib.auth import views as auth_views
from django.contrib.auth.decorators import login_not_required
from django.urls import path
from loja import views, api

urlpatterns = [
    path("login/", views.Entrar.as_view(
        template_name="loja/login.html", redirect_authenticated_user=True,
    ), name="login"),
    path("cadastro/", views.Cadastro.as_view(), name="cadastro"),
    path("sair/", auth_views.LogoutView.as_view(), name="sair"),
    path("", views.inicio, name="inicio"),
    path("catalogo/", views.catalogo, name="catalogo"),
    path("veiculos/<int:pk>/", views.detalhe, name="detalhe"),
    path("carrinho/", views.carrinho, name="carrinho"),
    path("carrinho/<int:pk>/", views.alterar, name="alterar"),
    path("finalizar/", views.finalizar, name="finalizar"),
    path("pagamento/<int:pk>/", views.pagamento, name="pagamento"),
    path("pagamento/<int:pk>/alterar/", views.alterar_pagamento, name="alterar_pagamento"),
    path("pagamento/<int:pk>/codigo.svg", views.codigo_pagamento, name="codigo_pagamento"),
    path("confirmacao/", views.confirmacao, name="confirmacao"),
    path("pedidos/", views.historico, name="historico"),
    path("pedidos/<int:pk>/", views.confirmacao, name="confirmacao_pedido"),
    path("api/produtos", login_not_required(api.produtos)),
    path("api/produtos/<int:pk>", login_not_required(api.produto)),
    path("api/carrinho", login_not_required(api.carrinho)),
    path("api/pedidos", api.pedidos),
]

for rota in static("/imagens/", document_root=settings.IMAGENS_DIR):
    login_not_required(rota.callback)
    urlpatterns.append(rota)
