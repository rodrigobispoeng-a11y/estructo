"""Fatia 3 da frente de cargas (22/11/2026, D-468): carga por área numa região (polígono) da laje.

Caso base do K.4a (L1 = [0; 4] × [0; 2,5]). Oráculos à mão (área e centroide por decomposição em retângulos;
balanço da grelha = (F, Σ F·y − ΣMx, Σ F·x + ΣMy), como em `cg.balanco`):
- retângulo [1; 3] × [0,5; 1,5], q = 5 kN/m²: A = 2,0 m², centroide (2,0; 1,0) → (10; 10; 20);
- em L (côncavo) (1; 0,5) (3; 0,5) (3; 1) (2; 1) (2; 2) (1; 2), q = 3: A = 2 × 0,5 + 1 × 1 = 2,0 m²;
  Sx = 1 × 0,75 + 1 × 1,5 = 2,25 → ȳ = 1,125; Sy = 1 × 2,0 + 1 × 1,5 = 3,5 → x̄ = 1,75; F = 6 → (6; 6,75; 10,5);
- fora da malha [1,03; 2,97] × [0,55; 1,48], q = 5: A = 1,94 × 0,93 = 1,8042 m², centroide (2,0; 1,015);
  F = 9,021 → (9,021; 9,156315; 18,042).
"""
import pytest

from estructo.analitico import cargas as cg
from estructo.analitico import grelha
from estructo.cargas import somatorios as som
from estructo.modelo import ERRO, arquivo, comandos as cmd, validar
from estructo.modelo import elementos as el

from test_cargas_k4a import _caso

RET = [(1.0, 0.5), (3.0, 0.5), (3.0, 1.5), (1.0, 1.5)]
EL = [(1.0, 0.5), (3.0, 0.5), (3.0, 1.0), (2.0, 1.0), (2.0, 2.0), (1.0, 2.0)]
FORA = [(1.03, 0.55), (2.97, 0.55), (2.97, 1.48), (1.03, 1.48)]


def _erros(proj):
    return [p for p in validar(proj) if p.severidade == ERRO and p.caminho != "obra.nome"]


def _grelha(proj, ed, tipo):
    return cg.carregar_grelha(proj, ed, grelha.gerar(proj, ed, tipo.id, 1), tipo.id, 1)


def test_somatorio_e_arquivo(tmp_path):
    proj, ed, tipo, laje = _caso()
    laje.cargas.append(el.CargaAplicada("Permanente", 5.0, "equipamento", regiao=list(RET)))
    assert not _erros(proj)
    s = som.somar(proj, ed, tipo.id)
    assert s.total("Permanente") == pytest.approx(10.0, rel=1e-12)
    p, = [x for x in s.parcelas if x.parte.startswith("regiao")]
    assert (p.medida, p.total) == pytest.approx((2.0, 10.0)) and "região de 2,00 m²" in p.descricao
    lido = arquivo.abrir(arquivo.salvar(proj, tmp_path / "r.estr"))
    assert lido.edificios[0].pavimentos[1].lajes[0].cargas[0].regiao == RET


@pytest.mark.parametrize("regiao", [[(1.0, 1.0), (5.0, 1.0), (5.0, 2.0), (1.0, 2.0)],        # sai da laje
                                    [(1.0, 1.0), (2.0, 1.0)],                                   # 2 pontos
                                    [(1.0, 1.0), (2.0, 2.0), (2.0, 1.0), (1.0, 2.0)]])          # lados cruzados
def test_regiao_invalida(regiao):
    proj, _ed, _tipo, laje = _caso()
    laje.cargas.append(el.CargaAplicada("Permanente", 5.0, regiao=regiao))
    assert any("regiao" in p.caminho for p in _erros(proj))


def test_regiao_sobre_furo_e_na_viga_sao_erro():
    proj, _ed, tipo, laje = _caso()
    laje.furos = [[(1.5, 0.8), (1.8, 0.8), (1.8, 1.1), (1.5, 1.1)]]          # furo inteiro dentro da região
    laje.cargas.append(el.CargaAplicada("Permanente", 5.0, regiao=list(RET)))
    tipo.vigas[0].cargas.append(el.CargaAplicada("Permanente", 5.0, regiao=list(RET)))
    caminhos = [p.caminho for p in _erros(proj)]
    assert sum("regiao" in c for c in caminhos) == 2


@pytest.mark.parametrize("regiao,q,esperado", [(RET, 5.0, (10.0, 10.0, 20.0)), (EL, 3.0, (6.0, 6.75, 10.5)),
                                               (FORA, 5.0, (9.021, 9.156315, 18.042))])
def test_grelha_preserva_resultante_e_posicao(regiao, q, esperado):
    proj, ed, tipo, laje = _caso()
    laje.cargas.append(el.CargaAplicada("Permanente", q, regiao=list(regiao)))
    g = _grelha(proj, ed, tipo)
    assert cg.balanco(g)["Permanente"] == pytest.approx(esperado, rel=1e-9, abs=1e-9)
    assert any(c.origem[0].motivo == "carga_regiao" for c in g.cargas_concentradas)


