"""PC.4: a planta de cargas pela NBR 6122 (PORLID2 do TQS): grupos sem vento, vento não principal e vento principal.

Oráculo à mão, com as reações sintéticas do `test_planta_cargas` (pilar p1, kN e kN·m): PP N 100; permanente N 60, Fx 1,
Mx 2; variável N 40, Mx 1; vento N −20, Fy 5, Mx −10. A regra dos grupos vem do PORLID2 de duas obras de teste no TQS V26
(D-2265): 0,6·VENT no Grupo B, 1,0·VENT no Grupo C, FOGO e COMBFLU fora.
"""
import math
from types import SimpleNamespace

import pytest

from estructo.analitico import combinacoes as cm
from estructo.fundacoes import planta_cargas as pc
from estructo.fundacoes import planta_cargas_6122 as p6
from estructo.unidades import KN_POR_TF
from tests.test_planta_cargas import _POR_CASO, _acoes, _combs, _edificio, _snap

SERVICO = [cm.CombinacaoAnalise("FREQ1", "frequente", (("PP", 1.0), ("Permanente", 1.0), ("Variável", 0.7))),
           cm.CombinacaoAnalise("FREQ2", "frequente", (("PP", 1.0), ("Permanente", 1.0), ("Variável", 0.6),
                                                       ("Vento 90°", 0.3))),
           cm.CombinacaoAnalise("QP1", "quase permanente", (("PP", 1.0), ("Permanente", 1.0), ("Variável", 0.6)))]


def _planta(monkeypatch, **opcoes):
    monkeypatch.setattr(cm, "acoes_na_fundacao", _acoes)
    combs = _combs() + SERVICO
    casos = pc.casos_da_planta(_snap(), combs, 1.4, 0.3)
    monkeypatch.setattr(cm, "posicoes_das_bases", lambda _snap: {})
    portico = (_snap(), {k: None for k in _POR_CASO}, combs, [])
    op = pc.OpcoesPlantaCargas(modelo="nbr6122", **opcoes)
    return op, *p6.processar(_edificio(), portico, op, casos, combs, 1.4)


def _valor(linhas, serie, componente):
    return linhas[0].valores[serie][pc.COMPONENTES.index(componente)] * KN_POR_TF


def test_estrutura_fixa_da_planta(monkeypatch):
    _op, series, chaves, linhas = _planta(monkeypatch)
    titulos = {}
    for s in series:
        titulos.setdefault(s.grupo, []).append(s.titulo)
    dez = [f"{c} {e}" for c in ("Fz", "Fx", "Fy", "Mx", "My") for e in ("Máximo", "Mínimo")]
    assert titulos == {"ELU/A": ["Fz Máximo", "Fz Mínimo"], "ELU/B": dez, "ELU/C": dez}
    assert chaves == [s.curto for s in series]
    assert [ln.elemento for ln in linhas] == ["B1", "B2"]


def test_extremos_de_calculo_com_os_concomitantes(monkeypatch):
    _op, _s, _c, linhas = _planta(monkeypatch)
    # A (sem vento): PP+PERM+ACID = 200 e PP+PERM = 160, × 1,4
    assert _valor(linhas, "6122/ELU/A/FZ MAX", "FZ") == pytest.approx(1.4 * 200)
    assert _valor(linhas, "6122/ELU/A/FZ MAX", "MX") == pytest.approx(1.4 * 3)
    assert _valor(linhas, "6122/ELU/A/FZ MIN", "FZ") == pytest.approx(1.4 * 160)
    # B: só PP+PERM+ACID+0.6VENT1: FZ 200 − 12, FY 3, MX 3 − 6
    for serie in ("FZ MAX", "FZ MIN", "MX MIN"):
        assert _valor(linhas, f"6122/ELU/B/{serie}", "FZ") == pytest.approx(1.4 * 188)
        assert _valor(linhas, f"6122/ELU/B/{serie}", "FY") == pytest.approx(1.4 * 3)
        assert _valor(linhas, f"6122/ELU/B/{serie}", "MX") == pytest.approx(1.4 * -3)
    # C: 1,4·(PP+PERM+0,5ACID+VENT1) = 224, MX −10,5; 1,0·(PP+PERM)+1,4·VENT1 = 160 − 28 = 132, MX 2 − 14 = −12
    assert _valor(linhas, "6122/ELU/C/FZ MAX", "FZ") == pytest.approx(224)
    assert _valor(linhas, "6122/ELU/C/FZ MAX", "MX") == pytest.approx(-10.5)
    assert _valor(linhas, "6122/ELU/C/FZ MIN", "FZ") == pytest.approx(132)
    assert _valor(linhas, "6122/ELU/C/MX MIN", "MX") == pytest.approx(-12)
    assert _valor(linhas, "6122/ELU/C/MX MIN", "FZ") == pytest.approx(132)
    assert linhas[0].combinacoes["6122/ELU/C/MX MIN"].titulo == "ELU1/ACIDCOMB/0.71PP+0.71PERM+VENT1"


