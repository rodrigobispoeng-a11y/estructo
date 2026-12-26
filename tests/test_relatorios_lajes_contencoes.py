"""R.4 (29/11/2026): relatórios de lajes, muros de arrimo e cortinas na janela única de Relatórios.

Pedido do Eng. Rodrigo (28/11/2026, 11h29 a 11h39 Cuiabá): relatório por grupo com o aproveitamento e as taxas, aceite
do engenheiro por grupo, clique para descer ao detalhe, tudo em tf na tela. As páginas só LEEM os processamentos; os
oráculos abaixo são contas à mão com os números montados no próprio teste:

- laje: As,ef de ø6,3 c/15 = π·0,63²/4/0,15 = 2,0782 cm²/m; As,nec = máx(1,87; 1,50) = 1,87 → η = 1,87/2,0782 = 0,8998
  (NBR 6118:2023, 17.3.5.2.1 e 19.3.3.2); ø5 c/20: 0,9817 cm²/m < As,nec = 1,01 → não atende;
- muro (MuroCalc): FS tombamento 1,6577 com mínimo 2,0 → η = 2,0/1,6577 = 1,2065; e/B 0,2766 com máximo 1/6 →
  η = 0,2766·6 = 1,6596; σmáx 127 kPa com σadm 200 kPa → η = 0,635; flexão As,nec 6,27 ≤ As,ef 6,28 → 0,9984;
- cortina: «Md = 336,0 ≤? MRd = 338,7» → 336,0/338,7 = 0,9920; «As = 40,21 ≥? As,mín = 11,31» → 11,31/40,21 = 0,2813;
  deslocamento 140,4 mm com reprovação em 90 mm → 1,56;
- unidades: 9,80665 kN = 1 tf (`unidades.KN_POR_TF`).
"""
from __future__ import annotations

import math
from types import SimpleNamespace as NS

import pytest

from estructo import execucao_global as eg
from estructo import relatorios_resultados as rr
from estructo import resultados_grupos as rgp
from estructo import resumos_lajes_contencoes as rlc
from estructo.lajes import dimensionamento as dm
from estructo.memoria import limpar
from estructo.modelo import Edificio, Pavimento

TF = 9.80665


def _camada(papel, direcao, face, lado, md, as_calc, as_min, bitola, s):
    return dm.Camada(papel, direcao, face, lado, md=md, d=0.072, as_calc=as_calc, as_min=as_min, bitola=bitola,
                     espacamento=s, s_max=0.20)


def _laje(nome, laje_id, camadas, erro=None, avisos=()):
    painel = NS(h=0.10, vao_x=4.5, vao_y=5.0, lam=5.0 / 4.5, uma_direcao=False,
                apoios={"x0": NS(viga="V4", vizinha="", vizinha_id=""), "y1": NS(viga="V2", vizinha="L2",
                                                                                 vizinha_id="l2")})
    dim = None if erro else NS(camadas=list(camadas), parametros=NS(fck=30.0, cobrimento=0.025))
    return NS(laje_id=laje_id, nome=nome, painel=painel, dimensionamento=dim, erro=erro, avisos=list(avisos),
              trelicada=None, nervurada=None, momentos=None, armacao=None, faixas_editadas=[])


def _check(nome, estado, valor, limite, detalhe="", elemento=None):
    return dict(verificacao=nome, estado=estado, valor=valor, limite=limite, detalhe=detalhe, fonte="",
                elemento=elemento)


