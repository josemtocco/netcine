#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Orquestra uma atualização completa: coleta catálogo, resolve/valida streams,
controla ativos (remoção só após 6 atualizações) e regenera as listas M3U."""
import json
import os
import sys
import time

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

import coletar
import gerar_m3u
from common import (CATALOGO_PATH, CFG, ESTADO_PATH, RELATORIO_PATH, ROOT,
                    carregar_json, criar_sessao, req, salvar_json)
from resolver import (dados_da_pagina, listar_episodios, resolver_code,
                      validar_m3u8)


def _int_env(nome, padrao):
    v = os.environ.get(nome, "").strip()
    try:
        return int(v) if v else int(padrao)
    except Exception:
        return int(padrao)


def _novo_item_movie(sessao, item_catalogo, estado, at, sessao_site):
    r = req(sessao_site, item_catalogo["url"])
    if r is None or r.status_code != 200:
        return [], f"pagina {getattr(r,'status_code','erro')}"
    dados = dados_da_pagina(r.text, item_catalogo)
    if not dados["codes"]:
        return [], "sem player na pagina"
    cats = dados["categorias"]
    cat = cats[0] if cats else item_catalogo.get("categoria") or "Sem Categoria"
    if cat == "Últimas Atualizações":
        cat = "Sem Categoria"
    variantes = len(dados["codes"])
    novos = []
    for code, label in dados["codes"]:
        titulo = dados["titulo"] or item_catalogo["titulo"]
        if variantes > 1 and label:
            titulo = f"{titulo} - {label}"
        item, msg = resolver_code(
            sessao, code, titulo, "filme", "Filmes", cat, dados["poster"],
            item_catalogo["url"], "", at,
        )
        if item:
            item["status"] = "ativo"
            novos.append(item)
        else:
            print(f"  [falhou] {titulo} ({code}): {msg}", flush=True)
    return novos, "ok"


def main():
    inicio = time.time()
    estado = carregar_json(ESTADO_PATH, {}) or {}
    estado.setdefault("atualizacao", 0)
    estado.setdefault("itens", {})
    estado.setdefault("series_expandidas", {})
    estado["atualizacao"] += 1
    at = estado["atualizacao"]
    print(f"===== ATUALIZAÇÃO #{at} ====", flush=True)

    if os.environ.get("PULAR_COLETA") != "1":
        coletar.main()

    catalogo = (carregar_json(CATALOGO_PATH, {}) or {}).get("itens", {})
    cat_urls = set(catalogo.keys())
    remover_apos = CFG["remover_apos_atualizacoes"]

    # 1) Presença: quem sumiu do site conta ausência; remove só após 6 atualizações.
    removidos = 0
    for item_id, it in list(estado["itens"].items()):
        origem = it.get("url_origem") or ""
        serie = it.get("url_serie") or ""
        presente = origem in cat_urls or (serie and serie in cat_urls)
        if presente:
            it["ausencias"] = 0
        else:
            it["ausencias"] = int(it.get("ausencias", 0)) + 1
            if it["ausencias"] >= remover_apos:
                arq = os.path.join(ROOT, it.get("arquivo", ""))
                if it.get("arquivo") and os.path.exists(arq):
                    try:
                        os.remove(arq)
                    except OSError:
                        pass
                del estado["itens"][item_id]
                removidos += 1
    print(f"Presença atualizada. Removidos após {remover_apos} ausências: {removidos}", flush=True)

    budget = _int_env("MAX_NOVOS_POR_EXECUCAO", CFG.get("max_novos_por_execucao", 80))
    sessao_site = criar_sessao()
    sessao_cdn = criar_sessao()
    usados = 0

    # 2) Expandir séries em episódios (pendentes) — até 6 séries por rodada.
    expandidas = 0
    max_expandir = _int_env("MAX_SERIES_EXPANDIR", 6)
    for url, alvo in catalogo.items():
        if alvo.get("tipo") != "serie" or url in estado["series_expandidas"]:
            continue
        if expandidas >= max_expandir or usados >= budget:
            break
        r = req(sessao_site, url)
        if r is None or r.status_code != 200:
            continue
        eps = listar_episodios(r.text, alvo)
        for ep in eps:
            estado["itens"].setdefault(ep["id"], ep)
        estado["series_expandidas"][url] = {"em": at, "episodios": len(eps)}
        expandidas += 1
        print(f"  série expandida: {alvo['titulo']} ({len(eps)} episódios)", flush=True)

    # 3) Resolver episódios pendentes.
    pendentes = [it for it in estado["itens"].values() if it.get("status") == "pendente"]
    for ep in pendentes:
        if usados >= budget:
            break
        if ep.get("url_serie") and ep["url_serie"] not in cat_urls:
            continue
        r = req(sessao_site, ep["url"])
        if r is None or r.status_code != 200:
            continue
        dados = dados_da_pagina(r.text, ep)
        if not dados["codes"]:
            continue
        usados += 1
        variantes = len(dados["codes"])
        for code, label in dados["codes"]:
            titulo = ep["titulo"]
            if variantes > 1 and label:
                titulo = f"{titulo} - {label}"
            item, msg = resolver_code(
                sessao_cdn, code, titulo, "episodio", "Séries", ep.get("categoria", "Sem Categoria"),
                ep.get("poster", ""), ep["url"], ep.get("url_serie", ""), at,
            )
            if item:
                item["status"] = "ativo"
                estado["itens"][code] = item
            else:
                print(f"  [falhou] {titulo} ({code}): {msg}", flush=True)
        estado["itens"].pop(ep["id"], None)
        print(f"  episódio resolvido: {ep['titulo']}", flush=True)

    # 4) Resolver filmes ainda não resolvidos.
    ja_resolvidos = {it.get("url_origem") for it in estado["itens"].values()}
    for url, alvo in catalogo.items():
        if usados >= budget:
            break
        if alvo.get("tipo") != "filme":
            continue
        if url in ja_resolvidos:
            continue
        novos, msg = _novo_item_movie(sessao_cdn, alvo, estado, at, sessao_site)
        usados += 1
        for it in novos:
            estado["itens"][it["id"]] = it
            ja_resolvidos.add(url)
        if novos:
            print(f"  + {novos[0]['titulo']} [{novos[0]['categoria']}] ({novos[0]['segmentos']} seg)", flush=True)
        if msg != "ok":
            print(f"  [info] {alvo['titulo']}: {msg}", flush=True)

    # 5) Revalidar alguns itens ativos (rotação) — falha conta como inatividade.
    reval = _int_env("MAX_REVALIDAR_POR_EXECUCAO", CFG.get("max_revalidar_por_execucao", 5))
    ativos = sorted([it for it in estado["itens"].values() if it.get("ativo")], key=lambda x: x.get("validado_em", 0))
    for it in ativos[:reval]:
        arq = os.path.join(ROOT, it.get("arquivo", ""))
        if not os.path.exists(arq):
            it["falhas"] = int(it.get("falhas", 0)) + 1
            continue
        ok, msg = validar_m3u8(arq)
        if ok:
            it["validado_em"] = at
            it["falhas"] = 0
        else:
            it["falhas"] = int(it.get("falhas", 0)) + 1
            print(f"  [revalidação falhou] {it['titulo']}: {msg[:120]}", flush=True)

    salvar_json(ESTADO_PATH, estado)
    total, grupos = gerar_m3u.gerar(estado, catalogo)

    ativos_n = sum(1 for it in estado["itens"].values() if it.get("ativo"))
    pend_n = sum(1 for it in estado["itens"].values() if it.get("status") == "pendente")
    rel = {
        "atualizacao": at,
        "gerado_em": int(time.time()),
        "duracao_seg": round(time.time() - inicio, 1),
        "catalogo_titulos": len(catalogo),
        "itens_na_m3u": total,
        "ativos": ativos_n,
        "pendentes": pend_n,
        "grupos": {f"{g[0]} | {g[1]}": len(v) for g, v in sorted(grupos.items())},
        "removidos_nesta_rodada": removidos,
        "novos_resolvidos_nesta_rodada": usados,
        "extensoes": "teste real de reprodução via ffmpeg (decodificação de áudio/vídeo)",
    }
    salvar_json(RELATORIO_PATH, rel)
    print(json.dumps(rel, ensure_ascii=False, indent=2), flush=True)
    print("===== FIM ====", flush=True)


if __name__ == "__main__":
    main()
