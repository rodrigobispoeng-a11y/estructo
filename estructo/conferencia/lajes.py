"""FR.1b: conferência das lajes (checklist de desenho de lajes, procedimento França 9501, D-1060). Sem Qt.

Lê o modelo e as plantas de armadura das lajes já geradas (documentos de aplicação «laje», `aplicacoes.laje_desenho`,
uma planta positiva e uma negativa por pavimento). Nenhum cálculo novo. Itens:

- FR-LAJ-01 toda laje do pavimento detalhado está nas plantas positiva e negativa;
- FR-LAJ-02 laje maciça com positivo nas duas direções (a armadura secundária da laje armada numa direção também é
  obrigatória: NBR 6118:2023, 20.1 e tabela 19.1);
- FR-LAJ-03 barras até 12 m, o comprimento comercial (submúltiplo de 12 m, D-441); acima, a emenda tem de estar prevista;
- FR-LAJ-04 negativo sobre cada viga comum a duas lajes maciças contínuas (as do `lajes.painel`, lado inteiro);
- FR-LAJ-05 a FR-LAJ-10: itens que o programa ainda não confere (NÃO VERIFICÁVEL, conferir à mão);
- FR-LAJ-11 (FR.4b, procedimento França 9504, D-1165): taxa do negativo que atravessa a viga entre duas lajes de níveis
  diferentes, ρ = As/(b·d) com d da laje mais fina, até `lajes_desnivel_taxa_consultar` (1,0 %) OK; até
  `lajes_desnivel_taxa_rever` (1,2 %) consultar o responsável; acima, rever o trecho;
- FR-LAJ-12 a FR-LAJ-17 e FR-LAJ-09 (FR.5a, procedimento França 9503, D-1168): regras de detalhamento das lajes
  (`conferencia.lajes_9503`).

Pavimento com a armação importada do TQS (`Pavimento.armadura_lajes_tqs`) fica de fora: o detalhe é o do TQS.
"""
from __future__ import annotations

from itertools import pairwise

from estructo.conferencia import NAO_VERIFICAVEL, ItemConferencia, Ocorrencia, item

INFERIOR, SUPERIOR = "inferior", "superior"        # `lajes.dimensionamento.INFERIOR/SUPERIOR`
COMPLEMENTAR = "complementar"                      # `laje_desenho.COMPLEMENTAR` (D-3102): barras de baixo, conferidas com as da positiva
COMPRIMENTO_COMERCIAL_CM = 1200                    # barra de 12 m (D-441, submúltiplo de 12 m)
TOL = 1e-3                                         # m
SEM_PLANTA = "nenhuma planta de armadura de laje gerada; detalhe as lajes e confira de novo"
MANUAL = "ainda não conferido pelo programa; conferir à mão"


def plantas_de_lajes(edificio) -> dict[str, dict[str, object]]:
    """{id do pavimento: {"inferior": documento, "superior": documento}} das plantas de armadura de laje."""
    saida: dict[str, dict[str, object]] = {}
    for doc in edificio.documentos:
        app = doc.aplicacao or {}
        face = INFERIOR if app.get("face") == COMPLEMENTAR else app.get("face")
        if app.get("tipo") != "laje" or face not in (INFERIOR, SUPERIOR):
            continue
        faces = saida.setdefault(doc.pavimento_id or "", {})
        a = faces.setdefault(face, doc)
        if a is not doc and any("ampliada" in q or q.get("face") == COMPLEMENTAR for q in (app, a.aplicacao)):
            faces[face] = _juntas(*((doc, a) if a.aplicacao.get("face") == COMPLEMENTAR else (a, doc)))
    return saida


def _juntas(a, b):
    """D-3101: a planta do pavimento com as lajes, as barras e os dados da planta à parte (`laje_desenho.AMPLIADA`) ou da positiva complementar."""
    import copy
    junto = copy.copy(a)
    junto.objetos = [*a.objetos, *b.objetos]
    junto.aplicacao = dict(a.aplicacao)
    for k, v in b.aplicacao.items():
        antes = junto.aplicacao.get(k)
        if isinstance(v, dict):
            junto.aplicacao[k] = {**(antes or {}), **v}
        elif isinstance(v, list):
            junto.aplicacao[k] = [*(antes or []), *v]
    return junto


