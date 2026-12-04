from django.conf import settings
from django.conf.urls.static import static
from django.contrib.auth import views as auth_views
from django.contrib.auth.decorators import login_not_required
from django.urls import path
from loja import views, api, backoffice

urlpatterns = [
    path("backoffice/entrar/", backoffice.EntrarEquipe.as_view(), name="backoffice_login"),
    path("backoffice/", backoffice.inicio, name="backoffice_inicio"),
    path("backoffice/produtos/", backoffice.produtos, name="backoffice_produtos"),
    path("backoffice/produtos/novo/", backoffice.produto_novo, name="backoffice_produto_novo"),
    path("backoffice/produtos/<int:pk>/editar/", backoffice.produto_editar, name="backoffice_produto_editar"),
    path("backoffice/produtos/<int:pk>/alternar/", backoffice.produto_alternar, name="backoffice_produto_alternar"),
    path("backoffice/pedidos/", backoffice.pedidos, name="backoffice_pedidos"),
    path("backoffice/pedidos/<int:pk>/", backoffice.pedido_detalhe, name="backoffice_pedido"),
    path("backoffice/pedidos/<int:pk>/etiqueta/", backoffice.etiqueta, name="backoffice_etiqueta"),
    path("backoffice/metricas/", backoffice.metricas, name="backoffice_metricas"),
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


# Durante o desenvolvimento, o Django entrega os uploads do backoffice.
# Em produção, configure o servidor HTTP para /media/.
urlpatterns += static(settings.MEDIA_URL, document_root=settings.MEDIA_ROOT)
