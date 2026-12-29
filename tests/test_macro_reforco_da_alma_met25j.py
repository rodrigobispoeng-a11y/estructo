"""MET.25j: a macro que põe a chapa de reforço na alma do pilar, já dentro do que a verificação do nó cobra (NBR 8800:2024, 5.7.7.2), com as contas à mão.

HP 250 × 62,0: d 246, bf 256, tw 10,5, tf 10,7 mm, raio 12: entre as mesas, 224,6. W 310 × 38,7: d 310. VS 550 × 64: h 531, tw 6,3. Chapa ASTM A36: fy = 250 MPa.
"""
from __future__ import annotations

import copy
import math

import pytest
from test_alma_do_pilar_met25f import BRACO, VRD, _duas_aguas, _limpo, _paineis, _pilar, _viga
from test_reforco_da_alma_met25g import FILETE, _no
from test_reforco_da_alma_met25h import FAIXA, IV, VS, _alma, _cruzeta

from estructo.aplicacoes import ligacoes_do_portico as lp
from estructo.aplicacoes import soldas_do_modelo as sm
from estructo.aplicacoes.pilares_do_modelo import portico_resolvido
from estructo.geometria import ligacoes_metalicas as gl
from estructo.geometria import pecas_de_aco as pa
from estructo.modelo import comandos as cm
from estructo.modelo import ligacoes_modelo as lgm
from estructo.modelo import pecas_soldadas as ps

A36 = 0.6 * 250 / 1.10 / 1000                                             # kN/mm² ao cortante


def _fazer(g, tipo, *pecas, **valores):
    """Pelo caminho da tela, com as ligações vizinhas refeitas."""
    novas = gl.candidatas(g.e, tipo, [p.id for p in pecas], valores)
    assert novas
    g.h.executar(lgm.ajustar_ligacoes(g.e, lgm.lancar(g.e, novas)))
    ids = {x.id for x in novas}
    return [x for x in g.e.ligacoes_metalicas if x.id in ids]


def _chapas(g, x, comeco: str) -> list[ps.ChapaMetalica]:
    ids = {i for k, i in x.criadas.items() if k.startswith(comeco)}
    return [c for c in g.e.chapas_metalicas if c.id in ids]


def _pontos(c):
    return [c.ponto(*p) for p in c.contorno]


def _soldas(g):
    v = sm.Verificador(g.projeto, g.e, lp.Esforcos(g.projeto, g.e, portico_resolvido(g.projeto, g.e, "teste", extras=False)))
    nomes = {i: o.nome for i, (_t, o) in ps.pecas(g.e).items()}
    return {tuple(nomes[i] for i in s.pecas): s for s in v.todas_as_soldas()}


# --- a geometria --------------------------------------------------------------------------------------------------------
def test_o_par_de_chapas_no_pilar_laminado():
    g, b, pilar = _no()
    [x] = _fazer(g, lgm.REFORCO, pilar)                                   # só o pilar: a viga dele entra sozinha
    assert x.nome == "RA1" and x.pecas == [pilar.id, b.id]
    a, c = _chapas(g, x, "RA")
    # 12,5 mm é a comercial a partir dos 10,5 da alma; o meio fica a 5,25 + 12 + 6,25 = 23,5 mm
    assert {a.espessura, c.espessura} == {12.5} and sorted(k.origem[1] for k in (a, c)) == pytest.approx([-0.0235, 0.0235])
    zs, xs = [p[2] for p in _pontos(a)], [p[0] for p in _pontos(a)]
    assert (min(zs), max(zs)) == (pytest.approx(3.5 - 0.155 - 0.150), pytest.approx(3.5 + 0.155 + 0.150)) and max(xs) - min(xs) == pytest.approx(0.224)
    [s] = [s for s in g.e.soldas_metalicas if s.id in x.criadas.values()]
    # o filete que leva a chapa inteira: 0,6·250·12,5/1,1 = 1.704,5 kN/m, a 152,4 por mm de perna = 11,2
    assert 1000 * A36 * 12.5 / FILETE == pytest.approx(11.19, abs=0.01)
    assert (s.perna, s.tipo, s.lados, s.principal, set(s.secundarias)) == (12.0, ps.FILETE, ps.UM_LADO, pilar.id, {a.id, c.id})


