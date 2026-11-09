"""D.2Q: aba Vento nos Dados do edifício (V0 pelo mapa de isopletas, S1, S2 e S3 informados). Sem forças (G05).

Oráculos:
- Leitura do DXF: contagem das entidades LINE por camada feita aqui, com um varredor próprio do texto do
  arquivo (pares código/valor), e comparada com os segmentos das cadeias montadas pelo leitor.
- Sugestão: mapa sintético com três isopletas retas verticais (x = 1, 2, 3 → 30, 35, 40 m/s), distâncias à mão.
- Atribuição: matriz 2×2 em que o "mais perto de cada linha" erra (soma 11) e o ótimo dá 3.
- Regra da sugestão: DUVIDAS D-13 (as duas vizinhas, adotada a maior; fora do mapa, nada).
"""
import math

import pytest
from PySide6.QtCore import QPointF

from estructo.modelo import ERRO, Edificio, Obra, Pavimento, Projeto, adicionar_edificio, validar
from estructo.modelo.anotacoes import Anotacao
from estructo.modelo.arquivo_provisorio import de_dicionario, para_dicionario
from estructo.modelo.emissao import Folha
from estructo.modelo import template_edificio as tpl
from estructo.modelo.vento import Vento, validar_vento
from estructo.normas.isopletas import (
    ARQUIVO_PADRAO, Isopleta, MapaInvalido, MapaIsopletas, _atribuicao, ler_mapa,
)
from estructo_ui.janelas.edificio import JanelaEdificio
from estructo_ui.mapa_isopletas import MapaIsopletasWidget


# --- leitura do DXF ------------------------------------------------------------------------------
def _contar_linhas_por_camada(texto: str) -> dict[str, int]:
    linhas = [l.strip() for l in texto.splitlines()]
    contagem: dict[str, int] = {}
    k = 0
    while k < len(linhas) - 1:
        if linhas[k] == "0" and linhas[k + 1] == "LINE":
            j = k + 2
            while j < len(linhas) - 1 and linhas[j] != "0":
                if linhas[j] == "8":
                    contagem[linhas[j + 1]] = contagem.get(linhas[j + 1], 0) + 1
                j += 2
            k = j
        else:
            k += 1
    return contagem


@pytest.fixture(scope="module")
def mapa() -> MapaIsopletas:
    return ler_mapa()


def test_segmentos_do_arquivo_viram_cadeias(mapa):
    contagem = _contar_linhas_por_camada(ARQUIVO_PADRAO.read_text(encoding="latin-1"))
    def segmentos(cadeias):
        return sum(len(c) - 1 for c in cadeias)
    assert segmentos(mapa.contornos) == contagem["55"]
    assert segmentos(mapa.divisas) == contagem["54"]
    assert segmentos(i.pontos for i in mapa.isopletas) == contagem["56"]
    assert all(c[0] == c[-1] for c in mapa.contornos)


def test_isopletas_rotuladas_de_30_a_50(mapa):
    assert len(mapa.isopletas) == 8
    assert mapa.velocidades() == [30.0, 35.0, 40.0, 45.0, 50.0]   # faixa da figura da NBR 6123


def test_atribuicao_acha_o_minimo_que_o_mais_perto_erra():
    assert _atribuicao([[1, 2], [1, 10]]) == [1, 0]               # 2 + 1 = 3 (o "mais perto" daria 11)
    assert _atribuicao([[5], [1], [3]]) == [None, 0, None]        # mais pontas que rótulos


DXF_MINIMO = """0\nSECTION\n2\nENTITIES\n{entidades}0\nENDSEC\n0\nEOF\n"""


def _line(camada, x1, y1, x2, y2):
    return f"0\nLINE\n8\n{camada}\n10\n{x1}\n20\n{y1}\n11\n{x2}\n21\n{y2}\n"


def _text(x, y, valor):
    return f"0\nTEXT\n8\n0\n10\n{x}\n20\n{y}\n1\n{valor}\n"


def _quadrado():
    return (_line(55, 0, 0, 4, 0) + _line(55, 4, 0, 4, 4) + _line(55, 4, 4, 0, 4) + _line(55, 0, 4, 0, 0))


def test_rotulos_que_discordam_recusam_o_arquivo(tmp_path):
    bom = tmp_path / "bom.dxf"
    bom.write_text(DXF_MINIMO.format(entidades=_quadrado() + _line(56, 1, 0, 1, 2) + _line(56, 1, 2, 1, 4)
                                     + _text(1, -0.2, "30") + _text(1, 4.2, "30")))
    m = ler_mapa(bom)
    assert [(i.velocidade, i.pontos) for i in m.isopletas] in (
        [(30.0, ((1.0, 0.0), (1.0, 2.0), (1.0, 4.0)))], [(30.0, ((1.0, 4.0), (1.0, 2.0), (1.0, 0.0)))])
    ruim = tmp_path / "ruim.dxf"
    ruim.write_text(DXF_MINIMO.format(entidades=_quadrado() + _line(56, 1, 0, 1, 4)
                                      + _text(1, -0.2, "30") + _text(1, 4.2, "35")))
    with pytest.raises(MapaInvalido):
        ler_mapa(ruim)
    sem = tmp_path / "sem.dxf"
    sem.write_text(DXF_MINIMO.format(entidades=_line(56, 1, 0, 1, 4)))
    with pytest.raises(MapaInvalido):
        ler_mapa(sem)