def _muro_res(tomb=1.6577, etapas_dim=None):
    from estructo.fundacoes.muros import dimensionamento as dmm
    from estructo.fundacoes.muros import estabilidade as es
    from estructo.fundacoes.muros.central import ResultadoMuro
    from estructo.modelo import muros as mu
    est = es.ResultadoEstabilidade(etapas=(
        es.EtapaVerificada("Obra pronta", (
            _check("FS tombamento", "Não atende" if tomb < 2.0 else "Atende", tomb, 2.0),
            _check("FS deslizamento", "Atende", 1.80, 1.5),
            _check("Excentricidade e/B", "Não atende", 0.2766, 1 / 6),
            _check("Tensão na base σmáx", "Atende", 127.0, 200.0)), "Não atende" if tomb < 2.0 else "Atende"),
        es.EtapaVerificada("Aterro parcial", (
            _check("FS tombamento", "Atende", 3.0, 2.0),), "Atende")))
    etapas_dim = etapas_dim or (
        dmm.EtapaDimensionada("Etapa 1", (
            _check("Flexão — face do aterro", "Atende", 5.00e-4, 6.28e-4, "As,nec = 5,00 ≤? As,ef = 6,28 cm²/m",
                   "fuste"),
            _check("Cortante sem armadura transversal", "Atende", 49.23, 107.69,
                   "VSd = 49,23 ≤? VRd1 = 107,69 kN/m", "fuste")), "Atende"),
        dmm.EtapaDimensionada("Etapa 2", (
            _check("Flexão — face do aterro", "Atende", 6.27e-4, 6.28e-4, "As,nec = 6,27 ≤? As,ef = 6,28 cm²/m",
                   "fuste"),
            _check("Corte de barras", "Atende", None, 2.17, "Sem corte", "fuste")), "Atende"))
    arr = mu.ArranjoMuro(fuste_aterro=mu.BarrasMuro(10.0, 0.125), fuste_livre=mu.BarrasMuro(6.3, 0.20),
                         base_superior=mu.BarrasMuro(10.0, 0.15), base_inferior=mu.BarrasMuro(10.0, 0.15),
                         distribuicao=mu.BarrasMuro(8.0, 0.20))
    return ResultadoMuro(est, dmm.ResultadoDimensionamento(arranjo=arr, etapas=etapas_dim))


def _cortina_res():
    from estructo.fundacoes.cortinas import dimensionamento as dc
    est = [_check("Flexão — seção circular", "Atende", 336.0, 338.7, "Md = 336,0 kN·m ≤? MRd = 338,7 kN·m", "estaca"),
           _check("Armadura mínima", "Atende", 40.21e-4, 11.31e-4, "As = 40,21 cm² ≥? As,mín = 11,31 cm²", "estaca"),
           _check("Cortante — biela (VRd2)", "Atende", 241.7, 660.8, "VSd = 241,7 kN ≤? VRd2 = 660,8 kN", "estaca"),
           _check("Cortante — tração diagonal (VRd3)", "Atende", 241.7, 244.8, "VSd = 241,7 kN ≤? VRd3 = 244,8 kN",
                  "estaca"),
           _check("Cortante — armadura transversal mínima", "Atende", 7.88e-4, 6.95e-4, "≥? mínima", "estaca")]
    geo = [_check("Deslocamento do topo (estimativa)", "Não atende", 0.1404, 0.03, "δ ≈ 140,4 mm > 90,0 mm",
                  "estaca")]
    analise = dict(estrutura=dict(checks=est), geotecnia=dict(checks=geo),
                   resumo=dict(deslocamento=dict(delta=0.1404, limite=0.03, limite_nao_atende=0.09)))
    t = dc.TrechoDimensionado("T1", 6.0, 0.60, 11, 6.97, 12.22, -12.97,
                              dict(n=20, diameter=16.0, espiral=dict(diameter=8.0, passo=0.10)), 336.0, 241.7,
                              "Não atende", analise=analise)
    return dc.ResultadoCortina(trechos=(t,), avisos=("sobrecarga abaixo de 20 kPa",))


