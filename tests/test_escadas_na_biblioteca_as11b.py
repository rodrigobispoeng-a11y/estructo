"""AS.11b: as escadas na biblioteca por categoria. Escolhida a figura, a linha de comando pede os pontos um a um, na planta ou numa vista de lado, e o
último clique cria. Cada modelo se confere no mesmo exemplo que a figura dele mostra."""
import math

import pytest

from estructo.aplicacoes import catalogo_ligacoes as ct
from estructo.aplicacoes import padroes_de_ligacao as pl
from estructo.modelo import comandos as cm
from estructo.modelo import conjuntos_metalicos as cj
from estructo.modelo import vistas_trabalho as vt
from estructo_ui.vista_trabalho.figura_da_ligacao import exemplo, ligar, pontos_da_escada
from test_ligar_por_cliques_met36 import enter

ESCADAS = [m for m in ct.MODELOS if m.categoria == ct.ESCADAS]
RETA = ct.POR_ID["escada-reta"]

# Como nas ligações, os códigos vão para os projetos e não mudam.
CODIGOS = {"1001": "escada-reta", "1002": "escada-reta-grade", "1003": "escada-reta-soldada", "1004": "escada-reta-patamar", "1005": "escada-em-l", "1006": "escada-em-u", "1007": "marinheiro-parede",
           "1008": "marinheiro-parede-aberta", "1009": "marinheiro-perfil", "1010": "marinheiro-perfil-aberta", "1011": "helicoidal", "1012": "helicoidal-horaria"}


# --- sem tela ---------------------------------------------------------------------------------------------------------
def test_codigos_das_escadas():
    assert {m.codigo: m.id for m in ESCADAS if m.codigo in CODIGOS} == CODIGOS
    assert {m.tipo for m in ESCADAS} == {cj.ESCADA, cj.ESCADA_LU, cj.MARINHEIRO, cj.HELICOIDAL}
    for m in ESCADAS:
        assert m.por_pontos and len(m.passos) == 2 and set(m.valores) <= set(cj.padroes(m.tipo))
        assert cj.conferir(m.tipo, m.parametros())


def test_procura_por_codigo_nome_e_ingles():
    assert ct.procurar("1001")[0].id == "escada-reta"
    assert ct.procurar("101")[0].id == "base-gancho" and ct.procurar("103")[0].codigo == "103"         # 1010 também começa por 101
    assert {m.tipo for m in ct.procurar("ladder")} == {cj.MARINHEIRO}
    assert {m.tipo for m in ct.procurar("caracol")} == {cj.HELICOIDAL}
    assert {m.id for m in ct.procurar("landing")} >= {"escada-em-l", "escada-em-u"}
    assert {m.id for m in ct.procurar("escada")} == {m.id for m in ESCADAS}


@pytest.mark.parametrize("m", ESCADAS, ids=lambda m: m.id)
def test_o_exemplo_da_figura_se_cria(m):
    e, _ids = ligar(m)
    [c] = e.conjuntos_metalicos
    assert c.tipo == m.tipo and c.barras
    assert {k: c.parametros[k] for k in m.valores} == m.valores


@pytest.mark.parametrize("ident, forma", [("escada-em-l", cj.EM_L), ("escada-em-u", cj.EM_U)])
def test_a_escada_com_giro_da_figura_chega_na_viga(ident, forma):
    """2,10 m com espelhos de 17,5 cm: doze, seis em cada lance. O exemplo chega na face da viga sem andar e sem aviso."""
    from estructo.modelo import macros_escada_giro as eg
    e, [viga] = ligar(ct.POR_ID[ident])
    [c] = e.conjuntos_metalicos
    g = eg.resolver(c, c.parametros, e)
    assert c.parametros["forma"] == forma and (g.primeiro.n, g.segundo.n) == (6, 6) and g.primeiro.e == pytest.approx(0.175)
    assert not g.avisos and abs(g.andou) < 1e-6 and g.segundo.apoio.id == viga


def test_padrao_da_escada_nao_guarda_o_lugar():
    m = ct.POR_ID["marinheiro-parede"]
    p = pl.do_painel(m, {**m.parametros(), "largura": 0.55, "lado": cj.A_ESQUERDA}, "Da casa", pl.proximo_codigo((), ct.ESCADAS))
    assert p.codigo == "U1001"
    volta = pl.como_modelo(p)
    assert volta.valores["largura"] == 0.55 and volta.categoria == ct.ESCADAS and volta.passos == m.passos
    assert not {"subida", "lado", "inicio"} & set(volta.valores)
    assert pl.proximo_codigo([p], ct.ESCADAS) == "U1002" and pl.proximo_codigo([p], ct.BASES) == "U101"


