"""MET.25: chapas, parafusos e soldas; peças simples × compostas e peças individuais × conjuntos de fábrica.

Contas à mão com o galpão da MET.20c (pilares HP 250 × 62,0: h = 246, bf = 256, tf = 10,7, tw = 10,5 mm; aço a 7.850 kg/m³).
"""
from __future__ import annotations

import math

import pytest
from test_vistas_de_trabalho_met20c import _galpao

from estructo.aco import conjuntos_soldados as cs
from estructo.aco import fabricacao as fb
from estructo.aplicacoes import lancar_pecas as lp
from estructo.aplicacoes import pecas_e_conjuntos as pc
from estructo.aplicacoes import vista_de_trabalho as av
from estructo.geometria import pecas_de_aco as pa
from estructo.geometria.solidos import solidos_do_edificio
from estructo.modelo import barras_metalicas as bm
from estructo.modelo import comandos as cm
from estructo.modelo import pecas_soldadas as ps
from estructo.modelo import vistas_trabalho as vt


@pytest.fixture
def obra():
    p, e = _galpao()
    vista = next(v for v in vt.prontas(e) if v.grupo == vt.ALINHAMENTO)      # P1, P2, P3; quem olha está em y < 0
    return p, e, cm.Historico(p), vista


def _chapa(obra, a, b, **valores):
    _p, e, h, v = obra
    feito = lp.chapa(e, v, lp.retangulo(a, b), lp.ValoresDaChapa(**valores))
    h.executar(feito.diferenca)
    return next(c for c in e.chapas_metalicas if c.id == feito.ids[0])


# --- lançamento ---------------------------------------------------------------------------------------------------------
def test_chapa_na_face_do_pilar_nasce_soldada_e_desfaz_junto(obra):
    _p, e, h, _v = obra
    c = _chapa(obra, (-0.1, 1.0), (0.1, 1.3), espessura=12.5, onde=lp.FACE_DA_FRENTE)
    assert c.origem == pytest.approx((-0.1, -0.123, 1.0))                    # a face da mesa está a h/2 = 123 mm do eixo
    assert c.faixa == pytest.approx((0.0, 0.0125))                           # e a chapa vai dali para fora
    [s] = e.soldas_metalicas
    assert (s.principal, s.secundarias, s.uniao) == (e.pilares[0].id, [c.id], ps.FABRICA)
    h.desfazer()
    assert not e.chapas_metalicas and not e.soldas_metalicas                 # uma ação só


def test_chapa_que_nao_encosta_fica_solta(obra):
    _p, e, _h, _v = obra
    _chapa(obra, (2.0, 0.5), (2.3, 0.8))
    assert not e.soldas_metalicas


def test_sem_peca_para_encostar_recusa(obra):
    _p, e, _h, v = obra
    with pytest.raises(cm.ComandoRecusado, match="não há peça"):
        lp.chapa(e, v, lp.retangulo((2.0, 0.5), (2.3, 0.8)), lp.ValoresDaChapa(onde=lp.FACE_DE_TRAS))
    with pytest.raises(cm.ComandoRecusado, match="não há peça"):
        lp.parafusos(e, v, (2.0, 0.5), lp.ValoresDosParafusos())


