"""BP.4b: telhas, painéis e steel deck do escritório. Oráculos: as medidas publicadas dos de fábrica (peso da bobina, concreto na onda e laje mínima
que o catálogo do fabricante dá) e o produto de fábrica, que a cópia tem de reproduzir."""
from __future__ import annotations

import json
import multiprocessing
from dataclasses import asdict, replace

import pytest
from PySide6.QtWidgets import QDialog, QMessageBox

from estructo.aco import biblioteca as bb
from estructo.aco import materiais as mt
from estructo.modelo import Edificio, Pavimento, Projeto, arquivo_provisorio
from estructo.modelo import catalogo_steel_deck as ct
from estructo.modelo import conjuntos_metalicos as cj
from estructo.modelo import fechamentos as fe
from estructo.modelo import produtos_fechamento as pr
from estructo.modelo import produtos_proprios as pp
from estructo_ui.janelas import central_fechamentos as cf
from estructo_ui.janelas import central_perfis as cp

TELHA = replace(pp.de_fabrica("Trapezoidal 40/980", "Telha 40 do fornecedor"), fonte="Catálogo fictício",
                variantes=(pr.Variante("0,60 mm", 0.0006, 5.9, 2.0),))
DECK = pp.completo(replace(pp.de_fabrica("MF-75", "Fôrma 75 fictícia"), fonte="Catálogo fictício", variantes=(pr.Variante("0,90 mm", 0.0009, 10.5),),
                           deck=((0.86, 300.0, 1200.0, 1_100_000.0, 25_000.0, 37.5, 8.0, 25.0, 120.0, 0.03, 1.25),)))


@pytest.fixture(autouse=True)
def _limpa():
    yield
    bb.assumir(None)
    bb.usar(bb.Biblioteca())


def _com(*produtos) -> bb.Biblioteca:
    b = bb.Biblioteca()
    for p in produtos:
        bb.guardar_produto(b, p)
    bb.usar(b)
    return b


# --- o que sai das medidas ----------------------------------------------------------------------------------------------
def test_concreto_na_onda_e_laje_minima_a_mao():
    """MF-75: 75 mm × (119 + 18)/274 = 37,5 mm; MF-50: 50 × (130 + 22,5)/305 = 25 mm, como no catálogo. Laje mínima da onda de 60: 110 mm."""
    assert pp.concreto_na_onda(0.075, 0.274, 0.119, 0.018) == pytest.approx(0.0375)
    assert pp.concreto_na_onda(0.050, 0.305, 0.130, 0.0225) == pytest.approx(0.025)
    p = pp.completo(replace(DECK, altura=0.060, laje_minima=0.0))
    assert p.laje_minima == pytest.approx(0.110) and p.concreto == pytest.approx(0.030)


def test_peso_da_bobina_a_mao():
    """0,60 mm × 1,20 m × 7850 kg/m³ ÷ 0,98 m = 5,77 kg/m²."""
    assert pp.peso_da_bobina(0.0006, 0.98) == pytest.approx(5.77, abs=0.005)


@pytest.mark.parametrize("nome", list(pr.PRODUTOS))
def test_copia_do_de_fabrica_da_o_mesmo(nome):
    _com(pp.de_fabrica(nome, "Cópia"))
    a, b = pr.PRODUTOS[nome], pr.produtos()["Cópia"]
    assert replace(b, nome=nome, deck=()) == pp.ProdutoProprio(**vars(a)) and "Cópia" in pr.da_linha(a.linha) and pr.espessuras("Cópia") == pr.espessuras(nome)
    for v in a.variantes:
        assert pp.nome_da_variante(a.linha, v.e, v.nucleo, a.isolante) == v.nome and b.secao(v) == a.secao(v)
        if a.linha == pr.DECK:
            de, da_copia = ct.DE_FABRICA[nome, v.nome], ct.de_partida("Cópia", v.nome)
            assert replace(da_copia, fonte="") == replace(de, fonte="", tabela=())