def test_a_verificacao_do_no_reconhece_as_chapas():
    g, _b, pilar = _no()
    [antes] = _paineis(g)
    assert antes.situacao == sm.NAO_ATENDE and antes.conferencias[0].rd == pytest.approx(VRD)
    _fazer(g, lgm.REFORCO, pilar)
    [x] = _paineis(g)
    # o filete de 12 mm passa do que a chapa resiste, e governa ela: 224 · 12,5 · 0,6·250/1,1 = 381,8 kN
    cada = 224.0 * 12.5 * A36
    assert cada == pytest.approx(381.8, abs=0.1) and x.reforcos[0].motivo == "" and x.situacao == sm.ATENDE
    assert x.conferencias[0].rd == pytest.approx(VRD + 2 * cada, rel=1e-3)


@pytest.mark.parametrize("valores,cada", [({"solda": ps.TOTAL}, 24 * 6.35**3 * math.sqrt(200000 * 250) / 531 / 1100), ({}, 6 * FILETE / math.sqrt(2) * FAIXA / 1000)])
def test_contra_a_instabilidade_da_alma_fina(valores, cada):
    """Duas vigas opostas no pilar de alma de 6,3 mm: a mesma ligação serve às duas. Com penetração total governa a instabilidade da chapa
    (5.7.6.2: 24 t³ √(E fy) / h, 74,4 kN), abaixo do escoamento na faixa (57,2 · 6,35 · 250/1,1 = 82,6); com o filete, o cordão."""
    g, p, _f = _cruzeta()
    assert _paineis(g)[0].mesas[0].situacao == sm.NAO_ATENDE
    [x] = _fazer(g, lgm.REFORCO, p, **valores)
    assert len(x.pecas) == 3 and gl.gerar(g.e, x).avisos == []
    baixo = _paineis(g)[0].mesas[0]
    assert baixo.situacao == sm.ATENDE and baixo.reforco.vrd == pytest.approx(2 * cada, rel=2e-3)


def test_borda_na_inclinacao_do_pilar_variavel():
    g = _limpo()
    p = _pilar(g, "PV", 0.0, 0.0, 4.0, IV)
    _viga(g, "V", (0.0, 0.0, 2.0), (2.5, 0.0, 2.0), 120.0)
    [x] = _fazer(g, lgm.REFORCO, p, espessura=8.0, solda=ps.TOTAL)
    c = _chapas(g, x, "RA")[0]
    # o pilar abre 100 mm por metro: a 1,695 e a 2,305 m, 469,5 e 530,5 de altura, menos as duas mesas de 12,5
    de = {}
    for q in _pontos(c):
        de.setdefault(round(q[2], 3), []).append(q[0])
    assert {z: round(1000 * (max(v) - min(v)), 1) for z, v in de.items()} == {1.695: 444.5, 2.305: 505.5}
    [painel] = _paineis(g)
    h = 475 - 100 * BRACO / 2                                             # a menor altura entre as mesas da viga
    assert painel.reforcos[0].motivo == "" and painel.reforcos[0].vrd == pytest.approx(2 * h * 8 * A36, rel=2e-3)
    assert painel.conferencias[0].rd == pytest.approx((h + 25) * _alma(h, 8) + 2 * h * 8 * A36, rel=2e-3)


def test_no_topo_do_pilar_a_chapa_para_na_ponta():
    g = _limpo()
    p = _pilar(g, "A", 0.0, 0.0, 3.70)
    _viga(g, "V", (0.0, 0.0, 3.5), (2.0, 0.0, 3.5), 60.0)
    [x] = _fazer(g, lgm.REFORCO, p)
    assert max(q[2] for q in _pontos(_chapas(g, x, "RA")[0])) == pytest.approx(3.70)
    [painel] = _paineis(g)
    assert painel.reforcos and painel.reforcos[0].motivo == ""


