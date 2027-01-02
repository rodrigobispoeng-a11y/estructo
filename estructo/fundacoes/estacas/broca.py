"""BR.1: estaca broca (Eng. Rodrigo, 09/12/2026: «elemento de fundação tipo broca (estaca escavada manualmente de
pequeno diâmetro) normalmente com 2 a 2,5 m de profundidade e só serve para apoio de vigas baldrames»).

No modelo a broca é o `Pilar` com `estaca_broca` (D-1400): circular, nasce no solo sem fundação e morre na planta do
baldrame, como o TQS a lança (OBRA-3 R02, P904 e P905: «C 25» com NAS no topo da fundação, «DFS 100», MOR no térreo).
Ela não vai à folha de pilares: o detalhe é o da estaca pelo FundaCalc (D-254, «o detalhe da estaca é exatamente o que
sai do programa fundacalc»), o mesmo desenho do detalhe «BROCA Ø30 - ESCAVADA» da biblioteca do escritório (elevação
com o solo, nível do fundo da viga, nível da ponta, seção e estribo).

- Tipo: critério `brocas_tipo` (padrão escavada sem fluido estabilizante, NBR 6122:2022, tabela 4, a linha que cobre a
  escavação a seco, manual ou mecânica). Sem carga, a armadura é a mínima do FundaCalc para a Padm estrutural do tipo.
- Comprimento (D-1401): do fundo da viga mais alta que se apoia na broca até a base do pilar (cota da planta em que nasce
  menos o `rebaixo_base`); o arranque de 40Ø dentro da viga é o do FundaCalc. Sem viga sobre ela, até o topo do pilar.
- Brocas iguais (diâmetro e comprimento) num detalhe só, «PB4=PB5», com a quantidade; o nome é o título do TQS
  (`titulo_tqs`) quando há.

Sem Qt.
"""
from __future__ import annotations

import itertools
import math

from estructo.desenho.montagem import chave_natural
from estructo.fundacoes.estacas import detalhe as de

TIPO_PADRAO = "Escavada sem fluido estabilizante"
APOIO = "VIGA"
# Eng. Rodrigo, 09/12/2026: «detalhe da broca na escala 1/25», sem espaçador e sem notas (`enxuto`)
ESCALA = 25
ORDEM_NA_FOLHA = "ordem_na_folha"      # `trelicada_desenho.ORDEM_NA_FOLHA`, lida por `arvore_detalhes`
# o rótulo do tipo no título, como o do detalhe «BROCA Ø30 - ESCAVADA» do escritório
_ROTULO_TIPO = {"Escavada sem fluido estabilizante": "ESCAVADA", "Estaca Strauss": "STRAUSS"}                       # «NÍVEL FUNDO DA VIGA» e «ARRANQUE 40Ø … NA VIGA» no detalhe do FundaCalc


def e_broca(pilar) -> bool:
    return bool(getattr(pilar, "estaca_broca", False))


def brocas(edificio) -> list:
    """As brocas do edifício, em ordem natural do nome."""
    return sorted((p for p in getattr(edificio, "pilares", []) if e_broca(p)), key=lambda p: chave_natural(p.nome))


def nome(pilar) -> str:
    return getattr(pilar, "titulo_tqs", "") or pilar.nome


def diametro(pilar) -> float:
    """m: o da seção do lance (b do círculo)."""
    return float(pilar.lances[0].b) if pilar.lances else 0.25


def _pavimentos(edificio) -> dict:
    return {p.id: p for p in edificio.pavimentos}


def _distancia_ao_eixo(ponto, pontos) -> float:
    px, py = ponto
    melhor = math.inf
    for (ax, ay), (bx, by) in itertools.pairwise(pontos):
        vx, vy = bx - ax, by - ay
        L2 = vx * vx + vy * vy
        t = 0.0 if L2 <= 0 else max(0.0, min(1.0, ((px - ax) * vx + (py - ay) * vy) / L2))
        melhor = min(melhor, math.hypot(px - (ax + t * vx), py - (ay + t * vy)))
    return melhor


def vigas_apoiadas(edificio, pilar) -> list:
    """As vigas da planta em que a broca morre cujo eixo passa sobre ela (a seção dela toca a largura da viga)."""
    pav = _pavimentos(edificio).get(pilar.morre_pavimento_id)
    if pav is None:
        return []
    r = diametro(pilar) / 2
    return [v for v in getattr(pav, "vigas", []) if len(v.pontos) >= 2
            and _distancia_ao_eixo((pilar.x, pilar.y), v.pontos) <= r + v.b / 2 + 1e-6]


