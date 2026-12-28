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

DA_CATEGORIA = [m for m in ct.MODELOS if m.categoria == ct.ESCADAS]
ESCADAS, GUARDA_CORPOS = [m for m in DA_CATEGORIA if m.por_pontos], [m for m in DA_CATEGORIA if not m.por_pontos]
RETA = ct.POR_ID["escada-reta"]

# Como nas ligações, os códigos vão para os projetos e não mudam.
CODIGOS = {"1001": "escada-reta", "1002": "escada-reta-grade", "1003": "escada-reta-soldada", "1004": "escada-reta-patamar", "1005": "escada-em-l", "1006": "escada-em-u", "1007": "marinheiro-parede",
           "1008": "marinheiro-parede-aberta", "1009": "marinheiro-perfil", "1010": "marinheiro-perfil-aberta", "1011": "helicoidal", "1012": "helicoidal-horaria",
           "1013": "escada-central", "1014": "escada-central-madeira", "1015": "escada-tres-lances-l", "1016": "escada-tres-lances-u", "1017": "guarda-corpo",
           "1018": "guarda-corpo-balaustres"}


# --- sem tela ---------------------------------------------------------------------------------------------------------
def test_codigos_das_escadas():
    assert {m.codigo: m.id for m in DA_CATEGORIA if m.codigo in CODIGOS} == CODIGOS
    assert {m.tipo for m in ESCADAS} == {cj.ESCADA, cj.ESCADA_LU, cj.ESCADA_CENTRAL, cj.MARINHEIRO, cj.HELICOIDAL}
    assert {m.tipo for m in GUARDA_CORPOS} == {cj.GUARDA_CORPO}
    for m in DA_CATEGORIA:
        assert m.da_estrutura and len(m.passos) == (2 if m.por_pontos else 1) and set(m.valores) <= set(cj.padroes(m.tipo))
        assert cj.conferir(m.tipo, m.parametros())


def test_procura_por_codigo_nome_e_ingles():
    assert ct.procurar("1001")[0].id == "escada-reta"
    assert ct.procurar("101")[0].id == "base-gancho" and ct.procurar("103")[0].codigo == "103"         # 1010 também começa por 101
    assert {m.tipo for m in ct.procurar("ladder")} == {cj.MARINHEIRO}
    assert {m.tipo for m in ct.procurar("caracol")} == {cj.HELICOIDAL}
    assert {m.id for m in ct.procurar("landing")} >= {"escada-em-l", "escada-em-u"}
    assert {m.id for m in ct.procurar("escada")} == {m.id for m in DA_CATEGORIA}
    assert {m.id for m in ct.procurar("guarda-corpo")} == {m.id for m in ct.procurar("handrail")} == {m.id for m in GUARDA_CORPOS}
    assert {m.id for m in ct.procurar("longarina central")} == {"escada-central", "escada-central-madeira"}
    assert {m.id for m in ct.procurar("tres lances")} == {"escada-tres-lances-l", "escada-tres-lances-u"}


@pytest.mark.parametrize("m", DA_CATEGORIA, ids=lambda m: m.id)
def test_o_exemplo_da_figura_se_cria(m):
    e, _ids = ligar(m)
    *_a_escada, c = e.conjuntos_metalicos
    assert c.tipo == m.tipo and c.barras
    assert {k: c.parametros[k] for k in m.valores} == m.valores


@pytest.mark.parametrize("ident, forma", [("escada-em-l", cj.EM_L), ("escada-em-u", cj.EM_U)])
def test_a_escada_com_giro_da_figura_chega_na_viga(ident, forma):
    """2,10 m com espelhos de 17,5 cm: doze, seis em cada lance. O exemplo chega na face da viga sem andar e sem aviso."""
    from estructo.modelo import macros_escada_giro as eg
    e, [viga] = ligar(ct.POR_ID[ident])
    [c] = e.conjuntos_metalicos
    g = eg.resolver(c, c.parametros, e)
    assert c.parametros["forma"] == forma and [s.n for s in g.lances] == [6, 6] and g.lances[0].e == pytest.approx(0.175)
    assert not g.avisos and abs(g.andou) < 1e-6 and g.lances[-1].apoio.id == viga


@pytest.mark.parametrize("ident, sai", [("escada-tres-lances-l", (-1.0, 0.0)), ("escada-tres-lances-u", (1.0, 0.0))])
def test_a_de_tres_lances_da_figura_chega_na_viga(ident, sai):
    """3,15 m com espelhos de 17,5 cm: dezoito, seis em cada lance. O primeiro sobe em +x. Em L duas vezes para a esquerda, o terceiro volta em −x; em U para a
    esquerda e depois para a direita, segue em +x ao lado dos outros, sem passar por cima do primeiro."""
    from estructo.modelo import macros_escada_giro as eg
    e, [viga] = ligar(ct.POR_ID[ident])
    [c] = e.conjuntos_metalicos
    g = eg.resolver(c, c.parametros, e)
    assert [s.n for s in g.lances] == [6, 6, 6] and g.lances[0].e == pytest.approx(0.175) and len(g.viradas) == 2
    assert tuple(g.lances[-1].d[:2]) == pytest.approx(sai, abs=1e-9)
    assert not g.avisos and abs(g.andou) < 1e-6 and g.lances[-1].apoio.id == viga