def _lajes_do_doc(doc) -> dict[str, dict]:
    return {str(x.get("id")): x for x in (doc.aplicacao or {}).get("lajes_3d") or [] if x.get("id")}


def _ferros(doc) -> list:
    from estructo.desenho import ferro_desenho as fd
    return [o.ferro for o in doc.objetos if getattr(o, "ferro", None) is not None and not fd.e_estribo(o.ferro)]


def _trecho_maior(f):
    pts = [tuple(p) for p in f.pontos]
    if len(pts) < 2:
        return None
    return max(pairwise(pts), key=lambda s: abs(s[1][0] - s[0][0]) + abs(s[1][1] - s[0][1]))


def _direcao(f) -> str | None:
    t = _trecho_maior(f)
    if t is None:
        return None
    (x0, y0), (x1, y1) = t
    return "x" if abs(x1 - x0) >= abs(y1 - y0) else "y"


def _dentro(f, r: dict) -> bool:
    """O meio do trecho reto mais longo da barra dentro do retângulo da laje (eixos das vigas)."""
    t = _trecho_maior(f)
    if t is None:
        return False
    mx, my = (t[0][0] + t[1][0]) / 2, (t[0][1] + t[1][1]) / 2
    return r["x0"] - TOL < mx < r["x1"] + TOL and r["y0"] - TOL < my < r["y1"] + TOL


def _cruza(f, eixo: str, valor: float, a: float, b: float) -> bool:
    """A barra atravessa a linha `eixo` = `valor` (a viga comum) em algum ponto entre `a` e `b` ao longo dela: um
    trecho do eixo da barra com uma ponta de cada lado e a faixa de distribuição (ou a própria barra) dentro do trecho."""
    k, j = (0, 1) if eixo == "x" else (1, 0)
    pts = [tuple(p) for p in f.pontos]
    cruza = any((p[k] - valor) * (q[k] - valor) < 0 for p, q in pairwise(pts))
    if not cruza:
        return False
    if f.faixa and len(f.faixa) >= 2:
        lo, hi = sorted((float(f.faixa[0][j]), float(f.faixa[1][j])))
    else:
        lo = hi = pts[0][j]
    return hi > a + TOL and lo < b - TOL


def _cm(v: float) -> str:
    return f"{v * 100.0:.0f}"


def taxa_do_negativo(f, h: float, cobrimento: float) -> float | None:
    """FR.4b: ρ = As/(b·d) da barra de negativo `f` com faixa (área de uma barra / espaçamento, por metro), na laje de
    espessura `h` (m) com o `cobrimento` (m) e d = h − c − φ/2 (NBR 6118:2023, 14.6.2.1 e 17.2.4.1, armadura de uma
    camada). None sem faixa (sem espaçamento não há taxa por metro)."""
    import math
    if not f.faixa or len(f.faixa) < 3 or not f.faixa[2]:
        return None
    phi = float(f.bitola) / 1000.0
    d = h - cobrimento - phi / 2.0
    if d <= 0.0:
        return None
    grupos = max(1, int(getattr(f, "grupos", 1) or 1))          # barras por posição da faixa (Q.9b)
    return (grupos * math.pi * phi ** 2 / 4.0 / float(f.faixa[2])) / d