def test_parafusos_furam_a_chapa_e_a_mesa(obra):
    _p, e, h, v = obra
    c = _chapa(obra, (-0.11, 1.0), (0.11, 1.4), espessura=12.5, onde=lp.FACE_DA_FRENTE)
    feito = lp.parafusos(e, v, (0.0, 1.2), lp.ValoresDosParafusos(linhas=3, passo_v=0.1, passo_h=0.13, onde=lp.FACE_DA_FRENTE))
    h.executar(feito.diferenca)
    pegas = pa.pegas(e, e.parafusos_metalicos[0])
    assert len(pegas) == 6
    assert all(g.espessura == pytest.approx(0.0125 + 0.0107) and set(g.ids) == {c.id, e.pilares[0].id} for g in pegas)
    # pega 23,2 mm: o parafuso é o comercial da MET.22 para a mesma pega
    assert {pa.comprimento(e.parafusos_metalicos[0], g.espessura) for g in pegas} == {fb.comprimento_do_parafuso('3/4"', 23.2)}
    furos = sorted(pa.furos_da_chapa(e, c))
    assert [c for f in furos for c in f[:2]] == pytest.approx([c for x in (0.045, 0.175) for y in (0.1, 0.2, 0.3) for c in (x, y)])
    assert {f[2] for f in furos} == {fb.PARAFUSOS['3/4"'][1]}
    # o sólido desconta os furos: 220 × 400 × 12,5 menos seis discos
    d = fb.PARAFUSOS['3/4"'][1] / 1000
    [s] = solidos_do_edificio(e)[c.id]
    assert s.volume == pytest.approx((0.22 * 0.40 - 6 * math.pi * d * d / 4) * 0.0125, rel=1e-6)


# --- classes e conjuntos ------------------------------------------------------------------------------------------------
def test_simples_composta_individual_e_conjunto(obra):
    _p, e, h, _v = obra
    a = _chapa(obra, (2.0, 0.5), (2.3, 0.8), soldar=False)
    b = _chapa(obra, (3.0, 0.5), (3.3, 0.8), soldar=False)
    h.executar(cm.criar(e, bm.BarraMetalica("B1", inicio=(0, 2, 1), fim=(6, 2, 1), perfil="CS 150 × 25")))
    barra = e.barras_metalicas[0].id
    assert ps.classe(e, a.id) == ps.SIMPLES and ps.classe(e, e.pilares[0].id) == ps.SIMPLES
    assert ps.classe(e, barra) == ps.CLASSE_COMPOSTA                         # o perfil soldado sai de três chapas
    assert ps.conjuntos(e) == []                                             # tudo individual
    h.executar(ps.soldar(e, a.id, [b.id], ps.COMPOSTA))
    assert ps.classe(e, a.id) == ps.classe(e, b.id) == ps.CLASSE_COMPOSTA
    [c] = ps.conjuntos(e)
    assert c.composta and set(c.ids) == {a.id, b.id}


def test_solda_de_obra_nao_faz_conjunto(obra):
    _p, e, h, _v = obra
    c = _chapa(obra, (-0.1, 1.0), (0.1, 1.3), onde=lp.FACE_DA_FRENTE, soldar=False)
    h.executar(ps.soldar(e, e.pilares[0].id, [c.id], ps.OBRA))
    assert ps.conjuntos(e) == [] and len(e.soldas_metalicas) == 1
    with pytest.raises(cm.ComandoRecusado, match="já estão"):
        h.executar(ps.soldar(e, e.pilares[0].id, [c.id]))


def test_soldas_em_cadeia_dao_um_conjunto_so(obra):
    _p, e, h, _v = obra
    x, y, z = (_chapa(obra, (2 + k, 0.5), (2.3 + k, 0.8), soldar=False) for k in range(3))
    h.executar(ps.soldar(e, x.id, [y.id]))
    h.executar(ps.soldar(e, y.id, [z.id]))
    [c] = ps.conjuntos(e)
    assert set(c.ids) == {x.id, y.id, z.id}
    h.executar(ps.separar(e, [z.id]))
    assert set(ps.conjuntos(e)[0].ids) == {x.id, y.id}
    with pytest.raises(cm.ComandoRecusado, match="nenhuma"):
        ps.separar(e, [e.pilares[0].id])


def test_soldar_uma_peca_so_recusa(obra):
    _p, e, _h, _v = obra
    with pytest.raises(cm.ComandoRecusado):
        ps.soldar(e, e.pilares[0].id, [e.pilares[0].id])