def test_caracteristicos_sem_o_gama_f_e_majorador(monkeypatch):
    op, _s, _c, linhas = _planta(monkeypatch, valores="caracteristico", majorador=1.1)
    assert _valor(linhas, "6122/ELU/A/FZ MAX", "FZ") == pytest.approx(1.1 * 200)
    assert "CARACTERÍSTICOS" in p6.nota_dos_valores(op, 1.4) and "1,40" in p6.nota_dos_valores(op, 1.4)


def test_plantas_els_com_o_gama_f_so_nos_valores_de_calculo_e_sem_grupo_vazio(monkeypatch):
    _op, _s, _c, linhas = _planta(monkeypatch, els=["frequente"])
    assert _valor(linhas, "6122/frequente/A/FZ MAX", "FZ") == pytest.approx(1.4 * 188)       # como o TQS (D-2266)
    _op, series, _c, linhas = _planta(monkeypatch, els=["frequente", "quase permanente"], valores="caracteristico")
    grupos = list(dict.fromkeys(s.grupo for s in series))
    assert grupos == ["ELU/A", "ELU/B", "ELU/C", "quase permanente/A", "frequente/A", "frequente/C"]
    assert _valor(linhas, "6122/frequente/A/FZ MAX", "FZ") == pytest.approx(160 + 0.7 * 40)
    # o vento da frequente só entra como principal (ψ1 = 0,3): Grupo C, 160 + 24 − 6
    assert _valor(linhas, "6122/frequente/C/FZ MAX", "FZ") == pytest.approx(178)
    assert _valor(linhas, "6122/quase permanente/A/FZ MIN", "FZ") == pytest.approx(184)


def test_grupo_do_vento():
    tipos = {"G": "permanente", "Q": "variável", "V": "vento", "D": "desaprumo"}
    assert p6.grupo_do_vento((("G", 1.0), ("Q", 1.0)), tipos) == "A"
    assert p6.grupo_do_vento((("G", 1.0), ("Q", 1.0), ("V", 0.6)), tipos) == "B"
    assert p6.grupo_do_vento((("G", 1.0), ("Q", 0.8), ("V", 1.4 / 1.4)), tipos) == "C"
    assert p6.grupo_do_vento((("G", 1.0), ("D", 1.0)), tipos) == "C"
    assert p6.grupo_do_vento((("G", 1.0), ("Q", 0.3), ("V", 0.3)), tipos, "característica") == "B"


def test_sobrecarga_reduzida_usa_as_combinacoes_do_elu2_e_as_do_vtn():
    tipos = {"PP": "permanente"}
    casos = [pc.CasoPlanta(n, k, k, "combinação", (("PP", 1.0),), grupo=g, vtn=v)
             for n, (k, g, v) in enumerate([("a", "ELU1", False), ("b", "ELU2", False), ("b_V", "ELU2", True)], 1)]
    por = {"a": {"B1": (0, 0, 999, 0, 0, 0)}, "b": {"B1": (0, 0, 10, 0, 0, 0)}, "b_V": {"B1": (0, 0, 12, 0, 0, 0)}}
    r = p6.extremos(por, {"ELU1": ["a"], "ELU2": ["b", "b_V"]}, casos, tipos)
    assert r["6122/ELU/A/FZ MAX"]["B1"][0][2] == 12 and r["6122/ELU/A/FZ MAX"]["B1"][1].vtn
    assert r["6122/ELU/A/FZ MIN"]["B1"][0][2] == 10