def conferir(projeto, edificio) -> list[ItemConferencia]:
    from estructo.desenho import ferro_desenho as fd
    plantas = plantas_de_lajes(edificio)
    pavs = [p for p in sorted(edificio.pavimentos, key=lambda p: p.cota) if p.lajes and not p.armadura_lajes_tqs]
    detalhados = [p for p in pavs if p.id in plantas]
    itens: list[ItemConferencia] = []

    def _oc(laje, pav, mensagem):
        xs = [float(q[0]) for q in laje.contorno] or [0.0]
        ys = [float(q[1]) for q in laje.contorno] or [0.0]
        return Ocorrencia(laje.id, f"{laje.nome} ({pav.nome})", mensagem, pav.id,
                          ((min(xs) + max(xs)) / 2, (min(ys) + max(ys)) / 2))

    # FR-LAJ-01 ------------------------------------------------------------------------------------------------------
    d01 = "Toda laje do pavimento detalhado nas plantas positiva e negativa"
    if not detalhados:
        itens.append(ItemConferencia("FR-LAJ-01", d01, NAO_VERIFICAVEL, SEM_PLANTA if pavs else "edifício sem lajes"))
    else:
        oc, n = [], 0
        for pav in detalhados:
            faces = plantas[pav.id]
            nas = {face: set(_lajes_do_doc(doc)) for face, doc in faces.items()}
            for laje in pav.lajes:
                n += 1
                falta = [rot for face, rot in ((INFERIOR, "positiva"), (SUPERIOR, "negativa"))
                         if laje.id not in nas.get(face, set())]
                if falta:
                    oc.append(_oc(laje, pav, "laje sem armadura " + " e ".join(falta) + " na planta do pavimento"))
        itens.append(item("FR-LAJ-01", d01, oc, f"{n} lajes em {len(detalhados)} pavimentos"))

    # FR-LAJ-02 ------------------------------------------------------------------------------------------------------
    d02 = "Laje maciça com armadura positiva nas duas direções"
    if not detalhados:
        itens.append(ItemConferencia("FR-LAJ-02", d02, NAO_VERIFICAVEL, SEM_PLANTA))
    else:
        oc, n = [], 0
        lajes = {la.id: la for pav in detalhados for la in pav.lajes}
        for pav in detalhados:
            doc = plantas[pav.id].get(INFERIOR)
            if doc is None:
                continue
            ferros = _ferros(doc)
            for lid, r in _lajes_do_doc(doc).items():
                if r.get("tipo") != "maciça" or lid not in lajes:
                    continue
                n += 1
                dirs = {_direcao(f) for f in ferros if _dentro(f, r)}
                falta = [d for d in ("x", "y") if d not in dirs]
                if falta:
                    oc.append(_oc(lajes[lid], pav, "positivo sem barras na direção " + " e ".join(falta)))
        itens.append(item("FR-LAJ-02", d02, oc, f"{n} lajes maciças com positivo em x e em y" if n
                          else "nenhuma laje maciça detalhada"))

    # FR-LAJ-03 ------------------------------------------------------------------------------------------------------
    d03 = "Barras de laje até 12 m (comprimento comercial)"
    if not detalhados:
        itens.append(ItemConferencia("FR-LAJ-03", d03, NAO_VERIFICAVEL, SEM_PLANTA))
    else:
        oc = []
        for pav in detalhados:
            for face, doc in sorted(plantas[pav.id].items()):
                for f in _ferros(doc):
                    c = fd.comprimento_cm(f)
                    if c > COMPRIMENTO_COMERCIAL_CM:
                        oc.append(Ocorrencia(None, f"N{f.marca} ({doc.nome})",
                                             f"barra de {c} cm, acima de {COMPRIMENTO_COMERCIAL_CM} cm: prever a emenda",
                                             pav.id, tuple(_trecho_maior(f)[0]) if _trecho_maior(f) else None))
        itens.append(item("FR-LAJ-03", d03, oc, "nenhuma barra acima de 12 m"))

    # FR-LAJ-04 ------------------------------------------------------------------------------------------------------
    d04 = "Negativo sobre toda viga comum a duas lajes maciças contínuas"
    if not detalhados:
        itens.append(ItemConferencia("FR-LAJ-04", d04, NAO_VERIFICAVEL, SEM_PLANTA))
    else:
        from estructo.lajes import painel as pn
        oc, n = [], 0
        for pav in detalhados:
            doc_neg = plantas[pav.id].get(SUPERIOR)
            if doc_neg is None:
                continue
            nas = _lajes_do_doc(doc_neg)
            ferros = _ferros(doc_neg)
            vistos = set()
            for laje in pav.lajes:
                if laje.id not in nas or nas[laje.id].get("tipo") != "maciça":
                    continue
                try:
                    p = pn.painel(edificio, pav, laje, lambda _v: 0.0)
                except (pn.ErroPainel, ValueError):
                    continue
                for lado, ap in p.apoios.items():
                    par = frozenset((laje.id, ap.vizinha_id))
                    if not ap.vizinha_id or ap.vizinha_id not in nas or par in vistos:
                        continue
                    if nas[ap.vizinha_id].get("tipo") != "maciça":
                        continue
                    vistos.add(par)
                    n += 1
                    eixo = "x" if lado in ("x0", "x1") else "y"
                    valor = getattr(p, lado)
                    a, b = (p.y0, p.y1) if eixo == "x" else (p.x0, p.x1)
                    if not any(_cruza(f, eixo, valor, a, b) for f in ferros):
                        oc.append(_oc(laje, pav, f"sem negativo sobre a {ap.viga} (continuidade com {ap.vizinha})"))
        itens.append(item("FR-LAJ-04", d04, oc, f"{n} continuidades com negativo" if n
                          else "nenhuma continuidade entre lajes maciças detalhadas"))

    # FR-LAJ-05 a 10 (o 09 e os 12 a 17 vêm das regras do 9503, FR.5a, D-1168) --------------------------------------
    from estructo.conferencia import lajes_9503
    regras = lajes_9503.conferir(projeto, edificio, plantas, detalhados)
    for codigo, descricao in (
            ("FR-LAJ-05", "Bitola e espaçamento adotados iguais ou maiores que os calculados"),
            ("FR-LAJ-06", "Borda livre com dobra dupla, gaiola ou positivo e negativo com patas"),
            ("FR-LAJ-07", "Negativo interrompido em furo grande e reforço nos cantos com ângulo maior que 90°"),
            ("FR-LAJ-08", "Momento volvente junto a cortina ou pilar rígido"),
            ("FR-LAJ-09", ""),
            ("FR-LAJ-10", "Espaçadores e taxa de armadura coerente com o quantitativo preliminar")):
        itens.append(regras.get(codigo) or ItemConferencia(codigo, descricao, NAO_VERIFICAVEL, MANUAL))

    # FR-LAJ-11 (FR.4b) ----------------------------------------------------------------------------------------------
    itens.append(_taxa_no_desnivel(projeto, edificio, plantas, detalhados, _oc))
    # FR-LAJ-12 a 17 (FR.5a, procedimento França 9503) ---------------------------------------------------------------
    itens += [regras[f"FR-LAJ-{k}"] for k in range(12, 18)]
    return itens


