"""N.2b: criar sólidos de volumetria clicando no 3D.

Oráculos à mão (edifício de teste: Fundação na cota −1,5 m, Térreo na cota 0 com 3 m, Tipo na cota 3 com 2,88 m e
8 repetições, Cobertura na cota 3 + 8 × 2,88 = 26,04 m):
- Ponto clicado em z = 10 m: ocorrências do Tipo nas cotas 3; 5,88; 8,76; 11,64… A mais alta com piso ≤ 10 é a 3ª
  (8,76 m), então o sólido vai para o Tipo com a base 10 − 8,76 = 1,24 m acima do piso.
- z = 1,5 m: Térreo (cota 0), base 1,5 m. z = 26,04 m: Cobertura, base 0. z = −2 m (abaixo do edifício): o pavimento
  mais baixo (Fundação, −1,5 m), base −2 − (−1,5) = −0,5 m.
- Raio do ponto (0; 0; 10) na direção (1; 1; −1) até o plano z = 4: t = (4 − 10)/(−1) = 6, ponto (6; 6). Raio
  horizontal (dz = 0): não corta o plano, None.
- Caixa pelos pontos (20; 2; 10) e (22; 5; 10): centro (21; 3,5), 2 × 3 m, base 1,24 m no Tipo (D-103).
"""
import math

import pytest

from estructo.geometria import volumetria as gv
from estructo.modelo import Obra, Projeto, adicionar_edificio
from estructo.modelo import comandos as cmd
from estructo.modelo import volumetria as vol
from tests.test_elementos_fisicos import _modelo, _pav


@pytest.fixture
def ed():
    proj = Projeto(obra=Obra("Obra", autores=["A"]))
    return adicionar_edificio(proj, _modelo()), cmd.Historico(proj)


def _cotas(e):
    return {p.nome: (p.cota, p.pe_direito, p.repeticoes) for p in e.pavimentos}


def test_edificio_do_oraculo(ed):
    e, _ = ed
    assert _cotas(e)["Tipo"] == pytest.approx((3.0, 2.88, 8))
    assert _cotas(e)["Térreo"][0] == 0.0 and _cotas(e)["Fundação"][0] == -1.5
    assert _cotas(e)["Cobertura"][0] == pytest.approx(26.04)


@pytest.mark.parametrize("z, nome, base", [(10.0, "Tipo", 1.24), (1.5, "Térreo", 1.5), (26.04, "Cobertura", 0.0),
                                           (-2.0, "Fundação", -0.5), (3.0, "Tipo", 0.0)])
def test_pavimento_da_cota(ed, z, nome, base):
    e, _ = ed
    pav_id, cota_piso = vol.pavimento_da_cota(e, z)
    assert next(p.nome for p in e.pavimentos if p.id == pav_id) == nome
    assert z - cota_piso == pytest.approx(base, abs=1e-9)


def test_raio_no_plano_horizontal():
    assert vol.ponto_no_plano_horizontal((0.0, 0.0, 10.0), (1.0, 1.0, -1.0), 4.0) == pytest.approx((6.0, 6.0))
    assert vol.ponto_no_plano_horizontal((0.0, 0.0, 10.0), (1.0, 0.0, 0.0), 4.0) is None
    # plano atrás da câmera: olho em z = 10 olhando para cima (dz = +1), plano em z = 4 → t = −6, recusa
    assert vol.ponto_no_plano_horizontal((0.0, 0.0, 10.0), (1.0, 1.0, 1.0), 4.0) is None
    # rasante: dz/|d| = 0,01/√(1 + 0,0001) ≈ 0,0100 < sen 1° = 0,01745 → recusa; 0,02 → aceita, t = −6/−0,02 = 300
    assert vol.ponto_no_plano_horizontal((0.0, 0.0, 10.0), (1.0, 0.0, -0.01), 4.0) is None
    assert vol.ponto_no_plano_horizontal((0.0, 0.0, 10.0), (1.0, 0.0, -0.02), 4.0) == pytest.approx((300.0, 0.0))


