"""OBRA-3 R02 (09/12/2026, folha 016 «VIGAS PROTENDIDAS» da entrega): os cabos e a tabela de protensão das vigas
protendidas do TQS, lidos dos DXF que o TQS grava na pasta da planta (`PRO####E.DXF`, elevação dos cabos médios C1,
C2…, e `PRO####T.DXF`, tabela de protensão), pelo leitor do VigaCalc (`protensao_tqs.ler_cabos` e `ler_tabela`).

Cada cabo vai para a viga protendida da planta com a mesma altura e o comprimento mais perto (o cabo vai de face
externa a face externa dos apoios das pontas), em `Viga.protensao_tqs`: o cabo (perfil e ordenadas escritas pelo TQS,
ancoragens), a linha da tabela e o aço. O detalhe dos cabos e a tabela da prancha usam esses dados no lugar do cabo
calculado pelo Estructo (D-1339, hipótese: o cabo do TQS manda, como a armadura importada das vigas comuns). Sem Qt.
"""
from __future__ import annotations

import math
from dataclasses import asdict
from pathlib import Path

TOL_COMPRIMENTO = 0.60          # m: diferença máxima entre o cabo e o eixo da viga somado às meias larguras
TOL_ALTURA = 0.005              # m


def _comprimento_do_eixo(viga) -> float:
    pts = [tuple(p) for p in viga.pontos]
    return sum(math.dist(a, b) for a, b in zip(pts, pts[1:]))


def _comprimento_do_cabo(cabo) -> float:
    xs = [x for anel in cabo.contorno for x, _y in anel] or [x for x, _y in cabo.perfil]
    return (max(xs) - min(xs)) / 100.0


def dados_do_cabo(cabo, linha, tabela, arquivo: str) -> dict:
    return {"arquivo": arquivo, "aco": tabela.aco, "tipo": tabela.tipo,
            "cabo": {"nome": cabo.nome, "quantidade": int(cabo.quantidade),
                     "perfil": [list(map(float, p)) for p in cabo.perfil],
                     "estacoes": [list(map(float, p)) for p in cabo.estacoes], "altura": float(cabo.altura),
                     "contorno": [[list(map(float, p)) for p in anel] for anel in cabo.contorno],
                     "ancoragem_inicio": cabo.ancoragem_inicio, "ancoragem_fim": cabo.ancoragem_fim,
                     "grupo": cabo.grupo},
            "linha": asdict(linha) if linha is not None else None}


def cabo_do_tqs(dados: dict):
    """O `CaboTQS` gravado em `Viga.protensao_tqs`."""
    from estructo.protensao.vigacalc.protensao_tqs import CaboTQS
    c = dados["cabo"]
    return CaboTQS(c["nome"], int(c["quantidade"]), [tuple(p) for p in c["perfil"]],
                   [tuple(p) for p in c["estacoes"]], float(c["altura"]),
                   [[tuple(p) for p in anel] for anel in c["contorno"]], c["ancoragem_inicio"], c["ancoragem_fim"],
                   c.get("grupo", ""))


def importar_cabos_das_vigas(edificio, pastas: dict[str, Path]) -> list[str]:
    """Na importação pela pasta do TQS (`pastas`: id do pavimento → pasta da planta)."""
    from estructo.modelo.elementos import viga_protendida
    from estructo.protensao.vigacalc import protensao_tqs as ptqs
    avisos: list[str] = []
    for pav in edificio.pavimentos:
        pasta = pastas.get(pav.id)
        protendidas = [v for v in pav.vigas if viga_protendida(v)]
        if pasta is None or not protendidas or not Path(pasta).is_dir():
            continue
        elevacoes = sorted(Path(pasta).glob("PRO[0-9][0-9][0-9][0-9]E.DXF"))
        if not elevacoes:
            continue
        e = elevacoes[0]
        t = e.with_name(e.stem[:-1] + "T.DXF")
        try:
            cabos = [c for c in ptqs.ler_cabos(e) if c.grupo != "TRANSVERSAIS"]
            tabela = ptqs.ler_tabela(t) if t.exists() else None
        except Exception as erro:                 # noqa: BLE001 (arquivo do TQS ilegível: aviso, a planta segue)
            avisos.append(f"{pav.nome}: cabos das vigas protendidas do TQS não lidos ({e.name}: {str(erro)[:120]})")
            continue
        livres = list(cabos)
        for v in sorted(protendidas, key=lambda x: x.nome):
            b = v.b
            # a altura do cabo do TQS é a maior da viga (V902 'VP102' da OBRA-3: 26/50 nos três primeiros trechos e
            # 26/30 nos outros; a elevação do TQS traz h = 50)
            alturas = {float(v.h)} | {float(s.get("h", v.h)) for s in (getattr(v, "secoes_trecho", None) or [])}
            alvo = _comprimento_do_eixo(v)
            cand = [c for c in livres if any(abs(c.altura / 100.0 - h) <= TOL_ALTURA for h in alturas)
                    and abs(_comprimento_do_cabo(c) - alvo) <= TOL_COMPRIMENTO + max(b, 0.0)]
            if not cand:
                avisos.append(f"{pav.nome} {v.nome}: viga protendida sem cabo no {e.name} (fica o cabo calculado)")
                continue
            c = min(cand, key=lambda x: abs(_comprimento_do_cabo(x) - alvo))
            livres.remove(c)
            linha = None
            if tabela is not None:
                try:
                    linha = tabela.cabo(c.nome)
                except (KeyError, ValueError):
                    linha = None
            v.protensao_tqs = dados_do_cabo(c, linha, tabela or ptqs.TabelaProtensao("", "", []), e.name)
            avisos.append(f"{pav.nome} {v.nome}: cabo {c.nome} ({c.quantidade}X) do TQS ({e.name})")
    return avisos