def test_o_elu2_leva_tambem_as_combinacoes_so_de_permanentes(monkeypatch):
    # com a sobrecarga reduzida, o Fz mínimo sem vento é o das permanentes (ELU2/PERM do TQS na obra com ACID_R)
    from estructo.analitico import sobrecarga_reduzida as sr
    from estructo.fundacoes.blocos import cargas as cb
    snap = SimpleNamespace(casos=[SimpleNamespace(id=c, tipo=t) for c, t in (
        ("PP", "permanente"), ("Permanente", "permanente"), ("Variável", "variável"), (sr.CASO, "variável reduzida"),
        ("Vento 0°", "vento"))])
    G, Q = (("PP", 1.4), ("Permanente", 1.4)), ("Variável", 1.4)
    combs = [cm.CombinacaoAnalise("ELU1", cb.ELU, G), cm.CombinacaoAnalise("ELU4", cb.ELU, (*G, ("Vento 0°", 1.4))), cm.CombinacaoAnalise("ELU2", cb.ELU, (*G, Q))]
    monkeypatch.setattr(sr, "combinacoes_de_pilares", lambda _s, cs: [
        cs[0], cs[1], cm.CombinacaoAnalise("ELU3", cb.ELU, (*G, (sr.CASO, 1.4)))])
    casos = pc.casos_da_planta(snap, combs, 1.4, 0.3)
    assert {c.parcelas for c in casos if c.grupo == "ELU2" and c.tipo == "combinação"} == {
        (("PP", 1.0), ("Permanente", 1.0)), (("PP", 1.0), ("Permanente", 1.0), ("Vento 0°", 1.0)), (("PP", 1.0), ("Permanente", 1.0), (sr.CASO, 1.0))}


def _largura_e_textos(op, series, linhas):
    from estructo.desenho import planta_cargas_6122_desenho as p6d
    tr = p6d.tracos(series, linhas, op, 50)
    xs = [x for t in tr if t.tipo == "linha" for anel in t.pontos for x, _y in anel]
    return (max(xs) - min(xs)) * 1000 / 50, [t for t in tr if t.tipo == "texto"]


def test_desenho_com_os_tres_grupos(monkeypatch):
    op, series, _c, linhas = _planta(monkeypatch)
    w, textos = _largura_e_textos(op, series, linhas)
    t = [x.texto for x in textos]
    assert [x for x in t if x in p6.GRUPOS.values()] == list(p6.GRUPOS.values())
    assert t.count("Fz (tf)") == 22 and t.count("My (tfm)") == 22            # 2 + 10 + 10 séries
    assert "VALORES DE CÁLCULO (USADO GAMA F = 1,40)" in t
    op.crescimento = "empilhado"
    assert _largura_e_textos(op, series, linhas)[0] < w / 2                  # 4 séries por fileira em vez de 10


def test_documento_e_observacoes_sem_dizer_caracteristicos(monkeypatch):
    from estructo.desenho import documento as dd
    from estructo.desenho import gerar_folhas as gf
    from estructo.desenho import planta_cargas_desenho as pcd
    from estructo.desenho import tipico_obs_tabela_cargas as to
    from estructo.modelo.pranchas import CriteriosPranchas
    op, series, chaves, linhas = _planta(monkeypatch)
    doc = pcd.documento(SimpleNamespace(config_dwg={}, esquema_plotagem={}), "f", series, chaves, linhas, op)
    assert doc.tipo == pcd.TIPO_PLANTA_CARGAS and not dd.validar(doc) and doc.aplicacao["series"] == 22
    monkeypatch.setattr(gf, "_tipicos_por_nome", lambda: {to.NOME: to.detalhe()})
    obs = gf.observacoes_da_tabela_de_cargas(doc, CriteriosPranchas())
    textos = [o.anotacao.texto for o in obs[0].objetos if o.anotacao is not None and o.anotacao.texto]
    assert not any("CARACTERÍSTICOS" in t for t in textos) and any("CONFORME O TÍTULO" in t for t in textos)


def test_opcoes_antigas_continuam_na_tabela_geral():
    assert pc.OpcoesPlantaCargas.de_dict({"escala": 75.0}).modelo == "geral"
    op = pc.OpcoesPlantaCargas(modelo="nbr6122", els=["frequente"])
    assert pc.OpcoesPlantaCargas.de_dict(op.como_dict()) == op