def _edificio_e_resultado():
    ed = Edificio("R4", "Residencial", pavimentos=[Pavimento("Fundação", 0.0, 3.0, "Fundação"),
                                                    Pavimento("Térreo", 3.0, 3.0, "Tipo")])
    fund, ter = ed.pavimentos
    from estructo.modelo import cortinas as ct
    from estructo.modelo import muros as mu
    muro = mu.Muro(nome="M1", pontos=[(0.0, 0.0), (5.0, 0.0)], altura=2.5, largura_base=1.6, espessura_topo=0.20,
                   espessura_base=0.20, altura_base=0.30)
    fund.muros.append(muro)
    cortina = ct.CortinaEstacas(nome="CE1", id="CE1", pontos=[(0.0, -3.0), (6.0, -3.0)], tipologia="Justaposta",
                                diametro=0.60, espacamento=0.60, altura_escavacao=6.0)
    fund.cortinas.append(cortina)
    l1 = _laje("L1", "l1", [
        _camada(dm.POSITIVA_2D, "x", dm.INFERIOR, "", 3.0, 0.99, 1.01, 5.0, 0.15),
        _camada(dm.POSITIVA_2D, "y", dm.INFERIOR, "", 2.6, 0.87, 1.01, 5.0, 0.15),
        _camada(dm.NEGATIVA_CONTINUIDADE, "y", dm.SUPERIOR, "y1", 5.8, 1.87, 1.50, 6.3, 0.15)])
    l2 = _laje("L2", "l2", [_camada(dm.POSITIVA_2D, "x", dm.INFERIOR, "", 3.1, 0.99, 1.01, 5.0, 0.20)])
    l3 = _laje("L3", "l3", [], erro="Md = 47.09 kN·m/m não cabe na laje de h = 12 cm com armadura simples")
    r = eg.ResultadoGlobal((eg.DETALHAR,))
    r.tipos_detalhados = ("lajes", "muros", "cortinas")
    r.lajes = {ter.id: NS(lajes={"l1": l1, "l2": l2, "l3": l3})}
    r.muros = {muro.id: _muro_res()}
    r.cortinas = {"CE1": _cortina_res()}
    return ed, r, muro


# --------------------------------------------------------------------------------------------- resumos
def test_resumo_da_laje_contra_a_conta_a_mao():
    ed, r, _m = _edificio_e_resultado()
    lp = r.lajes[ed.pavimentos[1].id].lajes["l1"]
    rl = rlc.resumo_da_laje(lp)
    neg = rl.negativo
    as_ef = math.pi * 0.63 ** 2 / 4 / 0.15
    assert neg.as_ef == pytest.approx(as_ef, rel=1e-9) and neg.razao == pytest.approx(1.87 / as_ef, rel=1e-9)
    assert neg.armadura == "ø6,3 c/15" and "V2" in neg.rotulo and "L2" in neg.rotulo
    px = rl.positivo("x")
    assert px.as_nec == 1.01 and px.razao == pytest.approx(1.01 / (math.pi * 0.5 ** 2 / 4 / 0.15), rel=1e-9)
    assert rl.ok and rl.h == 0.10 and rl.tipo == rlc.TIPO_MACICA
    # ø5 c/20 = 0,9817 cm²/m < 1,01: não atende
    l2 = rlc.resumo_da_laje(r.lajes[ed.pavimentos[1].id].lajes["l2"])
    assert l2.positivo("x").as_ef == pytest.approx(math.pi * 0.25 / 4 / 0.20, rel=1e-9) and not l2.ok


def test_eta_dos_muros_e_das_cortinas_contra_a_conta_a_mao():
    assert rlc.eta_estabilidade_muro(_check("FS tombamento", "", 1.6577, 2.0)) == pytest.approx(2.0 / 1.6577)
    assert rlc.eta_estabilidade_muro(_check("Excentricidade e/B", "", 0.2766, 1 / 6)) == pytest.approx(0.2766 * 6)
    assert rlc.eta_estabilidade_muro(_check("Tensão na base σmáx", "", 127.0, 200.0)) == pytest.approx(0.635)
    assert rlc.eta_dimensionamento_muro(_check("Flexão — face do aterro", "", 6.27e-4, 6.28e-4)) == pytest.approx(
        6.27 / 6.28)
    assert rlc.eta_dimensionamento_muro(_check("Corte de barras", "", None, 2.17)) is None
    assert rlc.eta_dimensionamento_muro(_check("Ancoragem fuste→base", "", 0.13, 1.07)) is None   # sem razão definida
    assert rlc.eta_cortina(_check("Flexão", "", 336.0, 338.7, "Md = 336,0 ≤? MRd = 338,7")) == pytest.approx(
        336.0 / 338.7)
    assert rlc.eta_cortina(_check("Armadura mínima", "", 40.21, 11.31, "As = 40,21 ≥? 11,31")) == pytest.approx(
        11.31 / 40.21)
    assert rlc.eta_cortina(_check("Ficha", "", 6.97, None, "Ficha de projeto")) is None


