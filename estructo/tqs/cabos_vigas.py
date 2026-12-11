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
import tempfile
from dataclasses import asdict
from itertools import pairwise
from pathlib import Path

TOL_COMPRIMENTO = 0.60          # m: diferença máxima entre o cabo e o eixo da viga somado às meias larguras
TOL_ALTURA = 0.005              # m


def _comprimento_do_eixo(viga) -> float:
    pts = [tuple(p) for p in viga.pontos]
    return sum(math.dist(a, b) for a, b in pairwise(pts))


def _comprimento_do_cabo(cabo) -> float:
    xs = [x for anel in cabo.contorno for x, _y in anel] or [x for x, _y in cabo.perfil]
    return (max(xs) - min(xs)) / 100.0


def _alturas_do_cabo(cabo) -> set[float]:
    """As alturas (cm) que a elevação do TQS mostra: a do leitor e a distância entre duas linhas horizontais longas
    do contorno (D-1693: OBRA-9 R02, C1 com dente embaixo da ponta lido com h 125 para a VP201 19/85, linhas em
    10/40/125; C6 desenhado junto do C7, linhas em 20/40/80, para a V906 h 40)."""
    ys = sorted({round(a[1], 1) for anel in cabo.contorno for a, b in pairwise(anel)
                 if abs(a[1] - b[1]) < 0.01 and abs(a[0] - b[0]) >= 100.0})
    return {round(float(cabo.altura), 1)} | {round(b - a, 1) for i, a in enumerate(ys) for b in ys[i + 1:]}


def _mesmo_perfil(a, b, tol: float = 0.1) -> bool:
    """Dois cabos com o mesmo perfil (cm) e o mesmo comprimento."""
    return (len(a.perfil) == len(b.perfil) and abs(_comprimento_do_cabo(a) - _comprimento_do_cabo(b)) <= 0.01
            and all(abs(p[0] - q[0]) <= tol and abs(p[1] - q[1]) <= tol for p, q in zip(a.perfil, b.perfil)))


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


def _dxf_do_dwg(dwg: Path, pasta: Path) -> Path:
    from estructo.tqs.dwg_para_dxf import converter
    return converter(dwg, pasta / (dwg.stem + ".DXF"))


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
        temp = None
        if not elevacoes:
            # D-1693: sem o DXF exportado, o TQS só tem o DWG (OBRA-9 R02): converte para uma pasta temporária
            dwgs = sorted(Path(pasta).glob("PRO[0-9][0-9][0-9][0-9]E.DWG"))
            if not dwgs:
                continue
            temp = tempfile.TemporaryDirectory(prefix="estructo-pro-")
            try:
                elevacoes = [_dxf_do_dwg(dwgs[0], Path(temp.name))]
                td = dwgs[0].with_name(dwgs[0].stem[:-1] + "T.DWG")
                if td.exists():
                    _dxf_do_dwg(td, Path(temp.name))
            except Exception as erro:             # noqa: BLE001 (DWG ilegível: aviso, a planta segue)
                avisos.append(f"{pav.nome}: cabos das vigas protendidas do TQS não lidos ({dwgs[0].name}: "
                              f"{str(erro)[:120]})")
                temp.cleanup()
                continue
        e = elevacoes[0]
        t = e.with_name(e.stem[:-1] + "T.DXF")
        try:
            # D-1693: os TRANSVERSAIS do TQS também são cabos de vigas (OBRA-9 R02: V904–V907); os LONGITUDINAIS têm a
            # preferência, como antes
            cabos = ptqs.ler_cabos(e)
            tabela = ptqs.ler_tabela(t) if t.exists() else None
        except Exception as erro:                 # noqa: BLE001 (arquivo do TQS ilegível: aviso, a planta segue)
            avisos.append(f"{pav.nome}: cabos das vigas protendidas do TQS não lidos ({e.name}: {str(erro)[:120]})")
            continue
        finally:
            if temp is not None:
                temp.cleanup()
        if temp is not None:
            e = e.with_suffix(".DWG")             # o nome gravado na viga é o do arquivo do TQS
        livres = list(cabos)
        for v in sorted(protendidas, key=lambda x: x.nome):
            b = v.b
            # a altura do cabo do TQS é a maior da viga (V902 'VP102' da OBRA-3: 26/50 nos três primeiros trechos e
            # 26/30 nos outros; a elevação do TQS traz h = 50)
            alturas = {float(v.h)} | {float(s.get("h", v.h)) for s in (getattr(v, "secoes_trecho", None) or [])}
            alvo = _comprimento_do_eixo(v)
            def serve(c, alturas=alturas, alvo=alvo, b=b) -> bool:
                return (any(abs(a / 100.0 - h) <= TOL_ALTURA for h in alturas for a in _alturas_do_cabo(c))
                        and abs(_comprimento_do_cabo(c) - alvo) <= TOL_COMPRIMENTO + max(b, 0.0))

            cand = [c for c in livres if serve(c)]
            if not cand:
                # D-1693: cabo igual (mesmo perfil) a um que serve e já foi usado: o TQS desenha os cabos iguais um a
                # um e junta na tabela («C6 A C7», OBRA-9 R02 V906 = V907), e o contorno do segundo pode vir errado
                usados = [c for c in cabos if serve(c) and c not in livres]
                cand = [c for c in livres if any(_mesmo_perfil(c, u) for u in usados)]
            if not cand:
                avisos.append(f"{pav.nome} {v.nome}: viga protendida sem cabo no {e.name} (fica o cabo calculado)")
                continue
            c = min(cand, key=lambda x: (x.grupo == "TRANSVERSAIS",
                                         not any(abs(x.altura / 100.0 - h) <= TOL_ALTURA for h in alturas),
                                         abs(_comprimento_do_cabo(x) - alvo)))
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