def test_janela_troca_para_a_nbr6122(qapp):
    from estructo_ui.janelas.planta_cargas import JanelaPlantaCargas
    j = JanelaPlantaCargas(pc.casos_da_planta(_snap(), _combs(), 1.4, 0.3), pc.OpcoesPlantaCargas())
    assert j.nbr6122.isHidden() and not j.tabela.isHidden() and j.opcoes().como_dict() == {}
    j.modelo_6122.setChecked(True)
    assert j.tabela.isHidden() and not j.nbr6122.isHidden() and j.calculo.isChecked()
    j.caracteristico.setChecked(True)
    j.els["frequente"].setChecked(True)
    op = j.opcoes()
    assert (op.modelo, op.valores, op.els) == ("nbr6122", "caracteristico", ["frequente"])
    j.reinicializar()
    assert j.opcoes().como_dict() == {}
    j.deleteLater()


def test_um_pilar_fora_do_centro_da_sapata_sai_no_centro_dela():
    # P1 com o centroide em (0,2; 0,1) e a sapata 1 × 1 centrada em (0,5; 0,5): 100 kN para baixo em r = (−0,3; −0,4)
    # do centro: MX = 5 − (−0,4)·100 = 45 e MY = 7 + (−0,3)·100 = −23; as forças ficam
    sapata = SimpleNamespace(nome="S1", pilares=["p1"], origem=(0.0, 0.0), angulo=0.0,
                             contorno=[(0, 0), (1, 0), (1, 1), (0, 1)])
    ed = SimpleNamespace(pilares=[SimpleNamespace(id="p1", nome="P1", angulo=0.0, nasce_pavimento_id="f", x=0.5, y=0.5)],
                         pavimentos=[SimpleNamespace(id="f", blocos=[], sapatas=[sapata])])
    agrupar, _p = pc.agrupador(ed, ["p1"], {"p1": (0.2, 0.1)})
    assert agrupar({"p1": (1.0, 2.0, 100.0, 5.0, 7.0, 0.0)})["S1"] == pytest.approx((1, 2, 100, 45, -23, -0.2))


def test_centro_da_fundacao_em_l_e_o_centroide_da_area():
    # L de 2 × 2 com abas de 1: (3 quadrados de lado 1 com centros (0,5; 0,5), (1,5; 0,5) e (0,5; 1,5)) → 5/6; girado
    # de 90° em torno da origem (10; 20): (10 − 5/6; 20 + 5/6)
    contorno = [(0, 0), (2, 0), (2, 1), (1, 1), (1, 2), (0, 2)]
    f = SimpleNamespace(contorno=contorno, origem=(0.0, 0.0), angulo=0.0)
    assert pc._centro_da_fundacao(f) == pytest.approx((5 / 6, 5 / 6))
    f = SimpleNamespace(contorno=contorno, origem=(10.0, 20.0), angulo=math.pi / 2)
    assert pc._centro_da_fundacao(f) == pytest.approx((10 - 5 / 6, 20 + 5 / 6))


def test_casos_com_o_mesmo_comeco_tem_nomes_diferentes():
    assert [c for c, _t in pc._curtos(["Empuxo solo A", "Empuxo solo B"]).values()] == ["EMPUXO_S", "EMPUXO_2"]


@pytest.mark.parametrize("no_unico", [1.0, 0.0])
def test_portico_real_soma_no_centro_do_bloco(no_unico):
    # oráculo 2 do D-1964: 10 kN em +x a 3 m da base; no centro do bloco, |FX| = 10, |MY| = 30 e o resto zero, com um
    # apoio por bloco e com um por pilar (o binário de FZ dos dois pilares, a 2 m, entra no MY)
    from tests.test_portico_bloco_no_unico_d1964 import _gerar
    s, _r, acoes, p1, p2 = _gerar(no_unico)
    bases = cm.posicoes_das_bases(s)
    assert bases[p1.id] == pytest.approx((0, 0)) and bases[p2.id] == pytest.approx((2, 0))
    bloco = SimpleNamespace(nome="B1", pilares=[p1.id, p2.id], origem=(1.0, 0.0), angulo=0.0,
                            contorno=[(-1.4, -0.5), (1.4, -0.5), (1.4, 0.5), (-1.4, 0.5)])
    ed = SimpleNamespace(pilares=[p1, p2], pavimentos=[SimpleNamespace(
        id=p1.nasce_pavimento_id, blocos=[bloco], sapatas=[])])
    agrupar, _p = pc.agrupador(ed, [p1.id, p2.id], bases)
    v = agrupar({p: pc._vetor(e) for p, e in acoes.items()})["B1"]
    assert [abs(x) * KN_POR_TF for x in v] == pytest.approx([10, 0, 0, 0, 30, 0], abs=1e-6) and v[0] * v[4] > 0
