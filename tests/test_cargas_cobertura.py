"""Carga de cobertura em retângulo (22/11/2026, pedido do Eng. Rodrigo; D-464).

Oráculos à mão sobre o caso base do K.4a (`test_cargas_k4a._caso`): laje L1 4,00 × 2,50 m, vigas 20 × 50 nos eixos
(V1 y = 0, V2 y = 2,5, V3 x = 0, V4 x = 4,0). Telha cerâmica em geral (NBR 6120:2019, Tabela 6): 0,7 kN/m² na
projeção horizontal. Retângulo (0; 0)–(4; 2,5): A = 10 m², F = 0,7 × 10 = 7,0 kN.

- Com laje (pontaletes): a carga fica distribuída como estava; resultante e momentos preservados:
  Σ F·y = 7,0 × 1,25 = 8,75; Σ F·x = 7,0 × 2,0 = 14,0 (balanço da grelha: F, Σ F·y − ΣMx, Σ F·x + ΣMy).
- Sem laje, só vigas: áreas de influência por charneiras a 45° (painel 4,0 × 2,5 apoiado nas quatro bordas):
  triângulos nos lados curtos, b²/4 = 2,5²/4 = 1,5625 m² cada → V3 = V4 = 0,7 × 1,5625 = 1,09375 kN;
  trapézios nos lados longos, (10 − 2 × 1,5625)/2 = 3,4375 m² → V1 = V2 = 0,7 × 3,4375 = 2,40625 kN.
  Tolerância de 2 %, fixada antes de rodar: o retângulo se divide em células de 0,10 m e as que a charneira corta
  vão inteiras para um lado (ou meio a meio, no empate).
- Sem laje e sem vigas, pilares 20 × 20 nos cantos (pórtico): por simetria, 7,0/4 = 1,75 kN em cada pilar.
- Somatório: 0,7 × 10 = 7,0 kN permanente e 0,25 × 10 = 2,5 kN variável.
"""
import pytest

from estructo.analitico import cargas as cg
from estructo.analitico import grelha, portico
from estructo.cargas import somatorios as som
from estructo.cargas.cobertura import TELHADOS, TELHADOS_POR_CODIGO, origem_telhado
from estructo.modelo import ERRO, arquivo, validar
from estructo.modelo import comandos as cmd
from estructo.modelo import elementos as el

from test_cargas_k4a import _caso, _pilares


def _cobertura(a=(0.0, 0.0), b=(4.0, 2.5), g=0.7, q=0.0, **kw):
    return el.CargaCobertura(pontos=el.retangulo_cobertura(a, b), composicao="CER", permanente=g, variavel=q,
                             origem=origem_telhado("CER"), **kw)


def _grelha(proj, ed, tipo):
    return cg.carregar_grelha(proj, ed, grelha.gerar(proj, ed, tipo.id, 1), tipo.id, 1)


def _erros(proj):
    return [p for p in validar(proj) if p.severidade == ERRO and p.caminho != "obra.nome"]


def test_tabela_6():
    assert [(t.codigo, t.peso) for t in TELHADOS] == [("CER", 0.7), ("CERGC", 0.85), ("FIBOND", 0.4),
                                                      ("ALUACO", 0.3), ("ALUALU", 0.2), ("FIBCAN", 0.35)]
    assert TELHADOS_POR_CODIGO["CERGC"].peso == 0.85


def test_gravada_lida_validada_e_movida(tmp_path):
    proj, ed, tipo, _laje = _caso()
    c = _cobertura(q=0.25, nome="CB1")
    tipo.cargas_cobertura.append(c)
    assert not _erros(proj) and c.area == pytest.approx(10.0)
    lido = arquivo.abrir(arquivo.salvar(proj, tmp_path / "c.estr"))
    c2 = lido.edificios[0].pavimentos[1].cargas_cobertura[0]
    assert (c2.nome, c2.pontos, c2.composicao, c2.permanente, c2.variavel) == (
        "CB1", [(0.0, 0.0), (4.0, 0.0), (4.0, 2.5), (0.0, 2.5)], "CER", 0.7, 0.25)
    c2.composicao = "PALHA"
    assert _erros(lido)
    cmd.aplicar(ed, cmd.mover(ed, [c.id], 1.0, 0.5))
    assert c.pontos[0] == pytest.approx((1.0, 0.5))
    c.pontos = c.pontos[:2]
    assert _erros(proj)


def test_somatorio():
    proj, ed, tipo, _laje = _caso()
    tipo.cargas_cobertura.append(_cobertura(q=0.25, descricao="telha cerâmica"))
    s = som.somar(proj, ed, tipo.id)
    assert (s.total("Permanente"), s.total("Variável")) == pytest.approx((7.0, 2.5), rel=1e-12)
    p = [x for x in s.parcelas if x.parte == "cobertura" and x.caso == "Permanente"]
    assert [(x.intensidade, x.medida) for x in p] == [pytest.approx((0.7, 10.0))]


