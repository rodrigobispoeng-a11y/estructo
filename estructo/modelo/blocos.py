"""Q.2b: bloco sobre estacas no modelo (`elementos.BlocoEstacas`): geometria em planta, validação e conversão para o
contrato de cálculo da frente de blocos (`fundacoes.blocos.contrato.Bloco`). Sem Qt.

Sistema local do bloco (o do contrato): origem em `bloco.origem`, x local girado de `bloco.angulo` (rad,
anti-horário), z para cima e z = 0 no fundo do bloco. Ponto local (u, v) → planta: origem + R(θ)·(u, v).

Pilar no bloco (hipótese da D-216): o ponto de referência, onde os esforços do pilar chegam, é o centroide da seção do
pilar na planta do bloco; o polígono da seção vai em coordenadas locais em relação a esse ponto, já girado
(`rotacao` = 0), para servir a qualquer forma de pilar (retangular, L, U, circular, poligonal).
"""
from __future__ import annotations

import math
from typing import Any

from estructo.geometria import poligonos as pg

FYK_PADRAO = 500.0                       # MPa, CA-50 (NBR 7480), o aço das armaduras do edifício
ELEMENTO_COBRIMENTO = "em contato com o solo"   # linha da NBR 6118, tabela 7.2, usada para o bloco


def _finito(x: Any) -> bool:
    return isinstance(x, (int, float)) and not isinstance(x, bool) and math.isfinite(x)


def _positivo(x: Any) -> bool:
    return _finito(x) and x > 0


def para_planta(bloco, ponto) -> tuple[float, float]:
    """Ponto local (u, v) do bloco → planta."""
    c, s = math.cos(bloco.angulo), math.sin(bloco.angulo)
    u, v = ponto
    return (bloco.origem[0] + c * u - s * v, bloco.origem[1] + s * u + c * v)


def para_local(bloco, ponto) -> tuple[float, float]:
    """Ponto da planta → local (u, v) do bloco (rotação inversa)."""
    c, s = math.cos(bloco.angulo), math.sin(bloco.angulo)
    dx, dy = ponto[0] - bloco.origem[0], ponto[1] - bloco.origem[1]
    return (c * dx + s * dy, -s * dx + c * dy)


def contorno_na_planta(bloco) -> list[tuple[float, float]]:
    return [para_planta(bloco, p) for p in bloco.contorno]


def estacas_na_planta(bloco) -> list[tuple[Any, tuple[float, float]]]:
    """(estaca, centro da cabeça na planta) de cada estaca."""
    return [(e, para_planta(bloco, (e.x, e.y))) for e in bloco.estacas]


def cota_do_topo(bloco, cota_da_planta: float) -> float:
    """Topo do bloco: cota da planta menos o desnível (positivo para baixo, convenção do DFS)."""
    return cota_da_planta - float(bloco.desnivel_topo)


def secao_do_pilar(edificio, pilar, pavimento_id: str) -> list[tuple[float, float]]:
    """Seção do pilar na planta (a do lance da planta do bloco; sem lance, a do primeiro)."""
    from estructo.geometria.solidos import contorno_do_pilar
    lance = pilar.lance(pavimento_id) or (pilar.lances[0] if pilar.lances else None)
    if lance is None:
        raise ValueError(f"{pilar.nome}: pilar sem seção")
    return list(contorno_do_pilar(pilar, lance))


def pilares_no_bloco(edificio, pavimento_id: str, bloco) -> tuple:
    """`contrato.PilarNoBloco` de cada pilar do bloco (hipótese do cabeçalho, D-216)."""
    from estructo.fundacoes.blocos.contrato import PilarNoBloco
    por_id = {p.id: p for p in edificio.pilares}
    saida = []
    for ident in bloco.pilares:
        pilar = por_id.get(ident)
        if pilar is None:
            raise ValueError(f"{bloco.nome}: pilar inexistente ({ident or 'vazio'})")
        secao = [para_local(bloco, q) for q in secao_do_pilar(edificio, pilar, pavimento_id)]
        cx, cy = pg.centroide(secao)
        saida.append(PilarNoBloco(pilar.id, cx, cy, tuple((u - cx, v - cy) for u, v in secao), 0.0))
    return tuple(saida)


