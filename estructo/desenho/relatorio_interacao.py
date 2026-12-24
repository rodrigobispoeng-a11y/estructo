"""SE.8a: relatório da interação solo-estrutura em PDF: critérios, síntese por bloco, bacia de recalques e, de cada bloco, as cargas das
estacas, as tensões, a armadura do fuste, os diagramas da estaca mais carregada e a listagem das molas e dos esforços a cada metro. Sem Qt; reportlab (BSD).

Usa o padrão editorial do memorial (`memorial_pdf`) e a unidade de apresentação do projeto. Os números são os do `ModeloConjunto`.
"""
from __future__ import annotations

import datetime

import numpy as np

from estructo import unidades as un
from estructo.analitico import molas_blocos as mbl
from estructo.desenho import memorial_pdf as mp
from estructo.fundacoes.blocos import cargas as cb
from estructo.fundacoes.interacao import bacia as ba
from estructo.fundacoes.interacao import capacidade
from estructo.fundacoes.interacao import modelo_conjunto as mc
from estructo.fundacoes.interacao import tensoes as te

SONDAGENS = ("média ponderada das duas mais próximas", "média ponderada de todas", "média simples de todas", "a mais próxima")
LIMITES = ("Os esforços incluem o peso do bloco. Não incluem o peso próprio das estacas nem a majoração da 2ª ordem global (D-2797). A carga "
           "admissível de compressão e o recalque são verificados nas combinações características; a armadura, nas de ELU. "
           "Na armadura, z é a profundidade a partir da boca do furo.")


def _n(v: float, casas: int = 1) -> str:
    t = un.formatar_numero(v, casas)
    return t if any(c in "123456789" for c in t) else t.lstrip("-")


def _f(v: float, casas: int = 1) -> str:
    return _n(un.em_apresentacao(v, "forca"), casas)


def criterios(projeto, edificio, modelo) -> list[tuple[str, str]]:
    from estructo.criterios import valor_efetivo

    def v(chave):
        return float(valor_efetivo(chave, projeto.criterios, edificio.norma, edificio=edificio.id).valor)
    fatores = [f"vertical {_n(a, 2)} e horizontal {_n(b, 2)}" for a, b in (mbl.fatores(projeto, edificio, k) for k in
                                                                         (mbl.MINIMO, mbl.MAXIMO, mbl.PORTICO))]
    agregada = round(v(mc.BASE_DO_PORTICO)) == mbl.DISCRETIZADA
    return [("Sondagens de cada bloco", SONDAGENS[round(v("portico_molas_sondagens"))]),
            ("Voltas das molas com as reações do pórtico", _n(v("portico_molas_iteracoes"), 0)),
            ("Bloco sobre estacas", str(valor_efetivo("portico_bloco_das_estacas", projeto.criterios, edificio.norma, edificio=edificio.id).valor)),
            ("Fatores das molas mínimas", fatores[0]), ("Fatores das molas máximas", fatores[1]), ("Fatores das molas no pórtico", fatores[2]),
            ("Fundação agregada ao pórtico do edifício", "sim" if agregada else "não"),
            ("Recalque limite do bloco sobre estacas", f"{_n(1000 * capacidade.RECALQUE_LIMITE, 0)} mm"),
            ("Recalque limite da sapata", f"{_n(1000 * modelo.recalque_limite, 0)} mm"),
            ("Diferença de recalque limite entre pilares vizinhos", f"{_n(1000 * modelo.diferencial_limite, 0)} mm"),
            ("Distorção angular limite entre pilares vizinhos", f"1/{_n(1.0 / modelo.distorcao_limite, 0)}"),
            ("Combinações de ELU", str(sum(c.finalidade == cb.ELU for c in modelo.combinacoes)))]