def test_sobre_laje_preserva_resultante_e_momentos():
    proj, ed, tipo, _laje = _caso()
    tipo.cargas_cobertura.append(_cobertura())
    g = _grelha(proj, ed, tipo)
    assert cg.balanco(g)["Permanente"] == pytest.approx((7.0, 8.75, 14.0), rel=1e-9, abs=1e-9)
    assert all(c.origem[0].motivo == "carga_cobertura" for c in g.cargas_concentradas
               if c.origem[0].elemento_id == tipo.cargas_cobertura[0].id)


def test_sem_laje_vai_as_vigas_por_area_de_influencia():
    proj, ed, tipo, laje = _caso()
    tipo.lajes.remove(laje)
    tipo.cargas_cobertura.append(_cobertura())
    g = _grelha(proj, ed, tipo)
    viga_da_barra = {b.id: b.origem[0].elemento_id for b in g.barras}
    por_viga = {}
    for c in g.cargas_concentradas:
        if c.origem[0].motivo == "carga_cobertura":
            v = viga_da_barra[c.barra_id]
            por_viga[v] = por_viga.get(v, 0.0) - c.forca[2]
    assert sum(por_viga.values()) == pytest.approx(7.0, rel=1e-9)    # 1e-9: o arredondamento do contrato (ct.arred)
    assert por_viga == pytest.approx({"V1": 2.40625, "V2": 2.40625, "V3": 1.09375, "V4": 1.09375}, rel=0.02)


def test_so_pilares_no_portico():
    proj, ed, tipo, laje = _caso()
    _pilares(ed)
    tipo.lajes.remove(laje)
    tipo.vigas.clear()
    tipo.cargas_cobertura.append(_cobertura())
    p = cg.carregar_portico(proj, ed, portico.gerar(proj, ed))
    cob = [c for c in p.cargas_concentradas if c.origem[0].motivo == "carga_cobertura"]
    assert len(cob) == 4
    assert sorted(-c.forca[2] for c in cob) == pytest.approx([1.75] * 4, rel=1e-12)


# --- tela ----------------------------------------------------------------------------------------------------------
def test_janela_da_cobertura(qtbot):
    from estructo_ui.janelas.cobertura import JanelaCobertura
    _proj, ed, _tipo, _laje = _caso()
    j = JanelaCobertura(el.CargaCobertura(pontos=el.retangulo_cobertura((0, 0), (4, 2.5))), ed, "TQS")
    qtbot.addWidget(j)
    assert j.composicao.currentData() == "CER" and j.g.isReadOnly()
    j.q.setText("0,025")                                        # 0,025 tf/m² = 0,2451663 kN/m²
    c = j.carga()
    assert (c.composicao, c.permanente) == ("CER", 0.7)
    assert c.variavel == pytest.approx(0.025 * 9.80665, rel=1e-12)
    j.composicao.setCurrentIndex(j.composicao.findData(""))
    j.g.setText("0,05")
    assert j.carga().permanente == pytest.approx(0.05 * 9.80665, rel=1e-12) and j.carga().origem is None


def test_comando_cria_desenha_e_desfaz(qtbot):
    from PySide6.QtWidgets import QGraphicsSimpleTextItem

    from estructo.modelo import Obra, Projeto
    from estructo_ui.janela_principal import JanelaPrincipal
    from estructo_ui.planta import vista as vp
    _proj, ed, tipo, _laje = _caso()
    jp = JanelaPrincipal()
    qtbot.addWidget(jp)
    jp.definir_projeto(Projeto(obra=Obra("X", autores=["A"]), edificios=[ed]))
    planta = vp.VistaPlanta()
    qtbot.addWidget(planta)
    planta.carregar(ed, tipo.id)

    def responder(carga, edificio, titulo=""):
        carga.composicao, carga.permanente = "CER", 0.7
        return carga
    jp.perguntar_cobertura = responder
    jp._executar_dominio = lambda dif, _o=jp._executar_dominio: (_o(dif), planta.carregar(ed, tipo.id, False))[0]
    assert jp.criar_cobertura(planta, (4.0, 2.5), (0.0, 0.0))
    c, = tipo.cargas_cobertura
    assert (c.nome, c.pontos[0], c.pontos[2]) == ("CB1", (0.0, 0.0), (4.0, 2.5))
    textos = [i.text() for i in planta.itens_desenho[c.id] if isinstance(i, QGraphicsSimpleTextItem)]
    assert textos == ["CB1", "CB 0.071 tf/m2"]
    jp.pilha_desfazer.undo()
    assert tipo.cargas_cobertura == []
