"""K.9d5 (D-2802): a armação das escadas em L, em U e helicoidal lançadas no modelo, para o «Gerar detalhamento». Sem Qt.

O cálculo e o desenho são os da janela das escadas especiais (`escadas_especiais.dimensionamento`, D-2726; `escada_especial_armacao`
e `_desenho`, D-2727/D-2728). Aqui entram os dados do modelo: a geometria, as cargas, o fck do pavimento, o cobrimento de laje do
edifício e os apoios de cada ponta, medidos na linha do lance (a viga que entra no lance, a laje, o pilar).
"""
from __future__ import annotations

import math
from dataclasses import astuple, replace
from functools import lru_cache

from estructo.aplicacoes import escada_apoios as eap
from estructo.aplicacoes import escada_especial_armacao as ea
from estructo.aplicacoes import escada_lisa as el
from estructo.escadas_especiais import analise as an
from estructo.escadas_especiais import dimensionamento as di
from estructo.escadas_especiais import no_modelo as nm
from estructo.modelo import escadas as es
from estructo.modelo import escadas_giro as eg

TIPO = "escada_especial"
FOLGA = 0.02                     # m entre a ponta e o apoio que ainda contam como encostados
JUNTO_DA_BORDA = 0.05            # m da borda do lance às linhas de fora em que o apoio é medido
LAJE_MAXIMA = 1.50               # m da laje de apoio que interessam à ancoragem
EXTREMOS = (("Início", "pé"), ("Fim", "topo"))


def _para_fora(e, extremo: str) -> tuple[tuple[float, float], tuple[float, float]]:
    """O meio da ponta em planta e a direção do lance ali, para fora da escada."""
    linha = eg.pontas(e)["pé" if extremo == "Início" else "topo"][0]
    if extremo == "Início":
        v = (-1.0, 0.0)
    elif e.tipo == "Helicoidal":
        v = (math.cos(eg.angulo(e)), math.sin(eg.angulo(e)))
    else:
        v = eg.lances(e)[1][1]
    return tuple((a + b) / 2 for a, b in zip(*linha)), eg.vetor_para_planta(e, (*v, 0.0))[:2]


def _trechos(edificio, pavimento, achado, origem, u) -> list[tuple[float, float]]:
    from estructo.geometria import solidos
    tipo, pav_id, _i, obj = achado
    if tipo == "Viga":
        return [t for f in eap._faixas_da_viga(obj) for t in eap.intervalos_na_reta(f, origem, u)]
    if tipo == "Pilar":
        lance = next((la for la in obj.lances if la.pavimento_id == pav_id), None) or \
            next((la for la in obj.lances if la.pavimento_id == pavimento.id), obj.lances[0])
        return eap.intervalos_na_reta(solidos.contorno_do_pilar(obj, lance), origem, u)
    if tipo == "Laje":
        return eap.intervalos_na_reta([tuple(map(float, q)) for q in obj.contorno], origem, u)
    return []


def _na_linha(edificio, pavimento, achado, origem, u) -> tuple[float, float] | None:
    """(começo, fim) do apoio na linha do lance, com o começo negativo dentro dele; None se não encosta na ponta."""
    t = eap._mais_perto(_trechos(edificio, pavimento, achado, origem, u), 0.0)
    if t is None or t[0] > FOLGA or t[1] < (FOLGA if achado[0] == "Laje" else -FOLGA):
        return None
    return min(t[0], 0.0), max(t[1], 0.0)


def apoio_da_ponta(edificio, pavimento, e, extremo: str) -> tuple[ea.Apoio | None, str]:
    """(apoio, motivo de não haver): entre os lançados na ponta, as vigas, senão o pilar, senão as lajes. Medido no eixo do lance e
    até junto das bordas: o apoio que não recebe a largura toda, ou que chega torto, não ancora as barras como o corte mostra."""
    ponta = dict(EXTREMOS)[extremo]
    achados = [eap._localizar(edificio, a.elemento_id) for a in e.apoios or () if a.extremo == extremo]
    achados = [a for a in achados if a is not None]
    if not achados:
        return None, f"o {ponta} está sem apoio lançado"
    ordem = ("Viga", "Pilar", "Laje")
    achados = [a for a in achados if a[0] in ordem]
    if not achados:
        return None, f"o apoio do {ponta} não é viga, pilar nem laje"
    origem, u = _para_fora(e, extremo)
    menor = min(ln.L for ln in ea.lances(nm.do_modelo(e))) if e.tipo != "Helicoidal" else es.comprimento(e)
    fundo = float(e.espessura) * math.hypot(1.0, float(e.espelho) / float(e.piso))         # m do piso da ponta ao fundo do lance ali
    return medir_apoio(edificio, pavimento, achados, origem, u, float(e.largura), menor, fundo, ponta)


