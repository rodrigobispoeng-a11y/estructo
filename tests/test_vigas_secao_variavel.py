"""Viga com variação de seção (pedido do Eng. Rodrigo, 18/11/2026; D-411).

Caso: V1 contínua de (0; 0) a (9; 0) com um vértice em (5; 0), sobre P1 (x = 0), P2 (x = 5) e P3 (x = 9), 20 × 20,
nascendo na fundação; 20 kN/m permanentes, sem peso próprio. Trecho 1 (0 → 5) com a seção da viga, 20/50; trecho 2
(5 → 9) alterado para 15/40 (como o «Alterar trecho» do TQS, docs.tqs.com.br id 3778). O topo fica alinhado.

Oráculo à mão:
- seções ao longo do eixo: (s = 0; 20/50) e (s = 5,00; 15/40), a mudança no centro do P2 (modelo);
- na entrada da viga e no desenho, a mudança vai para a face do P2 do lado do trecho alterado (pedido do Eng. Rodrigo,
  18/11/2026): trecho 2 alterado → face direita, s = 5,00 + 0,10 = 5,10 m; trecho 1 alterado → face esquerda, 4,90 m;
- grelha: as barras de 0 a 5 com 0,20 × 0,50 e as de 5 a 9 com 0,15 × 0,40;
- d = h − d′, d′ = c + φt + φ/2 = 3,0 + 0,5 + 0,8 = 4,3 cm (c = 3 cm, φt 5 mm, φ 16 mm, padrões do V.5):
  vão 1 d = 50 − 4,3 = 45,7 cm; vão 2 d = 40 − 4,3 = 35,7 cm;
- apoio P2: a seção de flexão é a menor dos dois lados (15/40, hipótese conservadora da D-411): d = 35,7 cm;
- estribos fechados de 2 ramos, medidas externas (bw − 2c) × (h − 2c): vão 1 14 × 44; vão 2 9 × 34;
- mudança de seção no meio do vão (fora de apoio): o vão é calculado com a menor seção dele, com aviso.
"""
from __future__ import annotations

import math

import pytest

from estructo.modelo import Edificio, Pavimento, Projeto
from estructo.modelo import elementos as el
from estructo.vigas import armacao as am
from estructo.vigas import entrada as en
from estructo.vigas import processamento as pr

from test_grelha_pavimento import _pilar


def _caso(secoes=({"trecho": 1, "b": 0.15, "h": 0.40},)):
    ed = Edificio("Seção variável", "Residencial", pavimentos=[Pavimento("Fundação", 0.0, 3.0, "Fundação"),
                                                               Pavimento("Térreo", 3.0, 3.0, "Tipo")])
    proj = Projeto(edificios=[ed])
    fund, ter = ed.pavimentos
    for i, x in enumerate((0.0, 5.0, 9.0), start=1):
        _pilar(ed, f"P{i}", x, 0.0, fund, fund)
    v = el.Viga("V1", b=0.20, h=0.50, pontos=[(0.0, 0.0), (5.0, 0.0), (9.0, 0.0)], sem_peso_proprio=True,
                secoes_trecho=[dict(s) for s in secoes])
    v.cargas.append(el.CargaAplicada(valor=20.0, descricao="parede"))
    ter.vigas.append(v)
    return proj, ed, ter, v


@pytest.fixture(scope="module")
def processada():
    proj, ed, ter, v = _caso()
    # D-2311: o oráculo à mão é o d′ fixo (4,3 cm); o d pelo arranjo das barras, como o TQS, fica de fora aqui
    from estructo.modelo import Criterio
    proj.criterios.append(Criterio("vigas_d_pelo_arranjo", False, "edifício", ed.id))
    proc = pr.processar_pavimento(proj, ed, ter.id, servico=False)
    vp = proc.vigas[v.id]
    assert vp.ok, vp.erro
    return proc, vp


def test_secoes_ao_longo_do_eixo():
    _p, _e, _t, v = _caso()
    assert el.secoes_ao_longo(v) == [(0.0, 0.20, 0.50), (5.0, 0.15, 0.40)]
    assert el.validar_viga(v, "v") == []


def test_trecho_inexistente_e_erro():
    _p, _e, _t, v = _caso(secoes=({"trecho": 2, "b": 0.15, "h": 0.40},))
    assert any("não existe" in p.mensagem for p in el.validar_viga(v, "v"))