@pytest.mark.parametrize(("p", "motivo"), [
    (replace(TELHA, linha="Outro"), "tipo de produto"), (replace(TELHA, util=0.0), "largura útil"), (replace(TELHA, comprimento=50.0), "comprimento"),
    (replace(TELHA, altura=0.0), "altura da onda"), (replace(TELHA, crista=0.15), "não cabem no passo"), (replace(TELHA, passo=2.0), "não cabe na largura"),
    (replace(TELHA, variantes=()), "ao menos uma"), (replace(TELHA, variantes=TELHA.variantes * 2), "iguais"),
    (replace(TELHA, variantes=(pr.Variante("a", 0.05, 5.0),)), "até 3 mm"), (replace(TELHA, variantes=(pr.Variante("a", 0.0006, 0.0),)), "peso"),
    (replace(TELHA, variantes=(pr.Variante("a", float("nan"), 5.0),)), "inválido"), (replace(DECK, laje_minima=0.10), "50 mm"),
    (replace(DECK, deck=((*DECK.deck[0][:-1], 0.5),)), "γsl"), (replace(DECK, deck=((1.0, *DECK.deck[0][1:]),)), "sem o zinco"),
    (replace(DECK, deck=((1.0,),)), "mal formados"), (replace(TELHA, nome="trapezoidal 40/980"), "já existe"),
    (replace(pp.de_fabrica("Isotelha trapezoidal 1000", "x"), variantes=(pr.Variante("a", 0.00043, 9.0),)), "isolante"),
])
def test_medidas_que_nao_servem(p, motivo):
    with pytest.raises(ValueError, match=motivo):
        bb.guardar_produto(bb.Biblioteca(), p)


# --- arquivo, projeto e processos ----------------------------------------------------------------------------------------
def test_arquivo_vai_e_volta_e_o_antigo_abre(tmp_path):
    b = _com(TELHA, DECK)
    arq = tmp_path / bb.NOME_ARQUIVO
    bb.gravar(b, arq)
    assert bb.abrir(arq).produtos == [TELHA, DECK]
    dados = json.loads(arq.read_text(encoding="utf-8"))
    del dados["produtos"]
    arq.write_text(json.dumps(dados), encoding="utf-8")
    assert bb.abrir(arq).produtos == []
    outra = bb.Biblioteca()
    assert bb.juntar(outra, b) == ([TELHA.nome, DECK.nome], []) and bb.juntar(outra, b)[1] == [TELHA.nome, DECK.nome]


def _projeto(*produtos) -> Projeto:
    e = Edificio(nome="E", pavimentos=[Pavimento(nome="Piso")])
    p = Projeto(edificios=[e])
    for x in produtos:
        e.conjuntos_metalicos.append(cj.ConjuntoMetalico("Piso", cj.AREA, [(0, 0, 0), (6, 0, 0), (6, 4, 0), (0, 4, 0)],
                                                         parametros=dict(linha=x.linha, produto=x.nome, espessura=x.variantes[0].nome)))
    return p


def test_o_projeto_leva_os_que_usa(tmp_path):
    _com(TELHA, DECK)
    arq = tmp_path / "obra.json"
    arquivo_provisorio.salvar(_projeto(DECK), arq)
    bb.usar(bb.Biblioteca())                                                   # outra máquina, sem a biblioteca
    lido = arquivo_provisorio.abrir(arq)
    assert [d["nome"] for d in lido.produtos_proprios] == [DECK.nome]
    v = cj.conferir(cj.AREA, lido.edificios[0].conjuntos_metalicos[0].parametros)
    assert pr.do_painel(v) == (DECK, DECK.variantes[0]) and TELHA.nome not in pr.produtos()


def _no_processo(produto: str, espessura: str):
    return pr.do_painel(dict(linha=pr.DECK, produto=produto, espessura=espessura))[1].peso, ct.de_partida(produto, espessura).fy


def test_processo_de_trabalho_do_windows_conhece_os_produtos():
    _com(DECK)
    with multiprocessing.get_context("spawn").Pool(1) as p:
        assert p.apply(_no_processo, (DECK.nome, "0,90 mm")) == (10.5, 300.0)


