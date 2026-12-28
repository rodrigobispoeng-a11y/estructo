"""Planta de cargas como a do TQS (13/12/2026): casos, combinações características, envoltórias e a tabela global.

Oráculos à mão: os nomes e fatores da lista de casos do TQS (ESPACIAL/PORLID2.DAT da EST-OP-VA, V26: «ELU1/PERMACID/
PP+PERM+ACID», «ELU1/ACIDCOMB/PP+PERM+ACID+0.6VENT1», «FX MAX-ELU1-…», curto «ELU1-FX MAX») e as reações sintéticas
somadas por superposição, calculadas no próprio teste.
"""
import math
from types import SimpleNamespace

import pytest

from estructo.analitico import combinacoes as cm
from estructo.fundacoes import planta_cargas as pc
from estructo.fundacoes.blocos.contrato import Esforcos
from estructo.unidades import KN_POR_TF


def _snap():
    casos = [SimpleNamespace(id=i, tipo="", psi=None) for i in ("PP", "Permanente", "Variável", "Vento 90° ")]
    casos[3] = SimpleNamespace(id="Vento 90°", tipo="vento", psi=(0.6, 0.3, 0.0))
    return SimpleNamespace(casos=casos)


def _combs():
    """As combinações últimas do gerador para PP, G, Q e um vento, com γ = 1,4 (ψ0 0,5 da Q e 0,6 do vento)."""
    E = "ELU"
    return [cm.CombinacaoAnalise("ELU1", E, (("PP", 1.4), ("Permanente", 1.4), ("Variável", 1.4))),
            cm.CombinacaoAnalise("ELU2", E, (("PP", 1.4), ("Permanente", 1.4), ("Variável", 1.4),
                                              ("Vento 90°", 1.4 * 0.6))),
            cm.CombinacaoAnalise("ELU3", E, (("PP", 1.4), ("Permanente", 1.4), ("Variável", 1.4 * 0.5),
                                              ("Vento 90°", 1.4))),
            cm.CombinacaoAnalise("ELU4", E, (("PP", 1.0), ("Permanente", 1.0), ("Vento 90°", 1.4))),
            cm.CombinacaoAnalise("ELU5 (permanentes favoráveis)", E, (("PP", 1.0), ("Permanente", 1.0))),
            cm.CombinacaoAnalise("ELU6", E, (("PP", 1.4), ("Permanente", 1.4))),
            cm.CombinacaoAnalise("CAR1", "característica", (("PP", 1.0), ("Permanente", 1.0), ("Variável", 1.0))),
            cm.CombinacaoAnalise("EXC1", E, (("PP", 1.2), ("Permanente", 1.2)))]


def test_casos_com_os_nomes_e_a_ordem_do_tqs():
    casos = pc.casos_da_planta(_snap(), _combs(), 1.4, 0.3)
    curtos = [c.curto for c in casos]
    assert curtos[:5] == ["TODAS", "PP", "PERM", "ACID", "VENT1"]
    assert casos[0].titulo == "Todas permanentes e acidentais dos pavimentos"
    assert casos[0].parcelas == (("PP", 1.0), ("Permanente", 1.0), ("Variável", 1.0))
    assert casos[4].titulo == "Vento (1) 90°"
    combs = [c for c in casos if c.tipo == "combinação"]
    # ELU ÷ 1,4; sem a favorável (D-2262) nem a excepcional; ELU4 (G·1,0 + vento·1,4) ÷ 1,4 = 0,71 G
    assert [c.titulo for c in combs] == [
        "ELU1/PERMACID/PP+PERM+ACID",
        "ELU1/ACIDCOMB/PP+PERM+ACID+0.6VENT1",
        "ELU1/ACIDCOMB/PP+PERM+0.5ACID+VENT1",
        "ELU1/ACIDCOMB/0.71PP+0.71PERM+VENT1",
        "ELU1/PERM/PP+PERM",
        "FOGO/PERMVAR/PP+PERM+0.3ACID",
        "COMBFLU/COMBFLU/PP+PERM+0.3ACID"]
    assert dict(combs[1].parcelas)["Vento 90°"] == pytest.approx(0.6)
    env = [c for c in casos if c.tipo == "envoltória"]
    assert len(env) == 4 * 12
    assert env[0].curto == "ELU1-FX MAX"
    assert env[0].titulo == "FX MAX-ELU1-Verificações de estado limite último - Vigas e lajes"
    assert env[6].curto == "ELU1-FX MIN"
    assert env[12].titulo == "FX MAX-ELU2-Verificações de estado limite último - Pilares e fundações"
    assert [c.numero for c in casos] == list(range(1, len(casos) + 1))