@pytest.mark.parametrize("ident", ("escada-central", "escada-central-madeira"))
def test_a_de_longarina_central_da_figura(ident):
    """1,44 m com oito espelhos de 18 cm, uma longarina só, que chega na viga do exemplo."""
    from estructo.modelo import macros_escada_central as mc
    e, [viga] = ligar(ct.POR_ID[ident])
    [c] = e.conjuntos_metalicos
    r = mc.resolver(c, c.parametros, e)
    assert [k for k in c.barras if k.startswith("LC")] == ["LC1"] and r.s.n == 8 and r.s.e == pytest.approx(0.18) and r.s.apoio.id == viga
    assert any(q.madeira for q in e.chapas_metalicas) == (ident == "escada-central-madeira")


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
    _marcar(v, (4.4 if m.tipo in (cj.ESCADA, cj.ESCADA_CENTRAL) else 1.0, 0, 0))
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


# --- o guarda-corpo (AS.11b3) -------------------------------------------------------------------------------------------
NO_LADO = ct.POR_ID["guarda-corpo"]
NA_VIGA = ct.POR_ID["guarda-corpo-balaustres"]


@pytest.mark.parametrize("m", GUARDA_CORPOS, ids=lambda m: m.id)
def test_o_clique_na_peca_e_o_enter_criam_o_guarda_corpo(abrir, qtbot, m):
    e, v = abrir(m)
    [peca] = [i for i in exemplo_ids(e, m)]
    v.usar(m.id)
    assert v.rotulo_instrucao.text() == f"{m.titulo}: Clique na longarina da escada, na viga ou no piso metálico. Esc sai."
    assert v.painel.titulo.text() == m.titulo and not v.painel.botao_aplicar.isEnabled()
    antes = len(e.conjuntos_metalicos)
    v._peca_clicada(peca, False)
    texto = v.rotulo_instrucao.text()
    assert "Enter cria." in texto and m.mais in texto and f"Em {nome_da(e, peca)}" in texto and v.quadro.previa
    enter(v)
    assert len(e.conjuntos_metalicos) == antes + 1
    c = e.conjuntos_metalicos[-1]
    assert c.tipo == cj.GUARDA_CORPO and c.base == [peca] and c.parametros["fechar"] == m.valores["fechar"]
    assert v.modelo is None and v.macro.id == c.id and "Enter repete" in v.statusBar().currentMessage()
    v.quadro.setFocus()
    v.usar(v.ultima_ligacao)
    assert v.modelo is m and not v.selecao and "Clique na longarina" in v.rotulo_instrucao.text()


def exemplo_ids(e, m) -> list[str]:
    return [e.conjuntos_metalicos[0].barras["LD1"]] if m is NO_LADO else [e.barras_metalicas[0].id]


def nome_da(e, ident: str) -> str:
    return next(b.nome for b in e.barras_metalicas if b.id == ident)


def test_guarda_corpo_recusa_o_pilar_e_solta_a_peca_clicada_de_novo(abrir):
    from estructo.modelo import barras_metalicas as bm
    e, v = abrir(NA_VIGA)
    e.barras_metalicas.append(bm.BarraMetalica("P9", inicio=(2.0, 0.0, 0.0), fim=(2.0, 0.0, 3.0), perfil="W 200 × 46,1", funcao="Pilar"))
    v.recarregar()
    v.usar(NA_VIGA.id)
    viga, pilar = (b.id for b in e.barras_metalicas)
    v._peca_clicada(pilar, False)
    assert "P9 não recebe guarda-corpo. Clique na longarina" in v.rotulo_instrucao.text() and not v.selecao
    enter(v)
    assert not e.conjuntos_metalicos and v.modelo is NA_VIGA                              # sem peça, o Enter não cria nem larga o comando
    v._peca_clicada(viga, False)
    assert "não recebe" not in v.rotulo_instrucao.text() and v.selecao == {viga}
    v._peca_clicada(viga, False)
    assert not v.selecao and "Clique na longarina" in v.rotulo_instrucao.text()