def comprimento(edificio, pilar) -> tuple[float, list[str]]:
    """(m, avisos): da base da broca ao fundo da viga mais alta apoiada nela (D-1401)."""
    topo, base, avisos = extremos(edificio, pilar)
    return round(topo - base, 4), avisos


def extremos(edificio, pilar) -> tuple[float, float, list[str]]:
    """(cota do topo, cota da base, avisos), m absolutos: o topo é o fundo da viga mais alta apoiada na broca (D-1401),
    a base é a cota da planta em que ela nasce menos o rebaixo. ValueError sem as plantas ou com comprimento nulo."""
    pavs = _pavimentos(edificio)
    base_pav, topo_pav = pavs.get(pilar.nasce_pavimento_id), pavs.get(pilar.morre_pavimento_id)
    if base_pav is None or topo_pav is None:
        raise ValueError(f"{pilar.nome}: broca sem a planta em que nasce ou em que morre")
    base = base_pav.cota - (pilar.altura_fundacao or pilar.rebaixo_base or 0.0)
    topo = topo_pav.cota - (pilar.desnivel_topo or 0.0)
    avisos = []
    vigas = vigas_apoiadas(edificio, pilar)
    if vigas:
        topo = min(topo, min(topo_pav.cota - (v.dfs or 0.0) - v.h for v in vigas))
    else:
        avisos.append(f"{nome(pilar)}: broca sem viga baldrame sobre ela; o comprimento vai até o topo do pilar")
    if topo - base <= 0:
        raise ValueError(f"{nome(pilar)}: broca de comprimento nulo (base {base:.2f} m, fundo da viga {topo:.2f} m)")
    return topo, base, avisos


def _projetar(ponto, pontos) -> tuple[float, float]:
    """O ponto do eixo (polilinha) mais perto de `ponto`."""
    px, py = ponto
    melhor, alvo = math.inf, (px, py)
    for (ax, ay), (bx, by) in itertools.pairwise(pontos):
        vx, vy = bx - ax, by - ay
        L2 = vx * vx + vy * vy
        t = 0.0 if L2 <= 0 else max(0.0, min(1.0, ((px - ax) * vx + (py - ay) * vy) / L2))
        q = (ax + t * vx, ay + t * vy)
        d = math.hypot(px - q[0], py - q[1])
        if d < melhor:
            melhor, alvo = d, q
    return alvo


def nova(edificio, pavimento_id: str, ponto, diametro_m: float = 0.25, profundidade: float = 2.0,
         nome_pilar: str = "P1"):
    """BR.2: a broca lançada no modelador, sob a viga baldrame da planta `pavimento_id` mais perto do clique (a até meia
    largura + o raio do eixo dela), centrada no eixo da viga. Nasce na planta de baixo e morre na da viga; `profundidade`
    é o comprimento do fundo da viga à ponta (D-1401), guardado como `rebaixo_base` abaixo da planta de baixo (D-1403).
    Recusa (ValueError) sem viga no clique, sem planta abaixo ou com profundidade que não chega à planta de baixo."""
    from estructo.modelo import elementos as el
    pavs = sorted(edificio.pavimentos, key=lambda p: p.cota)
    pav = next((p for p in pavs if p.id == pavimento_id), None)
    if pav is None:
        raise ValueError("escolha a planta da viga baldrame")
    d, prof = float(diametro_m), float(profundidade)
    if not 0.10 <= d <= 0.50:
        raise ValueError("diâmetro da broca entre 10 e 50 cm")
    if prof <= 0:
        raise ValueError("profundidade da broca maior que zero")
    vigas = [(v, _distancia_ao_eixo(ponto, v.pontos)) for v in getattr(pav, "vigas", []) if len(v.pontos) >= 2]
    vigas = [(v, dist) for v, dist in vigas if dist <= v.b / 2 + d / 2 + 1e-6]
    if not vigas:
        raise ValueError(f"clique sobre uma viga baldrame da planta {pav.nome}")
    from estructo.modelo.pre_moldado import e_misto
    viga = min(vigas, key=lambda t: t[1])[0]
    baixo = [p for p in pavs if p.cota < pav.cota - 1e-9]
    if not baixo:
        raise ValueError(f"não há planta abaixo de {pav.nome} para a broca nascer")
    baixo = baixo[-1]
    fundo = pav.cota - (viga.dfs or 0.0) - viga.h
    rebaixo = round(prof - (fundo - baixo.cota), 4)
    if rebaixo < -1e-6:
        raise ValueError(f"a broca precisa de pelo menos {texto_cm(fundo - baixo.cota)} cm de profundidade para chegar "
                         f"à planta {baixo.nome}")
    x, y = _projetar(ponto, viga.pontos)
    pilar = el.Pilar(nome=nome_pilar, x=round(x, 9), y=round(y, 9), nasce_em=el.APOIOS_PILAR[0],
                     nasce_pavimento_id=baixo.id, morre_pavimento_id=pav.id,
                     lances=[el.LancePilar(pav.id, d, d)], estaca_broca=True, rebaixo_base=max(0.0, rebaixo),
                     moldada_no_local=e_misto(edificio))
    el.definir_forma(pilar, "Circular")
    return pilar