def medir_apoio(edificio, pavimento, achados, origem, u, largura: float, menor: float, fundo: float, ponta: str
                ) -> tuple[ea.Apoio | None, str]:
    """O apoio da ponta entre os `achados`, medido a partir de `origem` (o meio da ponta) na direção `u`, para fora do lance de
    `largura`. `menor`: o comprimento do lance mais curto; `fundo`: do piso da ponta ao fundo do lance ali; `ponta`: «pé» ou «topo»."""
    ordem = ("Viga", "Pilar", "Laje")
    (ox, oy), meia = origem, largura / 2 - JUNTO_DA_BORDA
    linhas = [(ox - k * meia * u[1], oy + k * meia * u[0]) for k in (0.0, -1.0, -0.5, 0.5, 1.0)]
    motivo = f"o {ponta} não encosta em {', '.join(a[3].nome for a in achados)}"
    for tipo in ordem:
        medidos, usados = [], []
        for origem in linhas:
            achou = next(((t, a) for a in achados if a[0] == tipo and (t := _na_linha(edificio, pavimento, a, origem, u))), None)
            if achou:
                medidos.append(achou[0])
                usados += [achou[1][3]] if all(achou[1][3] is not o for o in usados) else []
        if not medidos:
            continue
        nome = ", ".join(o.nome for o in usados)
        inicio, fim = [t[0] for t in medidos], [t[1] for t in medidos]
        if len(medidos) < len(linhas):
            motivo = f"{nome} não recebe a largura toda do lance no {ponta}"
        elif tipo != "Laje" and -min(inicio) > menor / 4:         # a laje do andar pode seguir por baixo do lance
            motivo = f"{nome} corre ao longo do lance no {ponta}"
        elif tipo != "Laje" and max(max(inicio) - min(inicio), max(fim) - min(fim)) > FOLGA:
            motivo = f"{nome} não chega na perpendicular do lance no {ponta}"
        elif tipo == "Laje":
            rebaixo = max(float(o.rebaixo or 0.0) for o in usados)
            if rebaixo < fundo:
                return ea.Apoio(min(*fim, LAJE_MAXIMA), min(float(o.espessura) for o in usados), rebaixo=rebaixo, laje=True, nome=nome), ""
            motivo = f"o lance passa por cima de {nome} no {ponta}"
        else:
            s0, s1 = max(inicio), min(fim)
            altura, rebaixo = (eap.ALTURA_PILAR, 0.0) if tipo == "Pilar" else (min(float(o.h) for o in usados),
                                                                               max(float(o.dfs or 0.0) for o in usados))
            if rebaixo >= fundo:
                motivo = f"o lance passa por cima de {nome} no {ponta}"
                continue
            return ea.Apoio(s1 - s0, altura, -s0, rebaixo, nome=nome, corta=tipo == "Pilar"), ""
    return None, motivo


def apoios(edificio, pavimento, e) -> tuple[ea.Apoio, ea.Apoio, list[str]]:
    """(pé, topo, avisos): na ponta sem apoio que sirva entra o padrão da janela (viga de 30 × 60 cm), com aviso."""
    saida, avisos = [], []
    for extremo, _ponta in EXTREMOS:
        ap, motivo = apoio_da_ponta(edificio, pavimento, e, extremo)
        if ap is None:
            ap = ea.APOIO_LAJE
            avisos.append(f"{e.nome}: {motivo}; detalhe com viga de {100 * ap.largura:g} × {100 * ap.altura:g} cm ali, confira")
        saida.append(ap)
    return saida[0], saida[1], avisos


