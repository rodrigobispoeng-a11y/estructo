"""VI.10e8 (D-3000 a D-3004): os dois lances lisos e o patamar que só eles sustentam, calculados e armados juntos. Sem Qt.

O patamar de nível auxiliar sem viga, pilar nem laje que o apoie (`analitico.escadas.patamares_soltos`, D-1428) fica fora da grelha e
nenhuma planta de lajes o arma. Decisão do Eng. Rodrigo (25/12/2026): ele sai no detalhe da escada, com os lances que o sustentam. Os
três viram uma escada em L ou em U do motor em cascas (`escadas_especiais`), com o cálculo e o desenho da escada que gira (D-2726 a
D-2802) e com o patamar na espessura dele.

Geometria (D-3000): cada lance liso do modelo tem n espelhos e n − 1 pisos. O primeiro vai do pé à borda do patamar; o segundo, da borda
do patamar ao apoio de cima. No corte, o último piso do primeiro já é o patamar e o do segundo, a chegada.
"""
from __future__ import annotations

import math
from dataclasses import astuple, replace
from functools import lru_cache

from estructo.aplicacoes import escada_apoios as eap
from estructo.aplicacoes import escada_especial_armacao as ea
from estructo.aplicacoes import escada_especial_modelo as em
from estructo.escadas_especiais import analise as an
from estructo.escadas_especiais import dimensionamento as di
from estructo.escadas_especiais import no_modelo as nm
from estructo.escadas_especiais.com_patamar import TOL, Conjunto, SemConjunto, conjuntos
from estructo.modelo import escadas as es
from estructo.unidades import KN_POR_TF

def detalhados(edificio, inclinada: bool = False) -> tuple[list[Conjunto], list[tuple], dict]:
    """(conjuntos com detalhe, [(pavimento, laje, motivo)] dos patamares que ficam sem, {id do patamar: (documento, avisos)}). O conjunto
    que o cálculo não fecha sai da lista: os lances dele seguem com os detalhes de antes."""
    feitos, sem = conjuntos(edificio)
    docs = {}
    for c in feitos:
        try:
            docs[c.laje.id] = documento(edificio, c, inclinada)
        except SemConjunto as erro:
            sem.append((c.pavimento, c.laje, str(erro)))
    return [c for c in feitos if c.laje.id in docs], sem, docs


def da_escada(edificio, escada_id: str) -> Conjunto | None:
    return next((c for c in conjuntos(edificio)[0] if escada_id in c.ids), None)


# -------------------------------------------------------------------------------------------------------- cargas e apoios
def dados(edificio, c: Conjunto, inclinada: bool = False) -> tuple[an.EscadaEspecial, di.Parametros, list[str]]:
    """A escada com as cargas, os parâmetros do cálculo e os avisos. Os dois lances com a mesma carga, a maior deles; o patamar com a
    dele."""
    from estructo.aplicacoes import escada_lisa as el
    from estructo.aplicacoes import escada_lisa_dimensionamento as edim
    from estructo.fundacoes.blocos.fissuracao import wk_limite
    avisos, cargas = [], []
    for peca in (*c.lances, c.laje):
        if peca.cargas:
            cargas.append(nm.cargas_por_area(peca, inclinada) if peca is not c.laje else _por_area(peca))
        else:
            cargas.append((edim.REVESTIMENTO_PADRAO, edim.ACIDENTAL_PADRAO))
            avisos.append(f"{c.nome}: {peca.nome} sem carga lançada; adotados {edim.REVESTIMENTO_PADRAO:g} kN/m² de revestimento e "
                          f"{edim.ACIDENTAL_PADRAO:g} kN/m² de acidental")
    *dos_lances, (gp, qp) = cargas
    dos_lances = [_da_largura_toda(c, k, carga, avisos) for k, carga in enumerate(dos_lances)]
    g, q = (max(x[k] for x in dos_lances) for k in (0, 1))
    if any(abs(a - b) > 0.01 for a, b in zip(*dos_lances)):
        avisos.append(f"{c.nome}: cargas diferentes nos dois lances; o cálculo usa a maior nos dois")

    pavs = {id(p): p for p in (c.pavimento, *c.pavimentos)}.values()
    return (replace(c.com_os_apoios(), revestimento=g, acidental=q, revestimento_patamar=gp, acidental_patamar=qp,
                    fck=min(float(edificio.fck_do_pavimento(p)) for p in pavs)),
            di.Parametros(cobrimento=el.cobrimento_da_escada(edificio), wk_limite=wk_limite(edificio.caa_projeto)), avisos)


