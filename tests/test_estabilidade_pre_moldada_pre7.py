"""PRE.7: estabilidade global do edifício pré-moldado (NBR 9062:2017, 5.1.2, 5.4.3 e Anexo A). Oráculos à mão.

Pilar em balanço de 40 × 40 cm, C40, 0,40 da inércia no galpão (Anexo A). Eci = 5600·√40 = 35 417,5 MPa (NBR 6118, 8.2.8, αE = 1).
"""
import math
from dataclasses import replace
from types import SimpleNamespace

import pytest

from estructo import criterios as cr
from estructo.analitico import combinacoes as cm
from estructo.analitico import contrato as ct
from estructo.analitico import desaprumo as dp
from estructo.analitico import estabilidade as es
from estructo.analitico import estabilidade_limites as li
from estructo.analitico import estabilidade_pre_moldada as e7
from estructo.analitico import mola_laje as ml
from estructo.analitico import grelha
from estructo.analitico import portico as pt
from estructo.aplicacoes import pilares_do_modelo as pm_portico
from estructo.fundacoes.blocos import cargas as cb
from estructo.modelo import Criterio, Pavimento, comandos
from estructo.modelo import alveolares as al
from estructo.modelo import elementos as el
from estructo.modelo import pre_moldado as pm
from estructo.modelo.vento import CasoVento
from estructo.vigas import segunda_ordem as so
from tests.test_laje_alveolar_pre8 import FIXA, edificio_com_laje, secao
from tests.test_peca_pre_moldada_pre4 import portico

NOVE = "NBR 9062"


def _crit(p, e, chave, valor):
    p.criterios = [c for c in p.criterios if c.chave != chave] + [Criterio(chave, valor, "edifício", e.id)]


def _laje(nome="L1"):
    return el.Laje(nome, contorno=[(0, 0), (8, 0), (8, 5), (0, 5)], espessura=0.12)


def _fatores(snap, e, tipo):
    """{fIy em ELU_horizontal} das barras dos elementos do tipo."""
    ids = {x.id for x in (e.pilares if tipo == "pilar" else [v for p in e.pavimentos for v in p.vigas])}
    return {dict(b.modificadores)["ELU_horizontal"][1] for b in snap.barras
            if b.tipo == "portico" and b.origem and b.origem[0].elemento_id in ids}


# --- o tipo da edificação e os limites da tabela 7 -----------------------------------------------------------------------------
def test_tipo_pela_posicao_das_lajes():
    _p, e = portico()
    assert e7.tipo_da_edificacao(e) == e7.GALPAO
    e.pavimentos[1].lajes.append(_laje())
    assert e7.tipo_da_edificacao(e) == e7.TERREO
    e.pavimentos.append(Pavimento("Cobertura metálica", 8.0, 4.0, "Cobertura"))
    assert e7.tipo_da_edificacao(e) == e7.MEZANINO
    e.pavimentos[2].lajes.append(_laje("L2"))
    assert e7.tipo_da_edificacao(e) == e7.VARIOS


def test_tipo_com_repeticoes_e_escolhido():
    p, e = portico(repeticoes=2)
    e.pavimentos[1].lajes.append(_laje())
    assert e7.tipo_da_edificacao(e) == e7.VARIOS
    _crit(p, e, "pre_moldados_tipo_edificacao", e7.GALPAO)
    assert e7.tipo_da_edificacao(e, p.criterios) == e7.GALPAO


@pytest.mark.norma(NOVE, "5.4.3.3")
@pytest.mark.parametrize("tipo, topo, piso", [(e7.GALPAO, 400, 400), (e7.TERREO, 500, 500), (e7.MEZANINO, 500, 750), (e7.VARIOS, 1200, 750)])
def test_limites_da_tabela_7(tipo, topo, piso):
    p, e = portico()
    _crit(p, e, "pre_moldados_tipo_edificacao", tipo)
    lim = e7.limites_de_deslocamento(e, p.criterios)
    assert (lim.topo, lim.piso) == (topo, piso)
    # H = 6 m em dois pisos de 3 m, 7 mm no topo e 3,2 mm no primeiro
    v = es.verificar_deslocamentos([3.0, 6.0], [0.0032, 0.0070], limites=lim)
    assert v.limite_topo == pytest.approx(6.0 / topo) and [x.limite for x in v.pisos] == pytest.approx([3.0 / piso] * 2)
    assert v.ok == (0.0070 <= 6.0 / topo and 0.0038 <= 3.0 / piso)
    _crit(p, e, "pre_moldados_alvenaria_encunhada", True)
    assert e7.limites_de_deslocamento(e, p.criterios) is li.NBR_6118


