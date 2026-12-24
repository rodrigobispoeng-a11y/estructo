"""SE.6b1: tubulão no modelo (`elementos.Tubulao`): geometria em planta e em 3D, validação e lançamento sob os pilares. Sem Qt.

Origem no eixo do fuste; x local girado de `angulo` (rad), como no bloco. O topo fica na cota da planta menos `desnivel_topo` (positivo para
baixo); o fundo da base, `comprimento` abaixo do topo. A geometria e as exigências da base e da escavação são as do cálculo
(`fundacoes.tubuloes`).
"""
from __future__ import annotations

import math

from estructo.fundacoes import tubuloes as tb
from estructo.modelo.blocos import _finito, _positivo, secao_do_pilar

ESCAVACOES = ("Manual", "Mecânica")
FCK_MIN = {"I": 25.0, "II": 25.0, "III": 40.0, "IV": 40.0}      # MPa por classe de agressividade, NBR 6122:2022, Tabela 4 (D-2840)
MEDIDAS = (("fuste", "diâmetro do fuste"), ("base", "diâmetro da base"), ("comprimento", "comprimento"),
           ("altura_base", "altura da base"))
LADOS_MALHA = 48


def geometria(tubulao) -> tb.Tubulao:
    """A geometria de cálculo. ValueError com o motivo."""
    return tb.Tubulao(float(tubulao.fuste), float(tubulao.base), float(tubulao.comprimento), float(tubulao.altura_base), float(tubulao.rodape))


def cota_do_topo(tubulao, cota_da_planta: float) -> float:
    return cota_da_planta - float(tubulao.desnivel_topo)


def circulo(tubulao, diametro: float | None = None) -> list[tuple[float, float]]:
    """O fuste (ou o círculo de `diametro`) na planta, polígono de mesma área (D-81)."""
    from estructo.geometria.solidos import circulo_pilar
    return list(circulo_pilar(float(tubulao.origem[0]), float(tubulao.origem[1]), float(diametro or tubulao.fuste), float(tubulao.angulo)))


def contorno_na_planta(tubulao) -> list[tuple[float, float]]:
    return circulo(tubulao)


def perfil(t: tb.Tubulao) -> list[tuple[float, float]]:
    """(raio, altura acima do fundo) da geratriz, de baixo para cima."""
    r, b = t.fuste / 2.0, t.base / 2.0
    if not t.alargado:
        return [(r, 0.0), (r, t.comprimento)]
    pontos = [(b, 0.0), (b, t.rodape), (r, t.altura_base), (r, t.comprimento)]
    return [p for k, p in enumerate(pontos) if k == 0 or math.dist(p, pontos[k - 1]) > 1e-9]


def malha(tubulao, topo: float) -> tuple[list, list, list]:
    """(vértices, triângulos, arestas) do sólido de revolução fechado com o topo na cota `topo`, normais para fora."""
    t, n = geometria(tubulao), LADOS_MALHA
    x0, y0 = (float(c) for c in tubulao.origem)
    fundo, aneis = topo - t.comprimento, perfil(t)
    vert = [(x0 + r * math.cos(2 * math.pi * k / n), y0 + r * math.sin(2 * math.pi * k / n), fundo + z) for r, z in aneis for k in range(n)]
    ultimo = (len(aneis) - 1) * n
    tris = [(0, k + 1, k) for k in range(1, n - 1)] + [(ultimo, ultimo + k, ultimo + k + 1) for k in range(1, n - 1)]
    ares = []
    for i in range(len(aneis)):
        for k in range(n):
            a, b = i * n + k, i * n + (k + 1) % n
            ares.append((a, b))
            if i + 1 < len(aneis):
                tris += [(a, b, b + n), (a, b + n, a + n)]
    return vert, tris, ares


def tubulao_do_pilar(pavimento, pilar_id: str):
    return next((t for t in getattr(pavimento, "tubuloes", ()) if isinstance(t.pilares, list) and pilar_id in t.pilares), None)


def _com_os_pilares(tubulao, base: str, nome: str, pilares, geometria_ok: bool, edificio, pavimento) -> list:
    from estructo.modelo import AVISO, ERRO, Problema
    p, caminho = [], f"{base}.pilares"
    por_id = {x.id: x for x in edificio.pilares}
    for ident in pilares:
        pilar = por_id.get(ident)
        if pilar is None:
            p.append(Problema(ERRO, caminho, f"{nome}: pilar inexistente ({ident or 'vazio'})."))
            continue
        if pilar.nasce_pavimento_id != pavimento.id:
            p.append(Problema(ERRO, caminho, f"{nome}: o pilar {pilar.nome} não nasce na planta {pavimento.nome}."))
            continue
        if not geometria_ok:
            continue
        try:
            secao = secao_do_pilar(edificio, pilar, pavimento.id)
        except (TypeError, ValueError, ZeroDivisionError, IndexError):
            continue
        centro = [sum(q[i] for q in secao) / len(secao) for i in (0, 1)]
        if math.dist(centro, tubulao.origem) > float(tubulao.fuste) / 2.0:
            p.append(Problema(AVISO, caminho, f"{nome}: o pilar {pilar.nome} está fora do fuste."))
        elif any(math.dist(q, tubulao.origem) > float(tubulao.fuste) / 2.0 + 1e-6 for q in secao):
            p.append(Problema(AVISO, caminho, f"{nome}: a seção do pilar {pilar.nome} sai do fuste; aumente o fuste ou use um bloco de "
                                              "transição."))
    return p