def _da_largura_toda(c: Conjunto, k: int, carga: tuple[float, float], avisos: list) -> tuple[float, float]:
    """(g, q) do lance `k` com a carga e o peso próprio da faixa lançada que passa da largura do cálculo (D-3001)."""
    e, lance = c.escada, c.lances[k]
    b, vao, n = (e.b2, e.planta_2, e.degraus_2) if k else (e.largura, e.planta_1, e.degraus)
    x = float(lance.largura) / b
    if float(lance.largura) - b <= TOL:
        return carga
    avisos.append(f"{c.nome}: {lance.nome} tem {100 * lance.largura:.0f} cm e chega em {100 * b:.0f} cm do patamar; armado nessa largura, com a "
                  "carga da largura toda")
    peso = an.GAMA * (e.espessura * math.hypot(1.0, n * e.espelho / vao) + e.espelho / 2)
    return x * carga[0] + (x - 1.0) * peso, x * carga[1]


def _por_area(laje) -> tuple[float, float]:
    g = sum(float(x.valor) for x in laje.cargas if x.natureza == "Permanente")
    return g, sum(float(x.valor) for x in laje.cargas) - g


def apoios(edificio, c: Conjunto, e: an.EscadaEspecial) -> tuple[ea.Apoio, ea.Apoio, list[str]]:
    """(pé, topo, avisos). Primeiro os apoios lançados na ponta; sem eles, a viga ou a laje do piso que a ponta encontra. `SemConjunto`:
    a sobra do lance lançado não está em cima de nenhum apoio, e o vão calculado seria menor que o real."""
    u = math.hypot(1.0, e.espelho / e.piso)
    menor = min(e.planta_1, e.planta_2)
    saida, avisos = [], []
    pontas = (("Início", "pé", c.pe, (-c.sentido[0], -c.sentido[1]), e.largura, 0.0),
              ("Fim", "topo", c.chegada, c.sentido_2, e.b2, e.piso))
    for (extremo, ponta, origem, fora, largura, dentro), lance, pav, sobra in zip(pontas, c.lances, c.pavimentos, c.sobras):
        # a altura do piso da ponta ao fundo do lance; no topo, mais o último espelho
        fundo = e.espessura * u + (e.espelho if extremo == "Fim" else 0.0)
        lancados = [a for a in (eap._localizar(edificio, x.elemento_id) for x in lance.apoios or () if x.extremo == extremo) if a]
        ap, motivo = None, ""
        for achados in (lancados, _do_piso(edificio, pav, lance, extremo)):
            if achados and ap is None:
                ap, porque = em.medir_apoio(edificio, pav, achados, origem, fora, largura, menor, fundo, ponta)
                motivo = motivo or porque
        if ap is None and sobra > TOL:
            raise SemConjunto(f"{lance.nome} tem {100 * sobra:.0f} cm além dos pisos no {ponta}, fora do apoio")
        if ap is None:
            ap = ea.APOIO_LAJE
            avisos.append(f"{c.nome}: {motivo or f'o {ponta} não encontra viga nem laje no piso dele'}; detalhe com viga de "
                          f"{100 * ap.largura:g} × {100 * ap.altura:g} cm ali, confira")
        # o último piso do segundo lance já é a chegada: o corte passa `piso` para dentro do apoio
        ap = replace(ap, largura=ap.largura + (dentro if ap.laje else 0.0), dentro=ap.dentro + dentro)
        saida.append(ap)
    return saida[0], saida[1], avisos


def _do_piso(edificio, pavimento, lance, extremo: str) -> list:
    """As vigas e as lajes do nível do piso da ponta, como `escada_apoios._localizar` as devolve."""
    pav_id = eap._pavimento_do_piso(edificio, pavimento, lance, extremo)
    pav = next((p for p in edificio.pavimentos if p.id == pav_id), None)
    if pav is None:
        return []
    return [(tipo, pav.id, i, o) for tipo, lista in (("Viga", pav.vigas), ("Laje", pav.lajes)) for i, o in enumerate(lista)
            if not int(getattr(o, "nivel_auxiliar", 0) or 0) and len(getattr(o, "pontos", None) or getattr(o, "contorno", ())) >= 2]


@lru_cache(maxsize=64)
def _empuxo(dados_: tuple) -> float:
    e = an.EscadaEspecial(*dados_)
    _malha, casos = an.analisar(e, tamanho=an.tamanho_da_malha(e, nm.TAMANHO))
    return max(math.hypot(*(sum(casos[k].reacoes[lado][0][i] for k in ("G", "Q")) for i in (0, 1))) for lado in ("pe", "topo"))


def empuxo(e: an.EscadaEspecial) -> float:
    """kN, característico (G + Q): a maior reação horizontal nas pontas, que o patamar solto exige (D-3003)."""
    return _empuxo(astuple(e))