# --- comandos do modelo -------------------------------------------------------------------------------------------------
def test_chapa_vai_com_o_pilar_e_a_solda_cai_com_ele(obra):
    _p, e, h, _v = obra
    c = _chapa(obra, (-0.1, 1.0), (0.1, 1.3), onde=lp.FACE_DA_FRENTE)
    p1 = e.pilares[0].id
    antes = c.origem
    h.executar(cm.mover(e, [p1], 0.5, 0.25))
    c = e.chapas_metalicas[0]
    assert c.origem == pytest.approx((antes[0] + 0.5, antes[1] + 0.25, antes[2]))
    h.executar(cm.copiar(e, [p1], 0.0, -3.0))
    assert len(e.chapas_metalicas) == len(e.soldas_metalicas) == 2
    assert {s.principal for s in e.soldas_metalicas} <= {x.id for x in e.pilares}
    h.executar(cm.apagar(e, [p1], propagar=True))
    assert len(e.soldas_metalicas) == 1 and e.soldas_metalicas[0].principal != p1
    for _ in range(4):
        h.desfazer()
    assert not e.chapas_metalicas and not e.soldas_metalicas


def test_vai_e_volta_no_arquivo(obra, tmp_path):
    from estructo.modelo import arquivo_provisorio as ap
    p, e, h, v = obra
    _chapa(obra, (-0.11, 1.0), (0.11, 1.4), onde=lp.FACE_DA_FRENTE)
    h.executar(lp.parafusos(e, v, (0.0, 1.2), lp.ValoresDosParafusos(onde=lp.FACE_DA_FRENTE)).diferenca)
    caminho = tmp_path / "a.estructo"
    ap.salvar(p, caminho)
    lido = ap.abrir(caminho)
    lido = lido if hasattr(lido, "edificios") else lido[0]
    outro = lido.edificios[0]
    for campo in ps.CAMPOS:
        assert getattr(outro, campo) == getattr(e, campo), campo


def test_nada_disso_invalida_o_calculo(obra):
    from estructo.processamento import assinatura_edificio
    _p, e, h, _v = obra
    antes = assinatura_edificio(e)
    c = _chapa(obra, (-0.1, 1.0), (0.1, 1.3), onde=lp.FACE_DA_FRENTE)
    h.executar(cm.alterar(e, c.id, espessura=16.0))
    assert assinatura_edificio(e) == antes


# --- fabricação ---------------------------------------------------------------------------------------------------------
def _marca(f, nome):
    return next(m for m in f.marcas if any(x.nome == nome for x in m.pecas))


def test_pilar_com_chapa_vira_conjunto_com_marca_e_peso_proprios(obra):
    _p, e, _h, _v = obra
    antes = fb.fabricacao(e)
    liso = _marca(antes, "P1").peca.peso
    for x in (0.0, 6.0):                                                     # P1 e P2 iguais; os outros ficam lisos
        _chapa(obra, (x - 0.1, 1.0), (x + 0.1, 1.3), espessura=12.5, onde=lp.FACE_DA_FRENTE)
    _chapa(obra, (2.0, 0.5), (2.2, 0.7))
    f = fb.fabricacao(e)
    m = _marca(f, "P1")
    assert m is _marca(f, "P2") and m.quantidade == 2 and m.marca != _marca(f, "P3").marca
    chapa = 0.2 * 0.3 * 0.0125 * 7850.0                                      # 5,8875 kg
    assert m.peca.peso == pytest.approx(liso + chapa, abs=0.02)
    assert _marca(f, "P3").peca.peso == pytest.approx(liso)
    solta = 0.2 * 0.2 * 0.0095 * 7850.0
    assert f.peso == pytest.approx(antes.peso + 2 * chapa + solta, abs=0.05)
    assert len({f.chapas[c] for c in f.avulsas}) == 1