def test_guarda_corpo_diz_o_que_impede_e_some_quando_passa(abrir):
    e, v = abrir(NA_VIGA)
    v.usar(NA_VIGA.id)
    v._peca_clicada(e.barras_metalicas[0].id, False)
    v.painel.campos["desvio"].definir_valor(0.5)                                          # longe da mesa da viga
    v.painel.mudou.emit()
    assert "O montante não assenta no apoio" in v.rotulo_instrucao.text() and "Enter cria" not in v.rotulo_instrucao.text()
    enter(v)
    assert not e.conjuntos_metalicos
    v.painel.campos["desvio"].definir_valor(0.0)
    v.painel.mudou.emit()
    assert "não assenta" not in v.rotulo_instrucao.text() and "Enter cria" in v.rotulo_instrucao.text()


def test_guarda_corpo_na_troca_de_vista_e_no_3d(abrir):
    _e, v = abrir(NA_VIGA)
    v.usar(NA_VIGA.id)
    v.painel.campos["altura"].definir_valor(1.3)
    v.abrir_vista(PLANTA)
    assert v.modelo is NA_VIGA and v.painel.valores()["altura"] == 1.3 and v.rotulo_instrucao.text().startswith("1018 ")
    v.abrir_3d()
    assert v.em_3d and v.modelo is None and not v.tipo_da_macro
    v.usar(NA_VIGA.id)
    assert not v.em_3d and v.modelo is NA_VIGA


def test_guarda_corpo_na_longarina_central(abrir):
    """AS.11f: pelo mesmo cartão, o clique na longarina única cria o guarda-corpo dela."""
    central = ct.POR_ID["escada-central"]
    e, v = abrir(central)
    v.usar(central.id)
    _marcar(v, *pontos_da_escada(central))
    longarina = e.conjuntos_metalicos[0].barras["LC1"]
    v.usar(NO_LADO.id)
    v._peca_clicada(longarina, False)
    assert "Enter cria." in v.rotulo_instrucao.text(), v.rotulo_instrucao.text()
    enter(v)
    assert e.conjuntos_metalicos[-1].tipo == cj.GUARDA_CORPO and e.conjuntos_metalicos[-1].base == [longarina]


def test_guarda_corpo_na_viga_de_concreto_e_recusa_do_pilar_de_concreto(qtbot):
    from estructo_ui.vista_trabalho.janela import JanelaVistaTrabalho
    from test_piso_metalico_as6 import _mezanino
    p, e = _mezanino()
    viga, pilar = e.pavimentos[1].vigas[0], e.pilares[0]
    viga.perfil, viga.b, viga.h, pilar.lances[0].perfil = "", 0.30, 0.40, ""
    h = cm.Historico(p)
    v = JanelaVistaTrabalho(p, e, lambda d: h.executar(d) or True)
    qtbot.addWidget(v)
    v.abrir_vista(next(x for x in v.vistas if x.grupo == vt.PLANTA and abs(x.origem[2] - 3.0) < 0.3))
    v.usar(NA_VIGA.id)
    v._peca_clicada(pilar.id, False)
    assert "P1 não recebe guarda-corpo." in v.rotulo_instrucao.text() and not v.selecao
    v._peca_clicada(viga.id, False)
    assert "Em V1. " in v.rotulo_instrucao.text() and "Enter cria." in v.rotulo_instrucao.text()
    enter(v)
    assert [c.base for c in e.conjuntos_metalicos] == [[viga.id]]


def test_guarda_corpo_recusa_o_parafuso(abrir):
    e, v = abrir(NO_LADO)
    v.usar(NO_LADO.id)
    grupo = next(x.peca for x in v.quadro.conteudo.pecas if x.peca.tipo == "Parafusos")
    v._peca_clicada(grupo.id, False)
    assert f"{grupo.nome} não recebe guarda-corpo." in v.rotulo_instrucao.text() and not v.selecao


def test_guarda_corpo_volta_a_pedir_a_peca_quando_ela_e_apagada(abrir):
    e, v = abrir(NA_VIGA)
    v.usar(NA_VIGA.id)
    v._peca_clicada(e.barras_metalicas[0].id, False)
    assert "Enter cria" in v.rotulo_instrucao.text()
    e.barras_metalicas.clear()
    v.recarregar()
    assert "Enter cria" not in v.rotulo_instrucao.text() and "Clique na longarina" in v.rotulo_instrucao.text()
    assert not v.quadro.previa and not v.painel.botao_aplicar.isEnabled()


def test_padrao_do_guarda_corpo_nao_guarda_o_lado():
    p = pl.do_painel(NA_VIGA, {**NA_VIGA.parametros(), "altura": 1.3, "lado": "À direita"}, "Da casa", pl.proximo_codigo((), ct.ESCADAS))
    volta = pl.como_modelo(p)
    assert volta.valores["altura"] == 1.3 and "lado" not in volta.valores and volta.mais == NA_VIGA.mais and not volta.por_pontos