def linhas_do_fuste(modelo, e, i: int) -> list[list[str]]:
    """Por nó do fuste: cota, solo, CRV e CRH (mínimas e máximas), normal, cortante e momento de ELU e recalque característico."""
    fustes = [modelo.fuste(e.id, i, k) for k in (modelo.modelos[0], modelo.modelos[-1])]
    casos = [t[2] for t in modelo._casos(e.id, i, (cb.ELU,), None)]
    recalque = modelo.envoltoria(e.id, i, (cb.CARACTERISTICA,))["recalque"][1]
    m = np.max([np.hypot(c.mx, c.my) for c in casos], axis=0)
    v = np.max([np.hypot(c.vx, c.vy) for c in casos], axis=0)
    n0, n1 = np.min([c.n for c in casos], axis=0), np.max([c.n for c in casos], axis=0)

    def mola(k):
        return _n(un.em_apresentacao(k, "forca_por_comprimento"), 0)
    saida = []
    for k, (a, b) in enumerate(zip(fustes[0].nos, fustes[1].nos)):
        t = min(k, len(n0) - 1)                                    # o trecho abaixo do nó; na ponta, o último
        prof = a.z + e.boca - e.cota
        solo = next((c.solo for c in e.camadas if prof <= c.base + 1e-9), e.camadas[-1].solo)
        saida.append([_n(e.cota - a.z, 2), str(solo), mola(a.kz), mola(b.kz), mola(a.kh), mola(b.kh), _f(n0[t]), _f(n1[t]), _f(v[t], 2),
                      _n(un.em_apresentacao(float(m[k]), "momento"), 2), _n(1000 * float(recalque[k]), 1)])
    return saida


def _diagramas(modelo, e, i: int, largura: float):
    """Os diagramas de ELU da estaca `i` (envoltória) em elevação."""
    from reportlab.graphics.shapes import Drawing, Line, Polygon, PolyLine, String
    from reportlab.lib.colors import HexColor
    normal, negrito = mp.fontes()
    alto, topo, folga = 190.0, 30.0, 12.0
    d = Drawing(largura, alto)
    valores = modelo.envoltoria(e.id, i)
    z = np.array([no.z for no in modelo.fuste(e.id, i).nos])
    paineis = (("Normal", "n", "forca", 1), ("Cortante X", "vx", "forca", 2), ("Cortante Y", "vy", "forca", 2),
               ("Momento X", "mx", "momento", 2), ("Momento Y", "my", "momento", 2), ("Recalque", "recalque", "", 1))
    margem = 34.0
    larg = (largura - margem) / len(paineis)
    esc = (alto - topo - 14.0) / z[-1]

    def y(prof):
        return alto - topo - prof * esc
    passo = max(1, round(z[-1] / 8))
    for k in range(0, int(z[-1]) + 1, passo):
        d.add(String(margem - 6, y(k) - 2.5, _n(e.cota - k, 2), fontName=normal, fontSize=7, textAnchor="end", fillColor=HexColor(mp.COR_SECUNDARIA)))
        d.add(Line(margem, y(k), largura, y(k), strokeColor=HexColor(mp.COR_FIO), strokeWidth=0.4))
    for p, (nome, campo, grandeza, casas) in enumerate(paineis):
        fator = un.em_apresentacao(1.0, grandeza) if grandeza else 1000.0
        a, b = (np.asarray(v) * fator for v in valores[campo])
        x0, x1 = margem + p * larg + folga, margem + (p + 1) * larg - folga
        menor, maior = min(float(a.min()), 0.0), max(float(b.max()), 0.0)
        unidade = un.unidade_de_apresentacao(grandeza) if grandeza else "mm"
        d.add(String((x0 + x1) / 2, alto - 9, nome, fontName=negrito, fontSize=8, textAnchor="middle", fillColor=HexColor(mp.COR_TEXTO)))
        if maior - menor < 0.5 * 10 ** -casas:
            d.add(String((x0 + x1) / 2, alto - 19, f"zero ({unidade})", fontName=normal, fontSize=7, textAnchor="middle",
                         fillColor=HexColor(mp.COR_SECUNDARIA)))
            continue
        e_x = (x1 - x0) / (maior - menor)
        eixo = x0 - menor * e_x

        def linha(v, eixo=eixo, e_x=e_x):
            pares = list(zip(z, v)) if len(v) == len(z) else [q for i0, i1, w in zip(z, z[1:], v) for q in ((i0, w), (i1, w))]
            return [(eixo + w * e_x, y(prof)) for prof, w in pares]
        la, lb = linha(a), linha(b)
        d.add(Polygon([c for q in la + lb[::-1] for c in q], fillColor=HexColor("#E4E4E4"), strokeColor=None))
        for q in (la, lb):
            d.add(PolyLine([c for ponto in q for c in ponto], strokeColor=HexColor(mp.COR_TEXTO), strokeWidth=0.8))
        d.add(Line(eixo, y(0), eixo, y(z[-1]), strokeColor=HexColor(mp.COR_SECUNDARIA), strokeWidth=0.6))
        extremos = " a ".join(_n(v, casas) for v in (float(a.min()), float(b.max())))
        d.add(String((x0 + x1) / 2, alto - 19, f"{extremos} {unidade}", fontName=normal, fontSize=7, textAnchor="middle",
                     fillColor=HexColor(mp.COR_SECUNDARIA)))
    return d