def test_vtn_repete_os_verticais_e_as_combinacoes():
    casos = pc.casos_da_planta(_snap(), _combs(), 1.4, 0.3, com_vtn=True)
    curtos = [c.curto for c in casos if c.tipo == "caso"]
    assert curtos == ["TODAS", "PP", "PERM", "ACID", "VENT1", "TODAS_V", "PP_V", "PERM_V", "ACID_V"]
    v = next(c for c in casos if c.curto == "PP_V")
    assert v.titulo == "Peso Próprio - VTN" and v.vtn
    assert sum(1 for c in casos if c.tipo == "combinação" and c.vtn) == 7


# reações sintéticas por caso (kN, kN·m) em dois pilares: Esforcos(N, Vx, Vy, Mx, My, T)
_POR_CASO = {"PP": {"p1": (100, 0, 0, 0, 0, 0), "p2": (50, 0, 0, 0, 0, 0)},
             "Permanente": {"p1": (60, 1, 0, 2, 0, 0), "p2": (40, 0, 0, 0, 0, 0)},
             "Variável": {"p1": (40, 0, 0, 1, 0, 0), "p2": (30, 0, 0, 0, 0, 0)},
             "Vento 90°": {"p1": (-20, 0, 5, -10, 0, 0), "p2": (20, 0, 5, 10, 0, 0)}}


def _acoes(_snap, _res, combs, segunda_ordem=None):
    saida = {}
    for c in combs:
        por = {}
        for p in ("p1", "p2"):
            v = [sum(f * _POR_CASO[k][p][i] for k, f in c.parcelas) for i in range(6)]
            por[p] = Esforcos(*v)
        saida[c.nome] = por
    return saida


def test_envoltoria_pega_o_extremo_com_os_concomitantes(monkeypatch):
    monkeypatch.setattr(cm, "acoes_na_fundacao", _acoes)
    casos = pc.casos_da_planta(_snap(), _combs(), 1.4, 0.3)
    r = pc.reacoes_por_caso(None, {k: None for k in _POR_CASO}, casos)
    # TODAS do p1 = 100 + 60 + 40 = 200 kN
    assert r["TODAS"]["p1"][2] == pytest.approx(200 / KN_POR_TF)
    # FZ do p1 nas combinações do ELU1 (à mão): PERMACID 200; +0.6VENT1 200 − 12 = 188; 0.5ACID+VENT1
    #   100 + 60 + 20 − 20 = 160; 0.71(PP+PERM)+VENT1 160/1,4 − 20 = 94,3 (a menor); PERM 160. A maior é 200
    fz = r["ELU1-FZ MAX"]["p1"]
    assert fz[2] == pytest.approx(200 / KN_POR_TF)
    assert r["ELU1-FZ MIN"]["p1"][2] == pytest.approx((160 / 1.4 - 20) / KN_POR_TF)
    # MX MIN do p1: PP+PERM+0.5ACID+VENT1 = 2 + 0,5 − 10 = −7,5; 0,71·2 − 10 = −8,57 (a menor), concomitantes dela
    mx = r["ELU1-MX MIN"]["p1"]
    assert mx[3] == pytest.approx((2 / 1.4 - 10) / KN_POR_TF)
    assert mx[2] == pytest.approx((160 / 1.4 - 20) / KN_POR_TF)          # FZ concomitante
    assert mx[1] == pytest.approx(5 / KN_POR_TF)                          # FY concomitante
    # sem ACID_R e sem o pórtico das fundações, o ELU2 é o ELU1
    assert r["ELU2-FZ MAX"] == r["ELU1-FZ MAX"]
    # FOGO = PP + PERM + 0,3 ACID (ψ2 do critério) = 100 + 60 + 12 = 172
    assert r["FOGO-FZ MAX"]["p1"][2] == pytest.approx(172 / KN_POR_TF)


def _edificio(bloco_com_os_dois=False):
    pilares = [SimpleNamespace(id="p2", nome="P2", angulo=0.0, nasce_pavimento_id="f", x=2.0, y=0.0),
               SimpleNamespace(id="p1", nome="P1", angulo=math.pi / 2, nasce_pavimento_id="f", x=0.0, y=0.0)]
    if bloco_com_os_dois:      # bloco 3 × 1 m com o centro em (1, 0)
        blocos = [SimpleNamespace(nome="B1", pilares=["p1", "p2"], origem=(-0.5, -0.5), angulo=0.0,
                                  contorno=[(0, 0), (3, 0), (3, 1), (0, 1)])]
    else:
        blocos = [SimpleNamespace(nome="B1", pilares=["p1"]), SimpleNamespace(nome="B2", pilares=["p2"])]
    return SimpleNamespace(pilares=pilares, pavimentos=[SimpleNamespace(id="f", blocos=blocos, sapatas=[])], conjuntos_metalicos=[])