def test_um_par_por_no():
    g = _limpo()
    p = _pilar(g, "A", 0.0, 0.0, 7.0)
    v = [_viga(g, f"V{k}", (0.0, 0.0, z), (2.0, 0.0, z), 10.0) for k, z in enumerate((3.0, 3.5, 6.0))]
    # de 3,155 + 150 a 3,345 − 150 as duas de baixo se encontram: um par só
    assert [x.pecas for x in gl.candidatas(g.e, lgm.REFORCO, [p.id])] == [[p.id, v[0].id, v[1].id], [p.id, v[2].id]]
    assert [x.pecas for x in gl.candidatas(g.e, lgm.REFORCO, [p.id, v[1].id])] == [[p.id, v[1].id]]
    _fazer(g, lgm.REFORCO, p)
    assert gl.candidatas(g.e, lgm.REFORCO, [p.id]) == []


def test_viga_na_alma_nao_forma_a_ligacao():
    g = _limpo()
    p = _pilar(g, "A", 0.0, 0.0, 7.0)
    v = _viga(g, "V", (0.0, 0.0, 3.5), (0.0, 2.0, 3.5), 10.0)
    assert gl.candidatas(g.e, lgm.REFORCO, [p.id, v.id]) == []
    with pytest.raises(lgm.LigacaoInvalida, match="chega à alma"):
        gl.gerar(g.e, lgm.LigacaoMetalica("RA1", lgm.REFORCO, [p.id, v.id]))


def test_o_que_atravessa_a_chapa_sai_no_aviso():
    g, _b, pilar = _no()
    t = _viga(g, "T", (0.0, 0.0, 3.5), (0.0, 2.0, 3.5), 10.0)
    [x] = _fazer(g, lgm.REFORCO, pilar)
    assert any(a.startswith(f"{t.nome} atravessa a chapa") for a in gl.gerar(g.e, x).avisos)


@pytest.mark.parametrize("valores,trecho", [({"espessura": 100.0, "afastamento": 60.0}, "para fora das mesas"), ({"alem_cima": 100.0}, "fora dos limites")])
def test_recusas(valores, trecho):
    g, _b, pilar = _no()
    with pytest.raises(cm.ComandoRecusado, match=trecho):
        lgm.lancar(g.e, gl.candidatas(g.e, lgm.REFORCO, [pilar.id], valores))


# --- com as outras ligações do nó ---------------------------------------------------------------------------------------
def test_o_enrijecedor_nasce_na_face_da_chapa():
    g, b, pilar = _no(40.0)
    [ct] = _fazer(g, lgm.TOPO, b, pilar)
    larguras = lambda: {round(1000 * (max(q[1] for q in c.contorno) - min(q[1] for q in c.contorno)), 1) if abs(c.u[2]) > 0.5 else  # noqa: E731
                        round(1000 * (max(abs(q[1]) for q in _pontos(c)) - min(abs(q[1]) for q in _pontos(c))), 2) for c in _chapas(g, ct, "EN")}
    assert larguras() == {122.0}                                          # (256 − 10,5)/2, em mm inteiros
    [ra] = _fazer(g, lgm.REFORCO, pilar)
    ct = next(x for x in g.e.ligacoes_metalicas if x.id == ct.id)
    assert larguras() == {97.5}                                           # sem os 12 de afastamento e os 12,5 da chapa
    for c in _chapas(g, ct, "EN"):
        for r in _chapas(g, ra, "RA"):
            assert not pa.da_chapa(r).trechos(c.ponto(*c.contorno[0]), c.v) or max(q - p for p, q in pa.da_chapa(r).trechos(c.ponto(*c.contorno[0]), c.v)) < 1.0
    nas_chapas = [s for s in g.e.soldas_metalicas if s.principal in ra.criadas.values()]
    assert len(nas_chapas) == 2 and all(len(s.secundarias) == 2 for s in nas_chapas)
    g.h.executar(lgm.ajustar_ligacoes(g.e, cm.apagar(g.e, [ra.id])))
    assert larguras() == {122.0} and not any(s.principal in ra.criadas.values() for s in g.e.soldas_metalicas)
    g.h.desfazer()
    assert larguras() == {97.5}