# --- na tela ----------------------------------------------------------------------------------------------------------
LADO = vt.VistaTrabalho(nome="De lado", origem=(0.0, 0.0, 0.0), u=(1.0, 0.0, 0.0), v=(0.0, 0.0, 1.0))
PLANTA = vt.VistaTrabalho(nome="Planta", origem=(0.0, 0.0, 0.0), u=(1.0, 0.0, 0.0), v=(0.0, 1.0, 0.0))


@pytest.fixture
def abrir(qtbot):
    from estructo_ui.vista_trabalho.janela import JanelaVistaTrabalho

    def _abrir(m=RETA, vista=LADO):
        projeto, e, _ids = exemplo(m)
        historico = cm.Historico(projeto)
        v = JanelaVistaTrabalho(projeto, e, lambda dif: historico.executar(dif) or True)
        qtbot.addWidget(v)
        v.resize(1500, 900)
        v.abrir_vista(vista)
        return e, v
    return _abrir


def _marcar(v, *pontos):
    for p in pontos:
        v.quadro.marcar(tuple(map(float, p)))


def clicar(v, ponto):
    from PySide6.QtCore import Qt
    from PySide6.QtTest import QTest
    QTest.mouseClick(v.quadro, Qt.MouseButton.LeftButton, pos=v.quadro._ponto_na_tela(ponto).toPoint())


@pytest.mark.parametrize("m", ESCADAS, ids=lambda m: m.id)
def test_os_dois_pontos_criam_a_escada(abrir, m):
    e, v = abrir(m)
    v.usar(m.id)
    pontos = pontos_da_escada(m)
    for k, p in enumerate(m.passos):
        assert f"({k + 1} de 2): {p.texto}." in v.rotulo_instrucao.text() and not e.conjuntos_metalicos
        _marcar(v, pontos[k])
    [c] = e.conjuntos_metalicos
    assert c.tipo == m.tipo and v.macro.id == c.id
    assert {k: c.parametros[k] for k in m.valores} == m.valores
    assert v.modelo is None and not v.categorias.cartoes.selectedItems() and "Enter repete" in v.statusBar().currentMessage()


@pytest.mark.parametrize("m", ESCADAS, ids=lambda m: m.id)
def test_na_planta_a_altura_e_a_do_painel(abrir, m):
    e, v = abrir(m, PLANTA)
    v.usar(m.id)
    texto = v.rotulo_instrucao.text()
    assert f"(1 de 2): {m.passos[0].na(True)}." in texto and "a altura do painel" in texto
    assert v.painel.valores()["subida"] == cj.PELA_ALTURA and not v.painel.campos["altura"].isHidden()
    altura = 2.2 if m.id == "escada-reta-patamar" else 3.0
    v.painel.campos["altura"].definir_valor(altura)
    _marcar(v, (0, 0, 0))
    assert f"(2 de 2): {m.passos[1].na(True)}." in v.rotulo_instrucao.text()
    _marcar(v, (4.4 if m.tipo == cj.ESCADA else 1.0, 0, 0))
    [c] = e.conjuntos_metalicos
    assert c.parametros["subida"] == cj.PELA_ALTURA and c.parametros["altura"] == altura
    alto = max(max(b.inicio[2], b.fim[2]) for b in e.barras_metalicas if b.id in c.barras.values())
    assert alto >= altura - 0.35


def test_clique_no_desenho_esc_e_enter(abrir, qtbot):
    e, v = abrir()
    with qtbot.waitActive(v):
        v.show()
        v.activateWindow()
    v.categorias.abrir_categoria(ct.ESCADAS)
    v.categorias.cartoes.itemClicked.emit(v.categorias.cartoes.item(0))
    assert v.rotulo_instrucao.text() == ("1001 Escada reta com degraus de chapa (1 de 2): Clique no pé da escada. Depois, clique no topo, na face de cima da viga em que ela "
                                         "chega. Esc sai.")
    assert [i.text() for i in v.categorias.cartoes.selectedItems()] == [RETA.nome] and v.painel.titulo.text() == RETA.titulo
    pe, topo = pontos_da_escada(RETA)
    clicar(v, pe)
    assert "(2 de 2)" in v.rotulo_instrucao.text() and "Esc larga o ponto." in v.rotulo_instrucao.text()
    v._esc()
    assert "(1 de 2)" in v.rotulo_instrucao.text() and v.modelo is RETA
    clicar(v, pe)
    clicar(v, topo)
    [c] = e.conjuntos_metalicos
    assert math.dist(c.pontos[0], pe) < 0.05 and math.dist(c.pontos[1], topo) < 0.05
    enter(v)
    assert v.modelo is RETA and "(1 de 2)" in v.rotulo_instrucao.text() and v.painel.titulo.text() == RETA.titulo
    v._esc()
    assert v.modelo is None and not v.tipo_da_macro and "Escada" not in v.rotulo_instrucao.text() and not v.categorias.cartoes.selectedItems()