def test_linhas_com_majorador_modulo_e_sistema_local(monkeypatch):
    monkeypatch.setattr(cm, "acoes_na_fundacao", _acoes)
    casos = pc.casos_da_planta(_snap(), _combs(), 1.4, 0.3)
    r = pc.reacoes_por_caso(None, {k: None for k in _POR_CASO}, casos)
    op = pc.OpcoesPlantaCargas(selecao={"VENT1": ["FY"]}, majorador=1.1, modulo=True, sistema="local")
    escolhidos, linhas = pc.linhas_da_tabela(_edificio(), r, op, casos)
    assert escolhidos == ["VENT1"]
    assert [ln.elemento for ln in linhas] == ["B1", "B2"]                  # ordem natural
    v = linhas[0].valores["VENT1"]
    # p1 girado 90°: FX local = FY global = 5; FY local = −FX global = 0; MX local = MY = 0; MY local = −MX = 10
    assert v[0] == pytest.approx(5 / KN_POR_TF * 1.1)
    assert v[4] == pytest.approx(10 / KN_POR_TF * 1.1)
    assert v[2] == pytest.approx(20 / KN_POR_TF * 1.1)                    # |−20| em módulo


def test_bloco_de_dois_pilares_numa_linha_somado_no_centro(monkeypatch):
    monkeypatch.setattr(cm, "acoes_na_fundacao", _acoes)
    casos = pc.casos_da_planta(_snap(), _combs(), 1.4, 0.3)
    ed = _edificio(bloco_com_os_dois=True)
    agrupar, primeiros = pc.agrupador(ed, ["p1", "p2"])
    r = pc.reacoes_por_caso(None, {k: None for k in _POR_CASO}, casos, agrupar=agrupar)
    op = pc.OpcoesPlantaCargas(selecao={"TODAS": ["FZ", "MY"], "ELU1-MY MAX": ["MY"]})
    _esc, linhas = pc.linhas_da_tabela(ed, r, op, casos, primeiros)
    assert [ln.elemento for ln in linhas] == ["B1"]
    # TODAS: p1 (x = 0) 200 kN, MX 3; p2 (x = 2) 120 kN. Centro em x = 1: MY = Σ dx·FZ = −1·200 + 1·120 = −80
    v = linhas[0].valores["TODAS"]
    assert v[2] == pytest.approx(320 / KN_POR_TF)
    assert v[4] == pytest.approx(-80 / KN_POR_TF)
    assert v[3] == pytest.approx(3 / KN_POR_TF)
    # envoltória do bloco (não de cada pilar): MY no centro por combinação, à mão (vento: p1 −20, p2 +20 → +40):
    #   PERMACID −80; +0.6VENT1 −80 + 24 = −56; 0.5ACID+VENT1 = −160 + 125 = −35;
    #   0.71(PP+PERM)+VENT1 = −(160/1,4 − 20) + (90/1,4 + 20) = −14,29 (a maior); PERM −160 + 90 = −70
    assert linhas[0].valores["ELU1-MY MAX"][4] == pytest.approx((-(160 / 1.4 - 20) + (90 / 1.4 + 20)) / KN_POR_TF)


def test_opcoes_guardam_so_o_que_difere():
    op = pc.OpcoesPlantaCargas()
    assert op.como_dict() == {}
    assert set(op.selecao) == {"ELU2-FZ MAX", "ELU2-MX MAX", "ELU2-MY MAX", "ELU2-FZ MIN", "ELU2-MX MIN",
                               "ELU2-MY MIN"}
    op2 = pc.OpcoesPlantaCargas(escala=75.0, sistema="local")
    assert op2.como_dict() == {"escala": 75.0, "sistema": "local"}
    assert pc.OpcoesPlantaCargas.de_dict({"escala": 75.0, "desconhecida": 1}).escala == 75.0


def test_tabela_desenhada_no_formato_do_porlid():
    from estructo.desenho import planta_cargas_desenho as pcd
    casos = pc.casos_da_planta(_snap(), _combs(), 1.4, 0.3)
    op = pc.OpcoesPlantaCargas()
    linhas = [pc.LinhaPlanta("B1", "p1", {k: (0.0, 0.0, 12.345, -0.004, 1.0, 0.0) for k in op.selecao})]
    escolhidos = [c.curto for c in casos if c.curto in op.selecao]
    def largura(op):
        tr = pcd.tracos_da_tabela(casos, escolhidos, linhas, op, 50)
        xs = [x for t in tr if t.tipo == "linha" for anel in t.pontos for x, _y in anel]
        return (max(xs) - min(xs)) * 1000 / 50, tr
    # padrão (Eng. Rodrigo, 13/12/2026): os casos crescem na horizontal, 12 mm de Elem + 6 casos × 3 × 18 mm = 336 mm
    w, tr = largura(op)
    assert w == pytest.approx(336.0)
    # empilhados: 12 mm de Elem + 3 casos × 3 componentes × 18 mm = 174 mm (o ~174 mm medido na entrega 002 da OBRA-1)
    assert largura(pc.OpcoesPlantaCargas(crescimento="empilhado"))[0] == pytest.approx(174.0)
    textos = [t.texto for t in tr if t.tipo == "texto"]
    assert "12.35" in textos and "0.00" in textos and "-0.00" not in textos
    assert textos.count("Fz") == 6 and textos.count("tfm") == 12
    assert not any("SÉRIES" in t for t in textos)          # as observações são o detalhe típico, embaixo


