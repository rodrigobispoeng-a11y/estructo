"""PB.3 (T.13, ponte completa e sem perda): aplica ao edifício importado do TQS os critérios que o LDF não traz, lidos
pela API do TQS no `volta.json` (`tools/tqs_ponte/ler_do_tqs.py`). Sem Qt e sem o pacote `TQS`.

O que se aplica (o inverso da ida, `estructo.tqs.ida` e `montar_no_tqs.py`, PB.1):
- fck de vigas e lajes, de pilares (base e variações por piso, pisos contados a partir de 0 = a primeira planta,
  repetições incluídas: D-1114 confirmada na rodada PB.1) e de fundações; fck de cada planta quando difere;
- classe de agressividade (`environmentalClass` 0..3 = I..IV, D-1112) como CAA do edifício, sem as notas a/b;
- cobrimentos: só os que diferem do nominal da tabela 7.2 pela CAA lida viram cobrimento do usuário (mm);
- vento NBR 6123: V0, S1, categoria, classe, S3 e os casos (ângulo, Ca, cota inicial); os pares de casos do mesmo
  ângulo com excentricidade +e/−e (como a ida grava, D-367) voltam como um caso com a excentricidade do edifício;
- modelo estrutural IV ou VI;
- casos de carga adicionais do usuário: nome (título do TQS), natureza (grupo permanente/acidental) e ψ.
O que o Estructo não guarda fica nos avisos (desaprumo, 2ª ordem, excentricidades diferentes por caso, cargas dos
casos adicionais, que o LDF lido ainda não traz; PB.4).
"""
from __future__ import annotations

import json
import math
from pathlib import Path
from typing import Any

from estructo.modelo.casos_carga import CasoCarga
from estructo.modelo.vento import CasoVento

FORMATO = "estructo-volta-tqs"
# onde o `ler_do_tqs.py` grava e a importação procura, pelo nome da pasta do edifício do TQS (nunca na pasta do TQS)
PASTA_PADRAO = Path.home() / "Documents" / "Estructo" / "volta-tqs"


def arquivo_de(nome_edificio: str, pasta: Path | None = None) -> Path:
    return Path(pasta or PASTA_PADRAO) / f"{nome_edificio}.json"


def ler(nome_edificio: str, pasta: Path | None = None) -> dict | None:
    """O `volta.json` do edifício do TQS, se o `ler_do_tqs.py` já o gravou; None se não existe."""
    arq = arquivo_de(nome_edificio, pasta)
    if not arq.is_file():
        return None
    return json.loads(arq.read_text(encoding="utf-8"))
TOL_COBRIMENTO = 0.05          # cm
TOL_FCK = 1e-6


def _pisos(edificio) -> list:
    """Pavimento de cada piso do TQS (pisos a partir de 0, de baixo para cima, repetições incluídas)."""
    pisos = []
    for pav in sorted(edificio.pavimentos, key=lambda p: p.cota):
        n = pav.repeticoes if isinstance(pav.repeticoes, int) and pav.repeticoes >= 1 else 1
        pisos += [pav] * n
    return pisos


def _fck_do_piso(base: float, variacoes, piso: int) -> float:
    """A variação de menor «até o piso» que cobre o piso; sem nenhuma, a base (TQS: SetColumnConcreteVariantion)."""
    for f, ate in sorted(variacoes, key=lambda v: v[1]):
        if piso <= ate and f:
            return float(f)
    return float(base)


def _materiais(edificio, mat: dict, plantas: list[dict], avisos: list[str]) -> None:
    if mat.get("fck_vigas_lajes"):
        edificio.fck = float(mat["fck_vigas_lajes"])
    if mat.get("fck_fundacoes"):
        edificio.fck_fundacoes = float(mat["fck_fundacoes"])
    base = mat.get("fck_pilares")
    if base:
        edificio.fck_pilares = float(base)
        variacoes = mat.get("variacoes_pilares") or []
        por_pav: dict[str, list[float]] = {}
        for i, pav in enumerate(_pisos(edificio)):
            por_pav.setdefault(pav.id, []).append(_fck_do_piso(base, variacoes, i))
        for pav in edificio.pavimentos:
            valores = por_pav.get(pav.id)
            if not valores:
                continue
            if len(set(valores)) > 1:
                avisos.append(f"{pav.nome}: pilares com fck {', '.join(f'C{v:g}' for v in valores)} nas repetições "
                              f"no TQS; fica C{valores[0]:g} (o da primeira)")
            pav.fck_pilares = None if abs(valores[0] - edificio.fck_pilares) < TOL_FCK else valores[0]
    por_nome = {p.get("nome"): p for p in plantas}
    for pav in edificio.pavimentos:
        f = (por_nome.get(pav.nome) or {}).get("fck")
        if f:
            pav.fck = None if abs(float(f) - edificio.fck) < TOL_FCK else float(f)
    caa = mat.get("caa")
    if caa in ("I", "II", "III", "IV"):
        edificio.caa, edificio.caa_nota_a, edificio.caa_nota_b = caa, False, False