def cobrimento_do_bloco(edificio, bloco) -> float:
    """m: o do bloco; senão o do usuário no edifício para "em contato com o solo"; senão o nominal da tabela 7.2 da
    NBR 6118 pela CAA e pela edição do edifício (`normas.durabilidade_6118`)."""
    if bloco.cobrimento is not None:
        return float(bloco.cobrimento)
    usuario = getattr(edificio, "cobrimentos_usuario", {}).get(ELEMENTO_COBRIMENTO)
    if usuario is not None:
        return float(usuario) / 1000.0
    from estructo.normas.durabilidade_6118 import cobrimento_nominal
    c = cobrimento_nominal(edificio.caa, ELEMENTO_COBRIMENTO, edificio.norma,
                           controle_rigoroso=edificio.controle_rigoroso)
    return c.valor / 1000.0


def para_contrato(edificio, pavimento_id: str, bloco):
    """`contrato.Bloco` do bloco do modelo. As estacas são as mesmas instâncias (o modelo guarda o `contrato.Estaca`);
    o contorno vai em coordenadas locais; fck, fyk e cobrimento pelos padrões do edifício quando None."""
    from estructo.fundacoes.blocos.contrato import Bloco
    fck = float(bloco.fck) if bloco.fck is not None else float(edificio.fck_fundacoes)
    fyk = float(bloco.fyk) if bloco.fyk is not None else FYK_PADRAO
    return Bloco(bloco.id, tuple(tuple(p) for p in bloco.contorno), float(bloco.altura), tuple(bloco.estacas),
                 pilares_no_bloco(edificio, pavimento_id, bloco), float(bloco.embutimento), fck, fyk,
                 cobrimento_do_bloco(edificio, bloco))