def test_barras_da_grelha_com_a_secao_do_trecho(processada):
    proc, _vp = processada
    secoes = {s.id: dict(s.dimensoes) for s in proc.snapshot.secoes}
    barras = [b for b in proc.snapshot.barras if b.tipo == "grelha_viga"]
    assert barras
    for b in barras:
        s0, s1 = b.origem[0].intervalo
        esperado = (0.20, 0.50) if s1 <= 5.0 + 1e-9 else (0.15, 0.40)
        assert s0 >= 5.0 - 1e-9 or s1 <= 5.0 + 1e-9                    # nenhuma barra atravessa a mudança
        assert (secoes[b.secao_id]["b"], secoes[b.secao_id]["h"]) == pytest.approx(esperado)


def test_altura_util_de_cada_vao_e_do_apoio(processada):
    _proc, vp = processada
    d = {t.vao: t.cortante.d_banzo for t in vp.dimensionamento.cortante}      # o da flexão; o do cortante é h − yg (D-2454)
    assert d == {1: pytest.approx(45.7), 2: pytest.approx(35.7)}
    p2 = next(f for f in vp.dimensionamento.flexao if f.rotulo == "Apoio P2")
    assert p2.resultado.d == pytest.approx(35.7)


def test_estribos_de_cada_vao(processada):
    _proc, vp = processada
    medidas = {e.vao: (e.b, e.h) for e in vp.armacao.estribos if not e.suspensao}
    assert medidas == {1: (14.0, 44.0), 2: (9.0, 34.0)}


def test_desenho_com_as_duas_secoes_e_dois_cortes(processada):
    from estructo.aplicacoes import viga_desenho as vd
    from estructo.desenho import saida_folha as sf
    _proc, vp = processada
    dxf = sf.dxf_da_vista(vd.documento(vp.dimensionamento, vp.armacao))
    textos = {e.dxf.text for e in dxf.modelspace().query("TEXT")}
    # exemplo V40 do escritório (18/11/2026): só o nome no título e a seção sobre cada trecho (a lista ao lado do título
    # e a seção sobre o símbolo do corte, da rodada anterior, saíram por esse critério do Eng. Rodrigo)
    assert "20/50 - 15/40" not in textos
    assert {"Corte A", "Corte B"} <= textos
    secoes = sorted(e.dxf.text for e in dxf.modelspace().query("TEXT") if e.dxf.text in ("20/50", "15/40"))
    assert secoes == ["15/40", "20/50"]                 # uma por trecho (os dois vãos)


def test_mudanca_no_meio_do_vao_usa_a_menor_secao():
    pilares = [(f"P{i}", [(x - 0.1, -0.1), (x + 0.1, -0.1), (x + 0.1, 0.1), (x - 0.1, 0.1)])
               for i, x in enumerate((0.0, 5.0), start=1)]
    ent = en.montar_entrada("v", "V1", 0.20, 0.50, [(0.0, 0.0), (5.0, 0.0)], pilares,
                            secoes=[(0.0, 0.20, 0.50), (2.5, 0.15, 0.40)])
    assert ent.secao_vao(ent.vaos[0]) == (0.15, 0.40)
    assert any("fora de apoio" in a for a in ent.avisos)


def test_mudanca_na_face_direita_do_pilar(processada):
    _proc, vp = processada
    assert [s for s, _b, _h in vp.entrada.secoes] == [pytest.approx(0.0), pytest.approx(5.10)]


def test_trecho_da_esquerda_alterado_muda_na_face_esquerda():
    proj, ed, ter, v = _caso(secoes=({"trecho": 0, "b": 0.15, "h": 0.40},))
    ent = pr.en.entrada_da_viga(ed, ter.id, v.id)
    assert [s for s, _b, _h in ent.secoes] == [pytest.approx(0.0), pytest.approx(4.90)]


# ------------------------------------------------------------------ largura variável no meio do vão (exemplo V40)
def _v40():
    """V1 20/50 de (0; 0) a (9; 0) sobre P1, P2 (x = 5) e P3 (x = 9), vértices em 5 e 7; o trecho 2 (5 → 7) alargado
    para 30/50 (exemplo V40 do escritório, 18/11/2026: a largura muda no meio do vão 2, em x = 7)."""
    ed = Edificio("V40", "Residencial", pavimentos=[Pavimento("Fundação", 0.0, 3.0, "Fundação"),
                                                     Pavimento("Térreo", 3.0, 3.0, "Tipo")])
    proj = Projeto(edificios=[ed])
    fund, ter = ed.pavimentos
    for i, x in enumerate((0.0, 5.0, 9.0), start=1):
        _pilar(ed, f"P{i}", x, 0.0, fund, fund)
    v = el.Viga("V1", b=0.20, h=0.50, pontos=[(0.0, 0.0), (5.0, 0.0), (7.0, 0.0), (9.0, 0.0)],
                sem_peso_proprio=True, secoes_trecho=[{"trecho": 1, "b": 0.30, "h": 0.50}])
    v.cargas.append(el.CargaAplicada(valor=20.0, descricao="parede"))
    ter.vigas.append(v)
    vp = pr.processar_pavimento(proj, ed, ter.id, servico=False).vigas[v.id]
    assert vp.ok, vp.erro
    return vp