def test_moldado_no_local_fica_com_a_6118():
    _p, e = portico(pm.MOLDADA_NO_LOCAL)
    assert e7.limites_de_deslocamento(e) is li.NBR_6118 and (li.NBR_6118.topo, li.NBR_6118.piso) == (1700.0, 850.0)


# --- a rigidez -------------------------------------------------------------------------------------------------------------------
@pytest.mark.norma(NOVE, "Anexo A")
@pytest.mark.parametrize("repeticoes, esperado", [(1, 0.40), (4, 0.55), (5, 0.70)])
def test_redutor_do_pilar_pelo_numero_de_pavimentos(repeticoes, esperado):
    p, e = portico(repeticoes=repeticoes)
    e.pavimentos[1].lajes.append(_laje())
    assert e7.redutor_dos_pilares(e, p.criterios) == esperado


def test_portico_leva_os_redutores_da_peca_e_nao_majora_o_axial():
    p, e = portico()
    snap = pt.gerar(p, e)
    assert _fatores(snap, e, "pilar") == {0.40} and _fatores(snap, e, "viga") == {0.50}
    assert next(x.valor for x in snap.parametros if x.chave == "portico_mulaxi") == 1.0
    # a área dos pilares nos casos verticais: sem a multiplicação das transições, 1 no lugar do 3 do moldado no local (D-3610)
    _crit(p, e, "portico_transicao_multiplicador", 1.0)
    def areas():
        return {dict(b.modificadores)["ELU_vertical"][0] for b in pt.gerar(p, e).barras if b.origem and b.origem[0].elemento_id == e.pilares[0].id}
    assert areas() == {1.0}
    _crit(p, e, "pre_moldados_mulaxi", True)
    assert areas() == {3.0}
    assert next(x.valor for x in pt.gerar(p, e).parametros if x.chave == "portico_mulaxi") == 3.0


def test_viga_e_pilar_moldados_no_local_seguem_com_a_6118():
    p, e = portico()
    e.pavimentos[1].vigas[0].moldada_no_local = True
    e.pilares[0].moldada_no_local = True
    snap = pt.gerar(p, e)
    assert _fatores(snap, e, "pilar") == {0.80, 0.40} and _fatores(snap, e, "viga") == {0.40}


def test_criterios_do_pre_moldado_nao_mexem_no_moldado_no_local():
    a, b = portico(pm.MOLDADA_NO_LOCAL), portico(pm.MOLDADA_NO_LOCAL)
    for chave, valor in (("pre_moldados_inercia_vigas", 0.9), ("pre_moldados_inercia_pilares_ate_1", 0.9), ("pre_moldados_gama_z_inteiro", True)):
        _crit(*b, chave, valor)
    assert sorted(x.modificadores for x in pt.gerar(*a).barras) == sorted(x.modificadores for x in pt.gerar(*b).barras)
    snap = pt.gerar(*b)
    assert _fatores(snap, b[1], "pilar") == {0.80} and _fatores(snap, b[1], "viga") == {0.40}
    assert dp.gama_z_inteiro_acima(snap) == math.inf


def test_laje_de_painel_leva_o_redutor_dela():
    projeto, e, pav = edificio_com_laje()
    das_vigas = {v.id: 0.50 for v in pav.vigas[1:]}
    pav.vigas[0].moldada_no_local = True                                                      # esta fica com o 0,40 da NBR 6118
    assert ml.redutores_proprios(projeto, e, pav.id, 1) == das_vigas                       # laje maciça: 0,30 da NBR 6118
    comandos.Historico(projeto).executar(al.distribuir_nas_lajes(e, [pav.lajes[0].id], secao(), 0.05, criterios=FIXA))
    assert ml.redutores_proprios(projeto, e, pav.id, 1) == {**das_vigas, pav.lajes[0].id: 0.25}


