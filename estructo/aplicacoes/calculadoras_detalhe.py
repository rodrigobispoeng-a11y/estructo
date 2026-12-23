"""P.12d6b: o detalhe de armaduras das calculadoras isoladas que ainda não tinham desenho (pedido do Eng. Rodrigo,
07/12/2026: «para todas, adicione um botão para exportar o detalhe em dxf», «detalhe de armaduras e memorial de
cálculo»). Sem Qt.

Regra da frente: só apresentação. Cada calculadora entrega o resultado do motor dela e o detalhe sai pelos MESMOS
desenhos do modelo (lição 51 do HANDOFF: um elemento, um motor, um desenho):

- viga (seção): o «Corte» e a forma do estribo do detalhe das vigas (`viga_desenho._Viga.corte`/`forma_estribo`),
  com as barras do arranjo da calculadora (`vigas.calculadora`), porta-estribos 2 ø 10 na face sem As′ (o
  `ParametrosArmacao.phi_porta` das vigas do modelo) e a pele; sem elevação (a calculadora não tem vão). D-1191.
"""
from __future__ import annotations

import math

from estructo.aplicacoes import viga_desenho as vd
from estructo.desenho import documento as dd
from estructo.desenho.ferros import texto_bitola
from estructo.modelo.elementos import DesenhoPlanta
from estructo.vigas import armacao as am
from estructo.vigas import detalhamento as dt


class SemDetalhe(ValueError):
    """O resultado não tem o que detalhar; a mensagem vai para a tela."""


def _cm(v: float) -> str:
    return vd._cm(v)


# ------------------------------------------------------------------------------------------------ viga (seção)
class _SecaoViga(vd._Viga):
    """O `_Viga` do detalhe das vigas só com o que o corte e a forma do estribo leem: a seção, o cobrimento, o
    estribo e a armação (sem vão, sem apoios). A chamada do estribo leva o espaçamento no lugar da quantidade."""

    def __init__(self, arm: am.ArmacaoViga, bw_cm: float, h_cm: float, cobrimento_m: float, phi_t: float, s_cm: float):
        from types import SimpleNamespace
        from estructo.aplicacoes import pilar_detalhe as pd
        self.arm, self.res = arm, None
        self.par = SimpleNamespace(cobrimento=cobrimento_m, phi_estribo=phi_t)
        self.ent = SimpleNamespace(secao=lambda _s: (bw_cm / 100.0, h_cm / 100.0), desniveis=(), b=bw_cm / 100.0,
                                   h=h_cm / 100.0)
        self.d = pd._Det(vd.E, vd.S, pd.ESTILOS[pd.MODELO_LANCE])
        self.H = h_cm / vd.E
        self.s_cm = s_cm

    def chamada_estribo_linha(self, peca: am.EstriboViga) -> list[str]:
        # 4 ramos: 2 estribos iguais em cada posição («2 N3»), como o «2x69 N5» do escritório sem o total de posições
        qtd = [str(peca.por_posicao)] if peca.por_posicao > 1 else []
        return qtd + [f"N{self.arm.marca(peca)}", f"ø {texto_bitola(peca.phi)}", f"C/{_cm(self.s_cm)}",
                      f"C={peca.comprimento}"]


def _barras_no_corte(arr: dt.Arranjo, h: float, embaixo: bool, marca: int) -> list[am.BarraNoCorte]:
    """As barras do arranjo (prof a partir da face delas) com y a partir da face de baixo (cm)."""
    return [am.BarraNoCorte(marca, b.x, b.prof if embaixo else h - b.prof, arr.phi) for b in arr.barras]