def dados(edificio, pavimento, e, inclinada: bool = False) -> tuple[an.EscadaEspecial, di.Parametros, list[str]]:
    """A escada e os parâmetros do cálculo, com os avisos. Sem carga lançada, as da escada lisa (a favor da segurança)."""
    from estructo.aplicacoes import escada_lisa_dimensionamento as edim
    from estructo.fundacoes.blocos.fissuracao import wk_limite
    avisos = []
    if e.cargas:
        g, q = nm.cargas_por_area(e, inclinada)
    else:
        g, q = edim.REVESTIMENTO_PADRAO, edim.ACIDENTAL_PADRAO
        avisos.append(f"{e.nome}: escada sem carga lançada; adotados {g:g} kN/m² de revestimento e {q:g} kN/m² de acidental")
    return (nm.do_modelo(e, g, q, fck=float(edificio.fck_do_pavimento(pavimento))),
            di.Parametros(cobrimento=el.cobrimento_da_escada(edificio), wk_limite=wk_limite(edificio.caa_projeto)), avisos)


@lru_cache(maxsize=64)
def _dimensionado(escada: tuple, parametros: tuple) -> di.Resultado:
    return di.dimensionar(an.EscadaEspecial(*escada), di.Parametros(*parametros))


def dimensionar(e: an.EscadaEspecial, par: di.Parametros) -> di.Resultado:
    """O cálculo leva alguns segundos e é o mesmo para a mesma escada em outro pavimento ou na rodada seguinte: fica guardado.
    Só para leitura."""
    return _dimensionado(astuple(e), astuple(par))


def recusas_e_flechas(r: di.Resultado) -> tuple[list[str], list[str]]:
    """(o que não atende no ELU, as flechas acima do limite): a flecha avisa, não recusa (D-1290)."""
    flechas = [x for x in r.recusas if "flecha de" in x]
    return [x for x in r.recusas if x not in flechas], flechas


def armar(r: di.Resultado, pe: ea.Apoio, topo: ea.Apoio) -> tuple[di.Resultado, ea.Armacao | None, str]:
    """A armação de `r` (que atende ao ELU) ou, se uma barra não ancora, a do cálculo refeito com a bitola máxima seguinte para baixo, até ø8.
    (resultado, armação, motivo da primeira tentativa)."""
    if recusas_e_flechas(r)[0]:
        return r, None, "; ".join(recusas_e_flechas(r)[0])
    motivo, feito = "", r
    while True:
        try:
            arm = ea.armar(replace(feito, recusas=[]), pe, topo)
            if motivo:
                arm.avisos.append(f"barras dos lances e do patamar até ø{feito.parametros.bitola_max:g}: as mais grossas não ancoram")
            return feito, arm, motivo
        except ea.SemArranjo as erro:
            motivo = motivo or str(erro)
        maior = max(max(x.bitola, x.bitola_extra if any(x.extras) else 0.0) for x in feito.malhas)
        menores = [fi for fi in di.BITOLAS_LONG if 8.0 <= fi < maior]
        if not menores:
            return r, None, motivo
        feito = dimensionar(r.escada, replace(r.parametros, bitola_max=max(menores)))
        if recusas_e_flechas(feito)[0]:
            return r, None, motivo


def verificacoes(r: di.Resultado) -> list[dict]:
    """O que o memorial escreve, gravado no detalhe."""
    linhas = []
    for x in r.malhas:
        linhas.append({"nome": f"{x.trecho}, direção {x.direcao}, face {x.face}", "grandeza": "As (cm²/m)",
                       "solicitante": round(max(x.as_miolo, x.as_minima), 3), "resistente": round(x.area, 3), "item": "17.2.2 e 19.3.3.2"})
        for k, borda in enumerate(("de um lado", "do outro")):
            if x.extras[k]:
                linhas.append({"nome": f"{x.trecho}, direção {x.direcao}, face {x.face}, borda {borda}", "grandeza": "As (cm²/m)",
                               "solicitante": round(max(x.as_bordas[k], x.as_minima), 3),
                               "resistente": round(x.area_na_borda(k, r.faixa_de(x.trecho)), 3), "item": "17.2.2"})
        linhas.append({"nome": f"{x.trecho}, direção {x.direcao}, face {x.face}", "grandeza": "wk (mm)", "solicitante": round(x.wk, 3),
                       "resistente": r.parametros.wk_limite, "item": "17.3.3.2"})
    linhas += [{"nome": f"{c.trecho}, direção {c.direcao}", "grandeza": "V (kN/m)", "solicitante": round(c.vsd, 3),
                "resistente": round(c.vrd1, 3), "item": "19.4.1"} for c in r.cortantes]
    linhas += [{"nome": f"{t}, seção inteira", "grandeza": "Md/MRd", "solicitante": round(v, 3), "resistente": 1.0, "item": "17.2.2"}
               for t, v in r.aproveitamento.items()]
    linhas += [{"nome": f.nome, "grandeza": "flecha (cm)", "solicitante": round(100 * f.total, 3), "resistente": round(100 * f.limite, 3),
                "item": "17.3.2.1 e 13.3"} for f in r.flechas]
    return linhas