def test_grelha_reduzida_da_mola_da_laje_leva_os_redutores_da_peca():
    projeto, e, pav = edificio_com_laje()
    pav.vigas[0].moldada_no_local = True
    comandos.Historico(projeto).executar(al.distribuir_nas_lajes(e, [pav.lajes[0].id], secao(), 0.05, criterios=FIXA))
    g = grelha.gerar(projeto, e, pav.id, 1)
    r = ml.reduzida(g, *ml.reducoes(projeto, e), ml.redutores_proprios(projeto, e, pav.id, 1))
    razoes = {}
    for antes, depois in zip(g.barras, r.barras, strict=True):
        if antes.origem and antes.tipo in ("grelha_viga", "grelha_laje"):
            a, d = (dict(x.modificadores)["grelha"][1] for x in (antes, depois))
            razoes.setdefault(antes.origem[0].elemento_id, set()).add(round(d / a, 9))
    assert razoes == {pav.vigas[0].id: {0.40}, **{v.id: {0.50} for v in pav.vigas[1:]}, pav.lajes[0].id: {0.25}}


def test_modelo_vi_leva_os_redutores_da_peca():
    projeto, e, pav = edificio_com_laje()
    e.modelo_estrutural = "VI"
    comandos.Historico(projeto).executar(al.distribuir_nas_lajes(e, [pav.lajes[0].id], secao(), 0.05, criterios=FIXA))
    snap = pm_portico.portico_resolvido(projeto, e, "pre7")[0]
    def razoes(ident):
        return {round(dict(b.modificadores)["ELU_horizontal"][1] / dict(b.modificadores)["ELS"][1], 9) for b in snap.barras
                if b.origem and b.origem[0].elemento_id == ident and b.tipo in ("portico", "grelha_laje")}
    assert razoes(pav.lajes[0].id) == {0.25} and razoes(pav.vigas[0].id) == {0.50} and razoes(e.pilares[0].id) == {0.40}


# --- o γz -------------------------------------------------------------------------------------------------------------------------
def _pilar_em_balanco():
    """Um pilar pré-moldado de 40 × 40, C40, engastado na base, com 8 m de altura, sem vigas."""
    p, e = portico(xs=(0.0,), pontos=((0.0, 0.0), (1.0, 0.0)), embutido=0.0)
    e.pavimentos[1].vigas.clear()
    e.pavimentos[1].cota = e.pavimentos[1].pe_direito = 8.0
    return p, e


@pytest.mark.norma(NOVE, "Anexo A")
def test_gama_z_do_pilar_em_balanco():
    """E = 1,1·Ecs = 1,1·0,9·35 417,5 = 35 063,3 MPa (15.5.1 e 8.2.8, αi = 0,8 + 0,2·40/80); EI = 0,40·E·0,40⁴/12 = 29 920,7 kN·m². Com 170 kN
    no topo e o desaprumo θ: M1 = 1,4·θ·P·L e ΔM = 1,4·P·(1,4·θ·P·L³/3EI), logo ΔM/M1 = 1,4·P·L²/3EI = 0,16969; × 1/0,980665, do módulo
    do TQS (D-2600), 0,17304, mais 1,4·P/(k·L) = 0,00006 da mola de 500 000 kN/m da base (D-18): γz = 1,2093."""
    p, e = _pilar_em_balanco()
    snap = pt.gerar(p, e)
    barras = [b for b in snap.barras if b.tipo == "portico"]
    z = {n.id: n.z for n in snap.nos}
    alto = max(barras, key=lambda b: max(z[b.no_i], z[b.no_j]))
    comprimento = abs(z[alto.no_i] - z[alto.no_j])
    topo = 0.0 if z[alto.no_i] > z[alto.no_j] else comprimento
    P, L = 170.0, 8.0
    assert max(z.values()) - min(z.values()) == pytest.approx(L)
    snap = ct.com_hash(replace(snap, casos=(ct.CasoAnalise("Permanente", "ELU_vertical", "teste"),), cargas=(), cargas_concentradas=(
        ct.CargaConcentrada("P", "Permanente", alto.id, topo, (0.0, 0.0, -P), (0.0, 0.0, 0.0), ()),)))
    snap, _mapa = dp.com_desaprumo(snap, 0.005)
    c = cm.CombinacaoAnalise("ELU1", cb.ELU, (("Permanente", 1.4), ("Desaprumo 0°", 1.4)))
    g = dp.gama_z(snap, cm.resolver_casos(snap), c)
    ei = 0.40 * 35063.3e3 * 0.40 ** 4 / 12.0
    assert ei == pytest.approx(29920.7, rel=1e-5)
    assert g.valor == pytest.approx(1.0 / (1.0 - (1.4 * P * L ** 2 / (3.0 * ei) + 1.4 * P / (5e5 * L)) / 0.980665), rel=1e-5)
    assert g.valor == pytest.approx(1.2093, abs=1e-4)
    # com γz entre 1,20 e 1,30: 0,95·γz ou, com o critério, γz
    assert dp.majorada(snap, c, g).parcelas[1][1] == pytest.approx(1.4 * 0.95 * g.valor)