def test_catalogo_da_laje_parte_do_produto_e_o_projeto_completa():
    _com(DECK)
    e = Edificio(nome="E")
    d = ct.dados(e, DECK.nome, "0,90 mm")
    assert (d.fy, d.inercia, d.m, d.k, d.fonte) == (300, 1_100_000, 120, 0.03, "Catálogo fictício")
    assert ct.com_mudanca(e, DECK.nome, "0,90 mm", d) == {}                    # igual ao da biblioteca, nada fica no projeto
    e.catalogo_steel_deck = ct.importar(e, ";".join(ct.COLUNAS) + f"\n{DECK.nome};0,90 mm;150;3,00;500;kgf/m²;Tabela fictícia\n")
    assert ct.dados(e, DECK.nome, "0,90 mm").tabela[0][2] == pytest.approx(4.903, abs=0.001) and ct.dados(e, DECK.nome, "0,90 mm").fy == 300


def test_chapas_do_produto_na_area():
    """Área de 6 × 4 m com chapas de 0,82 m e laje de 150 mm: 24 m² × (0,150 − 0,0375) de concreto."""
    _com(DECK)
    p = _projeto(DECK)
    q = fe.paginar(p.edificios[0], p.edificios[0].conjuntos_metalicos[0])
    assert (q.produto, q.variante) == (DECK, DECK.variantes[0]) and q.area == pytest.approx(24.0) and q.concreto == pytest.approx(24 * 0.1125)


def test_laje_do_escritorio_calcula_como_a_de_fabrica_completada_no_projeto():
    """A mesma fôrma pelos dois caminhos: MF-75 com m e k digitados no projeto, e a cópia com eles na biblioteca."""
    from estructo.aco import laje_mista as lm
    from tests.test_laje_steel_deck_as9f import _deck, _galpao, _viga
    dela = pp.de_fabrica("MF-75", "Cópia")
    completa = replace(dela, deck=tuple((*x[:8], 120.0, 0.03, 1.25) for x in dela.deck))
    _com(completa)
    saidas = []
    for nome in ("MF-75", "Cópia"):
        _p, e = _galpao()
        for x in (3.0, 6.0, 9.0):
            _viga(e, x)
        if nome == "MF-75":
            e.catalogo_steel_deck = ct.com_mudanca(e, nome, "1,25 mm", replace(ct.DE_FABRICA[nome, "1,25 mm"], m=120.0, k=0.03))
        _deck(e, produto=nome, espessura="1,25 mm")
        r, = lm.do_edificio(e)
        assert not r.sem_verificar
        saidas.append([(i.nome, i.solicitante, i.limite) for i in r.itens])
    assert saidas[0] == saidas[1] and any("isalhamento longitudinal" in n for n, _s, _l in saidas[0])


# --- telas --------------------------------------------------------------------------------------------------------------
def _central(tmp_path, linha: str, nome: str = "") -> cf.PainelFechamentos:
    f = cp.CentralDePerfis(tmp_path / bb.NOME_ARQUIVO).fechamentos
    f._segura = f.central                                                      # noqa: SLF001
    f.grupos.setCurrentRow(list(cf.NOTAS).index(linha))
    f.recarregar(nome)
    return f


def _responder(monkeypatch, ajustar):
    monkeypatch.setattr(cf.JanelaProduto, "exec", lambda j: (ajustar(j), QDialog.DialogCode.Accepted)[1])


@pytest.mark.parametrize("nome", list(pr.PRODUTOS))
def test_abrir_e_salvar_sem_mexer_nao_muda_nada(qapp, nome):
    p = pp.de_fabrica(nome, "Cópia")
    j = cf.JanelaProduto(p, "x", pp.problemas)
    assert j.produto() == p and j.salvar.isEnabled(), j.motivo.text()
    assert not j.grab().isNull()


