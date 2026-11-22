"""Fatia 2 da frente de cargas (22/11/2026, D-467): carga na viga em trecho parcial.

Caso base do K.4a (V1 de (0; 0) a (4; 0), 20 × 50). Carga permanente q = 5 kN/m no trecho [1,0; 3,0] m da V1:
F = 5 × 2,0 = 10 kN no centro do trecho, x = 2,0, y = 0 → balanço da grelha (F, Σ F·y − ΣMx, Σ F·x + ΣMy) =
(10, 0, 20). Trecho [3,0; 4,0]: F = 5 kN, x̄ = 3,5 → (5, 0, 17,5). Somatório: 10 kN com medida 2,0 m.
"""
import pytest

from estructo.analitico import cargas as cg
from estructo.analitico import grelha, portico
from estructo.cargas import somatorios as som
from estructo.modelo import ERRO, arquivo, validar
from estructo.modelo import elementos as el

from test_cargas_k4a import _caso, _pilares


def _grelha(proj, ed, tipo):
    return cg.carregar_grelha(proj, ed, grelha.gerar(proj, ed, tipo.id, 1), tipo.id, 1)


def _erros(proj):
    return [p for p in validar(proj) if p.severidade == ERRO and p.caminho != "obra.nome"]


def test_somatorio_e_arquivo(tmp_path):
    proj, ed, tipo, _laje = _caso()
    v1 = tipo.vigas[0]
    v1.cargas.append(el.CargaAplicada("Permanente", 5.0, "parede", trecho=(1.0, 3.0)))
    assert not _erros(proj)
    s = som.somar(proj, ed, tipo.id)
    assert s.total("Permanente") == pytest.approx(10.0, rel=1e-12)
    p, = [x for x in s.parcelas if x.parte.startswith("trecho")]
    assert (p.medida, p.total) == pytest.approx((2.0, 10.0))
    lido = arquivo.abrir(arquivo.salvar(proj, tmp_path / "t.estr"))
    assert lido.edificios[0].pavimentos[1].vigas[0].cargas[0].trecho == (1.0, 3.0)


@pytest.mark.parametrize("trecho", [(3.0, 1.0), (1.0, 5.0), (-0.5, 1.0)])
def test_trecho_invalido(trecho):
    proj, _ed, tipo, _laje = _caso()
    tipo.vigas[0].cargas.append(el.CargaAplicada("Permanente", 5.0, trecho=trecho))
    assert any("trecho" in p.caminho for p in _erros(proj))


@pytest.mark.parametrize("trecho,esperado", [((1.0, 3.0), (10.0, 0.0, 20.0)), ((3.0, 4.0), (5.0, 0.0, 17.5))])
def test_grelha_preserva_resultante_e_posicao(trecho, esperado):
    proj, ed, tipo, laje = _caso()
    tipo.lajes.remove(laje)                            # só a carga do trecho no balanço permanente
    tipo.vigas[0].cargas.append(el.CargaAplicada("Permanente", 5.0, trecho=trecho))
    b = cg.balanco(_grelha(proj, ed, tipo))
    assert b["Permanente"] == pytest.approx(esperado, rel=1e-9, abs=1e-9)


def test_portico_com_pilares():
    proj, ed, tipo, _laje = _caso()
    _pilares(ed)
    tipo.vigas[0].cargas.append(el.CargaAplicada("Variável", 5.0, trecho=(3.0, 4.0)))
    p = cg.carregar_portico(proj, ed, portico.gerar(proj, ed))
    cs = [c for c in p.cargas_concentradas if c.origem[0].motivo == "carga_trecho"]
    assert {c.caso for c in cs} == {"Variável"}
    assert sum(c.forca[2] for c in cs) == pytest.approx(-5.0, rel=1e-9)


# --- Tela (D-467): janela da carga linear, comando «Carga em trecho de viga» e «Parede sobre laje» ---------------------

TF = 9.80665


def _janela_principal(qtbot, ed, tipo):
    from estructo.modelo import Obra, Projeto
    from estructo_ui.janela_principal import JanelaPrincipal
    from estructo_ui.planta import vista as vp
    jp = JanelaPrincipal()
    qtbot.addWidget(jp)
    jp.definir_projeto(Projeto(obra=Obra("X", autores=["A"]), edificios=[ed]))
    planta = vp.VistaPlanta()
    qtbot.addWidget(planta)
    planta.carregar(ed, tipo.id)
    jp._executar_dominio = lambda dif, _orig=jp._executar_dominio: (_orig(dif), planta.carregar(ed, tipo.id,
                                                                                               False))[0]
    return jp, planta