# -------------------------------------------------------------------------------------------------------------- documento
def documento(edificio, c: Conjunto, inclinada: bool = False):
    """(documento, avisos) do conjunto, com o multiplicador das repetições do pavimento; `SemConjunto` se o cálculo não fecha."""
    from estructo.aplicacoes import escada_especial_desenho as des
    from estructo.aplicacoes import impossivel_dimensionar as imp
    from estructo.aplicacoes.indicacoes import marcar_multiplicador
    vezes = max(1, int(c.pavimento.repeticoes or 1))
    try:
        e, par, avisos = dados(edificio, c, inclinada)
        r = em.dimensionar(e, par)
    except (an.ErroEscada, ZeroDivisionError) as erro:
        raise SemConjunto(str(erro)) from erro
    recusas, _flechas = em.recusas_e_flechas(r)
    if recusas:
        motivo = "; ".join(recusas)
        doc = imp.de_escada_com_patamar(c, motivo, vezes)
        doc.aplicacao["conjunto"] = _ligacao(c)
        return doc, [*avisos, f"{c.nome}: impossível dimensionar ({motivo})"]
    pe, topo, dos_apoios = apoios(edificio, c, e)
    r, arm, motivo = em.armar(r, pe, topo)
    if arm is None:
        raise SemConjunto(motivo)
    _elu, flechas = em.recusas_e_flechas(r)
    arm.direita = c.direita
    doc = des.documento(arm, nome=c.nome, pecas=(c.lances[0].nome, c.lances[1].nome, c.laje.nome))
    doc.multiplicador = vezes
    marcar_multiplicador(doc)
    doc.aplicacao.update({"escada_id": c.ids[0], "conjunto": _ligacao(c), "verificacoes": em.verificacoes(r)})
    doc.aplicacao["objetos"] = [o.id for o in doc.objetos]
    h = empuxo(e)
    avisos += dos_apoios
    if h >= 1.0:
        tf = f"{h / KN_POR_TF:.1f}".replace(".", ",")
        avisos.append(f"{c.nome}: o patamar sem apoio empurra as pontas de fora com {tf} tf na horizontal (característico); a força "
                      "vai ao pórtico, mas a borda da laje ou a flexão lateral da viga de cada ponta não é verificada: confira")
    return doc, [*avisos, *(f"{c.nome}: {x}" for x in (*flechas, *r.avisos, *arm.avisos))]


def _ligacao(c: Conjunto) -> dict:
    """O que liga o detalhe ao modelo: os dois lances e o patamar."""
    return {"lances": list(c.ids), "patamar": c.laje.id}


def posicao(c: Conjunto) -> dict:
    """A posição do 3D no modelo (`bim.posicao_detalhe`): o pé do primeiro lance, no eixo, com z acima da cota do pavimento dele."""
    a = c.lances[0]
    return {"id": a.id, "x": c.pe[0], "y": c.pe[1], "angulo": math.atan2(c.sentido[1], c.sentido[0]),
            "z": -float(a.desnivel_inicio) + es.deslocamento_do_concreto(a)}


def contorno_e_corte(c: Conjunto) -> tuple[list, list, list]:
    """(contornos, linhas dos degraus, perfis dos lances) do conjunto, para o desenho sem armadura."""
    e, k = c.escada, -1.0 if c.direita else 1.0
    b, b2, L1, L2 = e.largura, e.b2, e.planta_1, e.planta_2
    if e.tipo == "Em U":
        y2 = b / 2 + e.vao_central
        segundo = [(L1 - L2, y2), (L1, y2), (L1, y2 + b2), (L1 - L2, y2 + b2)]
        degraus = [((L1 - i * e.piso, y2), (L1 - i * e.piso, y2 + b2)) for i in range(1, e.degraus_2 - 1)]
    else:
        segundo = [(L1, b / 2), (L1 + b2, b / 2), (L1 + b2, b / 2 + L2), (L1, b / 2 + L2)]
        degraus = [((L1, b / 2 + i * e.piso), (L1 + b2, b / 2 + i * e.piso)) for i in range(1, e.degraus_2 - 1)]
    polis = [[(0.0, -b / 2), (L1, -b / 2), (L1, b / 2), (0.0, b / 2)],
             [(L1, -b / 2), (L1 + e.patamar_x, -b / 2), (L1 + e.patamar_x, -b / 2 + e.patamar_y), (L1, -b / 2 + e.patamar_y)], segundo]
    degraus += [((i * e.piso, -b / 2), (i * e.piso, b / 2)) for i in range(1, e.degraus - 1)]
    return ([[(x, k * y) for x, y in q] for q in polis], [[(x, k * y) for x, y in q] for q in degraus],
            [ea.perfil(ln) for ln in ea.lances(e)])


def mesma_geometria(dados_: dict, c: Conjunto) -> bool:
    """O conjunto do modelo ainda tem a forma do detalhe? As cargas, o fck e os apoios não entram."""
    antes, hoje = dados_.get("escada") or {}, c.escada
    campos = ("largura", "espessura", "piso", "espelho", "degraus", "degraus_2", "patamar", "vao_central", "espessura_patamar", "largura_2")
    return dados_.get("giro") == ("Direita" if c.direita else "Esquerda") and antes.get("tipo") == hoje.tipo and \
        all(abs(getattr(hoje, k) - antes.get(k, math.inf)) < 1e-4 for k in campos)