def _cobrimentos(edificio, cov: dict, avisos: list[str]) -> None:
    """Cobrimento do TQS (cm) → cobrimento do usuário (mm) só onde difere do nominal da CAA lida."""
    from estructo.tqs.ida import cobrimentos as nominais
    antes = dict(edificio.cobrimentos_usuario or {})
    edificio.cobrimentos_usuario = {}
    nominal = nominais(edificio)
    mapa = {"laje": ("slabLowerCover", "slabUpperCover"), "viga/pilar": ("beamCover", "columnCover"),
            "em contato com o solo": ("foundationCover", "beamAndSlabSoilCover"),
            "pilar junto à fundação": ("columnSoilCover",)}
    usuario = {}
    for el, campos in mapa.items():
        valores = [cov.get(c) for c in campos if cov.get(c) is not None]
        if not valores:
            if el in antes:
                usuario[el] = antes[el]
            continue
        if max(valores) - min(valores) > TOL_COBRIMENTO:
            avisos.append(f"cobrimento «{el}» diferente no TQS ({', '.join(f'{c} {cov.get(c):g}' for c in campos)} "
                          f"cm); fica o maior, {max(valores):g} cm")
        v = max(valores)
        if abs(v - nominal[el]) > TOL_COBRIMENTO:
            usuario[el] = round(v * 10.0, 3)
    edificio.cobrimentos_usuario = usuario


def _vento(edificio, v: dict, avisos: list[str]) -> None:
    casos = v.get("casos") or []
    if not v.get("v0") or not casos:
        avisos.append("TQS sem vento NBR 6123 (V0 ou casos); o vento do Estructo fica como estava")
        return
    vento = edificio.vento
    vento.v0, vento.s1, vento.s3 = float(v["v0"]), float(v.get("s1") or 1.0), float(v.get("s3") or 1.0)
    if v.get("categoria"):
        vento.categoria = v["categoria"]
    if v.get("classe"):
        vento.classe = v["classe"]
    por_angulo: dict[float, list[dict]] = {}
    for c in casos:
        por_angulo.setdefault(round(float(c["angulo"]), 6), []).append(c)
    novos, excs = [], set()
    for ang, grupo in por_angulo.items():
        c = grupo[0]
        if len({(round(g["ca"], 6), g.get("cota_inicial")) for g in grupo}) > 1:
            avisos.append(f"vento a {ang:g}°: casos do TQS com Ca ou cota diferentes; fica o primeiro")
        for g in grupo:
            for e in g.get("excentricidades") or []:
                excs.add(round(abs(float(e[3])), 4))
        novos.append(CasoVento(math.radians(ang), ca=c["ca"], cota_inicial=c.get("cota_inicial")))
    vento.casos = novos
    if excs:
        if len(excs) > 1:
            avisos.append(f"vento: excentricidades diferentes no TQS ({', '.join(f'{x:g}' for x in sorted(excs))} %); "
                          f"fica a maior")
        vento.excentricidade = max(excs)
    else:
        vento.excentricidade = 0.0


def _casos(edificio, casos: list[dict], avisos: list[str]) -> None:
    existentes = {c.nome for c in edificio.casos_carga}
    for c in casos:
        if not c.get("adicional"):
            continue
        nome = c.get("titulo") or c.get("prefixo")
        if nome in existentes:
            continue
        if c.get("grupo") not in ("permanente", "acidental"):
            avisos.append(f"caso «{nome}» do TQS ({c.get('grupo')}) não tem natureza no Estructo; não criado")
            continue
        variavel = c["grupo"] == "acidental"
        psi = tuple(float(x) for x in c.get("psi") or ()) if variavel else None
        edificio.casos_carga.append(CasoCarga(nome, "Variável" if variavel else "Permanente",
                                              psi=psi if psi and len(psi) == 3 else None))
        existentes.add(nome)
        avisos.append(f"caso «{nome}» do TQS criado; as cargas dele ainda não vêm do LDF (PB.4), confira")


def aplicar(edificio, volta: dict[str, Any]) -> list[str]:
    """Aplica o `volta.json` ao edifício (no lugar) e devolve os avisos."""
    if volta.get("formato") != FORMATO:
        raise ValueError(f"arquivo de volta do TQS com formato {volta.get('formato')!r}")
    avisos: list[str] = []
    _materiais(edificio, volta.get("materiais") or {}, volta.get("plantas") or [], avisos)
    _cobrimentos(edificio, volta.get("cobrimentos") or {}, avisos)
    _vento(edificio, volta.get("vento") or {}, avisos)
    modelo = (volta.get("modelo") or {}).get("estrutural")
    if modelo in ("IV", "VI"):
        edificio.modelo_estrutural = modelo
    elif modelo is not None:
        avisos.append(f"modelo estrutural {modelo} do TQS não existe no Estructo (só IV e VI); fica "
                      f"{edificio.modelo_estrutural}")
    segunda = (volta.get("modelo") or {}).get("segunda_ordem")
    if segunda:
        avisos.append(f"2ª ordem global no TQS por {'P-Δ' if segunda == 'p_delta' else 'γz'}: confira o critério "
                      "«p_delta_aplicar» do projeto")
    desaprumo = (volta.get("desaprumo") or {}).get("casos")
    if desaprumo is not None:
        avisos.append(f"desaprumo: {desaprumo} caso(s) no TQS; o Estructo calcula o desaprumo pela NBR 6118 (11.3.3.4)")
    _casos(edificio, volta.get("casos") or [], avisos)
    return avisos