def documento_viga(r, nome: str = "Seção") -> dd.DocumentoDesenho:
    """Documento «armadura_viga» da seção da calculadora de viga (`vigas.calculadora.ResultadoSecao`): o corte com as
    barras, o estribo e as chamadas, e a forma do estribo, nas medidas e camadas do detalhe das vigas (1:25 no
    documento de 1:50, como o «Corte A» da prancha de vigas)."""
    v = r.dados
    if r.arranjo is None:
        raise SemDetalhe("Sem Md não há armadura de flexão para detalhar.")
    bw, h, c = v.bw * 100.0, v.h * 100.0, v.cobrimento * 100.0
    positivo = v.md >= 0
    face_t, face_c = (am.INFERIOR, am.SUPERIOR) if positivo else (am.SUPERIOR, am.INFERIOR)
    est = r.estribos
    arm = am.ArmacaoViga(nome, [], [], [], [], [], "50A" if v.aco == "CA-50" else "60A",
                         "50A" if v.aco_estribo == "CA-50" else "60A")
    barras_t = am.BarraViga(face_t, r.arranjo.n, r.arranjo.phi, 0.0, 1.0, 0.0, 0.0, "tracionada",
                            papel=am.PRINCIPAL)
    arm.barras.append(barras_t)
    if r.arranjo_comp is not None and r.arranjo_comp.n:
        arr_c, papel = r.arranjo_comp, am.COMPRIMIDA
    else:                                 # porta-estribos do modelo (`ParametrosArmacao.phi_porta`, 2 barras)
        phi_p = am.ParametrosArmacao().phi_porta
        arr_c, papel = dt.arranjar(2, phi_p, bw, c, v.phi_estribo, v.brita), am.PORTA
    barras_c = am.BarraViga(face_c, arr_c.n, arr_c.phi, 0.0, 1.0, 0.0, 0.0, "comprimida", papel=papel)
    arm.barras.append(barras_c)
    if r.pele is not None:
        arm.barras.append(am.BarraViga(am.PELE, 2 * r.pele.n_face, r.pele.phi, 0.0, 1.0, 0.0, 0.0, "pele",
                                       papel=am.PELE))
    fechado = r.torcao is not None
    ramos = est.ramos
    externo = bw - 2 * c
    if ramos == 6:
        arm.estribos += [am.EstriboViga(1, 1, est.phi, 6, est.s, externo, h - 2 * c, am.gancho_estribo(est.phi),
                                        0.0, 1.0, papel="externo", fechado=fechado),
                         am.EstriboViga(1, 2, est.phi, 6, est.s, am.largura_estribo_interno(externo, 6, est.phi),
                                        h - 2 * c, am.gancho_estribo(est.phi), 0.0, 1.0, papel="interno")]
    else:
        por = max(1, ramos // 2)
        arm.estribos.append(am.EstriboViga(1, por, est.phi, ramos, est.s, am.largura_estribo(externo, ramos, est.phi),
                                           h - 2 * c, am.gancho_estribo(est.phi), 0.0, 1.0, fechado=fechado))
    arm.numerar()
    corte = am.CorteSecao("A-A", "Seção", 0.5, bw, h,
                          tuple(_barras_no_corte(r.arranjo, h, positivo, arm.marca(barras_t))
                                + _barras_no_corte(arr_c, h, not positivo, arm.marca(barras_c))),
                          arm.marca(arm.estribos[0]), None)
    s = _SecaoViga(arm, bw, h, v.cobrimento, v.phi_estribo, est.s)
    d = s.d
    x0, y_topo = 0.0, h / vd.S
    n0 = len(d.objetos)
    mesa = v.bf is not None and v.hf is not None and v.bf > v.bw + 1e-9
    x_cham = x0 + (bw + (v.bf * 100.0 - bw) / 2.0) / vd.S + vd.ROT_CORTE_DX if mesa else None
    _xr, yb, xe = s.corte(corte, "A", x0, y_topo, x_chamadas=x_cham)
    del d.objetos[n0]                     # o «Corte A»: o título do detalhe fica no lugar dele
    if mesa:
        _mesa(d, x0, y_topo, bw, h, v.bf * 100.0, v.hf * 100.0, positivo)
    # a forma do estribo embaixo do corte, FOLGA_CORTE abaixo dele, alinhada com o estribo da seção (V132 da 028)
    s.forma_estribo(arm.estribos[0], xe, yb)
    for o in d.objetos:                   # sem elevação não há faixa de estribos: a forma leva o C/s na chamada
        if o.ferro is not None:
            o.ferro.faixa_desenhada = False
    titulo_x = x0
    titulo = nome
    d.texto(vd.N_TITULO, titulo, (titulo_x, y_topo + 0.9), vd.T_TITULO)
    from estructo.aplicacoes import pilar_detalhe as pd
    secao = f"{_cm(v.bw * 100)}/{_cm(v.h * 100)}" + (f"  bf={_cm(v.bf * 100)} hf={_cm(v.hf * 100)}" if mesa else "")
    d.texto(vd.N_TEXTOS, secao, (titulo_x + pd.largura(titulo, vd.T_TITULO) + 0.8, y_topo + 0.9), vd.T_SECAO)
    doc = dd.DocumentoDesenho(tipo="armadura_viga", nome=nome, escala=vd.E,
                              niveis=[dd.NivelDesenho(n, t) for n, t in vd.NIVEIS], objetos=d.objetos)
    doc.aplicacao = {"tipo": "calculadora_viga", "formato": vd.FORMATO_TQS, "escala": vd.E, "escala_corte": vd.S,
                     "posicoes": [p.__dict__ for p in arm.posicoes()]}
    return doc


def _mesa(d, x0: float, y_topo: float, bw: float, h: float, bf: float, hf: float, positivo: bool) -> None:
    """Seção T: a mesa centrada na alma, em cima (Md > 0 comprime em cima; a calculadora só usa a mesa assim). O
    contorno e a hachura do retângulo da alma viram o T."""
    a, m = bw / vd.S, (bf - bw) / 2.0 / vd.S
    yb, ym = y_topo - h / vd.S, y_topo - hf / vd.S
    t = [(x0, yb), (x0 + a, yb), (x0 + a, ym), (x0 + a + m, ym), (x0 + a + m, y_topo), (x0 - m, y_topo),
         (x0 - m, ym), (x0, ym)]
    for o in d.objetos:
        if o.primitiva is not None and o.nivel == vd.N_TEXTOS and o.primitiva.tipo == "Polilinha" \
                and len(o.primitiva.pontos) == 4 and o.primitiva.fechada:
            o.primitiva.pontos = [d.pt(q) for q in t]
            break
    for o in d.objetos:
        if o.anotacao is not None and o.nivel == vd.N_HACHURA_SECAO:
            o.anotacao.pontos = [d.pt(q) for q in t]
            break


# ------------------------------------------------------------------------------------------------ pilar
NIVEL_BASE, NIVEL_TOPO = "Base", "Topo"


def lance_do_pilar(d, r):
    """O `LanceArmacao` do lance da calculadora de pilar (`pilares.calculadora`): seção sem rotação, da Base (0) ao
    Topo (comprimento), com o arranjo e o estribo do motor; L e U pelos retângulos da torção, como o
    `armacao_modelo._lance_poligonal` faz com o pilar lançado (giro 0)."""
    from estructo.pilares.armacao import LanceArmacao
    from estructo.pilares.armacao_modelo import aco_do_estribo, barras_tracionadas
    arr, t = r.escolha.arranjo, r.transversal
    if t is None or t.phi_t is None:
        raise SemDetalhe("O cálculo não adotou estribo: não há o que detalhar.")
    comum = dict(tracionadas=barras_tracionadas(r), aco_estribo=aco_do_estribo(t.phi_t))
    if d.forma == "retangular":
        return LanceArmacao(NIVEL_TOPO, 0.0, d.comprimento, d.b, d.h, arr.n_barras, arr.bitola_mm, t.phi_t,
                            t.s / 1000.0, arranjo=(arr.nx, arr.ny),
                            bitola_canto_mm=getattr(arr, "bitola_canto_mm", None), **comum)
    if d.forma == "circular":
        return LanceArmacao(NIVEL_TOPO, 0.0, d.comprimento, d.b, d.b, arr.n_barras, arr.bitola_mm, t.phi_t,
                            t.s / 1000.0, forma="circular", **comum)
    if d.forma not in ("L", "U"):
        raise SemDetalhe(f"O detalhe do pilar de seção {d.forma} ainda não existe no desenho de pilares.")
    from estructo.pilares.secao_avulsa import DadosSecaoAvulsa, contorno_poligonal
    from estructo.pilares.transversal_poligonal import _caixas
    if getattr(arr, "bitola_canto_mm", None) is not None:
        raise SemDetalhe(f"O desenho do pilar em {d.forma} não tem bitola de canto diferente.")
    contorno = contorno_poligonal(DadosSecaoAvulsa(forma=d.forma, b=d.b, h=d.h, esp_x=d.esp_x, esp_y=d.esp_y,
                                                   esp_x2=d.esp_x2, h2=d.h2))[0][0]
    x0, y0 = min(x for x, _ in contorno), min(y for _, y in contorno)
    barras = [(br.x - x0, br.y - y0) for br in arr.barras(r.escolha.secao, cobrimento=d.cobrimento,
                                                         estribo_mm=t.phi_t)]
    cx = _caixas(d.forma, d.b, d.h, d.esp_x, d.esp_y, d.esp_x2, d.h2)
    gx, gy = min(min(c[0], c[2]) for c in cx), min(min(c[1], c[3]) for c in cx)
    largura = max(max(c[0], c[2]) for c in cx) - gx
    altura = max(max(c[1], c[3]) for c in cx) - gy
    caixas = tuple((min(c[0], c[2]) - gx, min(c[1], c[3]) - gy, max(c[0], c[2]) - gx, max(c[1], c[3]) - gy)
                   for c in cx)
    return LanceArmacao(NIVEL_TOPO, 0.0, d.comprimento, largura, altura, arr.n_barras, arr.bitola_mm, t.phi_t,
                        t.s / 1000.0, forma=d.forma, caixas=caixas,
                        barras_xy=tuple((x - gx, y - gy) for x, y in barras), **comum)


def documento_pilar(d, r, nome: str = "P1") -> dd.DocumentoDesenho:
    """Documento «armadura_pilar» do pilar isolado: o MESMO detalhe dos pilares do modelo (`pilar_desenho`), com um
    lance da Base ao Topo. Hipótese (D-1191): pilar isolado sem fundação nem lance acima, então sem arranque e sem
    espera; as barras terminam no topo menos o cobrimento (`fim_no_topo`, D-309) e começam na base."""
    from estructo.aplicacoes import pilar_desenho as pdes
    from estructo.pilares.armacao import armar_pilar
    lance = lance_do_pilar(d, r)
    arm = armar_pilar([lance], fck=d.fck, cobrimento=d.cobrimento, prolongamento_topo=0.0, fim_no_topo=True)
    arranjos = [lance.arranjo] if lance.arranjo is not None else None
    return pdes.documento(nome, [lance], arm, nivel_base=NIVEL_BASE, cobrimento=d.cobrimento, arranjos=arranjos)


# ------------------------------------------------------------------------------------------------ seção com barras
ESCALA_SECAO = 25


def _offset(poligono, d_m: float) -> list[list[tuple[float, float]]]:
    """O polígono (m) deslocado de `d_m` para dentro (negativo) ou para fora, com os cantos vivos (pyclipper)."""
    import pyclipper
    k = 1e5
    pc = pyclipper.PyclipperOffset()
    pc.AddPath([(round(x * k), round(y * k)) for x, y in poligono], pyclipper.JT_MITER, pyclipper.ET_CLOSEDPOLYGON)
    return [[(x / k, y / k) for x, y in p] for p in pc.Execute(d_m * k)]


def _pecas_sem_furo(contornos, furos) -> list:
    """A hachura não tem furo: a seção vazada é cortada por uma fresta de 0,01 mm no meio do furo em peças simples."""
    if not furos:
        return list(contornos)
    import pyclipper
    k = 1e5
    pc = pyclipper.Pyclipper()
    for c in contornos:
        pc.AddPath([(round(x * k), round(y * k)) for x, y in c], pyclipper.PT_SUBJECT, True)
    for f in furos:
        pc.AddPath([(round(x * k), round(y * k)) for x, y in f], pyclipper.PT_CLIP, True)
        xm = sum(x for x, _ in f) / len(f)
        ys = [y for c in contornos for _, y in c]
        e = 1e-5
        fresta = [(xm - e, min(ys) - 1), (xm + e, min(ys) - 1), (xm + e, max(ys) + 1), (xm - e, max(ys) + 1)]
        pc.AddPath([(round(x * k), round(y * k)) for x, y in fresta], pyclipper.PT_CLIP, True)
    return [[(x / k, y / k) for x, y in p] for p in pc.Execute(pyclipper.CT_DIFFERENCE)]


def _chamada_barras(barras) -> list[str]:
    """«4 ø 16 + 4 ø 12.5», as bitolas maiores primeiro."""
    palavras: list[str] = []
    for f in sorted({round(b[2], 1) for b in barras}, reverse=True):
        n = sum(1 for b in barras if abs(b[2] - f) < 0.05)
        palavras += (["+"] if palavras else []) + [str(n), f"ø {texto_bitola(f)}"]
    return palavras


def _desenhar_secao(contornos, furos, barras, cobrimento: float, phi_t: float | None, titulo: str, subtitulo: str,
                    notas: list[str], *, tipo: str, nome: str, cordoalhas=(), aplicacao: dict | None = None,
                    extra=None, chamada: list[list[str]] | None = None,
                    estribo=None) -> dd.DocumentoDesenho:
    """A seção transversal em 1:25 (modelo da seção dos pilares e do corte das vigas): contorno com a hachura do
    concreto, o estribo (o contorno a c + φt/2 para dentro, indicativo), as barras em círculos cheios na posição
    dada, as cordoalhas em círculo vazado, as cotas da caixa envolvente, a chamada das barras embaixo e o título
    (4 mm) em cima. `barras` e `cordoalhas`: [(x, y, φ mm)] em m no sistema da seção."""
    from estructo.aplicacoes import pilar_detalhe as pd
    d = pd._Det(ESCALA_SECAO, ESCALA_SECAO, pd.ESTILOS[pd.MODELO_LANCE])

    def P(q):                                   # m da seção → cm de papel
        return (d.sec(q[0]), d.sec(q[1]))

    pts = [q for c in contornos for q in c]
    xmin, xmax = min(x for x, _ in pts), max(x for x, _ in pts)
    ymin, ymax = min(y for _, y in pts), max(y for _, y in pts)
    for c in list(contornos) + list(furos):
        d.poli(vd.N_TEXTOS, [P(q) for q in c], fechada=True)
    for c in _pecas_sem_furo(contornos, furos):
        d._add(vd.N_HACHURA_SECAO, anotacao=DesenhoPlanta(tipo="Hachura", pontos=[d.pt(P(q)) for q in c],
                                                          padrao_hachura="Sólida"))
    if phi_t:
        recuo = cobrimento + phi_t / 2000.0
        for c in ([estribo] if estribo is not None else contornos):     # `estribo`: só a alma (seção T)
            for p in _offset(c, -recuo):
                d.poli(vd.N_NA_SECAO, [P(q) for q in p], fechada=True)
        for f in furos:
            for p in _offset(f, recuo):
                d.poli(vd.N_NA_SECAO, [P(q) for q in p], fechada=True)
    import math
    for x, y, phi in barras:
        r = max(d.sec(phi / 2000.0), vd.R_PONTO)
        c = P((x, y))
        d.circulo(vd.N_PONTOS, c, r)
        d._add(vd.N_PONTOS, anotacao=DesenhoPlanta(
            tipo="Hachura", pontos=[d.pt((c[0] + r * math.cos(t), c[1] + r * math.sin(t)))
                                    for t in (math.radians(a) for a in range(0, 360, 30))], padrao_hachura="Sólida"))
    for x, y, phi in cordoalhas:                 # a ativa: círculo vazado, como no corte das ancoragens do VigaCalc
        d.circulo(vd.N_PONTOS, P((x, y)), max(d.sec(phi / 2000.0), vd.R_PONTO))
    # cotas da caixa: largura em cima e altura à esquerda (seção dos pilares)
    a, b = P((xmin, ymax)), P((xmax, ymax))
    d.cota(a, b, (0.0, 1.0), _cm((xmax - xmin) * 100.0), nivel=ec_nivel())
    a, b = P((xmin, ymin)), P((xmin, ymax))
    d.cota(a, b, (-1.0, 0.0), _cm((ymax - ymin) * 100.0), nivel=ec_nivel())
    # o que a calculadora acrescenta (elevação do chumbamento) devolve o y mais baixo dela (cm de papel)
    y_extra = extra(d, P, (xmin, ymin, xmax, ymax)) if extra is not None else math.inf
    # chamadas embaixo, uma linha por item, afastadas 0,45 cm do que está acima (textos longe das linhas)
    y = min(d.sec(ymin), y_extra) - 0.45
    if chamada is None:
        chamada = [_chamada_barras(barras)] if barras else []
    linhas = list(chamada) + [n.split(" ") for n in notas]
    for ln in linhas:
        y -= 0.3
        d.palavras(vd.N_TEXTOS_ARMACAO, ln, (d.sec(xmin), y), vd.T_ROT_CORTE)
    # título 4 mm e o subtítulo (dimensões) 1,2 acima da cota de cima
    yt = d.sec(ymax) + 1.1
    d.texto(vd.N_TITULO, titulo, (d.sec(xmin), yt), vd.T_TITULO)
    if subtitulo:
        d.texto(vd.N_TEXTOS, subtitulo, (d.sec(xmin) + pd.largura(titulo, vd.T_TITULO) + 0.8, yt), vd.T_SECAO)
    d.texto(vd.N_TEXTOS, f"1:{ESCALA_SECAO}", (d.sec(xmin), y - 0.6), vd.T_SECAO)
    doc = dd.DocumentoDesenho(tipo=tipo, nome=nome, escala=ESCALA_SECAO,
                              niveis=[dd.NivelDesenho(n, t) for n, t in vd.NIVEIS], objetos=d.objetos)
    doc.aplicacao = {"tipo": tipo, "formato": vd.FORMATO_TQS, "escala": ESCALA_SECAO, **(aplicacao or {})}
    return doc


def ec_nivel() -> int:
    from estructo.desenho import estilos_cota as ec
    return ec.NIVEL_COTAS


def documento_secao_obliqua(secao, d, nome: str = "Seção") -> dd.DocumentoDesenho:
    """Detalhe da calculadora de seção oblíqua: a seção avulsa (`pilares.secao_avulsa.montar_secao`) com as barras
    dadas. A calculadora verifica a seção (não dimensiona o estribo): o estribo sai indicativo, com a bitola dada e
    sem espaçamento (D-1191)."""
    contornos = [[(float(x), float(y)) for x, y in c] for c in secao.contornos]
    furos = [[(float(x), float(y)) for x, y in c] for c in secao.furos]
    barras = [(b.x, b.y, b.bitola_mm) for b in secao.barras]
    if not barras:
        raise SemDetalhe("A seção não tem barras para detalhar.")
    xs = [q[0] for c in contornos for q in c]
    ys = [q[1] for c in contornos for q in c]
    sub = (f"ø {_cm((max(xs) - min(xs)) * 100)}" if d.forma == "circular"
           else f"{_cm((max(xs) - min(xs)) * 100)}/{_cm((max(ys) - min(ys)) * 100)}")
    notas = [f"Estribo ø {texto_bitola(d.estribo_mm)}"]
    return _desenhar_secao(contornos, furos, barras, d.cobrimento, d.estribo_mm, nome, sub, notas,
                           tipo="armadura_pilar", nome=nome)


# ------------------------------------------------------------------------------------------------ escada lisa
def escada_do_calculo(dados):
    """O lance da calculadora como `modelo.Escada` lisa, sem apoios no corte, com a inclinação do cálculo
    (tg α = espelho/piso). O vão em projeção é dividido em k = round(vão/piso) pisos iguais (o desenho das escadas só
    arma o lance de pisos iguais, P.6g4): piso′ = vão/k e espelho′ = espelho·piso′/piso; k + 1 espelhos, topo na cota 0
    e pé (k + 1)·espelho′ abaixo, como no lance lançado de pé e topo apoiados em laje."""
    from estructo.modelo.elementos import Escada
    k = max(1, round(dados.vao / dados.piso))
    piso = dados.vao / k
    espelho = dados.espelho * piso / dados.piso
    return Escada(nome=dados.nome, pontos=[(0.0, 0.0), (dados.vao, 0.0)], largura=dados.largura,
                  espessura=dados.h, espelho=espelho, piso=piso, desnivel_inicio=(k + 1) * espelho,
                  desnivel_fim=0.0)


def documento_escada(r) -> dd.DocumentoDesenho:
    """Detalhe da calculadora de escada lisa: o MESMO detalhe das escadas do modelo (`escada_desenho`), com o arranjo
    do cálculo pela regra do escritório (`escada_lisa_dimensionamento.parametros_da_rotina`, P.12c-escada4) e a
    armação de partida do lance sem apoios no corte (o caminho do lance do modelo sem viga nas pontas)."""
    from estructo.aplicacoes import escada_desenho as ed
    from estructo.aplicacoes import escada_lisa as el
    from estructo.aplicacoes import escada_lisa_dimensionamento as edim
    d = r.dados
    if d.patamar > 0:
        raise SemDetalhe("A escada com patamar ainda não tem detalhe (o desenho das escadas detalha o lance, P.6g4).")
    escada = escada_do_calculo(d)
    par = edim.parametros_da_rotina(r)
    try:
        arm = el.armar(escada, d.cobrimento, par, (), d.fck)
    except el.ForaDoArranjo as erro:
        raise SemDetalhe(str(erro)) from erro
    return ed.documento(escada, arm, ed.ESCALA)


# ------------------------------------------------------------------------------------------------ chumbamento
def documento_chumbamento(r) -> dd.DocumentoDesenho:
    """Detalhe da calculadora de chumbamento (FR.8, `concreto.chumbamento`): a seção da viga com as barras chumbadas
    nas posições do cálculo e, ao lado, a elevação da ligação: o elemento existente com o furo de embutimento hef e a
    barra seguindo ℓb dentro da viga nova (9.4.2.4, o ℓb básico inteiro, CONSERVADOR: D-1191)."""
    import math
    d = r.dados
    contorno = [(0.0, 0.0), (d.bw, 0.0), (d.bw, d.h), (0.0, d.h)]
    barras = [(x, y, d.phi) for x, y in r.posicoes]
    lb_cm = math.ceil(r.lb * 100.0 - 1e-9)
    hef_cm = d.hef * 100.0
    comp = math.ceil(hef_cm + lb_cm - 1e-9)
    notas = [f"Chumbar com resina, furo ø {texto_bitola(d.furo)} mm, hef = {_cm(hef_cm)} cm",
             f"Barras C={comp} (hef + lb = {_cm(hef_cm)} + {lb_cm})",
             f"Estribo ø {texto_bitola(d.phi_estribo)}"]

    def elevacao(det, P, caixa):
        from estructo.aplicacoes import pilar_detalhe as pd
        xmin, ymin, xmax, ymax = caixa
        x_face = xmax + 0.80 + d.hef + 0.10                   # m: face do elemento existente, à direita da seção
        x_ext0 = x_face - d.hef - 0.10
        y0, y1 = ymin - 0.15, ymax + 0.15
        pts_ext = [(x_ext0, y0), (x_face, y0), (x_face, y1), (x_ext0, y1)]
        det.poli(vd.N_TEXTOS, [P(q) for q in pts_ext], fechada=True)
        det._add(vd.N_HACHURA_SECAO, anotacao=DesenhoPlanta(tipo="Hachura", pontos=[det.pt(P(q)) for q in pts_ext],
                                                            padrao_hachura="Sólida"))
        x_fim = x_face + r.lb + 0.15                          # a viga nova passa do fim da barra
        for y_ in (ymin, ymax):
            det.poli(vd.N_TEXTOS, [P((x_face, y_)), P((x_fim, y_))])
        ym = (ymin + ymax) / 2.0
        a, b = P((x_face - d.hef, ym)), P((x_face + r.lb, ym))
        with det.no_conjunto("N1"):
            det.poli(vd.N_ELEVACAO, [a, b])
        rf = d.furo / 2000.0                                  # o furo (φ do furo) no embutimento, tracejado
        det.poli(vd.N_COTA_PONTA, [P((x_face, ym - rf)), P((x_face - d.hef, ym - rf)), P((x_face - d.hef, ym + rf)),
                                   P((x_face, ym + rf))])
        # cotas do embutimento e do ℓb acima da viga, longe da barra e da chamada
        at, ft, bt = P((x_face - d.hef, y1)), P((x_face, y1)), P((x_face + r.lb, ymax))
        from estructo.desenho import estilos_cota as ec
        af = ec.DETALHE.afastamento_linha_mm * 0.1           # o afastamento do estilo, cm de papel
        det.cota(at, ft, (0.0, 1.0), _cm(hef_cm), nivel=ec_nivel())
        det.cota((ft[0], bt[1]), bt, (0.0, 1.0), str(lb_cm), nivel=ec_nivel(), afastamento=(ft[1] - bt[1]) + af)
        chamada = [str(r.n), "N1", f"ø {texto_bitola(d.phi)}", f"C={comp}"]
        larg = pd.comprimento_linha(chamada, vd.T_ROT_CORTE)
        xc = (P((x_face, ym))[0] + b[0]) / 2
        det.palavras(vd.N_TEXTOS_ARMACAO, chamada, (xc - larg / 2, a[1] + 0.2), vd.T_ROT_CORTE)
        det.texto(vd.N_TEXTOS_ARMACAO, "existente", (P((x_ext0, 0))[0], det.sec(y0) - 0.35), vd.T_ROT_CORTE)
        det.texto(vd.N_TEXTOS, "Elevação", (P((x_ext0, 0))[0], det.sec(y0) - 0.85), vd.T_SECAO)
        return det.sec(y0) - 0.85

    return _desenhar_secao([contorno], [], barras, d.cobrimento, d.phi_estribo, d.nome,
                           f"{_cm(d.bw * 100)}/{_cm(d.h * 100)}", notas, tipo="armadura_viga", nome=d.nome,
                           extra=elevacao)


# ------------------------------------------------------------------------------------------------ consolo
def documento_consolo(r) -> dd.DocumentoDesenho:
    """Detalhe da calculadora de consolo (P.12e1, `concreto.consolo`): a seção na face do pilar e, ao lado, a elevação com
    o tirante (N1, dobrado para baixo no pilar e soldado à barra da ponta), a costura (N2, laços horizontais em U) e os
    estribos verticais (N3)."""
    import math
    from estructo.aplicacoes import pilar_detalhe as pd
    d = r.dados
    c, y_tir = d.cobrimento, r.d
    folga = c + r.phi / 2000.0
    vao = (d.b - 2 * folga) / max(r.n - 1, 1)
    barras = [(folga + k * vao, y_tir, r.phi) for k in range(r.n)]
    barras += [(x, y, r.phi_cost) for y in r.y_costura for x in (c, d.b - c)]
    reto = 100 * (d.pilar - c + d.comprimento - c)
    dobra = math.ceil(max(1.2 * r.phi, 100 * (r.lb_nec - r.lb_disp)) - 1e-9)
    comp1 = math.ceil(reto + dobra - 1e-9)
    pernas = [100 * (d.pilar - c + r.fim_costura(y)) for y in r.y_costura]
    comp2 = [math.ceil(2 * p + 100 * (d.b - 2 * c) - 1e-9) for p in pernas]
    c2 = f"C={comp2[0]}" if len(set(comp2)) == 1 else "C=VAR"
    c3 = "C=VAR" if d.h_misula > 0 else f"C={math.ceil(200 * (d.b - 2 * c + d.h - 2 * c) + 10 - 1e-9)}"
    marcas = ([f"{r.n}", "N1", f"ø {texto_bitola(r.phi)}", f"C={comp1}"],
              [f"{r.camadas_cost}", "N2", f"ø {texto_bitola(r.phi_cost)}", f"C/{_cm(math.floor(100 * r.s_cost))}", c2],
              [f"{r.n_transv}", "N3", f"ø {texto_bitola(r.phi_transv)}", f"C/{_cm(math.floor(100 * r.s_transv))}", c3])
    notas = ["N1: soldar à barra transversal de mesmo ø na ponta",
             f"Cobrimento do tirante {_cm(100 * c)} cm"]
    if d.almofada is not None:
        p = d.almofada
        notas.append(f"Almofada de elastômero {_cm(100 * p.a)}x{_cm(100 * p.b)}x{_cm(100 * p.h)} cm, Shore {p.dureza}")

    def elevacao(det, P, caixa):
        _x0, ymin, xmax, _y1 = caixa
        face = xmax + 0.70 + d.pilar                          # m: a face do pilar, à direita da seção
        x0, x1 = face - d.pilar, face + d.comprimento
        y0, y1 = ymin - 0.20, d.h + 0.25
        contorno = [(x0, y0), (face, y0), (face, 0.0), (x1, d.h_misula), (x1, d.h), (face, d.h), (face, y1), (x0, y1)]
        det.poli(vd.N_TEXTOS, [P(q) for q in contorno], fechada=True)
        if d.almofada is not None:
            meia = d.almofada.a / 2
            det.poli(vd.N_TEXTOS, [P((face + d.a + s * meia, d.h + z)) for s, z in (
                (-1, 0.0), (1, 0.0), (1, d.almofada.h), (-1, d.almofada.h))], fechada=True)
        with det.no_conjunto("N1"):
            det.poli(vd.N_ELEVACAO, [P((x0 + c, y_tir - dobra / 100)), P((x0 + c, y_tir)), P((x1 - c, y_tir))])
        with det.no_conjunto("N2"):
            for y in r.y_costura:
                det.poli(vd.N_ELEVACAO, [P((x0 + c, y)), P((face + r.fim_costura(y), y))])
        with det.no_conjunto("N3"):
            for x in r.x_estribos:
                pe = d.h_misula * x / d.comprimento + c
                det.poli(vd.N_ELEVACAO, [P((face + x, pe)), P((face + x, d.h - c))])
        det.cota(P((x0, y1)), P((face, y1)), (0.0, 1.0), _cm(100 * d.pilar), nivel=ec_nivel())
        det.cota(P((face, 0.0)), P((x1, 0.0)), (0.0, -1.0), _cm(100 * d.comprimento), nivel=ec_nivel(),
                 afastamento=0.8)
        # as marcas: N1 e N2 à esquerda do pilar, na altura da barra; N3 embaixo do primeiro estribo
        for marca, y in (("N1", y_tir), ("N2", r.y_costura[len(r.y_costura) // 2])):
            larg = pd.comprimento_linha([marca], vd.T_ROT_CORTE)
            det.palavras(vd.N_TEXTOS_ARMACAO, [marca], (det.sec(x0) - 0.15 - larg, det.sec(y) - vd.T_ROT_CORTE / 2),
                         vd.T_ROT_CORTE)
        x = r.x_estribos[0]
        det.palavras(vd.N_TEXTOS_ARMACAO, ["N3"], (det.sec(face + x) - 0.1, det.sec(min(d.h_misula * x / d.comprimento, 0.0))
                                                   - 0.2 - vd.T_ROT_CORTE), vd.T_ROT_CORTE)
        det.cota(P((x1, d.h_misula)), P((x1, d.h)), (1.0, 0.0), _cm(100 * d.h_ponta), nivel=ec_nivel())
        det.texto(vd.N_TEXTOS, "Elevação", (det.sec(x0), det.sec(y0) - 0.95), vd.T_SECAO)
        return det.sec(y0) - 0.95

    return _desenhar_secao([[(0.0, 0.0), (d.b, 0.0), (d.b, d.h), (0.0, d.h)]], [], barras,
                           c - r.phi_transv / 1000.0, r.phi_transv, d.nome, f"{_cm(d.b * 100)}/{_cm(d.h * 100)}", notas,
                           tipo="armadura_viga", nome=d.nome, extra=elevacao, chamada=list(marcas))


# ------------------------------------------------------------------------------------------------ protendida
PHI_INF_PROT = (12.5, 16.0, 20.0)            # mm, bitolas tentadas na passiva de baixo (D-1191)
PHI_ESTRIBO_PROT = (5.0, 6.3, 8.0, 10.0)     # mm, a menor com s ≥ 7 cm
PHI_LAJE_PROT = 10.0                         # mm, passiva da faixa de laje (D-1191)


def _estribo_prot(asw: float, d_cm: float) -> tuple[float, int]:
    """(φ, s em cm) do estribo de 2 ramos para Asw/s (cm²/m): s = 2·Aφ/(Asw/s), arredondado para baixo, limitado a
    0,6·d ≤ 30 cm (18.3.3.2, o limite de VSd ≤ 0,67·VRd2; o maior espaçamento), D-1191."""
    from estructo.vigas import parametros as pm
    s_max = min(30.0, 0.6 * d_cm)
    for phi in PHI_ESTRIBO_PROT:
        s = 2.0 * pm.area_barra(phi) / asw * 100.0 if asw > 0 else s_max
        s = math.floor(min(s, s_max))
        if s >= 7 or phi == PHI_ESTRIBO_PROT[-1]:
            return phi, int(s)
    raise AssertionError


def documento_protendida(r, nome: str = "Seção") -> dd.DocumentoDesenho:
    """Detalhe da calculadora protendida (W.10): a seção com as cordoalhas na ordenada do cabo médio e a passiva que
    o cálculo pede. Hipóteses da escolha das barras (D-1191, a calculadora dá só as áreas):

    - viga: embaixo As = máx(As,ELU,inf; As,mín; As,ato,inf) em ø 12.5 (16 e 20 se não couber), arranjo das vigas
      (`detalhamento.arranjar`); em cima As = máx(As,ELU,sup; As,ato,sup), no mínimo os porta-estribos 2 ø 10 do
      modelo; pele (17.3.5.2.3) em ø 8 com h > 60 cm; estribo de 2 ramos pelo Asw/s (ø 5 a 10, s ≥ 7 cm);
    - laje (faixa de 1 m): ø 10 nas duas faces, c/ s pelas mesmas áreas (s ≤ 20 cm e ≤ 2h), sem estribo;
    - a barra fica com o eixo a d′ da face (o d′ do cálculo): c = d′ − φt − φ/2.
    O número de cordoalhas por metro da laje sai arredondado no desenho; a nota dá o valor do cálculo."""
    from estructo.protensao import calculadora as calc
    from estructo.vigas import parametros as pm
    dd_ = r.dados
    laje = dd_.elemento == calc.LAJE
    bw = calc.FAIXA_LAJE if laje else dd_.bw
    h = dd_.h
    t = (not laje) and bool(dd_.bf) and bool(dd_.hf) and dd_.bf > dd_.bw
    if t:
        a = (dd_.bf - bw) / 2.0
        contorno = [(0.0, 0.0), (bw, 0.0), (bw, h - dd_.hf), (bw + a, h - dd_.hf), (bw + a, h), (-a, h),
                    (-a, h - dd_.hf), (0.0, h - dd_.hf)]
    else:
        contorno = [(0.0, 0.0), (bw, 0.0), (bw, h), (0.0, h)]
    dl_cm = dd_.dl * 100.0
    as_inf = max(r.as_elu_inf, r.as_min, r.as_ato_inf)
    as_sup = max(r.as_elu_sup, r.as_ato_sup)
    barras: list[tuple[float, float, float]] = []
    chamada: list[list[str]] = []
    notas: list[str] = []
    phi_p = float(dd_.cordoalha.replace(",", "."))
    n_p = max(1, int(round(dd_.n)))
    cordoalhas: list[tuple[float, float, float]] = []
    if laje:                    # engraxadas, uma a uma, igualmente espaçadas na faixa
        passo = bw / n_p
        cordoalhas = [((i + 0.5) * passo, dd_.y_cabo, phi_p) for i in range(n_p)]
    else:                       # o feixe no meio da alma, centroide no y do cabo (cordoalhas encostadas)
        cols = max(1, math.ceil(math.sqrt(n_p)))
        filas = math.ceil(n_p / cols)
        e = phi_p / 1000.0
        for j in range(filas):
            k = min(cols, n_p - j * cols)
            y = dd_.y_cabo + ((filas - 1) / 2.0 - j) * e
            cordoalhas += [(bw / 2.0 + (i - (k - 1) / 2.0) * e, y, phi_p) for i in range(k)]
        # a passiva de baixo deixa o feixe livre (a abertura do vibrador das vigas, D-540), 2 cm de folga
        abertura = cols * phi_p / 10.0 + 2.0
    if laje:
        phi_t = None
        phi = PHI_LAJE_PROT
        s_max = min(20.0, 2.0 * h * 100.0)
        c = dl_cm - phi / 20.0
        for face, area in (("inf", max(as_inf, 1e-9)), ("sup", as_sup)):
            if face == "sup" and area <= 1e-6:
                continue
            s = min(s_max, math.floor(pm.area_barra(phi) / area * 100.0)) if area > 1e-6 else s_max
            s = max(5.0, s)
            n = int(math.floor(bw * 100.0 / s + 1e-9))
            x0 = (bw - (n - 1) * s / 100.0) / 2.0
            y = dl_cm / 100.0 if face == "inf" else h - dl_cm / 100.0
            barras += [(x0 + i * s / 100.0, y, phi) for i in range(n)]
            chamada.append([("Inferior" if face == "inf" else "Superior"), f"ø {texto_bitola(phi)}", f"c/{s:g}"])
    else:
        phi_t, s_t = _estribo_prot(r.cortante.asw, (h - dd_.dl) * 100.0)
        arr = None
        for phi in PHI_INF_PROT:
            c = max(1.5, dl_cm - phi_t / 10.0 - phi / 20.0)
            try:
                arr = dt.arranjar(dt.barras_para_area(as_inf, phi), phi, bw * 100.0, c, phi_t, 19.0, abertura)
            except dt.ErroDetalhamento:
                continue
            if len(arr.por_camada) <= 2:
                break
        if arr is None:
            raise SemDetalhe("A passiva de baixo não cabe na largura da seção.")
        barras += [(b.x / 100.0, b.prof / 100.0, b.phi) for b in arr.barras]
        chamada.append(["Inferior", str(arr.n), f"ø {texto_bitola(arr.phi)}"])
        phi_s = 10.0 if as_sup <= 2 * pm.area_barra(10.0) + 1e-9 else 12.5
        c_s = max(1.5, dl_cm - phi_t / 10.0 - phi_s / 20.0)
        arr_s = dt.arranjar(dt.barras_para_area(as_sup, phi_s), phi_s, bw * 100.0, c_s, phi_t, 19.0)
        barras += [(b.x / 100.0, h - b.prof / 100.0, b.phi) for b in arr_s.barras]
        chamada.append(["Superior", str(arr_s.n), f"ø {texto_bitola(phi_s)}"])
        pele = dt.armadura_pele(bw * 100.0, h * 100.0)
        if pele:
            k = max(2, math.ceil(pele / pm.area_barra(8.0) - 1e-9))
            yb, yt = dl_cm / 100.0, h - dl_cm / 100.0
            xs = (c / 100.0 + phi_t / 1000.0 + 0.004, bw - c / 100.0 - phi_t / 1000.0 - 0.004)
            barras += [(x, yb + (yt - yb) * (i + 1) / (k + 1), 8.0) for x in xs for i in range(k)]
            chamada.append(["Pele", f"2x{k}", "ø 8"])
        notas.append(f"Estribo ø {texto_bitola(phi_t)} c/{s_t}")
    qtd = (f"{_cm(dd_.n)} cordoalhas/m" if laje else f"{n_p} cordoalhas")
    notas.insert(0, f"Ativa: {qtd} CP190 RB ø {dd_.cordoalha} (cabo a {_cm(dd_.y_cabo * 100)} cm do fundo)")
    sub = (f"faixa 100/{_cm(h * 100)}" if laje else f"{_cm(bw * 100)}/{_cm(h * 100)}"
           + (f"  bf={_cm(dd_.bf * 100)} hf={_cm(dd_.hf * 100)}" if t else ""))
    return _desenhar_secao([contorno], [], barras, c / 100.0, phi_t, nome, sub, notas,
                           tipo="armadura_laje" if laje else "armadura_viga", nome=nome, cordoalhas=cordoalhas, chamada=chamada,
                           aplicacao={"tipo": "calculadora_protendida", "elemento": dd_.elemento},
                           estribo=[(0.0, 0.0), (bw, 0.0), (bw, h), (0.0, h)] if t else None)
