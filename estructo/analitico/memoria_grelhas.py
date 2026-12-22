"""As grelhas do último processamento global guardadas em disco, fora do projeto (GD.9, 14/12/2026).

O «Gerar detalhamento» reaproveita as grelhas resolvidas pelo global da sessão (textos das lajes, GD.5; cabos, GD.2).
Com o projeto aberto de novo, sem o global na sessão, cada etapa resolvia outra vez a grelha e o pórtico das mesas de
cada pavimento, e cada viga protendida o pórtico inteiro: OBRA-3 ~7 min, OBRA-7 mais de 80 min. Aqui as grelhas do
global (`ResultadoGlobal.vigas`, já com as vigas dimensionadas) ficam guardadas pela memória do G3
(`pilares.memoria_lances`: impressão do código na chave, gravação atômica, na dúvida recalcula), numa pasta irmã
(`memoria-grelhas`), aparada à parte.

Chaves:
- as grelhas de um global: o edifício e as assinaturas do modelo ao fim dele (`processamento.assinaturas_da_analise`,
  D-16 sem os cabos em planta, RR.12);
- o último global de cada edifício: as assinaturas dele. A etapa Protensão usa as grelhas do último global como na
  sessão (avisando a RPU mudada depois dele, D-1990); os textos das lajes, só com o modelo igual ao do global.
"""
from __future__ import annotations

import os
from pathlib import Path

LIMITE_BYTES = 2_000_000_000          # 2 GB; acima disso os mais antigos saem


def _pasta() -> Path | None:
    from estructo.pilares import memoria_lances as ml
    p = ml.pasta()
    return None if p is None else p.parent / "memoria-grelhas"


def _chave(*entradas) -> str | None:
    """Pelo texto JSON das entradas (só textos): o pickle das mesmas entradas muda com a identidade dos objetos (o id
    do pavimento que também está nas assinaturas sai como referência), e a chave de quem lê não bateria."""
    import json

    from estructo.pilares import memoria_lances as ml
    return ml.chave("grelhas", json.dumps(entradas, ensure_ascii=False)) if _pasta() is not None else None


def _ler(k):
    from estructo.pilares import memoria_lances as ml
    if k is None:
        return None
    achou, valor = ml.ler_em(_pasta(), k)
    return valor if achou else None


def _gravar(k, valor) -> bool:
    from estructo.pilares import memoria_lances as ml
    return k is not None and ml.gravar_em(_pasta(), k, valor, conferir=False, limite=LIMITE_BYTES)


def _ja_guardada(k) -> bool:
    """RR.17 (15/12/2026): a grelha com esta chave já está no disco (o 2º global sem mudança). A chave tem o modelo, os
    critérios e a impressão do código, então o conteúdo seria o mesmo: só renova a data (a aparação tira os mais
    antigos) em vez de refazer o pickle, que na OBRA-7 levava ~15 s na linha da interface. Um arquivo ilegível não
    muda nada: quem lê e não acha recalcula a grelha, como sem memória."""
    from estructo.pilares import memoria_lances as ml
    if k is None:
        return False
    try:
        arq = ml._arquivo(k, _pasta())
        if not arq.is_file():
            return False
        os.utime(arq)
        return True
    except OSError:
        return False


def _assinaturas(edificio, criterios) -> tuple:
    from estructo import processamento as prc
    return tuple(sorted(prc.assinaturas_da_analise(edificio, criterios or ()).items()))    # RR.12: sem os cabos


def guardar(edificio, assinaturas: dict, grelhas: dict) -> int:
    """Guarda as `grelhas` ({id do pavimento: ProcessamentoGrelha}) do global que terminou com estas `assinaturas`;
    devolve quantas. A grelha que não se deixa guardar fica de fora (a etapa a resolve, como antes)."""
    if _pasta() is None or not grelhas:
        return 0
    _ULTIMAS.update(chave=None, grelhas=None)
    assin = tuple(sorted(assinaturas.items()))
    feitas = []
    for pid, g in grelhas.items():
        k = _chave("grelha_do_global", edificio.id, pid, assin)
        if g is not None and (_ja_guardada(k) or _gravar(k, g)):
            feitas.append(pid)
    _gravar(_chave("grelhas_do_global", edificio.id, assin), tuple(feitas))
    _gravar(_chave("ultimo_global", edificio.id), assin)
    return len(feitas)


# GD.10b (14/12/2026): as últimas grelhas lidas, para a etapa Protensão e os textos das lajes do mesmo «Gerar
# detalhamento» não lerem as mesmas do disco duas vezes (OBRA-3 aberta de novo: ~0,7 s). Como as do global da sessão,
# os objetos são os mesmos para quem pede; o dicionário é sempre outro (quem usa guarda nele a grelha que resolver).
_ULTIMAS: dict = {"chave": None, "grelhas": None}


def _do_global(edificio, assin: tuple) -> dict:
    chave = (_pasta(), edificio.id, assin)
    if _ULTIMAS["chave"] == chave:
        return dict(_ULTIMAS["grelhas"])
    ids = _ler(_chave("grelhas_do_global", edificio.id, assin)) or ()
    saida = {}
    for pid in ids:
        g = _ler(_chave("grelha_do_global", edificio.id, pid, assin))
        if g is not None:
            saida[pid] = g
    if saida:
        _ULTIMAS.update(chave=chave, grelhas=saida)
    return dict(saida)


def do_modelo(edificio, criterios) -> dict:
    """As grelhas guardadas de um global com o modelo igual ao de agora ({} sem nenhuma)."""
    if _pasta() is None:
        return {}
    return _do_global(edificio, _assinaturas(edificio, criterios))


def do_ultimo_global(edificio) -> tuple[dict, dict | None]:
    """(grelhas, assinaturas) do último global guardado deste edifício, ({}, None) sem nenhum."""
    if _pasta() is None:
        return {}, None
    assin = _ler(_chave("ultimo_global", edificio.id))
    if not assin:
        return {}, None
    return _do_global(edificio, assin), dict(assin)


def esquecer(edificio, criterios=()) -> int:
    """LE.1 (Limpar edifício, 16/12/2026): esquece o último global do edifício: tira as marcas «último global» e as
    listas de grelhas dele e do modelo de agora, para o «Gerar detalhamento» não reaproveitar um global que o
    engenheiro apagou (pede o Processar de novo). As grelhas em si ficam como cache, sem índice que as ache, e saem na
    aparação. Devolve quantos arquivos saíram."""
    from estructo.pilares import memoria_lances as ml
    if _pasta() is None:
        return 0
    _ULTIMAS.update(chave=None, grelhas=None)
    chaves = [_chave("ultimo_global", edificio.id), _chave("grelhas_do_global", edificio.id,
                                                            _assinaturas(edificio, criterios))]
    ultimo = _ler(chaves[0])
    if ultimo:
        chaves.append(_chave("grelhas_do_global", edificio.id, tuple(ultimo)))
    feitos = 0
    for k in chaves:
        if k is None:
            continue
        try:
            ml._arquivo(k, _pasta()).unlink()
            feitos += 1
        except OSError:
            continue
    return feitos