def test_solda_diferente_da_marca_diferente_e_vai_na_nota(obra):
    from estructo.aplicacoes.metalica_conjuntos import _soldas
    _p, e, h, _v = obra
    for x in (0.0, 6.0):
        _chapa(obra, (x - 0.1, 1.0), (x + 0.1, 1.3), espessura=12.5, onde=lp.FACE_DA_FRENTE)
    h.executar(cm.alterar(e, e.soldas_metalicas[0].id, perna=8.0, lados=ps.DOIS_LADOS))
    f = fb.fabricacao(e)
    a, b = _marca(f, "P1"), _marca(f, "P2")
    assert a is not b
    o = type("O", (), {"f": f})()
    assert "SOLDA DE FILETE NOS DOIS LADOS: CH1 8 mm" in _soldas(o, a.peca)
    # a mínima para a menor espessura (10,7 mm da mesa): 5 mm
    assert _soldas(o, b.peca) == ["SOLDA DE FILETE EM TODO O CONTORNO: B1 5 mm; CH1 5 mm"]


def test_quadro_separa_conjuntos_de_pecas_individuais(obra):
    _p, e, _h, _v = obra
    _chapa(obra, (-0.1, 1.0), (0.1, 1.3), espessura=12.5, onde=lp.FACE_DA_FRENTE)
    solta = _chapa(obra, (2.0, 0.5), (2.2, 0.7))
    q = pc.quadro(e)
    conjunto = next(i for i in q.grupos[pc.CONJUNTOS] if "P1" in i.nomes.split(", "))
    assert [(p.peca, p.quantidade) for p in conjunto.partes] == [("Perfil", 1), ("Chapa", 1), ("Chapa", 1)]       # a base e a lançada
    assert e.chapas_metalicas[0].id in conjunto.ids
    [i] = [i for i in q.grupos[pc.INDIVIDUAIS] if i.peca == ps.CHAPA]
    assert i.ids == (solta.id,) and i.classe == ps.SIMPLES
    soma = sum(i.total for g in (pc.CONJUNTOS, pc.INDIVIDUAIS) for i in q.grupos[g])
    arruelas = sum(c.peso * n for c, n in fb.fabricacao(e).quantas.items() if fb.fabricacao(e).chapas[c].startswith("AR"))
    assert q.peso == pytest.approx(soma + arruelas, abs=0.05)


@pytest.mark.parametrize("ta,tb,perna", [(6.35, 6.35, 3), (8.0, 25.0, 5), (16.0, 16.0, 6), (25.0, 22.4, 8)])
def test_perna_minima_pela_menor_espessura(obra, ta, tb, perna):
    """NBR 8800:2024, Tabela 10: até 6,35 → 3 mm; até 12,5 → 5; até 19 → 6; acima → 8."""
    _p, e, _h, _v = obra
    a = _chapa(obra, (2.0, 0.5), (2.3, 0.8), espessura=ta, soldar=False)
    b = _chapa(obra, (3.0, 0.5), (3.3, 0.8), espessura=tb, soldar=False)
    assert cs.perna_minima(e, a.id, [b.id]) == perna


def test_soldadas_longe_uma_da_outra_avisam(obra):
    _p, e, h, _v = obra
    a = _chapa(obra, (2.0, 0.5), (2.3, 0.8), soldar=False)
    b = _chapa(obra, (2.302, 0.5), (2.6, 0.8), soldar=False)                 # 2 mm: encosta (D-3202)
    c = _chapa(obra, (3.0, 0.5), (3.3, 0.8), soldar=False)
    h.executar(ps.soldar(e, a.id, [b.id, c.id]))
    assert cs.sem_contato(e) == [(a.nome, c.nome)]
    assert any("não se encostam" in x for x in fb.fabricacao(e).avisos)