def _mapa_da_bacia(modelo, b, largura: float, alto: float = 250.0):
    """As curvas de igual recalque do terreno, as fundações e os pilares com o recalque deles, em mm."""
    from reportlab.graphics.shapes import Drawing, Line, Polygon, Rect, String
    from reportlab.lib.colors import HexColor
    normal, negrito = mp.fontes()
    x0, x1, y0, y1 = float(b.xs[0]), float(b.xs[-1]), float(b.ys[0]), float(b.ys[-1])
    esc = min(largura / (x1 - x0), alto / (y1 - y0))
    alto = esc * (y1 - y0)
    margem = (largura - esc * (x1 - x0)) / 2.0
    d = Drawing(largura, alto)

    def t(q):
        return margem + (q[0] - x0) * esc, (q[1] - y0) * esc

    def rotulo(x, y, texto, fonte):
        w = 4.0 * len(texto) + 4.0
        d.add(Rect(x - w / 2, y - 2.0, w, 8.5, fillColor=HexColor("#FFFFFF"), strokeColor=None))
        d.add(String(x, y, texto, fontName=fonte, fontSize=7, textAnchor="middle", fillColor=HexColor(mp.COR_TEXTO)))
    d.add(Rect(margem, 0, esc * (x1 - x0), alto, fillColor=None, strokeColor=HexColor(mp.COR_FIO), strokeWidth=0.6))
    curvas, casas = ba.curvas(b)
    for segmentos in curvas.values():
        for p, q in segmentos:
            d.add(Line(*t(p), *t(q), strokeColor=HexColor(mp.COR_SECUNDARIA), strokeWidth=0.6))
    caixas, nomes, recalque = [], [], {p.ponto.pilar_id: p.ponto.w for p in b.pilares}
    for contorno in ba.contornos(modelo):
        pts = [t(q) for q in contorno]
        d.add(Polygon([c for q in pts for c in q], fillColor=None, strokeColor=HexColor(mp.COR_TEXTO), strokeWidth=1.0))
        xs, ys = zip(*pts)
        caixas.append((min(xs) - 14, min(ys) - 14, max(xs) + 14, max(ys) + 8))
    for i, nome, x, y, secao, contorno in ba.pilares_das_fundacoes(modelo):
        px, py = t((x, y))
        perto = min(t(q)[1] for q in contorno)
        base = perto if py - perto <= 40.0 else min([t(q)[1] for q in secao], default=py)      # no radier, junto do pilar
        nomes.append((px - 22, base - 12, px + 22, base))
        rotulo(px, base - 9.0, f"{nome}: {_n(1000 * recalque[i])}", negrito)
    postos: list = []
    for nivel, segmentos in curvas.items():                        # um valor por curva: fora dos blocos ou, se ela não sai deles, dentro
        partes = segmentos[::max(1, len(segmentos) // 12)]
        for (p, q), caixas_ in [(s, caixas + postos) for s in partes] + [(s, nomes + postos) for s in partes]:
            x, y = ((a + c) / 2 for a, c in zip(t(p), t(q)))
            if margem + 12 < x < largura - margem - 12 and 8 < y < alto - 8 and not any(a - 12 < x < c + 12 and v - 6 < y < w + 6 for a, v, c, w in caixas_):
                rotulo(x, y - 2.5, _n(nivel, casas), normal)
                postos.append((x - 10, y - 5, x + 10, y + 5))
                break
    return d


def _tensoes(modelo, e) -> list[list[str]]:
    """Por estaca: o concreto, o trecho de atrito mais mobilizado e a ponta, nas combinações características."""
    saida = []
    for i, s in enumerate(e.estacas):
        t = te.da_estaca(modelo, e.id, i)
        x = max(t.trechos, key=lambda x: x.mobilizado)
        saida.append([s.nome, _n(t.concreto_min.valor / 1000), _n(t.concreto_max.valor / 1000), _n(un.em_apresentacao(abs(x.atrito), "pressao"), 2),
                      _n(100 * x.mobilizado, 0), f"{_n(e.cota - x.de, 2)} a {_n(e.cota - x.ate, 2)}", _n(un.em_apresentacao(t.ponta.valor, "pressao"), 1),
                      _n(100 * t.ponta_mobilizada, 0)])
    return saida


def _historia(projeto, edificio, modelo, est, largura, data) -> list:
    from reportlab.platypus import CondPageBreak, KeepTogether, PageBreak, Paragraph, Spacer
    f, fm = un.unidade_de_apresentacao("forca"), un.unidade_de_apresentacao("forca_por_comprimento")
    mom, up = un.unidade_de_apresentacao("momento"), un.unidade_de_apresentacao("pressao")
    est = {**est, "celula": est["celula"].clone("celula8", fontSize=8, leading=9.5), "corpo": est["corpo"].clone("corpo10", fontSize=10, leading=13.5)}

    def tabela(colunas, linhas, pesos, esquerda=False):
        return mp._tabela(colunas, linhas, est, larguras=[largura * p / sum(pesos) for p in pesos], esquerda=esquerda)

    def p(texto, estilo="corpo"):
        return Paragraph(mp._e(texto), est[estilo])
    obra = getattr(getattr(projeto, "obra", None), "nome", "") or ""
    h = [p("Interação solo-estrutura" + (": blocos sobre estacas" if modelo.elementos and not modelo.rasas else ""), "capa"), Spacer(1, 6), p(f"{obra} — {edificio.nome}" if obra and obra != edificio.nome else edificio.nome, "h2"),
         p(f"Emitido em {data}."), p("1. Critérios", "h1"),
         tabela(["Critério", "Valor"], criterios(projeto, edificio, modelo), (45, 55), True), Spacer(1, 6)] + ([p(LIMITES), p("2. Blocos sobre estacas", "h1")] if modelo.elementos or modelo.fora else [])
    linhas = []
    for e in modelo.elementos:
        a = modelo.armadura(e.id, modelo.armadura_que_governa(e.id))
        todas = {modelo.armadura(e.id, i).texto for i in range(len(e.estacas))}
        linhas.append([e.nome, ", ".join(e.pilares), f"{len(e.estacas)} ø{_n(100 * e.diametro, 0)} × {_n(e.comprimento)} m", _f(e.pior.nk_max), _f(min(s.nk_min for s in e.estacas)),
                       _f(e.capacidade.admissivel), _n(e.aproveitamento, 2), _n(1000 * e.recalque), a.texto if len(todas) == 1 else f"até {a.texto}", e.situacao if a.adotada else
                       ("" if e.situacao == mc.ATENDE else e.situacao + "; ") + "Não atende: armadura"])
    linhas += [[next((b.nome for pav in edificio.pavimentos for b in getattr(pav, "blocos", ()) or () if b.id == ident), "—"), *["—"] * 8,
                "Fora do cálculo"] for ident, _t in modelo.fora]
    if linhas:
        h.append(tabela(["Bloco", "Pilares", "Estacas", f"Nk máx. ({f})", f"Nk mín. ({f})", f"Admissível ({f})", "Nk/Adm.", "Recalque (mm)", "Armadura do fuste", "Situação"],
                        linhas, (8, 8.5, 9.4, 6.5, 6.5, 12, 9.6, 11.1, 18.4, 10)))
        h += [Spacer(1, 4), p("Admissível: a de compressão. Nk/Adm.: o maior entre a compressão e, com Nk mín. negativo, a tração.", "nota")]
    avisos = [f"Pórtico: {a}" for a in modelo.avisos] + [t for _i, t in modelo.fora]
    avisos += [f"{nome}: fora da bacia de recalques, {motivo}." for _i, nome, motivo in modelo.rasas.fora] + list(modelo.rasas.avisos)
    avisos += [f"{texto}." for _i, texto in ba.radiers_sem_interacao(modelo)]
    por_aviso: dict = {}
    for a in modelo.rasas.apoios:
        for texto in a.avisos:
            por_aviso.setdefault(texto, {})[a.nome] = None
    avisos += [f"{', '.join(quem)}: {texto}." for texto, quem in por_aviso.items()]
    h += [Spacer(1, 6)] + [p(f"{a[0].upper()}{a[1:]}", "nota") for a in avisos]
    if modelo.elementos or modelo.rasas:
        b = ba.calcular(modelo)
        nomes = {mbl.MINIMO: "mínimas", mbl.MAXIMO: "máximas"}
        molas = (lambda m: [nomes[m]]) if len(modelo.modelos) > 1 else (lambda _m: [])
        coluna = ["Molas"] if len(modelo.modelos) > 1 else []
        h += [CondPageBreak(400), p(("3" if modelo.elementos or modelo.fora else "2") + ". Bacia de recalques do edifício", "h1"),
              p(f"Curvas de igual recalque nas combinações características (envoltória): {ba.explicacao(modelo, b)}"),
              *([p(ba.resumo(b))] if b.conjunto else []), Spacer(1, 6), _mapa_da_bacia(modelo, b, largura - 12), Spacer(1, 6), p("Recalque dos pilares", "h2"),
              tabela(["Pilar", "Fundação", "Recalque (mm)", "Limite (mm)", "Combinação", *coluna, "Situação"],
                     [[x.ponto.nome, f"{x.ponto.elemento} ({x.ponto.tipo})", _n(1000 * x.ponto.w), "—" if x.limite is None else _n(1000 * x.limite, 0),
                       x.combinacao, *molas(x.modelo), "—" if x.limite is None else "Atende" if x.ok else "Não atende"] for x in sorted(b.pilares, key=lambda x: -x.ponto.w)],
                     (12, 22, 14, 12, 14, *([12] if coluna else []), 14))]
        if b.distorcoes:
            h += [p(f"Distorção angular entre pilares vizinhos (limites: 1/{_n(1.0 / b.limite, 0)} e {_n(1000 * b.diferencial_limite, 0)} mm de diferença)", "h2"),
                  tabela(["Pilares", "Distância (m)", "Diferença (mm)", "Distorção", "Combinação", *coluna, "Situação"],
                         [[f"{x.a} e {x.b}", _n(x.distorcao.distancia, 2), _n(1000 * x.distorcao.dw), "zero" if x.distorcao.um_sobre is None else
                           f"1/{_n(x.distorcao.um_sobre, 0)}", x.combinacao, *molas(x.modelo), x.situacao] for x in b.distorcoes],
                         (16, 13, 14, 13, 14, *([11] if coluna else []), 20))]
    for k, e in enumerate(modelo.elementos, start=4):
        k_arm, i = modelo.armadura_que_governa(e.id), e.estacas.index(e.pior)
        a, dela = modelo.armadura(e.id, k_arm), [modelo.armadura(e.id, j) for j in range(len(e.estacas))]
        h += [PageBreak(), p(f"{k}. Bloco {e.nome}", "h1"),
              p(f"Pavimento {e.pavimento}, " + ("pilar " if len(e.pilares) == 1 else "pilares ") + ", ".join(e.pilares) + f". {len(e.estacas)} "
                + ("estaca" if len(e.estacas) == 1 else "estacas") + f", {e.tipo.lower()}, ø{_n(100 * e.diametro, 0)} cm, "
                f"{_n(e.comprimento, 2)} m, cabeça na cota {_n(e.cota, 2)} m. Solo: {e.sondagem}. Molas com {_f(e.carga)} {f} por estaca, a carga "
                + ("da reação do pórtico com o peso do bloco" if e.da_reacao else "admissível do solo") + "."),
              p(f"Carga admissível: solo {_f(e.capacidade.solo)} {f} ({e.capacidade.metodo}, ponta {_f(e.capacidade.ponta)} e atrito "
                f"{_f(e.capacidade.atrito)} {f} na ruptura), concreto {_f(e.capacidade.concreto)} {f}, tração {_f(e.capacidade.tracao)} {f}."),
              *(p(f"{t[0].upper()}{t[1:]}", "nota") for t in e.avisos), p("Cargas e recalques das estacas", "h2"),
              tabela(["Estaca", "X (cm)", "Y (cm)", f"Nk máx. ({f})", "Combinação", f"Nk mín. ({f})", "Recalque (mm)"],
                     [[s.nome, _n(100 * s.x, 0), _n(100 * s.y, 0), _f(s.nk_max), s.combinacao, _f(s.nk_min), _n(1000 * s.recalque)] for s in e.estacas],
                     (10, 12, 12, 16, 18, 16, 16)),
              p("Tensões características nas estacas", "h2"),
              tabela(["Estaca", "Concreto mín. (MPa)", "Concreto máx. (MPa)", f"Atrito ({up})", "Atrito mobilizado (%)", "No trecho (cotas em m)",
                      f"Ponta ({up})", "Ponta mobilizada (%)"], _tensoes(modelo, e), (10, 12, 12, 11, 13, 18, 11, 13)),
              p("Concreto: seção sem fissura, compressão positiva. Atrito: o do trecho mais mobilizado em relação à ruptura; com molas lineares pode passar de "
                "100 %, e a segurança é a da carga admissível.", "nota"),
              p("Armadura do fuste das estacas", "h2"),
              tabela(["Estaca", "Barras e estribos", "As (cm²)", "Taxa (%)", "Flexão", "Cisalhamento", "Situação"],
                     [[s.nome, d.texto, *((_n(d.adotada.as_cm2, 2), _n(d.resultado.taxa, 2)) if d.adotada else ("—", "—")), _n(d.resultado.uso_flexao, 2),
                       _n(d.resultado.uso_cisalhamento, 2), "Atende" if d.adotada else "Não atende"] for s, d in zip(e.estacas, dela)],
                     (9, 33, 11, 11, 10, 17, 13)),
              p(f"Verificações da estaca {e.estacas[k_arm].nome}, a mais solicitada na armadura", "h2"),
              tabela(["Verificação", "Calculado", "Limite", "Situação", "Referência"],
                     [[v.item, v.calculado, v.limite, "Atende" if v.ok else "Não atende", v.referencia] for v in a.verificacoes],
                     (26, 28, 22, 12, 17), True),
              KeepTogether([p(f"Diagramas de ELU da estaca {e.pior.nome}, a mais carregada (cotas em m)", "h2"), _diagramas(modelo, e, i, largura - 12)])]
        for j, s in enumerate(e.estacas):
            h += [p(f"Estaca {s.nome}: molas do solo e esforços", "h2"),
                  tabela(["Cota (m)", "Solo", f"CRV mín. ({fm})", f"CRV máx. ({fm})", f"CRH mín. ({fm})", f"CRH máx. ({fm})", f"Nd mín. ({f})",
                          f"Nd máx. ({f})", f"Vd ({f})", f"Md ({mom})", "Recalque (mm)"], linhas_do_fuste(modelo, e, j),
                         (8.5, 13, 8.5, 8.5, 8.5, 8.5, 8.5, 8.5, 8, 8, 12))]
    return h


def gerar_pdf(projeto, edificio, modelo, caminho, data: str | None = None) -> int:
    """Grava o relatório e devolve o número de folhas."""
    from reportlab.lib.pagesizes import A4
    from reportlab.platypus import SimpleDocTemplate
    est, data = mp._estilos(), data or datetime.date.today().strftime("%d/%m/%Y")
    e, d, s, i = (v * mp.MM for v in mp.MARGENS)
    pagina, total = mp._pagina(f"ESTRUTURAS | INTERAÇÃO SOLO-ESTRUTURA | {edificio.nome}", f"SOLO · {data}"), "?"
    for _passo in (1, 2):                                          # o 1º passo conta as folhas para o «X / Y» do rodapé
        doc = SimpleDocTemplate(str(caminho), pagesize=A4, leftMargin=e, rightMargin=d, topMargin=s, bottomMargin=i,
                                title=f"Interação solo-estrutura — {edificio.nome}")
        doc.total_paginas = total
        doc.build(_historia(projeto, edificio, modelo, est, A4[0] - e - d, data), onFirstPage=pagina, onLaterPages=pagina)
        total = doc.page
    return total


__all__ = ["criterios", "gerar_pdf", "linhas_do_fuste"]