@pytest.mark.norma(NOVE, "5.1.2.12")
def test_gama_z_inteiro_entre_1_20_e_1_30():
    """γz 1,08 → 1; 1,15 → 0,95·1,15 = 1,0925; 1,25 → 0,95·1,25 = 1,1875 ou, com o critério, 1,25; acima de 1,30 não vale."""
    def f(v, inteiro=math.inf):
        return dp.fator_global(dp.GamaZ("C", (1.0, 0.0), 1.0, 0.0, v, ()), 1.10, inteiro)
    assert [f(v) for v in (1.08, 1.15, 1.20, 1.25)] == pytest.approx([1.0, 1.0925, 1.14, 1.1875])
    assert [f(v, 1.20) for v in (1.08, 1.15, 1.20, 1.25)] == pytest.approx([1.0, 1.0925, 1.14, 1.25])
    assert f(1.31, 1.20) is None
    assert so.fator(1.25, 1.10)[0] == pytest.approx(1.1875) and so.fator(1.25, 1.10, 1.20)[0] == pytest.approx(1.25)


def test_criterio_do_gama_z_inteiro_chega_ao_portico():
    p, e = portico()
    assert dp.gama_z_inteiro_acima(pt.gerar(p, e)) == math.inf
    _crit(p, e, "pre_moldados_gama_z_inteiro", True)
    assert dp.gama_z_inteiro_acima(pt.gerar(p, e)) == 1.20


@pytest.mark.parametrize("valor, inteiro, codigo", [(1.15, False, None), (1.25, False, "PRE7-GAMA-Z-INTEIRO"), (1.25, True, None),
                                                    (1.35, True, "PRE7-GAMA-Z-ACENTUADO")])
def test_avisos_do_gama_z(valor, inteiro, codigo):
    p, e = portico()
    _crit(p, e, "pre_moldados_gama_z_inteiro", inteiro)
    gamas = [SimpleNamespace(valor=v, combinacao=c, avisos=()) for v, c in ((1.02, "A"), (valor, "B"), (None, "C"))]
    saida = e7.avisos_do_gama_z(p, e, gamas)
    assert ([codigo] if codigo else []) == [a.split(":")[0] for a in saida] and all("(B)" in a for a in saida)
    assert e7.avisos_do_gama_z(*portico(pm.MOLDADA_NO_LOCAL), gamas) == []


def test_avisos_do_gama_z_com_p_delta_e_estrutura_instavel():
    p, e = portico()
    g = SimpleNamespace(valor=1.25, combinacao="B", avisos=())
    _crit(p, e, "p_delta_aplicar", "sempre")
    assert e7.avisos_do_gama_z(p, e, [g]) == []
    ruim = SimpleNamespace(valor=None, combinacao="C", avisos=("S6-GAMA-Z-INSTAVEL: ΔM ≥ M1",))
    assert [a.split(":")[0] for a in e7.avisos_do_gama_z(p, e, [g, ruim])] == ["PRE7-GAMA-Z-ACENTUADO"]


