# Netcine IPTV — listas M3U para SS IPTV

Gera automaticamente a cada **6 horas**, via GitHub Actions, uma lista M3U de **filmes e séries** do [cardume.lat](https://cardume.lat/) e uma lista de **canais ao vivo** (vazia — explicação abaixo).

## Arquivos gerados

| Arquivo | Conteúdo |
|---|---|\n| `netcine.m3u` | Filmes e séries, agrupados por `Filmes | Categoria` e `Séries | Categoria`, nomes e categorias como no site |
| `canais_ao_vivo.m3u` | Lista de canais ao vivo (a fonte não publica canais ao vivo) |
| `streams/*.m3u8` | Playlists HLS estáticas de cada título, publicadas no GitHub Pages |
| `data/estado.json` | Controle de ativos, ausências e validações |
| `data/relatorio.json` | Resumo de cada atualização |

Cada item da M3U usa `content-type="video"`, `#EXTSIZE: médium`, `#EXTVLCOPT:http-referrer=https://cardume.lat/` e o `group-title` no formato `Filmes | Ação`.

## Regra de manutenção

- **Ativos são mantidos.**
- **Novos** títulos encontrados no site entram na fila e são adicionados após gerar e testar o stream.
- Um título que some do catálogo ganha 1 "ausência" por atualização e só é **removido após 6 atualizações** consecutivas ausente (igual para falhas de redação/revalidação).
- A coleta percorre **todas as páginas** de cada categoria (link "Seguinte" / `/page/N/`) até não haver mais páginas.
- Todo stream só entra na lista depois de **teste real de reprodução** com `ffmpeg` (áudio/vídeo decodificados), não apenas resposta HTTP 200.

## Por que a lista de canais ao vivo está vazia

O site `cardume.lat` **não possui seção de canais ao vivo** — o catálogo é somente de filmes e séries sob demanda (o menu só tem Filmes, Séries, Desenhos, Mais Populares e Títulos por Ano; rotas como `/tv`, `/canais`, `/ao-vivo` retornam 404). A lista `canais_ao_vivo.m3u` é entregue pronta (cabeçalho válido) para receber canais caso a fonte passe a oferecê-los.

## Como funciona a resolução (importante)

1. A página do título tem um player `media-player/hlsarchive.php?n=CODIGO`.
2. O CDN guarda os segmentos em `https://server.my-pictures.lat/CODIGO-BAIXO/file_NNNN.woff|css|html|js` — **exige o Referer `https://cardume.lat/`** (sem ele, 404).
3. O projeto gera um `.m3u8` estático por título (VOD, segmentos absolutos) e o publica no GitHub Pages do seu repositório. O `#EXTVLCOPT:http-referrer` da M3U entrega o Referer ao player.
4. Esse caminho dispensa proxy Brasil, captcha e token temporário, e funciona de qualquer país — inclusive no GitHub Actions.

## Implantação no GitHub

1. Crie um repositório (ex.: `netcine`) e envie todo o conteúdo desta pasta para a branch `main`.
2. Em **Settings → Pages**, escolha **Source: GitHub Actions**.
3. Em **Settings → Actions → General**, permita "Read and write permissions" para o `GITHUB_TOKEN` (necessário para o commit automático).
4. Rode o workflow uma vez em **Actions → Atualizar listas Netcine → Run workflow**. Ele:
   - atualiza o catálogo e resolve/valida novos títulos (limite de 120 por execução);
   - reescreve os links dos `.m3u8` para `https://SEU_USUARIO.github.io/SEU_REPO/streams/...` automaticamente;
   - commita `data/`, `streams/`, `netcine.m3u` e `canais_ao_vivo.m3u`;
   - publica a pasta `streams/` no GitHub Pages.
5. No SS IPTV, carregue `https://raw.githubusercontent.com/SEU_USUARIO/SEU_REPO/main/netcine.m3u`.

> Observação: na primeira execução o Pages pode levar 1–2 minutos para ficar disponível. Rode o workflow de novo se os streams ainda não abrirem.

## Rodar no computador (Brasil)

- Windows: dê dois cliques em `atualizar.bat`.
- Linux/macOS: `pip install -r requirements.txt && python3 scripts/atualizar.py`.

Variáveis úteis: `MAX_NOVOS_POR_EXECUCAO`, `MAX_PAGINAS_POR_CATEGORIA`, `MAX_SERIES_EXPANDIR`, `MAX_REVALIDAR_POR_EXECUCAO`, `STREAMS_BASE_URL` (para testes locais), `PULAR_COLETA=1`.

## Estrutura

```
config/ajustes.json      site, referer, CDN, categorias, regra das 6 atualizações
scripts/common.py        utilidades e configuração
scripts/coletar.py       catálogo completo com paginação
scripts/resolver.py      códigos, m3u8 local e teste real com ffmpeg
scripts/gerar_m3u.py     geração de netcine.m3u e canais_ao_vivo.m3u
scripts/atualizar.py     orquestração e relatório
.github/workflows/atualizar.yml  cron 6h + commit + GitHub Pages
```