def _valor(chave: str, criterios, edificio, elemento: str | None = None):
    from estructo import criterios as cr
    return cr.valor_efetivo(chave, criterios or (), getattr(edificio, "norma", "NBR 6118:2023"),
                            edificio=edificio.id, elemento=elemento).valor


def grupos(edificio, criterios=()) -> tuple[list[tuple[de.Estaca, list]], list[str]]:
    """([(estaca do detalhe, brocas iguais)], avisos), na ordem do nome."""
    por: dict[tuple, list] = {}
    tipos: dict[tuple, de.Estaca] = {}
    avisos: list[str] = []
    for p in brocas(edificio):
        try:
            L, av = comprimento(edificio, p)
        except ValueError as erro:
            avisos.append(str(erro))
            continue
        avisos += av
        est = de.Estaca(round(diametro(p), 4), L, _valor("brocas_tipo", criterios, edificio, p.id))
        chave = (est.diametro, round(L, 2), est.tipo, p.nasce_pavimento_id)
        tipos.setdefault(chave, est)
        por.setdefault(chave, []).append(p)
    return [(tipos[k], por[k]) for k in por], avisos


def texto_cm(m: float) -> str:
    return f"{m * 100:.0f}" if abs(m * 100 - round(m * 100)) < 1e-6 else f"{m * 100:.1f}".replace(".", ",")


def documentos(projeto, edificio) -> tuple[list, list[str]]:
    """(documentos, avisos): um detalhe por grupo de brocas iguais, na planta em que nascem (folha de fundações)."""
    from estructo.aplicacoes import cortina_desenho as cd
    from estructo.aplicacoes import sapata_desenho as sd
    from estructo.desenho import documento as dd
    from estructo.desenho import folha as fl
    criterios = getattr(projeto, "criterios", ()) or ()
    lista, avisos = grupos(edificio, criterios)
    disponiveis = tuple(float(b) for b in _valor("bitolas_disponiveis", criterios, edificio))
    docs = []
    for est, membros in lista:
        rotulo = "=".join(nome(p) for p in membros)
        try:
            res, ra, par = de.dimensionar(est, disponiveis=disponiveis)
            doc = de.documento_de_resultado(res, ra, par, len(membros), rotulo, ESCALA, apoio=APOIO,
                                            titulos=False, enxuto=True)
        except (ValueError, KeyError, ZeroDivisionError) as erro:
            avisos.append(f"{rotulo}: {erro}")
            continue
        # título no padrão dos detalhes da prancha (4 mm, regra de 27/11/2026), como o das estacas da cortina
        k = doc.escala / 1000.0
        caixa = fl.caixa_ocupada(doc)
        f = sd._Folha(doc.escala)
        cd._titulo(f, caixa[0], caixa[3] + cd.ACIMA_TITULO_MM * k,
                   f"{rotulo} BROCA ø{texto_cm(est.diametro)} - {_ROTULO_TIPO.get(est.tipo, est.tipo.upper())}",
                   f"{len(membros)}X", f"(ESCALA 1:{doc.escala})")
        numeros = {n.numero for n in doc.niveis}
        for n, nome_nivel in sd.NIVEIS:
            if n in (sd.N_TITULO, sd.N_COTA) and n not in numeros:
                doc.niveis.append(dd.NivelDesenho(n, nome_nivel))
        doc.objetos = list(doc.objetos) + list(f.objetos)
        doc.tipo = "armadura_fundacao"
        # na folha, depois das sapatas e dos blocos (padrão 99 de `arvore_detalhes.detalhes_para_puxar`): o detalhe
        # pequeno fecha a prancha de fundações e não empurra a última sapata para a folha seguinte
        doc.aplicacao = {**doc.aplicacao, "tipo": "broca", "elementos": [p.id for p in membros],
                         "comprimento": est.comprimento, "diametro": est.diametro, ORDEM_NA_FOLHA: 100}
        doc.pavimento_id = membros[0].nasce_pavimento_id
        docs.append(doc)
    return docs, avisos