def test_resumo_do_muro_envoltoria_das_etapas():
    ed, r, muro = _edificio_e_resultado()
    rm = rlc.resumo_do_muro(muro, r.muros[muro.id])
    tomb = rm.pior_estabilidade("FS tombamento")
    assert tomb.etapa == "Obra pronta" and tomb.eta == pytest.approx(2.0 / 1.6577)
    flex = rm.pior_dimensionamento("Flexão")
    assert flex.etapa == "Etapa 2" and flex.eta == pytest.approx(6.27 / 6.28)          # a etapa de maior η
    assert [v.nome for v in rm.dimensionamento] == ["Flexão — face do aterro", "Cortante sem armadura transversal",
                                                    "Corte de barras"]
    fa = next(a for a in rm.armaduras if a.posicao == "fuste, face do aterro")
    assert fa.texto == "ø10 c/12,5" and fa.as_m == pytest.approx(math.pi * 1.0 ** 2 / 4 / 0.125, rel=1e-9)


def test_resumo_da_cortina():
    rc = rlc.resumo_da_cortina(NS(id="CE1", nome="CE1", tipologia="Justaposta", diametro=0.6, altura_escavacao=6.0),
                               _cortina_res())
    (t,) = rc.trechos
    assert t.flexao == pytest.approx(336.0 / 338.7) and t.mrd == 338.7
    assert t.vrd == 244.8 and t.cortante == pytest.approx(241.7 / 244.8)     # a menor entre VRd2 e VRd3
    assert t.deslocamento == pytest.approx(0.1404 / 0.09)
    assert t.armadura == "20 ø16 + espiral ø8 c/10"


# --------------------------------------------------------------------------------------------- grupos e páginas
def test_situacao_dos_grupos():
    ed, r, muro = _edificio_e_resultado()
    gs = {g.chave: g for g in rgp.grupos(ed, r)}
    assert list(gs) == [rgp.LAJES, rgp.MUROS, rgp.CORTINAS]
    lajes = {e.nome: e for e in gs[rgp.LAJES].elementos}
    assert lajes["L1"].situacao == rgp.ATENDE
    assert lajes["L2"].situacao == rgp.NAO_ATENDE and "Positivo x" in lajes["L2"].motivos[0]
    assert lajes["L3"].situacao == rgp.NAO_ATENDE and "não cabe" in lajes["L3"].motivos[0]   # Md acima da simples
    (m1,) = gs[rgp.MUROS].elementos
    assert m1.situacao == rgp.NAO_ATENDE and m1.motivos[0] == "estabilidade: FS tombamento, Excentricidade e/B"
    (ce1,) = gs[rgp.CORTINAS].elementos
    assert ce1.situacao == rgp.NAO_ATENDE and "Deslocamento do topo" in ce1.motivos[0]
    # o aceite muda quando o resultado muda: o tombamento passa a atender
    r.muros[muro.id] = _muro_res(tomb=2.5)
    m1b = next(g for g in rgp.grupos(ed, r) if g.chave == rgp.MUROS)
    assert m1b.assinatura != gs[rgp.MUROS].assinatura