def test_documento_da_tabela_para_a_folha():
    from estructo.desenho import documento as dd
    from estructo.desenho import planta_cargas_desenho as pcd
    casos = pc.casos_da_planta(_snap(), _combs(), 1.4, 0.3)
    op = pc.OpcoesPlantaCargas(selecao={"TODAS": ["FZ"]})
    linhas = [pc.LinhaPlanta("B1", "p1", {"TODAS": (0, 0, 20.4, 0, 0, 0)})]
    doc = pcd.documento(SimpleNamespace(config_dwg={}, esquema_plotagem={}), "f", casos, ["TODAS"], linhas, op)
    assert doc.tipo == pcd.TIPO_PLANTA_CARGAS and doc.escala == 50 and doc.pavimento_id == "f"
    assert not dd.validar(doc)
    cx = dd.caixa(doc)
    # 12 mm de Elem + 18 mm de Fz = 30 mm; o título «TABELA GERAL DE CARGAS» é mais largo e a moldura dele cresce
    titulo = pcd._largura(pcd.TITULO, pcd.TITULO_TABELA_MM) + 4.0
    assert titulo > 30.0 and (cx[2] - cx[0]) * 1000 / 50 == pytest.approx(titulo, abs=0.05)
    assert doc.aplicacao["series"] == 1


def test_observacoes_como_detalhe_tipico_com_as_series(monkeypatch):
    from estructo.desenho import gerar_folhas as gf
    from estructo.desenho import tipico_obs_tabela_cargas as to
    from estructo.modelo.pranchas import CriteriosPranchas
    det = to.detalhe()
    textos = [a.texto for a in det.anotacoes if a.texto]
    assert "OBSERVAÇÕES IMPORTANTES:" in textos and "(VISTA EM PLANTA)" in textos
    assert any("{SERIES_TABELA_CARGAS}" in t for t in textos)
    monkeypatch.setattr(gf, "_tipicos_por_nome", lambda: {to.NOME: det})
    tabela = SimpleNamespace(id="t", pavimento_id="f", aplicacao={"series": 6})
    obs = gf.observacoes_da_tabela_de_cargas(tabela, CriteriosPranchas())
    assert len(obs) == 1 and obs[0].tipo == "detalhe_tipico" and obs[0].pavimento_id == "f"
    assert obs[0].aplicacao == {"tipo": gf.TIPO_OBS_TABELA_CARGAS, "tabela": "t"}
    textos = [o.anotacao.texto for o in obs[0].objetos if o.anotacao is not None and o.anotacao.texto]
    assert any(t.startswith("2) AS TABELAS POSSUEM 6 SÉRIES") for t in textos)
    assert not gf._escolhido_pelo_usuario(obs[0])           # não segura os típicos de fôrmas da folha
    assert gf.observacoes_da_tabela_de_cargas(tabela, CriteriosPranchas(tipicos_tabela_cargas=[])) == []


def test_janela_escolhe_casos_e_componentes(qapp):
    from estructo_ui.janelas.planta_cargas import COL_COMP0, COL_SEL, JanelaPlantaCargas
    casos = pc.casos_da_planta(_snap(), _combs(), 1.4, 0.3)
    j = JanelaPlantaCargas(casos, pc.OpcoesPlantaCargas())
    assert j.opcoes().como_dict() == {}
    i = next(k for k, c in enumerate(casos) if c.curto == "VENT1")
    j._clicou(i, COL_SEL)                                   # liga com Fz, Mx e My
    j._clicou(i, COL_COMP0 + pc.COMPONENTES.index("FX"))    # e o Fx
    assert j.opcoes().selecao["VENT1"] == ["FX", "FZ", "MX", "MY"]
    j._cabecalho(COL_COMP0 + pc.COMPONENTES.index("MY"))    # «X» do My: sai de todos os escolhidos
    assert all("MY" not in v for v in j.opcoes().selecao.values())
    j.empilhados.setChecked(True)
    assert j.opcoes().crescimento == "empilhado"
    j.reinicializar()
    assert j.opcoes().como_dict() == {} and j.horizontal.isChecked()
    j.deleteLater()