@pytest.fixture(scope="module")
def v40():
    return _v40()


def test_estribos_por_trecho_com_a_largura_de_cada_um(v40):
    """À mão (c = 3 cm): trecho largo 5,10 → 7,00 com estribo (30 − 6) × (50 − 6) = 24 × 44; o resto do vão 2,
    7,00 → 8,90, com 14 × 44; a mudança na face direita do P2 (5,10) e no meio do vão (7,00)."""
    assert [s for s, _b, _h in v40.entrada.secoes] == [pytest.approx(0.0), pytest.approx(5.10), pytest.approx(7.0)]
    do_vao2 = sorted((e for e in v40.armacao.estribos if e.vao == 2 and not e.suspensao), key=lambda e: e.s0)
    assert [(e.b, e.h) for e in do_vao2] == [(24.0, 44.0), (14.0, 44.0)]
    assert do_vao2[0].s0 == pytest.approx(5.10) and do_vao2[0].s1 == pytest.approx(7.0)
    assert do_vao2[1].s0 == pytest.approx(7.0)


def test_estribo_do_trecho_largo_respeita_a_taxa_minima_dele(v40):
    """17.4.1.1.1: Asw/s ≥ ρw,mín·bw com o bw do trecho (30 cm), não o do vão (20 cm)."""
    from estructo.vigas import cortante as ct
    from estructo.vigas import flexao as fx
    largo = next(e for e in v40.armacao.estribos if e.vao == 2 and e.b == 24.0)
    par = v40.dimensionamento.parametros
    rho = ct.taxa_minima(fx.concreto(par.fck, par.crit), par.fywk)
    asw_s = largo.ramos * math.pi * (largo.phi / 10) ** 2 / 4 / largo.s          # cm²/cm
    assert asw_s >= rho * 30.0 - 1e-9


def test_barra_do_canto_sem_continuidade_so_no_trecho_largo(v40):
    """Pedido do Eng. Rodrigo (18/11/2026, N3 do V40): uma barra em cima e uma embaixo no canto da face sem continuidade,
    de face a face do trecho largo (5,10 + c a 7,00 − c), com gancho nas duas pontas."""
    canto = [b for b in v40.armacao.barras if b.papel == am.CANTO]
    assert sorted(b.face for b in canto) == [am.INFERIOR, am.SUPERIOR]
    for b in canto:
        assert b.qtd == 1
        assert b.s0 == pytest.approx(5.10 + 0.03) and b.s1 == pytest.approx(7.0 - 0.03)
        assert b.gancho_e > 0 and b.gancho_e == b.gancho_d <= 50 - 2 * 3


def test_um_corte_por_secao_e_a_secao_sobre_cada_trecho(v40):
    from estructo.aplicacoes import viga_desenho as vd
    from estructo.desenho import saida_folha as sf
    cortes = am.cortes(v40.armacao, v40.dimensionamento)
    largo = [c for c in cortes if abs(c.bw - 30.0) < 1e-6]
    assert largo and all(5.10 <= c.s <= 7.0 for c in largo)
    # no corte do trecho largo a barra do canto está num canto da 1ª camada de cima
    c = largo[0]
    marca = next(v40.armacao.marca(b) for b in v40.armacao.barras if b.papel == am.CANTO and b.face == am.SUPERIOR)
    topo = [p for p in c.barras if p.marca == marca]
    assert topo and max(p.x for p in c.barras if p.y > c.h / 2) == pytest.approx(topo[0].x)
    dxf = sf.dxf_da_vista(vd.documento(v40.dimensionamento, v40.armacao))
    textos = [e.dxf.text for e in dxf.modelspace().query("TEXT")]
    assert sorted(t for t in textos if t in ("20/50", "30/50")) == ["20/50", "20/50", "30/50"]
    assert {"Corte A", "Corte B"} <= set(textos)