# --- vista de trabalho --------------------------------------------------------------------------------------------------
def test_vista_mostra_e_captura_as_pecas(obra):
    _p, e, _h, v = obra
    c = _chapa(obra, (-0.1, 1.0), (0.1, 1.3), onde=lp.FACE_DA_FRENTE)
    k = av.conteudo(e, v)
    assert av.peca_no_ponto(k, (0.05, 1.1), 0.01).id == c.id                 # a chapa ganha do pilar embaixo dela
    assert av.peca_no_ponto(k, (0.05, 2.1), 0.01).id == e.pilares[0].id
    assert av.capturar(k, (0.098, 1.302), 0.01, no_corpo=True).tipo == "Canto"
    assert av.capturar(k, (0.128, 2.3), 0.02, no_corpo=True).tipo == "Face"
    assert (x := av.capturar(k, (0.098, 1.302), 0.01)) is None or x.tipo != "Canto"      # o traço de perfil não cola na chapa


# --- telas --------------------------------------------------------------------------------------------------------------
@pytest.fixture
def janela(obra, qtbot):
    from estructo_ui.vista_trabalho.janela import JanelaVistaTrabalho
    p, e, h, v = obra
    j = JanelaVistaTrabalho(p, e, lambda d: (h.executar(d), j.recarregar(), True)[2])
    qtbot.addWidget(j)
    j.abrir_vista(v)
    return j


def test_ferramentas_lancam_chapa_contorno_e_parafusos(obra, janela):
    from estructo_ui.vista_trabalho import quadro as qd
    _p, e, _h, v = obra
    janela.usar(qd.CHAPA)
    assert not janela.painel_pecas.isHidden() and janela.painel.isHidden()
    janela.painel_pecas.chapa["onde"].definir_valor(lp.FACE_DA_FRENTE)
    janela.quadro.marcar(v.no_espaco(-0.1, 1.0))
    janela.coordenada.setText("@0,2;0,3")
    janela._ponto_digitado()
    assert e.chapas_metalicas[0].medidas == pytest.approx((0.3, 0.2)) and len(e.soldas_metalicas) == 1
    janela.usar(qd.CONTORNO)
    janela.painel_pecas.chapa["onde"].definir_valor(lp.NO_PLANO)
    for q in ((0.005, 3.2), (0.3, 3.2), (0.005, 3.5), (0.005, 3.2)):         # o último, em cima do primeiro, fecha
        janela.quadro.marcar(v.no_espaco(*q))
    assert e.chapas_metalicas[1].area == pytest.approx(0.295 * 0.3 / 2)
    janela.usar(qd.PARAFUSOS)
    janela.painel_pecas.parafusos["onde"].definir_valor(lp.FACE_DA_FRENTE)
    janela.quadro.marcar(v.no_espaco(0.05, 1.15))
    assert len(e.parafusos_metalicos[0].lugares) == 4
    janela.usar(qd.SELECIONAR)
    assert janela.painel_pecas.isHidden()


def test_soldar_e_separar_pela_tela(obra, janela, qtbot):
    from estructo_ui.janelas.pecas_soldadas import JanelaPecasEConjuntos, JanelaSoldar
    p, e, _h, _v = obra
    c = _chapa(obra, (-0.1, 1.0), (0.1, 1.3), onde=lp.FACE_DA_FRENTE, soldar=False)
    janela.recarregar()
    janela.definir_selecao({c.id})
    assert janela.soldar_escolhidas() is None                                # uma só não solda
    s = JanelaSoldar(e, [c.id, e.pilares[0].id], janela._executar_e_avisar)
    qtbot.addWidget(s)
    assert s.principal == e.pilares[0].id                                    # o perfil manda na chapa
    assert s.aviso.isHidden()
    s.uniao.definir_valor(ps.FABRICA)
    assert s.soldar() and e.soldas_metalicas[0].secundarias == [c.id]
    q = JanelaPecasEConjuntos(p, e, janela._executar_e_avisar)
    qtbot.addWidget(q)
    assert q.tabela.rowCount() == 1
    q.tabela.selectRow(0)
    assert q.separar() and not e.soldas_metalicas and q.tabela.rowCount() == 0