def test_recusa_diz_o_motivo_e_volta_ao_primeiro_ponto(abrir):
    e, v = abrir()
    v.usar("escada-reta")
    _marcar(v, (0, 0, 0), (0.05, 0, 2.0))                                             # quase a prumo
    assert not e.conjuntos_metalicos and v.modelo is RETA
    texto = v.rotulo_instrucao.text()
    assert "(1 de 2): " in texto and not texto.split("(1 de 2): ")[1].startswith("Clique") and "Clique no pé da escada." in texto
    _marcar(v, (0, 0, 0))
    assert "(2 de 2): Clique no topo" in v.rotulo_instrucao.text()
    _marcar(v, pontos_da_escada(RETA)[1])
    assert len(e.conjuntos_metalicos) == 1


def test_trocar_de_vista_guarda_a_escada_e_os_valores(abrir):
    _e, v = abrir()
    v.usar("escada-reta-grade")
    v.painel.campos["largura"].definir_valor(1.2)
    assert v.painel.valores()["subida"] == cj.ATE_O_PONTO and v.painel.campos["altura"].isHidden()
    v.abrir_vista(PLANTA)
    assert v.painel.valores()["subida"] == cj.PELA_ALTURA and not v.painel.campos["altura"].isHidden()
    assert v.modelo.id == "escada-reta-grade" and v.painel.valores()["largura"] == 1.2 and v.painel.valores()["degrau"] == cj.DE_GRADE
    assert "Clique no ponto em que ela chega" not in v.rotulo_instrucao.text().split("Depois")[0] and "a altura do painel" in v.rotulo_instrucao.text()


def test_do_3d_leva_a_vista_plana_e_volta_sem_ela(abrir):
    _e, v = abrir()
    v.abrir_3d()
    v.usar("helicoidal")
    assert not v.em_3d and v.modelo.id == "helicoidal" and "Clique no pé do poste" in v.rotulo_instrucao.text()
    v.abrir_3d()
    assert v.em_3d and v.modelo is None and not v.tipo_da_macro


def test_os_valores_da_figura_voltam_e_os_outros_ficam(abrir):
    _e, v = abrir()
    v.usar("escada-reta-soldada")
    v.painel.campos["largura"].definir_valor(1.3)
    v.usar("escada-reta")
    assert v.painel.valores()["prender"] == cj.PARAFUSADO
    v.usar("escada-reta-soldada")
    assert v.painel.valores()["prender"] == cj.SOLDADO


def test_favorita_e_padrao_do_usuario(abrir, tmp_path, monkeypatch):
    from PySide6.QtCore import QTimer
    from PySide6.QtWidgets import QApplication
    monkeypatch.setenv("ESTRUCTO_PADROES_LIGACAO", str(tmp_path / "padroes.json"))
    e, v = abrir()
    b = v.categorias
    b.padroes.favoritar("helicoidal")
    b.abrir_categoria("Favoritas")
    assert "helicoidal" in b.mostrados()
    b.padroes.favoritar("helicoidal")
    v.usar("escada-reta-soldada")
    assert not v.painel.botao_padrao.isHidden()
    v.painel.campos["largura"].definir_valor(1.35)

    def salvar():
        w = QApplication.activeModalWidget()
        assert "Os pontos se marcam a cada uso" in "\n".join(r.text() for r in w.findChildren(type(v.rotulo_instrucao)))
        w.nome.setText("Escada do escritório")
        w.accept()
    QTimer.singleShot(200, salvar)
    v.painel.botao_padrao.click()
    [p] = pl.abrir(tmp_path / "padroes.json")
    assert p.codigo == "U1001" and p.figura and b.categoria() == ct.ESCADAS and b.mostrados()[0] == p.na_biblioteca
    v.usar("escada-reta")
    antes = v.painel.valores()["largura"]
    v.usar(p.na_biblioteca)
    assert v.painel.valores()["largura"] == 1.35 and v.rotulo_instrucao.text().startswith("U1001 Escada do escritório (1 de 2)")
    _marcar(v, *pontos_da_escada(RETA))
    assert e.conjuntos_metalicos[0].parametros["largura"] == 1.35
    v.usar("escada-reta")
    assert v.painel.valores()["largura"] == antes                                     # o padrão não muda os valores guardados no painel


def test_a_outra_macro_nao_ganha_padrao(abrir):
    _e, v = abrir()
    v.usar(cj.TESOURA)
    assert v.painel.botao_padrao.isHidden() and v.modelo is None and "(1 de" not in v.rotulo_instrucao.text()