# --- quem segura o edifício e o relatório ---------------------------------------------------------------------------------------------
def test_aviso_sem_viga_engastada():
    p, e = portico()
    assert [(c, "nas duas direções" in t) for c, t in e7.avisos(e, p.criterios)] == [("PRE-23", True)]
    v = e.pavimentos[1].vigas[0]
    v.moldada_no_local = True
    [(codigo, texto)] = e7.avisos(e, p.criterios)
    assert codigo == "PRE-23" and texto.startswith("na direção Y")
    assert e7.avisos(portico(pm.MOLDADA_NO_LOCAL)[1]) == []
    # articulada nos dois lados de cada pilar, não segura; solta em um deles, segura
    v.articulacoes = [{"s": s, "lado": lado, "flexao": 0.0} for s, lado in ((0.0, "inicio"), (8.0, "fim"), (8.0, "inicio"), (16.0, "fim"))]
    assert "nas duas direções" in e7.avisos(e, p.criterios)[0][1]
    del v.articulacoes[1]
    assert e7.avisos(e, p.criterios)[0][1].startswith("na direção Y")


def test_baldrame_nao_segura_o_edificio_e_sem_vigas_tambem_avisa():
    p, e = portico()
    baldrame = el.Viga("VB1", b=0.2, h=0.4, pontos=[(0.0, 0.0), (16.0, 0.0)], moldada_no_local=True)
    e.pavimentos[0].vigas.append(baldrame)
    assert "nas duas direções" in e7.avisos(e, p.criterios)[0][1]
    for pav in e.pavimentos:
        pav.vigas.clear()
    assert [c for c, _t in e7.avisos(e, p.criterios)] == ["PRE-23"]


def test_baldrame_no_terreo_acima_da_fundacao_nao_segura():
    p, e = portico()
    e.pavimentos.insert(1, Pavimento("Térreo", 1.0, 3.0, "Tipo"))                              # Fundação 0, Térreo 1 e Cobertura 4 m
    e.pavimentos[1].vigas += [el.Viga(n, b=0.2, h=0.4, pontos=[(0.0, 0.0), q], moldada_no_local=True) for n, q in (("VB1", (16.0, 0.0)), ("VB2", (0.0, 5.0)))]
    assert "nas duas direções" in e7.avisos(e, p.criterios)[0][1]


@pytest.mark.parametrize("repeticoes, esperado", [(1, 0.40), (4, 0.55)])
def test_caixa_d_agua_nao_enrijece_o_pilar(repeticoes, esperado):
    """Lajes de 40 m² e 4 m² na caixa d'água: ela não conta no pilar, e o limite do deslocamento fica o mais rigoroso."""
    p, e = portico(repeticoes=repeticoes)
    e.pavimentos[1].lajes.append(_laje())
    e.pavimentos.append(Pavimento("Caixa d'água", 40.0, 3.0, "Cobertura", lajes=[el.Laje("L2", contorno=[(0, 0), (2, 0), (2, 2), (0, 2)])]))
    assert e7.redutor_dos_pilares(e, p.criterios) == esperado
    assert e7.limites_de_deslocamento(e, p.criterios).topo == 1200.0


def test_relatorio_usa_os_limites_do_pre_moldado():
    p, e = portico()
    e.vento.v0, e.vento.categoria, e.vento.classe, e.vento.excentricidade = 40.0, "II", "A", 0.0
    e.vento.casos = [CasoVento(0.0, ca=1.2)]
    _crit(p, e, "analise_acoes_horizontais", 1.0)
    rel = es.do_edificio(p, e)
    [d] = rel.deslocamentos
    v = d.verificacao
    assert v.limite_topo == pytest.approx(v.htot / 400.0) and v.pisos[0].limite == pytest.approx(v.pisos[0].altura / 400.0)
    textos = [n.texto for n in es.explicar_deslocamentos(d).percorrer()]
    assert "NBR 9062, 5.4.3.3, tabela 7, galpão" in textos[0] and any("limite hi/400" in t for t in textos)


def test_criterios_no_catalogo():
    for chave, valor in (("pre_moldados_inercia_pilares_ate_1", 0.40), ("pre_moldados_inercia_pilares_ate_4", 0.55),
                         ("pre_moldados_inercia_pilares_mais_4", 0.70), ("pre_moldados_inercia_vigas", 0.50), ("pre_moldados_inercia_lajes", 0.25)):
        assert cr.valor_efetivo(chave, [], "NBR 6118:2023").valor == valor