def test_painel_de_propriedades(obra):
    from estructo_ui.janelas import elementos as jel
    _p, e, h, _v = obra
    c = _chapa(obra, (-0.1, 1.0), (0.1, 1.3), onde=lp.FACE_DA_FRENTE)
    a = jel.AtributosChapaMetalica(c, e)
    assert (a["largura"], a["altura"], a["classe"]) == (200.0, 300.0, ps.SIMPLES) and "P1" in a["conjunto"]
    h.executar(a.comando(e, [a], {"largura": 240.0, "espessura": 16.0}))
    c = e.chapas_metalicas[0]
    assert c.medidas == pytest.approx((0.3, 0.24)) and c.espessura == 16.0
    assert c.ponto(*[sum(p[k] for p in c.contorno) / 4 for k in (0, 1)])[0] == pytest.approx(0.0)      # o centro não sai do lugar


def test_ifc_leva_chapas_e_parafusos(obra, tmp_path):
    ifcopenshell = pytest.importorskip("ifcopenshell")
    from estructo.bim.exportar_ifc import exportar_edificio
    p, e, h, v = obra
    _chapa(obra, (-0.11, 1.0), (0.11, 1.4), onde=lp.FACE_DA_FRENTE)
    h.executar(lp.parafusos(e, v, (0.0, 1.2), lp.ValoresDosParafusos(onde=lp.FACE_DA_FRENTE)).diferenca)
    exportar_edificio(e, tmp_path / "a.ifc", p)
    m = ifcopenshell.open(str(tmp_path / "a.ifc"))
    assert "C1" in {x.Name for x in m.by_type("IfcPlate")}
    assert "PF1" in {x.Name for x in m.by_type("IfcMechanicalFastener")}


def test_comandos_do_ribbon_agem_na_selecao(obra, qtbot):
    from estructo_ui.janela_principal import JanelaPrincipal
    j = JanelaPrincipal()
    qtbot.addWidget(j)
    j.definir_projeto(obra[0])
    e = j.projeto.edificios[0]
    v = next(v for v in vt.prontas(e) if v.grupo == vt.ALINHAMENTO)
    feito = lp.chapa(e, v, lp.retangulo((-0.1, 1.0), (0.1, 1.3)), lp.ValoresDaChapa(onde=lp.FACE_DA_FRENTE, soldar=False))
    assert j._executar_dominio(feito.diferenca)
    c = e.chapas_metalicas[0]
    j._selecionar_do_3d({c.id})
    assert j.soldar_pecas() is None
    j._selecionar_do_3d({c.id, e.pilares[0].id})
    dialogo = j.soldar_pecas()
    assert dialogo.principal == e.pilares[0].id and dialogo.soldar()
    assert [s.secundarias for s in e.soldas_metalicas] == [[c.id]]
    assert j.separar_pecas() and not e.soldas_metalicas
    j.desfazer_modelo()
    assert len(e.soldas_metalicas) == 1
    assert j.abrir_pecas_e_conjuntos().tabela.rowCount() == 1


def test_viga_soldada_no_pilar_na_fabrica_perde_a_ligacao_parafusada(obra):
    """V1 do galpão chega a P1 com chapa de topo e seis parafusos; soldada nele, sobra só a da outra ponta."""
    _p, e, h, _v = obra
    antes = fb.fabricacao(e)
    viga = e.pavimentos[-1].vigas[0] if e.pavimentos[-1].vigas else next(p for p in e.pavimentos if p.vigas).vigas[0]
    h.executar(ps.soldar(e, e.pilares[0].id, [viga.id]))
    f = fb.fabricacao(e)
    m = _marca(f, "P1")
    assert viga.id in {i for js in f.conjuntos[m.marca] for i in js}
    assert len(m.peca.geometria.perfis) == 2                                 # o pilar com o trecho da viga
    assert sum(antes.parafusos.values()) - sum(f.parafusos.values()) == 6