# --- sugestão ------------------------------------------------------------------------------------
def _sintetico() -> MapaIsopletas:
    quadrado = ((0.0, 0.0), (4.0, 0.0), (4.0, 4.0), (0.0, 4.0), (0.0, 0.0))
    iso = tuple(Isopleta(v, ((x, 0.0), (x, 4.0))) for x, v in ((1.0, 30.0), (2.0, 35.0), (3.0, 40.0)))
    return MapaIsopletas((quadrado,), (), iso)


def test_sugere_a_maior_das_duas_vizinhas():
    m = _sintetico()
    s = m.sugerir((1.4, 2.0))          # 30 a 0,4; 35 a 0,6; 40 a 1,6
    assert (s.menor, s.maior, s.v0) == (30.0, 35.0, 35.0)
    assert math.isclose(s.distancia_menor, 0.4) and math.isclose(s.distancia_maior, 0.6)
    s = m.sugerir((2.2, 1.0))          # 35 a 0,2; vizinhas 30 a 1,2 e 40 a 0,8 → 40
    assert (s.menor, s.maior) == (35.0, 40.0)
    s = m.sugerir((0.5, 1.0))          # antes da primeira: 30 a 0,5 e 35 a 1,5
    assert (s.menor, s.maior) == (30.0, 35.0)
    assert m.sugerir((5.0, 1.0)) is None        # fora do mapa
    assert MapaIsopletas(m.contornos, (), m.isopletas[:1]).sugerir((1.4, 2.0)) is None   # uma só velocidade


def test_entre_duas_isopletas_de_mesma_velocidade_sugere_essa_velocidade():
    """Pedido do Eng. Rodrigo (09/11/2026): ponto entre duas isopletas de 30 m/s (como no centro do Brasil)
    sugeria 35 m/s. Oráculo manual: 30 em y = 1 e em y = 3, 35 em x = 3,5; ponto (1; 2). Para cima e para
    baixo a primeira isopleta é a de 30 (a 1,0); a de 35 está a 2,5 → vizinhas 30 e 30, sugestão 30."""
    quadrado = ((0.0, 0.0), (4.0, 0.0), (4.0, 4.0), (0.0, 4.0), (0.0, 0.0))
    iso = (Isopleta(30.0, ((0.0, 1.0), (3.0, 1.0))), Isopleta(30.0, ((0.0, 3.0), (3.0, 3.0))),
           Isopleta(35.0, ((3.5, 0.0), (3.5, 4.0))))
    s = MapaIsopletas((quadrado,), (), iso).sugerir((1.0, 2.0))
    assert (s.menor, s.maior, s.v0) == (30.0, 30.0, 30.0)
    assert math.isclose(s.distancia_menor, 1.0) and math.isclose(s.distancia_maior, 1.0)
    # perto da de 35 (x = 3,2), entre a de 30 e a de 35: volta a ser 35
    s = MapaIsopletas((quadrado,), (), iso).sugerir((3.2, 2.0))
    assert (s.menor, s.maior) == (30.0, 35.0)


def test_ponto_na_concavidade_de_uma_isopleta_curva():
    """Revisão D.2S: 30 m/s em parábola y = 0,5·x² (vértice abaixo do ponto), 35 m/s em y = 4; ponto (0; 1).
    Oráculo manual: para baixo a de 30 a 1,0; para cima a de 35 a 3,0. A parábola, cruzada de novo pelos
    raios laterais, não pode ser a vizinha do lado oposto → vizinhas 30 e 35, sugestão 35."""
    quadrado = ((-4.0, -1.0), (4.0, -1.0), (4.0, 5.0), (-4.0, 5.0), (-4.0, -1.0))
    parabola = tuple((x / 10, 0.5 * (x / 10) ** 2) for x in range(-28, 29))
    iso = (Isopleta(30.0, parabola), Isopleta(35.0, ((-4.0, 4.0), (4.0, 4.0))))
    s = MapaIsopletas((quadrado,), (), iso).sugerir((0.0, 1.0))
    assert (s.menor, s.maior, s.v0) == (30.0, 35.0, 35.0)
    assert math.isclose(s.distancia_maior, 3.0)