def documento(edificio, pavimento, e, inclinada: bool = False):
    """(documento ou None, avisos) da escada `e` do pavimento, com o multiplicador das repetições dele."""
    from estructo.aplicacoes import escada_especial_desenho as des
    from estructo.aplicacoes import impossivel_dimensionar as imp
    from estructo.aplicacoes.indicacoes import marcar_multiplicador
    vezes = max(1, int(getattr(pavimento, "repeticoes", 1) or 1))
    problemas = eg.problemas(e)
    if problemas:
        return None, [f"{e.nome}: {problemas[0][1]}"]
    try:
        esc, par, avisos = dados(edificio, pavimento, e, inclinada)
        r = dimensionar(esc, par)
    except (an.ErroEscada, ZeroDivisionError) as erro:
        return None, [f"{e.nome}: {erro}"]
    recusas, _flechas = recusas_e_flechas(r)
    if recusas:
        motivo = "; ".join(recusas)
        return imp.de_escada_que_gira(e, motivo, pavimento.id, vezes), [*avisos, f"{e.nome}: impossível dimensionar ({motivo})"]
    pe, topo, dos_apoios = apoios(edificio, pavimento, e)
    r, arm, motivo = armar(r, pe, topo)
    if arm is None:
        return None, [*avisos, *dos_apoios, f"{e.nome}: sem detalhe, {motivo}"]
    _elu, flechas = recusas_e_flechas(r)
    arm.direita = e.giro == "Direita"
    doc = des.documento(arm, nome=e.nome)
    doc.multiplicador = vezes
    marcar_multiplicador(doc)
    doc.aplicacao.update({"escada_id": e.id, "verificacoes": verificacoes(r)})
    doc.aplicacao["objetos"] = [o.id for o in doc.objetos]
    return doc, [*avisos, *dos_apoios, *(f"{e.nome}: {x}" for x in (*flechas, *r.avisos, *arm.avisos))]


def mesma_geometria(dados: dict, e) -> bool:
    """A escada `e` do modelo ainda tem a forma do detalhe (K.9d6)? As cargas e os apoios não entram."""
    campos = ("tipo", "largura", "espessura", "piso", "espelho", "degraus", "degraus_2", "patamar", "vao_central", "raio")
    if eg.problemas(e) or dados.get("giro") != e.giro:
        return False
    hoje, antes = nm.do_modelo(e), dados.get("escada") or {}
    return hoje.tipo == antes.get("tipo") and all(abs(getattr(hoje, c) - antes.get(c, math.inf)) < 1e-4 for c in campos[1:])


def contorno_e_corte(e) -> tuple[list, list, list]:
    """(contorno, linhas dos degraus, perfis dos lances) no sistema da escada, para o desenho sem armadura."""
    local = replace(e, pontos=[(0.0, 0.0), (1.0, 0.0)])
    if e.tipo == "Helicoidal":
        n, L = eg.numero_de_degraus(e)[0], es.comprimento(e)
        ln = ea.Lance("Lance", n, float(e.piso), float(e.espelho), float(e.espessura))
        perfis = [ea.perfil(ln)] if L > 0 else []
    else:
        perfis = [ea.perfil(ln) for ln in ea.lances(nm.do_modelo(e))]
    return eg.contorno(local), [list(x) for x in eg.linhas(local)], perfis
