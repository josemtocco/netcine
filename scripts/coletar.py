#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Coleta o catálogo completo (filmes, séries e episódios) do cardume.lat,
seguindo TODAS as páginas de cada categoria (Seguinte / /page/N/)."""
import os
import re
import sys
import time
from urllib.parse import urljoin

from bs4 import BeautifulSoup

from common import (CATALOGO_PATH, CFG, SITE, carregar_json, criar_sessao, req,
                    salvar_json)


def parse_lista(html, tipo, categoria):
    soup = BeautifulSoup(html, "lxml")
    itens = []
    for card in soup.select("div.movie"):
        a = card.select_one("a[href]")
        if not a:
            continue
        href = urljoin(SITE + "/", a["href"])
        if tipo == "filme":
            if "/category/" in href or "/tvshows/" in href or "/ano-lancamento/" in href:
                continue
        else:
            if "/tvshows/" not in href:
                continue
        titulo = ""
        h = card.select_one("h4, h2, .title")
        if h:
            titulo = h.get_text(" ", strip=True)
        img = card.select_one("img")
        if not titulo and img:
            titulo = (img.get("alt") or "").strip()
        if not titulo:
            titulo = a.get("title") or ""
        poster = ""
        if img:
            poster = img.get("data-src") or img.get("src") or ""
            if poster.startswith("data:"):
                poster = ""
        if href and titulo:
            itens.append({
                "url": href,
                "titulo": titulo,
                "tipo": tipo,
                "categoria": categoria,
                "poster": poster,
            })
    return itens


def proxima_pagina(html, atual):
    soup = BeautifulSoup(html, "lxml")
    for sel in ("link[rel='next']", "a.nextpostslink", "a[rel='next']"):
        el = soup.select_one(sel)
        if el and el.get("href"):
            return urljoin(atual, el["href"])
    for a in soup.find_all("a", href=True):
        if a.get_text(strip=True).lower() in ("seguinte", "próximo", "proximo", "next"):
            return urljoin(atual, a["href"])
    m = re.search(r"/page/(\d+)/?", atual)
    n = int(m.group(1)) + 1 if m else 2
    alvo = re.sub(r"/page/\d+/?", "/", atual).rstrip("/") + f"/page/{n}/"
    return None  # só usa paginação explícita (o site sempre expõe o link)


def coletar_categoria(sessao, url_base, tipo, categoria, max_paginas=0):
    achados = []
    url = url_base
    visitadas = set()
    pag = 1
    while url and url not in visitadas:
        if max_paginas and pag > max_paginas:
            break
        visitadas.add(url)
        r = req(sessao, url)
        if r is None or r.status_code != 200:
            print(f"  [aviso] falha ao abrir {url} ({getattr(r, 'status_code', 'erro')})", flush=True)
            break
        itens = parse_lista(r.text, tipo, categoria)
        achados.extend(itens)
        print(f"  {tipo} | {categoria} | página {pag}: {len(itens)} itens", flush=True)
        prox = proxima_pagina(r.text, url)
        if not prox or prox == url:
            break
        url = prox
        pag += 1
        time.sleep(0.15)
    return achados


def main():
    max_paginas = int(os.environ.get("MAX_PAGINAS_POR_CATEGORIA", CFG.get("max_paginas_por_categoria", 0)) or 0)
    sessao = criar_sessao()
    anterior = carregar_json(CATALOGO_PATH, {}) or {}
    itens = dict(anterior.get("itens", {}))
    total_max = os.environ.get("MAX_ITENS_CATALOGO")
    total_max = int(total_max) if total_max else 0

    print("== Coletando FILMES ==", flush=True)
    for cat in CFG["categorias_filmes"]:
        url = f"{SITE}/category/{cat['slug']}/"
        for it in coletar_categoria(sessao, url, "filme", cat["nome"], max_paginas):
            k = it["url"]
            if k not in itens:
                it["primeiro_visto"] = int(time.time())
                itens[k] = it
            elif itens[k].get("categoria") in ("Últimas Atualizações", "Sem Categoria", "") and cat["nome"] not in ("Últimas Atualizações", "Sem Categoria"):
                itens[k]["categoria"] = cat["nome"]
        if total_max and len(itens) >= total_max:
            break

    print("== Coletando SÉRIES ==", flush=True)
    for cat in CFG["categorias_series"]:
        url = f"{SITE}/tvshows/category/{cat['slug']}/"
        for it in coletar_categoria(sessao, url, "serie", cat["nome"], max_paginas):
            k = it["url"]
            if k not in itens:
                it["primeiro_visto"] = int(time.time())
                itens[k] = it
            elif cat["nome"] not in ("Últimas Atualizações", ""):
                if itens[k].get("categoria") in ("", "Últimas Atualizações"):
                    itens[k]["categoria"] = cat["nome"]

    salvar_json(CATALOGO_PATH, {"atualizado_em": int(time.time()), "itens": itens})
    filmes = sum(1 for v in itens.values() if v["tipo"] == "filme")
    series = sum(1 for v in itens.values() if v["tipo"] == "serie")
    print(f"Catálogo salvo: {len(itens)} títulos ({filmes} filmes, {series} séries)", flush=True)


if __name__ == "__main__":
    main()