def test_criar_caixa_pelo_3d_e_desfazer(ed):
    e, h = ed
    tipo = _pav(e, "Tipo")
    pav_id, campos = vol.campos_do_3d(e, "Caixa", [(20.0, 2.0, 10.0), (22.0, 5.0, 10.0)])
    assert pav_id == tipo.id
    assert campos["origem"] == pytest.approx((21.0, 3.5)) and campos["cota_base"] == pytest.approx(1.24)
    h.executar(vol.criar_pelo_3d(e, "Caixa", [(20.0, 2.0, 10.0), (22.0, 5.0, 10.0)]))
    obj, = tipo.volumetria
    assert (obj.largura, obj.profundidade) == pytest.approx((2.0, 3.0))
    # na 3ª ocorrência do Tipo a base fica em z = 10 (onde foi clicada)
    terceira = [s for s in gv.solidos_da_volumetria(e, obj, tipo.id) if s.ocorrencia == 3][0]
    assert terceira.z0 == pytest.approx(10.0)
    h.desfazer()
    assert tipo.volumetria == []


def test_so_o_primeiro_ponto_define_a_base(ed):
    """Os demais pontos valem só em planta (x, y): a caixa fica na cota do 1º clique."""
    e, _ = ed
    _, campos = vol.campos_do_3d(e, "Cilindro", [(25.0, 2.0, 10.0), (25.5, 2.0, 99.0)])
    assert campos["raio"] == pytest.approx(0.5) and campos["cota_base"] == pytest.approx(1.24)


def test_pontos_insuficientes(ed):
    e, _ = ed
    assert vol.campos_do_3d(e, "Caixa", [(20.0, 2.0, 10.0)]) is None
    assert vol.criar_pelo_3d(e, "Caixa", []) is None


def test_previa_do_3d(ed):
    from estructo.geometria.previa import solidos_da_previa_3d
    e, _ = ed
    prismas = solidos_da_previa_3d(e, "Cone", [(25.0, 2.0, 10.0), (26.0, 2.0, 10.0)])
    assert prismas and all(p.id.startswith("previa:") for p in prismas)
    assert min(p.z0 for p in prismas) == pytest.approx(3.0 + 1.24)       # 1ª ocorrência: piso 3 + base 1,24
    assert solidos_da_previa_3d(e, "Cone", [(25.0, 2.0, 10.0)]) == []
    assert math.isclose(max(p.z1 - p.z0 for p in prismas), 1.0)          # altura padrão 1 m


# --- na tela: o mesmo comando do ribbon corre na planta e no 3D ---------------------------------------------------
def _vista_com_cliques(monkeypatch, janela, tipo, z):
    """A 1ª vista 3D com o picking trocado por dicionários: o pixel (1; 1) cai na face em (20; 2; z); os pixels (2; 2),
    (3; 3) e (4; 4) não acham face e dão raios verticais por (22; 5), (22; 2) e (20; 5), de cima ou de baixo, que
    cortam o plano da base nesses pontos."""
    vista = janela._vistas_3d()[0]
    faces = {(1, 1): ((20.0, 2.0, z), (0.0, 0.0, 1.0), [(0.0, 0.0, z), (1.0, 0.0, z), (0.0, 1.0, z)])}
    raios = {(2, 2): ((22.0, 5.0, z + 10.0), (0.0, 0.0, -1.0)), (3, 3): ((22.0, 2.0, z + 10.0), (0.0, 0.0, -1.0)),
             (4, 4): ((20.0, 5.0, z - 3.0), (0.0, 0.0, 1.0))}
    monkeypatch.setattr(vista.renderer, "ponto_na_superficie", lambda x, y: faces.get((x, y)))
    monkeypatch.setattr(vista.renderer, "ponto_na_tela", lambda p: (1e6, 1e6))      # nenhum vértice perto do cursor
    monkeypatch.setattr(vista.renderer, "raio_no_pixel", lambda x, y: raios.get((x, y)))
    return vista