# --- o que a revisão independente achou ---------------------------------------------------------------------------------
def test_viga_continua_soldada_no_pilar_do_meio_leva_os_dois_trechos(obra):
    _p, e, h, _v = obra
    antes = fb.fabricacao(e)
    p1, p2, p3 = e.pilares[:3]
    pav = next(p for p in reversed(e.pavimentos) if p.vigas)
    viga = next(v for v in pav.vigas if math.dist(v.pontos[0], (p1.x, p1.y)) < 0.01 and math.dist(v.pontos[-1], (p3.x, p3.y)) < 0.01)
    h.executar(ps.soldar(e, p2.id, [viga.id]))
    f = fb.fabricacao(e)
    m = _marca(f, "P2")
    assert len(m.peca.geometria.perfis) == 3                                 # o pilar e a viga dos dois lados
    assert sum(antes.parafusos.values()) - sum(f.parafusos.values()) == 6    # a ligação dos dois lados dividia os seis
    h.desfazer()
    h.executar(ps.soldar(e, p1.id, [viga.id]))
    h.executar(ps.soldar(e, p3.id, [viga.id]))
    f = fb.fabricacao(e)
    a, b = _marca(f, "P1"), _marca(f, "P3")
    assert len(a.peca.geometria.perfis) == len(b.peca.geometria.perfis) == 2          # dois conjuntos, cada um com o trecho dele
    assert all(x.peca.acabado[1] - x.peca.acabado[0] < 8000 for x in (a, b))
    assert _marca(f, "P2").peca.elemento_id == p2.id


def test_parafusos_vao_com_a_peca_se_so_prendem_o_que_vai(obra):
    _p, e, h, v = obra
    c = _chapa(obra, (-0.11, 1.0), (0.11, 1.4), onde=lp.FACE_DA_FRENTE)
    h.executar(lp.parafusos(e, v, (0.0, 1.2), lp.ValoresDosParafusos(passo_h=0.13, onde=lp.FACE_DA_FRENTE)).diferenca)
    p1 = e.pilares[0].id
    furos = sorted(pa.furos_da_chapa(e, c))
    h.executar(cm.mover(e, [p1], 0.02, 0.0))
    assert [x for f in sorted(pa.furos_da_chapa(e, e.chapas_metalicas[0])) for x in f] == pytest.approx([x for f in furos for x in f])
    h.executar(cm.copiar(e, [p1], 0.0, -3.0))
    assert len(e.parafusos_metalicos) == 2
    f = fb.fabricacao(e)
    c1, c2 = e.chapas_metalicas
    assert cs.chapa_exata(e, c1) == cs.chapa_exata(e, c2) and len(cs.chapa_exata(e, c2).furos) == 4      # a cópia sai furada, com a mesma marca
    assert f.quantas[cs.chapa_exata(e, c1)] == 2
    # a chapa sozinha não leva o parafuso, que também prende o pilar
    h.executar(cm.mover(e, [e.chapas_metalicas[0].id], 0.0, -1.0))
    assert len(pa.furos_da_chapa(e, e.chapas_metalicas[0])) == 0


def test_furo_na_borda_avisa(obra):
    _p, e, h, v = obra
    _chapa(obra, (-0.11, 1.0), (0.11, 1.4), onde=lp.FACE_DA_FRENTE)
    h.executar(lp.parafusos(e, v, (0.1, 1.2), lp.ValoresDosParafusos(linhas=1, colunas=1, onde=lp.FACE_DA_FRENTE)).diferenca)
    assert any("cortando a borda" in a and "C1" in a for a in fb.fabricacao(e).avisos)          # centro a 10 mm da borda, furo de 21 mm
    h.executar(cm.mover(e, [e.parafusos_metalicos[0].id], -0.04, 0.0))
    assert not any("borda" in a for a in fb.fabricacao(e).avisos)