def test_a_ordem_das_ligacoes_nao_muda_o_no():
    def montar(primeiro):
        g, b, pilar = _no(40.0)
        for tipo in (primeiro, lgm.TOPO if primeiro == lgm.REFORCO else lgm.REFORCO):
            _fazer(g, tipo, b, pilar)
        return sorted((round(1000 * c.espessura), *(tuple(round(v, 5) for v in p) for p in sorted(_pontos(c)))) for c in g.e.chapas_metalicas)
    assert montar(lgm.TOPO) == montar(lgm.REFORCO)


def test_a_forca_do_enrijecedor_passa_pela_chapa():
    g, b, pilar = _no(40.0)
    _fazer(g, lgm.TOPO, b, pilar)
    antes = _soldas(g)["P1", "CT1.ENC1"]
    _fazer(g, lgm.REFORCO, pilar, solda=ps.TOTAL)
    agora = _soldas(g)
    s = agora["P1", "CT1.ENC1"]
    assert antes.conferencias and s.conferencias and s.motivo == ""
    # o lado da alma leva a metade do que passa do pilar, no cordão de contorno do enrijecedor na chapa
    puxa = next(c for c in s.conferencias if c.titulo == "Tração do enrijecedor")
    assert puxa.sd == pytest.approx(next(c for c in antes.conferencias if c.titulo == "Tração do enrijecedor").sd, rel=1e-3)
    assert agora["P1", "RA1.RAA"].motivo == sm.NA_ALMA and agora["RA1.RAA", "CT1.ENC1"].motivo == sm.NO_REFORCO
    [x] = _paineis(g)
    assert sm.SEM_CONTA not in [m.situacao for m in x.mesas]


def test_a_chapa_que_nao_aguenta_a_forca_do_enrijecedor():
    """A chapa de 3 mm: h/t = 74,7 passa de 1,10 √(5,34 · 200000/250) = 71,9 (5.4.3.1), e 224·3·0,6·250/1,1 = 91,6 kN cai para 88,2, menos do que o enrijecedor traz."""
    g, b, pilar = _no(60.0)
    _fazer(g, lgm.TOPO, b, pilar)
    _fazer(g, lgm.REFORCO, pilar, espessura=3.0, solda=ps.TOTAL)
    s = _soldas(g)["P1", "CT1.ENC1"]
    c = next(c for c in s.conferencias if c.titulo.startswith("Chapa de reforço"))
    assert c.rd == pytest.approx(224 * 3 * A36 * 1.10 * math.sqrt(5.34 * 200000 / 250) / (224 / 3), rel=1e-3) and s.situacao == sm.NAO_ATENDE and c.sd > c.rd


