#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Gera as listas M3U para SS IPTV a partir do estado validado."""
import os

from common import (CFG, ROOT, base_streams, carregar_json, salvar_json)

M3U_CONTEUDO = os.path.join(ROOT, "netcine.m3u")
M3U_AO_VIVO = os.path.join(ROOT, "canais_ao_vivo.m3u")

def _ordem_categoria(grupo, categoria):
    cats = CFG["categorias_filmes"] if grupo == "Filmes" else CFG["categorias_series"]
    for i, c in enumerate(cats):
        if c["nome"] == categoria:
            return i
    return 999


def gerar(estado, catalogo=None):
    base = base_streams().rstrip("/")
    itens = [
        it for it in estado.get("itens", {}).values()
        if it.get("ativo") and it.get("ausencias", 0) < CFG["remover_apos_atualizacoes"] and it.get("arquivo")
        and os.path.exists(os.path.join(ROOT, it["arquivo"]))
    ]
    grupos = {}
    for it in itens:
        grupos.setdefault((it.get("grupo", "Filmes"), it.get("categoria", "Sem Categoria")), []).append(it)

    linhas = [
        "#EXTM3U",
        "#PLAYLIST:Netcine - Filmes e Series",
        "#URL:https://cardume.lat/",
    ]
    for (grupo, cat) in sorted(grupos, key=lambda g: (0 if g[0] == "Filmes" else 1, _ordem_categoria(g[0], g[1]), g[1])):
        for it in sorted(grupos[(grupo, cat)], key=lambda x: x["titulo"].lower()):
            titulo = it["titulo"].replace('"', "'").strip()
            logo = (it.get("poster") or "").replace('"', "%22").strip()
            url = f"{base}/{it['arquivo']}"
            linhas.append(
                f'#EXTINF:-1 tvg-id="{it["id"]}" tvg-name="{titulo}" tvg-logo="{logo}" '
                f'group-title="{grupo} | {cat}" content-type="video",{titulo}'
            )
            linhas.append(f"#EXTVLCOPT:http-referrer={CFG['referer']}")
            linhas.append(f"#EXTVLCOPT:http-user-agent={CFG['user_agent']}")
            linhas.append("#EXTSIZE: médium")
            linhas.append(url)
    with open(M3U_CONTEUDO, "w", encoding="utf-8", newline="\n") as f:
        f.write("\n".join(linhas) + "\n")

    # O site cardume.lat não publica canais ao vivo (apenas filmes e séries VOD).
    with open(M3U_AO_VIVO, "w", encoding="utf-8", newline="\n") as f:
        f.write("#EXTM3U\n")
        f.write("#PLAYLIST:Netcine - Canais ao Vivo\n")
        f.write("# O site cardume.lat nao possui secao de canais ao vivo.\n")
        f.write("# Esta lista fica pronta para receber canais caso a fonte passe a oferecer.\n")

    return len(itens), grupos


if __name__ == "__main__":
    from common import ESTADO_PATH
    est = carregar_json(ESTADO_PATH, {"itens": {}})
    n, g = gerar(est)
    print(f"M3U gerada com {n} itens em {len(g)} grupos")