def validar_tubulao(tubulao, base: str, edificio=None, pavimento=None) -> list:
    """Geometria e materiais inválidos são erros; o que a NBR 6122 ou a NR-18 não aceitam, aviso com o item."""
    from estructo.modelo import AVISO, ERRO, Problema
    p: list = []
    nome = tubulao.nome or "Tubulão"
    origem_ok = (isinstance(tubulao.origem, (tuple, list)) and len(tubulao.origem) == 2 and all(_finito(c) for c in tubulao.origem)
                 and _finito(tubulao.angulo))
    if not origem_ok:
        p.append(Problema(ERRO, f"{base}.origem", f"{nome}: origem ou ângulo inválidos."))
    medidas_ok = True
    for campo, rotulo in MEDIDAS:
        if not _positivo(getattr(tubulao, campo)):
            medidas_ok = False
            p.append(Problema(ERRO, f"{base}.{campo}", f"{nome}: {rotulo} deve ser número positivo."))
    if not (_finito(tubulao.rodape) and tubulao.rodape >= 0):
        medidas_ok = False
        p.append(Problema(ERRO, f"{base}.rodape", f"{nome}: rodapé deve ser número não negativo."))
    if not _finito(tubulao.desnivel_topo):
        p.append(Problema(ERRO, f"{base}.desnivel_topo", f"{nome}: desnível do topo inválido."))
    if tubulao.escavacao not in ESCAVACOES:
        p.append(Problema(ERRO, f"{base}.escavacao", f"{nome}: escavação desconhecida ({tubulao.escavacao})."))
    for campo, rotulo in (("fck", "fck"), ("fyk", "fyk"), ("cobrimento", "cobrimento"), ("tensao_admissivel", "tensão admissível")):
        valor = getattr(tubulao, campo)
        if valor is not None and not _positivo(valor):
            p.append(Problema(ERRO, f"{base}.{campo}", f"{nome}: {rotulo} deve ser positivo (ou vazio)."))
    if medidas_ok:
        try:
            t = geometria(tubulao)
        except ValueError as erro:
            medidas_ok = False
            p.append(Problema(ERRO, f"{base}.base", f"{nome}: {erro}"))
        else:
            cabeca = max(float(tubulao.desnivel_topo), 0.0) if _finito(tubulao.desnivel_topo) else 0.0
            for falta in tb.conferir(t, manual=tubulao.escavacao == "Manual", cabeca=cabeca):
                p.append(Problema(AVISO, f"{base}.base", f"{nome}: {falta.texto} ({falta.referencia})."))
    fck = tubulao.fck if tubulao.fck is not None else getattr(edificio, "fck_fundacoes", None)
    caa = getattr(edificio, "caa_projeto", "II")
    minimo = FCK_MIN.get(caa, 25.0)
    if _positivo(fck) and fck < minimo:
        p.append(Problema(AVISO, f"{base}.fck", f"{nome}: concreto abaixo de C{minimo:.0f}, classe de agressividade {caa} (NBR 6122:2022, "
                                                "Tabela 4)."))
    pilares = tubulao.pilares if isinstance(tubulao.pilares, list) else None
    if pilares is None or not all(isinstance(i, str) for i in pilares):
        p.append(Problema(ERRO, f"{base}.pilares", f"{nome}: pilares inválidos."))
        return p
    if len(set(pilares)) != len(pilares):
        p.append(Problema(ERRO, f"{base}.pilares", f"{nome}: pilar repetido."))
    if not pilares:
        p.append(Problema(AVISO, f"{base}.pilares", f"{nome}: tubulão sem pilar."))
    if edificio is not None and pavimento is not None:
        p += _com_os_pilares(tubulao, base, nome, pilares, origem_ok and medidas_ok, edificio, pavimento)
    return p


def tubulao_sob_pilares(edificio, pavimento_id: str, ids_pilares, *, nome: str = "T1", **medidas):
    """Tubulão com o eixo no centro das seções dos pilares que nascem na planta. `altura_base` ausente: a menor com β ≥ 60°. ValueError com o
    motivo."""
    from estructo.modelo.blocos import angulo_dos_pilares, centro_dos_pilares
    from estructo.modelo.elementos import Tubulao
    por_id = {p.id: p for p in edificio.pilares}
    ids = list(ids_pilares)
    if not ids:
        raise ValueError("escolha o pilar do tubulão")
    faltam = [i for i in ids if i not in por_id]
    if faltam:
        raise ValueError(f"pilar inexistente ({faltam[0]})")
    pilares = [por_id[i] for i in ids]
    fora = next((p.nome for p in pilares if p.nasce_pavimento_id != pavimento_id), None)
    if fora:
        raise ValueError(f"o pilar {fora} não nasce nesta planta")
    if medidas.get("altura_base") is None:
        medidas.pop("altura_base", None)
        modelo = Tubulao(**medidas)
        medidas["altura_base"] = tb.altura_da_base(modelo.fuste, modelo.base, modelo.rodape)
    secoes = [secao_do_pilar(edificio, p, pavimento_id) for p in pilares]
    tubulao = Tubulao(nome=nome, origem=centro_dos_pilares(secoes), angulo=angulo_dos_pilares(pilares, secoes), pilares=ids, **medidas)
    geometria(tubulao)
    return tubulao