def validar_bloco(bloco, base: str, edificio=None, pavimento=None) -> list:
    """Q.2b: geometria, estacas, materiais e a ligação com os pilares (os pilares existem, nascem na planta do bloco e
    ficam dentro dele)."""
    from estructo.fundacoes.blocos.contrato import Estaca
    from estructo.modelo import AVISO, ERRO, Problema
    p: list = []
    nome = bloco.nome or "Bloco"
    origem_ok = (isinstance(bloco.origem, (tuple, list)) and len(bloco.origem) == 2
                 and all(_finito(c) for c in bloco.origem) and _finito(bloco.angulo))
    if not origem_ok:
        p.append(Problema(ERRO, f"{base}.origem", f"{nome}: origem ou ângulo inválidos."))
    contorno = bloco.contorno if isinstance(bloco.contorno, list) else []
    contorno_ok = (len(contorno) >= 3 and all(isinstance(q, (tuple, list)) and len(q) == 2
                                               and all(_finito(c) for c in q) for q in contorno))
    if contorno_ok:
        erros = pg.problemas_poligono(contorno)
        if erros:
            contorno_ok = False
            p.append(Problema(ERRO, f"{base}.contorno", f"{nome}: contorno inválido ({erros[0]})."))
    else:
        p.append(Problema(ERRO, f"{base}.contorno", f"{nome}: o contorno precisa de pelo menos três pontos."))
    if not _positivo(bloco.altura):
        p.append(Problema(ERRO, f"{base}.altura", f"{nome}: altura deve ser número positivo."))
    elif not (_finito(bloco.embutimento) and 0.0 <= bloco.embutimento < bloco.altura):
        p.append(Problema(ERRO, f"{base}.embutimento", f"{nome}: embutimento das estacas deve ficar entre 0 e a altura "
                                                        "do bloco."))
    if not _finito(bloco.desnivel_topo):
        p.append(Problema(ERRO, f"{base}.desnivel_topo", f"{nome}: desnível do topo inválido."))
    for campo, rotulo in (("fck", "fck"), ("fyk", "fyk"), ("cobrimento", "cobrimento")):
        valor = getattr(bloco, campo)
        if valor is not None and not _positivo(valor):
            p.append(Problema(ERRO, f"{base}.{campo}", f"{nome}: {rotulo} deve ser positivo (ou o do edifício)."))
    estacas = bloco.estacas if isinstance(bloco.estacas, list) else []
    if not estacas:
        p.append(Problema(ERRO, f"{base}.estacas", f"{nome}: bloco sem estacas."))
    ids = [getattr(e, "id", None) for e in estacas]
    if len(set(ids)) != len(ids):
        p.append(Problema(ERRO, f"{base}.estacas", f"{nome}: estacas com o mesmo nome."))
    for i, e in enumerate(estacas):
        be = f"{base}.estacas[{i}]"
        if not isinstance(e, Estaca):
            p.append(Problema(ERRO, be, f"{nome}: estaca inválida."))
            continue
        rotulo = f"{nome}, estaca {e.id}"
        if not (_finito(e.x) and _finito(e.y)):
            p.append(Problema(ERRO, f"{be}.x", f"{rotulo}: posição inválida."))
            continue
        if not _positivo(e.diametro):
            p.append(Problema(ERRO, f"{be}.diametro", f"{rotulo}: diâmetro deve ser positivo."))
        if not (_finito(e.inclinacao) and 0.0 <= e.inclinacao < 90.0 and _finito(e.azimute)):
            p.append(Problema(ERRO, f"{be}.inclinacao", f"{rotulo}: inclinação entre 0° e 90° e azimute finito."))
        for campo in ("comprimento", "modulo", "rigidez_axial", "adm_compressao", "adm_tracao"):
            valor = getattr(e, campo)
            if valor is not None and not _positivo(valor):
                p.append(Problema(ERRO, f"{be}.{campo}", f"{rotulo}: {campo.replace('_', ' ')} deve ser positivo."))
        if not (_finito(e.rigidez_transversal) and e.rigidez_transversal >= 0):
            p.append(Problema(ERRO, f"{be}.rigidez_transversal", f"{rotulo}: rigidez transversal deve ser ≥ 0."))
        if contorno_ok:
            onde = pg.ponto_no_poligono((e.x, e.y), contorno)
            if onde != pg.DENTRO:
                p.append(Problema(ERRO, f"{be}.x", f"{rotulo}: a cabeça da estaca fica fora do bloco."))
            elif _positivo(e.diametro) and min(pg.distancia_ponto_segmento((e.x, e.y), a, b)
                                               for a, b in zip(contorno, contorno[1:] + contorno[:1])) < e.diametro / 2:
                p.append(Problema(AVISO, f"{be}.x", f"{rotulo}: a estaca sai do contorno do bloco."))
    pilares = bloco.pilares if isinstance(bloco.pilares, list) else None
    if pilares is None or not all(isinstance(i, str) for i in pilares):
        p.append(Problema(ERRO, f"{base}.pilares", f"{nome}: pilares inválidos."))
        return p
    if len(set(pilares)) != len(pilares):
        p.append(Problema(ERRO, f"{base}.pilares", f"{nome}: pilar repetido."))
    if edificio is None or pavimento is None:
        return p
    por_id = {x.id: x for x in edificio.pilares}
    for ident in pilares:
        pilar = por_id.get(ident)
        if pilar is None:
            p.append(Problema(ERRO, f"{base}.pilares", f"{nome}: pilar inexistente ({ident or 'vazio'})."))
            continue
        if pilar.nasce_pavimento_id != pavimento.id:
            p.append(Problema(ERRO, f"{base}.pilares", f"{nome}: o pilar {pilar.nome} não nasce na planta "
                                                        f"{pavimento.nome}."))
            continue
        if contorno_ok and origem_ok:
            try:
                secao = [para_local(bloco, q) for q in secao_do_pilar(edificio, pilar, pavimento.id)]
            except (TypeError, ValueError, ZeroDivisionError, IndexError):
                continue
            if any(pg.ponto_no_poligono(q, contorno) == pg.FORA for q in secao):
                p.append(Problema(AVISO, f"{base}.pilares", f"{nome}: a seção do pilar {pilar.nome} sai do bloco."))
    return p