def _taxa_no_desnivel(projeto, edificio, plantas, detalhados, _oc) -> ItemConferencia:
    """FR-LAJ-11 (procedimento França 9504, D-1165): em cada viga entre duas lajes maciças de níveis diferentes (rebaixo
    total, com o nível auxiliar, diferente em mais de 1 mm), a maior taxa ρ = As/(b·d) das barras de negativo que a
    atravessam, com d da laje mais fina (a que limita o trecho rebaixado; CONSERVADOR)."""
    from estructo import criterios as cr
    from estructo.lajes import painel as pn
    from estructo.lajes.processamento import cobrimento_da_laje
    from estructo.modelo import desnivel_do_nivel
    d11 = "Taxa do negativo sobre a viga de desnível (até 1,0 % OK; até 1,2 % consultar; acima, rever)"
    if not detalhados:
        return ItemConferencia("FR-LAJ-11", d11, NAO_VERIFICAVEL, SEM_PLANTA)
    c = cobrimento_da_laje(edificio)
    oc, n, maior, fora = [], 0, 0.0, 0
    for pav in detalhados:
        doc_neg = plantas[pav.id].get(SUPERIOR)
        if doc_neg is None:
            continue
        lim = {k: float(cr.valor_efetivo(k, projeto.criterios if projeto else [], edificio.norma, edificio=edificio.id,
                                         pavimento=pav.id).valor) / 100.0
               for k in ("lajes_desnivel_taxa_consultar", "lajes_desnivel_taxa_rever")}
        nas = _lajes_do_doc(doc_neg)
        ferros = _ferros(doc_neg)
        por_id = {la.id: la for la in pav.lajes}
        vistos = set()
        for laje in pav.lajes:
            if laje.id not in nas or nas[laje.id].get("tipo") != "maciça":
                continue
            try:
                p = pn.painel(edificio, pav, laje, lambda _v: 0.0)
            except (pn.ErroPainel, ValueError):
                # laje fora do painel retangular (contorno não retangular, viga inclinada, D-443): não se acham as
                # vizinhas; se ela tem desnível em relação à planta, fica registrada como não conferida (D-1165)
                if abs(desnivel_do_nivel(pav, getattr(laje, "nivel_auxiliar", 0)) + float(laje.rebaixo or 0.0)) > TOL:
                    fora += 1
                continue
            for lado, ap in p.apoios.items():
                viz = por_id.get(ap.vizinha_id)
                par = frozenset((laje.id, ap.vizinha_id))
                if viz is None or par in vistos or nas.get(viz.id, {}).get("tipo") != "maciça":
                    continue
                vistos.add(par)
                topo = [desnivel_do_nivel(pav, getattr(x, "nivel_auxiliar", 0)) + float(x.rebaixo or 0.0)
                        for x in (laje, viz)]
                desnivel = abs(topo[0] - topo[1])
                if desnivel <= TOL:
                    continue
                n += 1
                h = min(float(laje.espessura), float(viz.espessura))
                eixo = "x" if lado in ("x0", "x1") else "y"
                valor = getattr(p, lado)
                a, b = (p.y0, p.y1) if eixo == "x" else (p.x0, p.x1)
                cruzam = [f for f in ferros if _cruza(f, eixo, valor, a, b)]
                taxas = [taxa_do_negativo(f, h, c) for f in cruzam]
                texto = f"negativo sobre a {ap.viga} (desnível de {_cm(desnivel)} cm com {viz.nome})"
                if any(t is None for t in taxas):    # barra sem faixa: sem espaçamento, sem taxa por metro
                    oc.append(_oc(laje, pav, f"{texto} com barra sem faixa de distribuição: taxa não determinada, "
                                             "conferir à mão"))
                taxas = [t for t in taxas if t is not None]
                if not taxas:
                    continue
                rho = max(taxas)
                maior = max(maior, rho)
                if rho > lim["lajes_desnivel_taxa_rever"] + 1e-12:
                    acao = "rever o trecho"
                elif rho > lim["lajes_desnivel_taxa_consultar"] + 1e-12:
                    acao = "consultar o responsável"
                else:
                    continue
                oc.append(_oc(laje, pav, f"{texto} com taxa {_pct(rho)} %: {acao}"))
    lajes_fora = f"{fora} laje{'s' if fora > 1 else ''} com desnível fora do painel retangular"
    # a viga dela ainda pode ter sido conferida pelo lado da vizinha (o `_vizinha` usa o contorno)
    nao_conferidas = f"; {lajes_fora} (conferir pelo lado dela à mão)" if fora else ""
    if not n and fora and not oc:
        return ItemConferencia("FR-LAJ-11", d11, NAO_VERIFICAVEL,
                               f"{lajes_fora} (não retangular ou viga inclinada)")
    return item("FR-LAJ-11", d11, oc, (f"{n} vigas de desnível, maior taxa {_pct(maior)} %" if n
                                       else "nenhuma viga entre lajes maciças de níveis diferentes") + nao_conferidas)


def _pct(rho: float) -> str:
    return f"{rho * 100:.2f}".replace(".", ",")
