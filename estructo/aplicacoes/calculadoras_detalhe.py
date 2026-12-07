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