def test_mapa_real_dentro_e_fora(mapa):
    x0, y0, x1, y1 = mapa.limites
    assert not mapa.dentro((x0 - 10, y0 - 10)) and not mapa.dentro((x1 + 10, y1 + 10))
    iso = mapa.isopletas[0]
    meio = iso.pontos[len(iso.pontos) // 2]
    if mapa.dentro(meio):
        s = mapa.sugerir(meio)
        assert iso.velocidade in (s.menor, s.maior)   # sobre a isopleta, ela é uma das vizinhas


# --- modelo --------------------------------------------------------------------------------------
def test_validacao_do_vento():
    assert validar_vento(Vento()) == []
    assert validar_vento(Vento(v0=35.0)) == []
    assert [c for c, _ in validar_vento(Vento(v0=10.0, s1=3.0, categoria="VI", classe="D", s3=0.1))] == \
        ["v0", "s1", "s3", "categoria", "classe"]
    assert [c for c, _ in validar_vento(Vento(v0=float("nan")))] == ["v0"]
    e = Edificio("T", "Residencial", pavimentos=[Pavimento("Térreo", 0.0, 3.0, "Térreo")])
    e.vento = Vento(v0=70.0)
    problemas = validar(Projeto(obra=Obra("X", autores=["A"]), edificios=[e]))
    assert any(p.severidade == ERRO and p.caminho == "edificios[0].vento.v0" for p in problemas)


def test_vento_vai_e_volta_no_arquivo_e_o_template_esquece_o_v0(tmp_path):
    e = Edificio("T", "Residencial", pavimentos=[Pavimento("Térreo", 0.0, 3.0, "Térreo")])
    e.vento = Vento(35.0, "mapa", 1.1, "III", "C", 1.05, "obra no alto do morro")
    p = Projeto(obra=Obra("X", autores=["A"]), edificios=[e])
    assert de_dicionario(para_dicionario(p)).edificios[0].vento == e.vento
    destino = tpl.salvar(tpl.do_projeto(p, e), tmp_path / "t.json")
    assert tpl.ler(destino).edificio.vento == Vento(0.0, "", 1.1, "III", "C", 1.05, "obra no alto do morro")
    assert e.vento.v0 == 35.0                         # o original não muda


# --- tela ----------------------------------------------------------------------------------------
def test_widget_converte_e_emite(qtbot, mapa):
    w = MapaIsopletasWidget(mapa)
    qtbot.addWidget(w)
    w.resize(400, 360)
    x0, y0, x1, y1 = mapa.limites
    meio = ((x0 + x1) / 2, (y0 + y1) / 2)
    volta = w.para_desenho(w.para_tela(meio))
    assert math.isclose(volta[0], meio[0]) and math.isclose(volta[1], meio[1])
    assert w.para_tela((x0, y1)).y() < w.para_tela((x0, y0)).y()      # norte para cima
    with qtbot.waitSignal(w.pontoEscolhido) as sinal:
        w.escolher(*meio)
    assert sinal.args == list(meio) and w.ponto == meio
    w.grab()                                          # pinta sem erro


def _janela(qtbot):
    p = Projeto(obra=Obra("Obra", autores=["A"]))
    e = adicionar_edificio(p, Edificio("Torre", "Residencial", pavimentos=[
        Pavimento("Fundação", -1.0, 1.0, "Fundação"), Pavimento("Térreo", 0.0, 3.0, "Térreo"),
        Pavimento("Tipo", 3.0, 2.88, "Tipo")]))
    e.anotacoes = [Anotacao("Furo na viga V3")]
    e.folhas = [Folha("Formas — Tipo")]
    j = JanelaEdificio(e, projeto=p)
    qtbot.addWidget(j)
    return j, e


def test_aba_vento_sugere_e_so_aplica_ao_confirmar(qtbot, mapa):
    j, e = _janela(qtbot)
    assert not j.botao_usar_v0.isEnabled() and j.v0.value() == 0
    meio = mapa.isopletas[0].pontos[len(mapa.isopletas[0].pontos) // 2]
    alvo = next(p for p in ((700.0, 380.0), meio) if mapa.dentro(p))
    j.mapa_vento.escolher(*alvo)
    s = mapa.sugerir(alvo)
    assert j.botao_usar_v0.isEnabled() and f"{s.maior:.0f} m/s" in j.sugestao_v0.text()
    assert j.v0.value() == 0 and not j.barra.botao_aplicar.isEnabled()     # só mostrou a sugestão
    j.usar_sugestao_v0()
    v = j.vento()
    assert v.v0 == s.maior and f"vizinhas {s.menor:.0f} e {s.maior:.0f}" in v.origem_v0
    assert j.barra.botao_aplicar.isEnabled()
    j.v0.setValue(32.0)
    assert j.vento().origem_v0 == "informado pelo usuário"
    j.v0.setValue(10.0)                               # abaixo da faixa: OK desliga
    assert not j.barra.botao_aplicar.isEnabled()
    x0, y0, _, _ = mapa.limites
    j.mapa_vento.escolher(x0 - 50, y0 - 50)
    assert not j.botao_usar_v0.isEnabled() and "fora do mapa" in j.sugestao_v0.text()


def test_editar_dados_do_edificio_nao_perde_anotacoes_nem_folhas(qtbot):
    """Achado do D.2Q: `edificio()` montava um Edificio novo sem as anotações e folhas do D.2O."""
    j, e = _janela(qtbot)
    j.s1.setValue(1.1)
    j.categoria.setCurrentIndex(j.categoria.findData("II"))
    novo = j.edificio()
    assert (novo.vento.s1, novo.vento.categoria) == (1.1, "II")
    assert novo.anotacoes == e.anotacoes and novo.folhas == e.folhas
    assert novo.anotacoes is not e.anotacoes