def test_no_joelho_vai_ate_a_ponta_do_pilar():
    g = _limpo()
    p = _pilar(g, "A", 0.0, 0.0, 3.5, VS)
    v = _viga(g, "V", (0.0, 0.0, 3.5), (5.0, 0.0, 3.5), 20.0, VS)
    [jo] = _fazer(g, lgm.JOELHO, v, p, diagonal=True)
    [ra] = _fazer(g, lgm.REFORCO, p)
    jo = next(x for x in g.e.ligacoes_metalicas if x.id == jo.id)
    assert not jo.problema and not ra.problema
    [q] = pa.prismas(g.e, {p.id})
    assert max(k[2] for k in _pontos(_chapas(g, ra, "RA")[0])) == pytest.approx(float((q.origem + q.s1 * q.R[:, 0])[2]), abs=1e-4)
    face = 0.00315 + 0.005 + 0.00635
    for c in (*_chapas(g, jo, "EN"), *_chapas(g, jo, "ED")):
        assert min(abs(k[1]) for k in _pontos(c)) == pytest.approx(face, abs=2e-4)
    # e quando o pilar sobe com a viga, as duas ligações acompanham
    novo_p, novo_v = (type(o)(**{**vars(o)}) for o in (p, v))
    novo_p.fim, novo_v.inicio, novo_v.fim = (0.0, 0.0, 4.0), (0.0, 0.0, 4.0), (5.0, 0.0, 4.0)
    dif = cm.Diferenca("subir", g.e.id, alterados=tuple(cm.Entrada(o.id, "BarraMetalica", "", antes=o, depois=n) for o, n in ((p, novo_p), (v, novo_v))))
    topo = max(k[2] for k in _pontos(_chapas(g, ra, "RA")[0]))
    g.h.executar(lgm.ajustar_ligacoes(g.e, dif))
    assert max(k[2] for k in _pontos(_chapas(g, ra, "RA")[0])) == pytest.approx(topo + 0.5, abs=1e-4)


def test_enrijecedor_solto_no_pilar_tambem():
    g, _b, pilar = _no()
    [en] = _fazer(g, lgm.ENRIJECEDORES, pilar, posicao=3500.0)
    _fazer(g, lgm.REFORCO, pilar)
    assert {round(1000 * min(abs(k[1]) for k in _pontos(c)), 2) for c in _chapas(g, en, "EN")} == {29.75}


def test_na_tela_basta_clicar_no_pilar(qtbot, tmp_path):
    from PySide6.QtCore import QSettings

    from estructo_ui.janela_principal import JanelaPrincipal
    g, _b, pilar = _no()
    j = JanelaPrincipal(QSettings(str(tmp_path / "c.ini"), QSettings.Format.IniFormat))
    qtbot.addWidget(j)
    j.definir_projeto(g.projeto)
    e = j.projeto.edificios[0]
    vista = j.abrir_vista_de_trabalho()
    vista.abrir_3d()
    vista.usar(lgm.REFORCO)
    vista._peca_clicada_3d(pilar.id, False)
    painel = vista.painel_ligacao
    assert painel.botao_aplicar.isEnabled() and vista.quadro.previa and "2 chapas e 1 solda" in painel.resumo.text()
    assert [painel.campos[k].editor.placeholderText() for k in ("espessura", "afastamento", "perna")] == ["auto: 12,5", "auto: 12", "auto: 12"]
    painel.campos["espessura"].definir_valor(9.5)
    assert vista.aplicar_ligacao()
    [x] = e.ligacoes_metalicas
    assert {c.espessura for c in e.chapas_metalicas} == {9.5} and vista.ligacao.id == x.id
    j.pilha_desfazer.undo()
    assert not e.ligacoes_metalicas and not e.chapas_metalicas and not e.soldas_metalicas


# --- os achados da revisão ------------------------------------------------------------------------------------------------
def test_viga_parafusada_no_enrijecedor_nao_some_da_conta():
    """A força da viga secundária passa pelo enrijecedor e pela chapa de reforço: sem ela na conta, o nó não pode sair «Atende»."""
    g, b, pilar = _no(5.0)
    [ct] = _fazer(g, lgm.TOPO, b, pilar)
    en = max((c for c in _chapas(g, ct, "EN") if c.origem[1] > 0), key=lambda c: c.origem[2])
    z = en.origem[2] + en.espessura / 2000
    sec = _viga(g, "SEC", (0.0, 0.0, z + 0.155), (0.0, 2.0, z + 0.155), 20.0)
    sec.ponta_inicio = -0.045
    pf = copy.deepcopy(g.e.parafusos_metalicos[0])
    pf.id, pf.nome, pf.lugares, pf.direcao = "pfs", "PFS", [(0.05, 0.09, z), (-0.05, 0.09, z)], (0.0, 0.0, 1.0)
    g.e.parafusos_metalicos.append(pf)
    _fazer(g, lgm.REFORCO, pilar, b)
    [x] = _paineis(g)
    assert x.geral != sm.ATENDE and any(m.situacao == sm.SEM_CONTA for m in x.mesas)
    soldas = _soldas(g)
    assert soldas["P1", "CT1.ENC1"].situacao != sm.ATENDE and soldas["P1", "RA1.RAA"].motivo == sm.OUTRO_CAMINHO and soldas["P1", "RA1.RAB"].motivo == sm.NA_ALMA