def test_caixa_por_dois_cliques_no_3d(qtbot, monkeypatch):
    """A face clicada fica 0,5 m acima do piso do pavimento da planta: a caixa (20; 2)–(22; 5) nasce com a base 0,5 m."""
    from tests.test_cortes_edicao import _janela
    janela, planta, ed, tipo = _janela(qtbot)
    z = tipo.cota + 0.5
    janela.registro.executar("volumetria.caixa")
    vista = _vista_com_cliques(monkeypatch, janela, tipo, z)
    assert planta.comando == "vol_caixa" and vista.modo_volumetria == "Caixa"
    vista.clicar(1, 1)
    assert vista._pontos_volumetria == [(20.0, 2.0, z)]
    assert vista.previa_de_volumetria(2, 2)                                   # prévia com o cursor
    vista.clicar(2, 2)
    obj, = tipo.volumetria
    assert obj.origem == pytest.approx((21.0, 3.5)) and obj.cota_base == pytest.approx(0.5)
    assert (obj.largura, obj.profundidade) == pytest.approx((2.0, 3.0))
    assert planta.comando is None and all(v.modo_volumetria is None for v in janela._vistas_3d())
    janela.pilha_desfazer.undo()
    assert tipo.volumetria == []


def test_extrusao_no_3d_com_enter(qtbot, monkeypatch):
    """Contorno (20; 2), (22; 2), (20; 5): triângulo de área 2 × 3 / 2 = 3 m², altura padrão 1 m → 3 m³."""
    from tests.test_cortes_edicao import _janela
    janela, planta, ed, tipo = _janela(qtbot)
    janela.registro.executar("volumetria.extrusao")
    vista = _vista_com_cliques(monkeypatch, janela, tipo, tipo.cota)
    for pixel in ((1, 1), (3, 3), (4, 4)):
        vista.clicar(*pixel)
    assert tipo.volumetria == []                     # a extrusão espera o Enter
    assert vista.concluir_volumetria()
    obj, = tipo.volumetria
    assert obj.tipo == "Extrusão" and gv.volume(obj) == pytest.approx(3.0) and obj.cota_base == pytest.approx(0.0)


def test_terminar_na_planta_encerra_no_3d(qtbot, monkeypatch):
    from tests.test_cortes_edicao import _janela
    janela, planta, ed, tipo = _janela(qtbot)
    janela.registro.executar("volumetria.cilindro")
    vista = _vista_com_cliques(monkeypatch, janela, tipo, tipo.cota)
    vista.clicar(1, 1)
    planta.ativar_selecionar()                       # Esc na planta
    assert vista.previa_de_volumetria(2, 2) == [] and vista.modo_volumetria is None
    vista.clicar(2, 2)                               # volta a ser clique de seleção
    assert tipo.volumetria == []
    janela.registro.executar("volumetria.cone")
    vista.encerrar_volumetria()                      # Esc no 3D: a planta segue no comando
    assert vista.modo_volumetria is None and planta.comando == "vol_cone"


def test_medir_encerra_a_volumetria_no_3d(qtbot, monkeypatch):
    """Um modo de cada vez na vista 3D: só um atalho de Esc ligado (dois iguais o Qt trata como ambíguos)."""
    from tests.test_cortes_edicao import _janela
    janela, planta, ed, tipo = _janela(qtbot)
    janela.registro.executar("volumetria.caixa")
    vista = janela._vistas_3d()[0]
    vista.definir_modo_medicao("Distância")
    assert vista.modo_volumetria is None
    assert vista.atalho_esc_medicao.isEnabled() and not vista.atalho_esc_volumetria.isEnabled()
    janela.registro.executar("volumetria.caixa")
    assert vista.modo_medicao is None and vista.atalho_esc_volumetria.isEnabled()
    assert not vista.atalho_esc_medicao.isEnabled()


def test_pavimento_na_cota_alta_com_erro_de_float32():
    """Piso a 100,08 m; o picking do VTK vem em float32 (ε = 2⁻²³ ≈ 1,19e-7 relativo, meio ulp em 100 m ≈ 3,8e-6 m).
    Ponto 5e-6 m abaixo do piso (erro de arredondamento, maior que 1e-6): conta como desse piso pela tolerância
    relativa 1e-6 × 100,08 ≈ 1e-4 m. 2 cm abaixo já é do pavimento de baixo."""
    from estructo.modelo import Edificio, Pavimento
    e = Edificio("Alto", pavimentos=[Pavimento("Térreo", 0.0, 3.0, "Térreo"), Pavimento("Topo", 100.08, 3.0, "Tipo")])
    nomes = {p.id: p.nome for p in e.pavimentos}
    assert nomes[vol.pavimento_da_cota(e, 100.08 - 5e-6)[0]] == "Topo"
    assert nomes[vol.pavimento_da_cota(e, 100.06)[0]] == "Térreo"
