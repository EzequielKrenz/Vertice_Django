import re
from io import BytesIO
from zipfile import ZIP_DEFLATED, ZipFile

from django.conf import settings
from django.core.management.base import BaseCommand, CommandError
from django.template.loader import render_to_string
from django.urls import reverse

from loja.servicos import buscar


class Command(BaseCommand):
    help = "Gera frontend.zip com uma vitrine estática que abre pelo index.html."

    def handle(self, *args, **options):
        produtos = list(buscar(""))
        paginas = [
            ("index.html", "inicio.html", {"produtos": sorted(produtos, key=lambda p: p.pk)[:3]}),
            ("catalogo.html", "catalogo.html", {"produtos": produtos}),
        ]
        links = {reverse("inicio"): "index.html", reverse("catalogo"): "catalogo.html"}
        for produto in produtos:
            nome = f"veiculo-{produto.pk}.html"
            links[reverse("detalhe", args=[produto.pk])] = nome
            paginas.append((nome, "detalhe.html", {"p": produto}))

        imagens = {"capa.webp"}

        def link_local(match):
            url = match[2]
            if url.startswith("/imagens/"):
                imagens.add(url.removeprefix("/imagens/"))
            if url.startswith(("/imagens/", "/static/")):
                return f'{match[1]}="{url[1:]}"'
            return f'{match[1]}="{links.get(url, url)}"'

        arquivo = BytesIO()
        with ZipFile(arquivo, "w", ZIP_DEFLATED) as zip_frontend:
            for nome, template, contexto in paginas:
                html = render_to_string(template, {**contexto, "vitrine_estatica": True})
                html = re.sub(r'(href|src)="(/[^"]*)"', link_local, html)
                zip_frontend.writestr(nome, html)

            css = (settings.FRONTEND_DIR / "static" / "estilo.css").read_text(encoding="utf-8")
            zip_frontend.writestr("static/estilo.css", css.replace("/imagens/", "../imagens/"))
            for nome in sorted(imagens):
                if not re.fullmatch(r"[\w-]+\.(webp|png|jpe?g)", nome, re.IGNORECASE):
                    raise CommandError(f"Caminho de imagem inválido: {nome}")
                imagem = settings.IMAGENS_DIR / nome
                if not imagem.is_file():
                    raise CommandError(f"Imagem ausente: {imagem}")
                zip_frontend.write(imagem, f"imagens/{nome}")

        destino = settings.BASE_DIR / "frontend.zip"
        destino.write_bytes(arquivo.getvalue())
        self.stdout.write(self.style.SUCCESS(f"Frontend exportado para {destino}"))