@pytest.mark.parametrize("oposta,divide", [(8.0, math.sqrt(2)), (0.0, 1.0)])
def test_o_cordao_que_tambem_leva_a_compressao_se_divide(oposta, divide):
    """Perna de 3 mm: 3 · 152,4 = 457,3 kN/m, em 531 mm 242,8 kN. Com vigas dos dois lados a chapa também entra na 5.7.6.4, e sobra 1/√2 (D-3922): 171,7 kN."""
    g = _limpo()
    p = _pilar(g, "P", 0.0, 0.0, 7.0, VS)
    vigas = [_viga(g, "V1", (0.0, 0.0, 3.5), (2.0, 0.0, 3.5), 75.0)] + ([_viga(g, "V2", (0.0, 0.0, 3.5), (-2.0, 0.0, 3.5), oposta)] if oposta else [])
    for v in vigas:
        _fazer(g, lgm.TOPO, v, p, espessura=25.0)
    _fazer(g, lgm.REFORCO, p, perna=3.0)
    for x in g.e.ligacoes_metalicas:                                      # o enrijecedor e a solda dele com folga, para a chapa governar
        for c in _chapas(g, x, "EN"):
            c.espessura = 16.0
        for s in g.e.soldas_metalicas:
            if x.tipo == lgm.TOPO and s.id in x.criadas.values():
                s.perna = 12.0
    achadas = [c for k, s in _soldas(g).items() if k[0] == "P" and "EN" in k[1] for c in s.conferencias if c.titulo.startswith("Chapa de reforço")]
    assert achadas and all(c.rd == pytest.approx(3 * FILETE * 0.531 / divide, rel=2e-3) for c in achadas)


@pytest.mark.parametrize("tg", [0.0, 0.02, 0.10, 0.25])
def test_beiral_com_a_viga_inclinada(tg):
    """O eixo da viga cruza a face do pilar acima do topo dele. A chapa desce 155/cos + 150 mm do encontro na face e para no topo."""
    g = _duas_aguas(tg)
    a = next(b for b in g.e.barras_metalicas if b.nome == "A")
    [x] = _fazer(g, lgm.REFORCO, a)
    zs = [q[2] for q in _pontos(_chapas(g, x, "RA")[0])]
    assert max(zs) == pytest.approx(4.0) and min(zs) == pytest.approx(4.0 + 0.123 * tg - 0.155 * math.hypot(1, tg) - 0.150, abs=1e-4)
    assert next(p for p in _paineis(g) if p.pilar == a.id).reforcos[0].motivo == ""


def test_viga_apoiada_em_cima_do_pilar_nao_forma_o_no():
    g = _limpo()
    p = _pilar(g, "A", 0.0, 0.0, 3.0)
    _viga(g, "V", (0.0, 0.0, 3.155), (3.0, 0.0, 3.155), 10.0)
    assert gl.candidatas(g.e, lgm.REFORCO, [p.id]) == []


def _joelho(perfil, tipos, tg=0.0):
    g = _limpo()
    p = _pilar(g, "A", 0.0, 0.0, 4.0, perfil)
    v = _viga(g, "V", (0.0, 0.0, 4.0), (5.0, 0.0, 4.0 + 5 * tg), 20.0, VS)
    for tipo in tipos:
        _fazer(g, tipo, *((v, p) if tipo == lgm.JOELHO else (p,)), **({"diagonal": True} if tipo == lgm.JOELHO else {}))
    return g, p, next(x for x in g.e.ligacoes_metalicas if x.tipo == lgm.REFORCO)