def test_paginas_em_tf_com_navegacao():
    ed, r, muro = _edificio_e_resultado()
    ctx = rr.Contexto(ed, r)
    lajes = rr.pagina("grupo/lajes", ctx)
    assert "estructo:laje/l1" in lajes and "Térreo" in lajes and "Positivo x" in lajes
    assert "barra:0.8998/" in lajes                                     # o negativo de L1, 1,87/2,0782
    assert "Md acima da armadura simples" in lajes and "tf·m/m" in lajes
    laje = rr.pagina("laje/l1", ctx)
    assert "Armaduras por metro" in laje and "ø6,3 c/15" in laje and "acao:3d/l1" in laje
    assert rr._n(5.8 / TF) in laje                                     # Md do negativo em tf·m/m
    assert [t for t, _a in rr.trilha("laje/l1", ctx)] == ["Relatórios", "Lajes", "Laje L1"]
    muros = rr.pagina("grupo/muros", ctx)
    assert f"estructo:muro/{muro.id}" in muros and "Tombamento" in muros and "barra:1.2065/" in muros
    pm = rr.pagina(f"muro/{muro.id}", ctx)
    assert "Não atende: FS tombamento (Obra pronta)" in pm and "ø10 c/12,5" in pm
    assert "kN/m" not in pm and f"{rr._n(49.23 / TF)} tf/m" in pm         # os dois lados em tf
    assert "≤?" not in pm
    cort = rr.pagina("grupo/cortinas", ctx)
    assert "estructo:cortina/CE1" in cort and "140 / 90 mm" in cort and "20 ø16 + espiral ø8 c/10" in cort
    pc = rr.pagina("cortina/CE1", ctx)
    assert "Verificações do trecho T1" in pc and f"{rr._n(336.0 / TF)} tf·m" in pc and "barra:0.2813/" in pc
    assert rr.endereco_do_elemento(ctx, "CE1") == "cortina/CE1"
    assert rr.endereco_do_elemento(ctx, muro.id) == f"muro/{muro.id}"
    assert rr.endereco_do_elemento(ctx, "l2") == "laje/l2"


def test_linha_de_pavimento_mantem_as_colunas():
    """Uma tabela só com o pavimento como linha de seção (pedido de 28/11/2026: «mantenha os alinhamentos»)."""
    h = rr._tabela(["A", "B", "C"], ["Térreo", ["1", "2", "3"], "Tipo", ["4", "5", "6"]])
    assert h.count('colspan="3"') == 2 and h.count("<tr") == 5


def test_texto_do_motor_com_os_dois_lados_na_unidade_da_tela():
    t = rr._texto_de_tela("VSd = 49,23 ≤? VRd1 = 107,69 kN/m (y = 0,30 m)")
    assert t == f"VSd = {rr._n(49.23 / TF)} tf/m ≤? VRd1 = {rr._n(107.69 / TF)} tf/m (y = 0,30 m)"
    assert rr._texto_de_tela("σmáx = 127,00 kPa <= σadm = 200,00 kPa") == (
        f"σmáx = {rr._n(127 / TF)} tf/m² <= σadm = {rr._n(200 / TF)} tf/m²")
    assert limpar("FS = 1,66 (cálculo isolado em balanço, D-362)") == "FS = 1,66 (cálculo isolado em balanço)"
    assert limpar("agrupamento (D-444) e (D-445)") == "agrupamento e"


def test_detalhamento_guarda_o_processamento_das_lajes():
    """O global guarda o processamento das lajes que o detalhamento fez (`ResultadoGlobal.lajes`)."""
    from estructo.aplicacoes import detalhar as dt
    from test_fatia_laje import caso
    proj, ed, ter, laje = caso(carga=2.0)
    calculadas: dict = {}
    docs, _avisos = dt.gerar(proj, ed, ("lajes",), grelhas={}, lajes=calculadas)
    assert docs and set(calculadas) == {ter.id} and calculadas[ter.id].lajes[laje.id].ok
    r = eg.ResultadoGlobal((eg.DETALHAR,))
    r.lajes, r.tipos_detalhados = calculadas, ("lajes",)
    (g,) = rgp.grupos(ed, r)
    assert g.chave == rgp.LAJES and g.elementos[0].situacao in (rgp.ATENDE, rgp.COM_AVISOS)