def test_copiar_editar_e_apagar_na_central(qapp, tmp_path, monkeypatch):
    f = _central(tmp_path, pr.TELHA, "Trapezoidal 40/980")
    assert not f.editar.isEnabled() and f.tabela.item(f.tabela.currentRow(), 6).text() == "Catálogo"

    def ajustar(j):
        j.nome.setText("Telha 40 do fornecedor")
        j.tabela.setCurrentCell(0, 0)
        j.tabela.colar("0,60\t0,70\n\t\n2,00\t2,20")
        assert [v.nome for v in j.produto().variantes] == ["0,60 mm", "0,70 mm", "0,65 mm", "0,80 mm"]
        assert j.produto().variantes[0].peso == pytest.approx(5.77, abs=0.005)   # vazio: o da bobina
        j.tabela.item(1, 0).setText("cinco")
        assert "cinco" in j.motivo.text() and not j.salvar.isEnabled()
        j.tabela.item(1, 0).setText("5,9")
    _responder(monkeypatch, ajustar)
    assert f.copiar_para_editar() and f.selecionado() == "Telha 40 do fornecedor" and f.editar.isEnabled()
    assert pr.produtos()["Telha 40 do fornecedor"].variantes[0] == pr.Variante("0,60 mm", 0.0006, 5.9, 2.0)
    monkeypatch.setattr(QMessageBox, "question", lambda *a: QMessageBox.StandardButton.Yes)
    assert f.apagar_proprio() and bb.abrir(tmp_path / bb.NOME_ARQUIVO).produtos == []


def test_apagar_a_telha_nao_leva_o_aco_de_mesmo_nome(qapp, tmp_path, monkeypatch):
    """Um arquivo pode trazer o mesmo nome nas duas listas; pela tela ele não se repete."""
    aco = mt.Aco(TELHA.nome, 350, 485)
    b = _com(TELHA)
    with pytest.raises(ValueError, match="já existe"):
        bb.guardar_aco(b, aco)
    b.acos.append(aco)
    bb.gravar(b, tmp_path / bb.NOME_ARQUIVO)
    f = _central(tmp_path, pr.TELHA, TELHA.nome)
    monkeypatch.setattr(QMessageBox, "question", lambda *a: QMessageBox.StandardButton.Yes)
    assert f.apagar_proprio()
    lida = bb.abrir(tmp_path / bb.NOME_ARQUIVO)
    assert lida.produtos == [] and lida.acos == [aco]


def test_arquivo_com_concreto_errado_vale_o_das_medidas():
    assert bb.ler_produtos([asdict(replace(DECK, concreto=0.2))])[0].concreto == pytest.approx(0.0375)


def test_criar_em_cada_categoria(qapp, tmp_path, monkeypatch):
    _responder(monkeypatch, lambda j: j.fonte.setText("Catálogo fictício"))
    for linha in pp.LINHAS:
        assert _central(tmp_path, linha).criar(), linha
    assert {p.linha for p in bb.abrir(tmp_path / bb.NOME_ARQUIVO).produtos} == set(pp.LINHAS)


def test_em_uso_no_projeto_entra_com_outro_nome(qapp, tmp_path, monkeypatch):
    bb.gravar(_com(DECK), tmp_path / bb.NOME_ARQUIVO)
    bb.assumir(_projeto(DECK))
    f = _central(tmp_path, pr.DECK, DECK.nome)

    def ajustar(j):
        assert not j.uso.isHidden() and j.nome.text() == DECK.nome + " 2"
        j.campos["laje_minima"].setValue(140)
    _responder(monkeypatch, ajustar)
    assert f.editar_proprio() and pr.produtos()[DECK.nome].laje_minima == DECK.laje_minima and pr.produtos()[DECK.nome + " 2"].laje_minima == 0.14


def test_numero_grande_volta_a_ser_lido(qapp):
    j = cf.JanelaProduto(DECK, "x", pp.problemas)
    assert j.produto() == DECK                                                 # 1.100.000 mm⁴/m sem ponto de milhar na célula
    assert asdict(j.produto()) == asdict(DECK)


def test_macro_oferece_os_do_escritorio():
    _com(TELHA, DECK)
    assert TELHA.nome in cj.opcoes(cj.COBRIR, "produto", {"linha": pr.TELHA}) and cj.opcoes(cj.COBRIR, "espessura", {"produto": TELHA.nome}) == ("0,60 mm",)
