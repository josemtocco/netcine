#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Funções e configurações compartilhadas pelo projeto Netcine IPTV."""
import hashlib
import json
import os
import re
import time
import unicodedata

import requests

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
DATA_DIR = os.path.join(ROOT, "data")
STREAMS_DIR = os.path.join(ROOT, "streams")
CONFIG_PATH = os.path.join(ROOT, "config", "ajustes.json")
CATALOGO_PATH = os.path.join(DATA_DIR, "catalogo.json")
ESTADO_PATH = os.path.join(DATA_DIR, "estado.json")
RELATORIO_PATH = os.path.join(DATA_DIR, "relatorio.json")


def carregar_cfg():
    with open(CONFIG_PATH, encoding="utf-8") as f:
        return json.load(f)


CFG = carregar_cfg()
UA = CFG["user_agent"]
SITE = CFG["site"].rstrip("/")
REFERER = CFG["referer"]


def carregar_json(caminho, padrao=None):
    if not os.path.exists(caminho):
        return padrao
    try:
        with open(caminho, encoding="utf-8") as f:
            return json.load(f)
    except Exception:
        return padrao


def salvar_json(caminho, dados):
    os.makedirs(os.path.dirname(caminho), exist_ok=True)
    tmp = caminho + ".tmp"
    with open(tmp, "w", encoding="utf-8") as f:
        json.dump(dados, f, ensure_ascii=False, indent=1, sort_keys=True)
    os.replace(tmp, caminho)


def slugify(texto):
    texto = unicodedata.normalize("NFKD", texto or "")
    texto = "".join(c for c in texto if not unicodedata.combining(c))
    texto = texto.lower()
    texto = re.sub(r"[^a-z0-9]+", "-", texto).strip("-")
    return texto[:70] or "item"


def hash_curto(texto, n=8):
    return hashlib.sha1(texto.encode("utf-8")).hexdigest()[:n]


def criar_sessao():
    s = requests.Session()
    s.headers.update({
        "User-Agent": UA,
        "Accept": "text/html,application/xhtml+xml,application/xml;q=0.9,*/*;q=0.8",
        "Accept-Language": "pt-BR,pt;q=0.9,en;q=0.8",
    })
    return s


def req(sessao, url, tentativas=3, timeout=30, **kwargs):
    """GET com novas tentativas. Retorna Response ou None."""
    headers = kwargs.pop("headers", {}) or {}
    headers.setdefault("User-Agent", UA)
    for i in range(tentativas):
        try:
            r = sessao.get(url, headers=headers, timeout=timeout, **kwargs)
            if r.status_code < 500:
                return r
        except Exception:
            pass
        time.sleep(1.2 * (i + 1))
    return None


def extrair_iframes(html_soup):
    """Retorna [(code, label)] dos players da página (ignora comentários)."""
    iframes = []
    for fr in html_soup.select("#player-container iframe"):
        if fr.get("id") == "commentsIframe":
            continue
        src = fr.get("src") or fr.get("data-src") or ""
        m = re.search(r"[?&]n=([^&]+)", src)
        if m:
            iframes.append(m.group(1).strip())
    labels = []
    for a in html_soup.select(".player-menu li a"):
        labels.append(a.get_text(" ", strip=True))
    out = []
    for i, code in enumerate(iframes):
        label = labels[i] if i < len(labels) else ""
        out.append((code, label))
    return out


def base_streams():
    """URL pública onde ficam os .m3u8 (GitHub Pages / variável)."""
    base = os.environ.get("STREAMS_BASE_URL", "").strip()
    if base:
        return base.rstrip("/")
    repo = os.environ.get("GITHUB_REPOSITORY", "").strip()
    if repo and "/" in repo:
        owner, name = repo.split("/", 1)
        return f"https://{owner}.github.io/{name}"
    return "https://SEU_USUARIO.github.io/netcine"