def test_janela_da_carga_linear_parede_e_valor(qtbot):
    """Parede CER14 (2,7 kN/m², D-463) com h = 2,80 m → q = 2,7 × 2,80 = 7,56 kN/m, Permanente; «Valor digitado»
    0,5 tf/m → 0,5 × 9,80665 = 4,903325 kN/m."""
    from estructo_ui.janelas.carga_linear import JanelaCargaLinear
    _proj, ed, _tipo, _laje = _caso()
    j = JanelaCargaLinear(ed, "TQS")
    qtbot.addWidget(j)
    j.tipo.setCurrentIndex(j.tipo.findData("CER14"))
    j.altura.setText("2,80")
    natureza, valor, _texto, origem, _caso_id = j.carga()
    assert natureza == "Permanente" and valor == pytest.approx(7.56, rel=1e-12)
    assert origem["alvenaria"] == "CER14" and origem["altura"] == pytest.approx(2.80)
    j.tipo.setCurrentIndex(j.tipo.findData(""))
    j.valor.setText("0,5")
    _n, valor, _t, origem, _c = j.carga()
    assert valor == pytest.approx(0.5 * TF, rel=1e-12) and not origem


def test_comando_carga_em_trecho_de_viga(qtbot):
    """Cliques em (1; 0,05) e (3; −0,05) sobre a V1 (eixo y = 0 de 0 a 4 m): trecho projetado (1,0; 3,0). A planta só
    desenha a carga no trecho; Ctrl+Z desfaz."""
    from PySide6.QtWidgets import QGraphicsSimpleTextItem
    _proj, ed, tipo, _laje = _caso()
    jp, planta = _janela_principal(qtbot, ed, tipo)
    vistos = []

    def responder(titulo, onde=""):
        vistos.append((titulo, onde))
        return ("Permanente", 0.5 * TF, "", {}, "")
    jp.perguntar_carga_linear = responder
    assert jp.criar_carga_viga(planta, (1.0, 0.05), (3.0, -0.05))
    v1 = next(v for v in tipo.vigas if v.id == "V1")
    c, = v1.cargas
    assert c.trecho == pytest.approx((1.0, 3.0)) and c.valor == pytest.approx(0.5 * TF)
    assert vistos[0][0] == "Carga na viga V1" and "1,00 a 3,00" in vistos[0][1]
    ret = [i for i in planta.cena.items() if i.data(1) == "carga_viga"]
    assert len(ret) == 1
    caixa = ret[0].sceneBoundingRect()                     # só o trecho: 2 m de 4 m (y da cena invertido não importa)
    assert caixa.width() == pytest.approx(2.0, abs=0.05) and caixa.left() == pytest.approx(1.0, abs=0.05)
    textos = [i.text() for i in ret[0].childItems() if isinstance(i, QGraphicsSimpleTextItem)]
    assert textos == ["CL 0.50 tf/m"]
    jp.pilha_desfazer.undo()
    assert v1.cargas == [] or next(v for v in tipo.vigas if v.id == "V1").cargas == []


def test_comando_trecho_recusa_fora_da_viga(qtbot):
    _proj, ed, tipo, _laje = _caso()
    jp, planta = _janela_principal(qtbot, ed, tipo)
    jp.perguntar_carga_linear = lambda *a, **k: pytest.fail("não deveria perguntar")
    assert not jp.criar_carga_viga(planta, (2.0, 1.2), (3.0, 1.2))
    assert all(not v.cargas for v in tipo.vigas)


def test_comando_parede_sobre_laje_aceita_e_recusa_abertura(qtbot):
    """Parede de (0,5; 1,8) a (3,5; 1,8) dentro da L1: entra como carga linear da laje; outra cruzando a abertura
    A1 [2,5; 3,0] × [1,0; 1,5] é recusada sem abrir a janela (D-466)."""
    _proj, ed, tipo, laje = _caso()
    tipo.aberturas.append(el.Abertura("A1", laje_id=laje.id,
                                      contorno=[(2.5, 1.0), (3.0, 1.0), (3.0, 1.5), (2.5, 1.5)]))
    jp, planta = _janela_principal(qtbot, ed, tipo)
    perguntas = []

    def responder(titulo, onde=""):
        perguntas.append(titulo)
        return ("Permanente", 7.56, "", {"alvenaria": "CER14", "altura": 2.8}, "")
    jp.perguntar_carga_linear = responder
    assert jp.criar_parede_laje(planta, [(0.5, 1.8), (3.5, 1.8)])
    lj = next(x for x in tipo.lajes if x.id == laje.id)
    c, = lj.cargas_lineares
    assert [tuple(p) for p in c.pontos] == [(0.5, 1.8), (3.5, 1.8)] and c.valor == pytest.approx(7.56)
    assert not jp.criar_parede_laje(planta, [(1.0, 1.2), (3.5, 1.2)])
    assert perguntas == ["Parede sobre a laje L1"] and len(lj.cargas_lineares) == 1