def test_recorte_soma_a_area_exata():
    """Soma dos recortes = área do polígono (2,0 e 1,8042 m²) e momento estático igual ao do oráculo."""
    for reg, area, (cx, cy) in ((EL, 2.0, (1.75, 1.125)), (FORA, 1.8042, (2.0, 1.015))):
        cel = cg._celulas_da_regiao(reg)
        assert sum(a for _p, a in cel) == pytest.approx(area, rel=1e-12)
        assert sum(p[0] * a for p, a in cel) / area == pytest.approx(cx, rel=1e-12)
        assert sum(p[1] * a for p, a in cel) / area == pytest.approx(cy, rel=1e-12)


def test_regiao_anda_com_a_laje_e_nao_vai_na_copia_de_propriedades():
    proj, ed, tipo, laje = _caso()
    laje.cargas.append(el.CargaAplicada("Permanente", 5.0, regiao=list(RET)))
    laje.cargas.append(el.CargaAplicada("Variável", 1.5))
    from estructo.modelo.contorno_lajes import apoios_da_laje
    apoios = apoios_da_laje(laje, tipo.vigas, tipo.bordos)     # 07/12/2026: a laje só anda com as vigas que a apoiam
    dif = cmd.mover(ed, [laje.id, *apoios], 1.0, 0.0)
    cmd.aplicar(ed, dif)
    lj = next(x for x in tipo.lajes if x.id == laje.id)
    assert lj.cargas[0].regiao == [(x + 1.0, y) for x, y in RET]
    outra = el.Laje("L2", contorno=[(10.0, 0.0), (14.0, 0.0), (14.0, 2.5), (10.0, 2.5)], espessura=0.12)
    tipo.lajes.append(outra)
    cmd.aplicar(ed, cmd.aplicar_propriedades(ed, laje.id, [outra.id]))
    l2 = next(x for x in tipo.lajes if x.id == outra.id)
    assert [(c.natureza, c.regiao) for c in l2.cargas] == [("Variável", None)]


# --- Tela (D-468): janela, comandos «Carga em região da laje» e «Adicional em laje», desenho ----------------------------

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


def test_janela_da_carga_por_area_le_tf(qtbot):
    """0,15 tf/m² → 0,15 × 9,80665 = 1,4709975 kN/m², Variável."""
    from estructo_ui.janelas.carga_area import JanelaCargaArea
    _proj, ed, _tipo, _laje = _caso()
    j = JanelaCargaArea(ed, "TQS")
    qtbot.addWidget(j)
    assert not j.barra.botao_aplicar.isEnabled()
    j.valor.setText("0,15")
    j.natureza.setCurrentText("Variável")
    natureza, q, _t, _c = j.carga()
    assert natureza == "Variável" and q == pytest.approx(0.15 * TF, rel=1e-12)
    assert j.barra.botao_aplicar.isEnabled()


def test_comando_regiao_cria_desenha_e_recusa_abertura(qtbot):
    from PySide6.QtWidgets import QGraphicsSimpleTextItem
    _proj, ed, tipo, laje = _caso()
    tipo.aberturas.append(el.Abertura("A1", laje_id=laje.id, contorno=[(3.3, 1.8), (3.7, 1.8), (3.7, 2.2), (3.3, 2.2)]))
    jp, planta = _janela_principal(qtbot, ed, tipo)
    perguntas = []

    def responder(titulo, onde=""):
        perguntas.append((titulo, onde))
        return ("Permanente", 0.5 * TF, "equipamento", "")
    jp.perguntar_carga_area = responder
    assert jp.criar_carga_regiao(planta, [*RET, RET[0]])           # o clique de volta ao 1º vértice fecha
    lj = next(x for x in tipo.lajes if x.id == laje.id)
    c, = lj.cargas
    assert c.regiao == RET and perguntas[0] == ("Carga em região da laje L1", "L1: região de 2,00 m²")
    assert laje.id not in planta._lajes_com_carga                  # só a região: a laje não fica verde
    item, = [i for i in planta.cena.items() if i.data(1) == "carga_regiao"]
    assert [i.text() for i in item.childItems() if isinstance(i, QGraphicsSimpleTextItem)] == ["CD 0.500 tf/m2"]
    assert not jp.criar_carga_regiao(planta, [(3.0, 1.6), (3.9, 1.6), (3.9, 2.4), (3.0, 2.4)])   # sobre A1
    assert not jp.criar_carga_regiao(planta, [(3.0, 1.0), (5.0, 1.0), (5.0, 2.0), (3.0, 2.0)])   # sai da laje
    assert len(perguntas) == 1
    jp.pilha_desfazer.undo()
    assert next(x for x in tipo.lajes if x.id == laje.id).cargas == []


def test_comando_adicional_em_laje(qtbot):
    _proj, ed, tipo, laje = _caso()
    jp, planta = _janela_principal(qtbot, ed, tipo)
    jp.perguntar_carga_area = lambda titulo, onde="": ("Variável", 1.5, "", "")
    assert jp.criar_adicional_laje(planta, (2.0, 1.2))
    lj = next(x for x in tipo.lajes if x.id == laje.id)
    assert [(c.natureza, c.valor, c.regiao) for c in lj.cargas] == [("Variável", 1.5, None)]
    assert laje.id in planta._lajes_com_carga
    assert not jp.criar_adicional_laje(planta, (8.0, 8.0))
