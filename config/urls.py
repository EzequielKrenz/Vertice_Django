from django.conf import settings
from django.conf.urls.static import static
from django.urls import path
from loja import views, api

urlpatterns = [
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
    path("api/produtos", api.produtos),
    path("api/produtos/<int:pk>", api.produto),
    path("api/carrinho", api.carrinho),
    path("api/pedidos", api.pedidos),
] + static("/imagens/", document_root=settings.IMAGENS_DIR)