@pytest.mark.parametrize("tg", [0.0, 0.3])
def test_joelho_no_pilar_variavel(tg):
    """O joelho estica o pilar, que segue abrindo 100 mm por metro: a borda acompanha a mesa até o canto mais curto da ponta."""
    g, p, x = _joelho(IV, (lgm.JOELHO, lgm.REFORCO), tg)
    [q] = pa.prismas(g.e, {p.id})
    for c in _chapas(g, x, "RA"):
        for s, _y, z in q.local(_pontos(c)):
            assert abs(z) == pytest.approx((0.300 + 0.100 * s) / 2 - 0.0125, abs=1e-4)
        ponta = min(q.local(q.faces[1])[:, 0])
        assert ponta > 4.3 and max(q.local(_pontos(c))[:, 0]) == pytest.approx(ponta, abs=1e-4)
    assert gl.gerar(g.e, x).avisos == []
    soldas = _soldas(g)
    assert soldas["A", "RA1.RAA"].motivo == sm.NA_ALMA
    # a diagonal, em bisel, encosta inteira na mesa a menos de 60°: o filete não vale ali, e a solda dela pede penetração total (D-4353); as outras têm conta
    sem_conta = {k[1]: s.motivo for k, s in soldas.items() if k[0] == "A" and s.situacao == sm.SEM_CONTA}
    assert set(sem_conta) == {"JO1.ED1", "JO1.ED2"} and all("penetração total" in m for m in sem_conta.values())


@pytest.mark.parametrize("perfil", [VS, IV])
def test_o_joelho_depois_da_chapa_da_no_mesmo(perfil):
    def pecas(ordem):
        g, p, _x = _joelho(perfil, ordem)
        assert lgm.mexidas(g.e, {x.id for x in g.e.ligacoes_metalicas}) == set() and lgm.refazer(g.e, [p.id]) is None
        g.h.desfazer()
        assert len(g.e.ligacoes_metalicas) == 1
        g.h.refazer()
        return sorted((c.nome, *(tuple(round(v, 5) for v in q) for q in sorted(_pontos(c)))) for c in g.e.chapas_metalicas), sorted(s.nome for s in g.e.soldas_metalicas)
    assert pecas((lgm.REFORCO, lgm.JOELHO)) == pecas((lgm.JOELHO, lgm.REFORCO))


def test_ligacao_noutra_altura_nao_desfaz_a_chapa_mudada_a_mao():
    g, p, _x = _joelho(VS, (lgm.REFORCO, lgm.JOELHO))
    en = next(c for c in g.e.chapas_metalicas if c.nome == "JO1.EN1")
    en.espessura = 25.0
    v = _viga(g, "V9", (0.0, 0.0, 1.5), (2.0, 0.0, 1.5), 10.0)
    _fazer(g, lgm.TOPO, v, p)
    assert next(c for c in g.e.chapas_metalicas if c.nome == "JO1.EN1").espessura == 25.0


def test_clicando_so_no_pilar_a_chapa_vem_depois_da_base():
    """Uma peça só: serve a placa de base e, quando uma viga chega à mesa do pilar, a chapa de reforço. Sem viga, só a base."""
    from estructo.aplicacoes import ligar_pecas as lp
    g = _limpo()
    p, so = _pilar(g, "A", 0.0, 0.0, 4.0), _pilar(g, "B", 9.0, 0.0, 4.0)
    _viga(g, "V", (0.0, 0.0, 3.0), (5.0, 0.0, 3.0), 20.0, VS)
    assert lp.servem(g.e, [p.id]) == [lgm.BASE, lgm.REFORCO] and lp.servem(g.e, [so.id]) == [lgm.BASE]
    assert lp.passo(lgm.REFORCO, 0) == "Clique no pilar" and lp.passo(lgm.REFORCO, 1) == ""
