"""MET.38c: código de cada ligação, procura, favoritas e padrões do usuário na biblioteca por categoria."""
import json

import pytest

from estructo.aplicacoes import catalogo_ligacoes as ct
from estructo.aplicacoes import padroes_de_ligacao as pl
from estructo.modelo import ligacoes_modelo as lgm
from estructo.modelo import pecas_soldadas as ps
from test_ligar_por_cliques_met36 import enter, vista  # noqa: F401 — fixture
from test_macros_de_ligacao_met28 import g, tela  # noqa: F401 — fixtures

# Os códigos já publicados: o escritório os escreve em projeto, então nenhum muda nem passa a outra ligação. Ligação nova entra com número novo.
CODIGOS = {
    "101": "base-gancho", "102": "base-reto", "103": "base-quimico", "104": "base-parabolt",
    "105": "base-seis", "106": "base-graute", "107": "base-dois", "108": "base-oito",
    "109": "base-deslocada", "110": "base-nervuras-mesas", "111": "base-nervuras", "112": "base-travessas",
    "113": "base-cisalhamento", "114": "base-cisalhamento-cruz", "201": "topo-pilar", "202": "topo-pilar-estendida",
    "203": "topo-pilar-cima", "204": "topo-pilar-simples", "205": "soldada", "206": "chapas-de-mesa",
    "207": "topo-pilar-baixo", "208": "topo-pilar-quatro", "209": "topo-pilar-alma", "210": "topo-pilar-penetracao",
    "211": "soldada-alma", "212": "chapas-de-mesa-soldadas", "301": "joelho", "302": "joelho-misula", "303": "joelho-deitada",
    "304": "joelho-diagonal", "305": "joelho-soldado", "306": "cumeeira", "307": "cumeeira-misula",
    "308": "cumeeira-soldada", "309": "joelho-misula-cima", "310": "joelho-misula-dupla", "311": "joelho-deitada-misula",
    "312": "joelho-nervura", "313": "cumeeira-nervura", "314": "cumeeira-misula-dupla", "401": "simples-pilar",
    "402": "simples-pilar-dupla", "403": "simples-pilar-colunas", "404": "simples-viga", "405": "topo-viga",
    "406": "simples-pilar-travas", "407": "simples-pilar-dentro", "408": "simples-viga-mesas", "409": "simples-viga-atras",
    "410": "simples-viga-dupla", "411": "simples-viga-colunas", "501": "cantoneiras-pilar", "502": "cantoneira-uma",
    "503": "cantoneiras-soldadas-viga", "504": "cantoneiras-soldadas-apoio", "505": "cantoneiras-viga", "506": "cantoneiras-soldadas",
    "507": "cantoneira-uma-soldada", "508": "cantoneira-uma-viga", "509": "cantoneiras-soldadas-outra-viga", "601": "assento-cantoneira",
    "602": "assento-cantoneira-soldada", "603": "assento-console", "604": "assento-console-duas", "605": "assento-chapa",
    "606": "sobre-pilar", "607": "sobre-viga", "608": "assento-console-i", "609": "assento-console-alma",
    "610": "assento-sem-trava", "611": "sobre-pilar-enrijecida", "612": "sobre-viga-enrijecida", "701": "talas",
    "702": "talas-internas", "703": "talas-alma", "704": "talas-mesas", "705": "emenda-topo",
    "706": "emenda-topo-estendida", "707": "talas-colunas", "708": "emenda-topo-baixo", "709": "emenda-topo-quatro",
    "710": "emenda-topo-penetracao", "801": "no-parafusado", "802": "no-soldado", "803": "no-retangular",
    "804": "cruzamento", "805": "contorno", "806": "no-envolve", "807": "no-uma",
    "808": "no-soldado-retangular", "809": "cruzamento-parafuso", "810": "no-tubo-rasgada", "811": "no-tubo-sanduiche", "812": "no-banzo-u", "813": "no-banzo-u-abas",
    "315": "joelho-reforco-diagonal", "412": "duas-vigas-pilar", "413": "duas-vigas-viga", "414": "duas-vigas-atravessa",
    "909": "travejamento-costas", "910": "travejamento-costas-parafusada", "911": "travejamento-dobrada", "912": "travejamento-em-u", "913": "travejamento-dois-perfis",
    "906": "tampa", "907": "tampa-respiro", "908": "tampa-duas", "901": "enrijecedores", "902": "enrijecedor-um", "903": "enrijecedores-tres",
    "904": "enrijecedores-curtos", "905": "enrijecedores-penetracao",
    "1001": "escada-reta", "1002": "escada-reta-grade",
    "1003": "escada-reta-soldada", "1004": "escada-reta-patamar", "1005": "escada-em-l", "1006": "escada-em-u",
    "1007": "marinheiro-parede", "1008": "marinheiro-parede-aberta", "1009": "marinheiro-perfil", "1010": "marinheiro-perfil-aberta",
    "1011": "helicoidal", "1012": "helicoidal-horaria", "1013": "escada-central", "1014": "escada-central-madeira",
    "1015": "escada-tres-lances-l", "1016": "escada-tres-lances-u", "1017": "guarda-corpo", "1018": "guarda-corpo-balaustres",
}


def test_os_codigos_sao_unicos_e_nao_mudam():
    assert {m.codigo: m.id for m in ct.MODELOS} == CODIGOS
    assert len({m.codigo for m in ct.MODELOS}) == len(ct.MODELOS)
    for m in ct.MODELOS:
        assert m.codigo[-2:].isdigit() and int(m.codigo[:-2]) == list(ct.CATEGORIAS).index(m.categoria) + 1


def test_procura_pelo_codigo():
    assert ct.procurar("203")[0].id == "topo-pilar-cima"
    assert [m.codigo for m in ct.procurar("20")][:6] == ["201", "202", "203", "204", "205", "206"]
    assert ct.procurar("201 topo")[0].id == "topo-pilar"


# --- o arquivo --------------------------------------------------------------------------------------------------------
def _padrao(padroes=(), **valores):
    m = ct.POR_ID["topo-pilar"]
    return pl.do_painel(m, {**m.parametros(), **valores}, "Topo do escritório", pl.proximo_codigo(padroes, m.categoria))


def test_guarda_le_muda_e_apaga(tmp_path):
    arquivo = tmp_path / "pasta" / pl.NOME_ARQUIVO
    assert pl.abrir(arquivo) == []
    a = _padrao(espessura=25.0)
    pl.guardar(arquivo, a)
    b = _padrao(pl.abrir(arquivo), espessura=19.0)
    pl.guardar(arquivo, b)
    assert [p.codigo for p in pl.abrir(arquivo)] == ["U201", "U202"]
    m = pl.como_modelo(pl.abrir(arquivo)[0])
    assert m.do_usuario and m.categoria == ct.ENGASTADAS and m.passos == ct.POR_ID["topo-pilar"].passos and m.valores["espessura"] == 25.0
    a.nome = "Outro nome"
    pl.guardar(arquivo, a)
    pl.apagar(arquivo, b.id)
    assert [(p.codigo, p.nome) for p in pl.abrir(arquivo)] == [("U201", "Outro nome")]
    assert [f.name for f in arquivo.parent.iterdir()] == [arquivo.name]                    # sem sobra do arquivo provisório


@pytest.mark.parametrize("nome, codigo, motivo", [("", "U1", "nome"), ("A", " ", "código"), ("A", "201", "já é de «Chapa de topo com enrijecedores»"), ("A", "u201", "já é de")])
def test_recusa_sem_nome_e_codigo_repetido(tmp_path, nome, codigo, motivo):
    arquivo = tmp_path / pl.NOME_ARQUIVO
    pl.guardar(arquivo, _padrao())
    p = _padrao()
    p.nome, p.codigo = nome, codigo
    with pytest.raises(pl.PadraoInvalido, match=motivo):
        pl.guardar(arquivo, p)
    assert len(pl.abrir(arquivo)) == 1


@pytest.mark.parametrize("texto", ["{", "[]", '{"formato": "outro", "padroes": []}',
                                   json.dumps({"formato": pl.FORMATO, "versao_formato": 99, "padroes": []}),
                                   json.dumps({"formato": pl.FORMATO, "versao_formato": 1, "padroes": [{"nome": 3}]})])
def test_arquivo_que_nao_se_entende_nao_e_gravado_por_cima(tmp_path, texto):
    arquivo = tmp_path / pl.NOME_ARQUIVO
    arquivo.write_text(texto, encoding="utf-8")
    for fazer in (lambda: pl.abrir(arquivo), lambda: pl.guardar(arquivo, _padrao()), lambda: pl.apagar(arquivo, "x")):
        with pytest.raises(pl.PadraoInvalido):
            fazer()
    assert arquivo.read_text(encoding="utf-8") == texto


def test_a_posicao_na_peca_nao_vai_no_padrao():
    m = ct.POR_ID["enrijecedores"]
    assert "posicao" not in pl.do_painel(m, {**m.parametros(), "posicao": 1.2}, "A", "U901").valores


def test_padrao_que_a_versao_nao_aceita_fica_de_fora():
    p = _padrao()
    p.tipo = "Macro que não existe"
    assert pl.como_modelo(p) is None
    q = _padrao()
    q.valores["espessura"] = "grossa"
    assert pl.como_modelo(q) is None
    r = _padrao()
    r.valores["de_uma_versao_nova"] = 1                                     # o que ela não conhece não impede o uso
    assert "de_uma_versao_nova" not in pl.como_modelo(r).valores


def test_o_modelo_mais_parecido():
    cima = ct.POR_ID["topo-pilar-cima"]
    assert ct.mais_parecido(lgm.TOPO, cima.parametros(), True).id == "topo-pilar-cima"
    assert ct.mais_parecido(lgm.TOPO, lgm.padroes(lgm.TOPO), False).passos[0].aceita == ct.VIGA
    for m in ct.MODELOS:
        if m.tipo:
            assert ct.mais_parecido(m.tipo, m.parametros(), m.passos[0].aceita == ct.PILAR).categoria == m.categoria, m.id


# --- na tela ----------------------------------------------------------------------------------------------------------
@pytest.fixture
def com_arquivo(monkeypatch, tmp_path, vista):  # noqa: F811
    monkeypatch.setenv("ESTRUCTO_PADROES_LIGACAO", str(tmp_path / pl.NOME_ARQUIVO))
    return (*vista, tmp_path / pl.NOME_ARQUIVO)


def responder(monkeypatch, nome="", codigo="", trocar=False):
    from estructo_ui.vista_trabalho.salvar_padrao import JanelaPadrao

    def exec_(janela):
        janela.trocar.setChecked(trocar)
        if nome:
            janela.nome.setText(nome)
        if codigo:
            janela.codigo.setText(codigo)
        assert janela.salvar.isEnabled(), janela.aviso.text()
        janela.accept()
        return True
    monkeypatch.setattr(JanelaPadrao, "exec", exec_)


def test_enter_na_procura_usa_a_primeira(vista):  # noqa: F811
    _e, v = vista
    b = v.categorias
    b.procura.setText("203")
    b.procura.returnPressed.emit()
    assert v.modelo.id == "topo-pilar-cima" and v.painel_ligacao.titulo.text().startswith("203 ")
    assert v.rotulo_instrucao.text().startswith("203 Chapa de topo")
    b.procura.setText("nada disso")
    assert not b.vazio.isHidden() and b.mostrados() == []
    b.procura.returnPressed.emit()
    assert v.modelo.id == "topo-pilar-cima"


def test_a_estrela_poe_nas_favoritas_sem_escolher(tela, qtbot):  # noqa: F811
    from PySide6.QtCore import Qt
    from estructo_ui.vista_trabalho import por_categoria as pc
    j, _e, v = tela
    v.resize(1500, 900)
    v.show()
    b = v.categorias
    v.abas.setCurrentWidget(b)
    b.abrir_categoria(ct.ENGASTADAS)
    v.usar("selecionar")
    item = b.cartoes.item(1)
    ponto = pc._Cartao.estrela(b.cartoes.visualItemRect(item)).center().toPoint()
    qtbot.mouseClick(b.cartoes.viewport(), Qt.MouseButton.LeftButton, pos=ponto)
    assert v.modelo is None and b.favoritas == ["topo-pilar-estendida"]
    b.abrir_categoria(pc.FAVORITAS)
    assert b.mostrados() == ["topo-pilar-estendida"] and b.categorias.item(0).text() == "Favoritas (1)"
    outra = j.abrir_vista_de_trabalho()                                     # guardadas por usuário: outra janela já abre nelas
    assert outra.categorias.categoria() == pc.FAVORITAS and outra.categorias.mostrados() == ["topo-pilar-estendida"]
    outra.categorias.menu_de("topo-pilar-estendida").actions()[0].trigger()
    assert b.favoritas == [] and b.mostrados() == [] and "estrela" in b.vazio.text()


def test_salva_usa_e_repete_o_padrao(com_arquivo, monkeypatch):
    e, v, arquivo = com_arquivo
    v.usar("topo-pilar-cima")
    v.painel_ligacao.campos["espessura"].definir_valor(25.0)
    responder(monkeypatch, "Topo do escritório")
    v.painel_ligacao.botao_padrao.click()
    [p] = pl.abrir(arquivo)
    assert p.codigo == "U201" and p.modelo == "topo-pilar-cima" and p.figura
    b = v.categorias
    assert b.mostrados()[0] == p.na_biblioteca and b.categoria() == ct.ENGASTADAS
    assert v.modelo.id == "topo-pilar-cima"                                 # a ligação em curso continua

    v.painel_ligacao.campos["espessura"].definir_valor(16.0)
    v.usar(p.na_biblioteca)
    assert v.painel_ligacao.titulo.text() == "U201 Topo do escritório" and v.painel_ligacao.valores()["espessura"] == 25.0
    p1, v1 = e.pilares[0], e.pavimentos[1].vigas[0]
    v._peca_clicada(v1.id, False)
    assert "V1 é uma viga" in v.rotulo_instrucao.text()
    v._peca_clicada(p1.id, False)
    v._peca_clicada(v1.id, False)
    [x] = e.ligacoes_metalicas
    assert x.parametros["espessura"] == 25.0 and x.parametros["sobra_cima"] == 90.0
    enter(v)
    assert v.modelo.id == p.na_biblioteca
    v.usar("topo-pilar-cima")                                               # os valores do padrão não passam para as de fábrica
    assert v.painel_ligacao.valores()["espessura"] == 16.0


def test_padrao_de_uma_ligacao_pronta(com_arquivo, monkeypatch):
    e, v, arquivo = com_arquivo
    v.usar("base-quimico")
    v._peca_clicada(e.pilares[0].id, False)
    assert v.ligacao is not None and v.modelo is None
    responder(monkeypatch, "Base do escritório", "B-01")
    assert v.salvar_padrao()
    [p] = pl.abrir(arquivo)
    assert (p.codigo, p.modelo, p.valores["chumbador"]) == ("B-01", "base-quimico", ps.QUIMICO)
    assert [m.id for m in ct.procurar("b-01", v.categorias.por_id.values())] == [p.na_biblioteca]


def test_troca_os_valores_renomeia_e_apaga(com_arquivo, monkeypatch):
    from PySide6.QtWidgets import QMessageBox
    _e, v, arquivo = com_arquivo
    v.usar("topo-pilar")
    responder(monkeypatch, "Topo do escritório")
    v.salvar_padrao()
    ident = pl.abrir(arquivo)[0].na_biblioteca
    v.categorias.padroes.favoritar(ident)
    v.usar(ident)
    v.painel_ligacao.campos["espessura"].definir_valor(31.5)
    responder(monkeypatch, trocar=True)
    v.salvar_padrao()
    [p] = pl.abrir(arquivo)
    assert p.na_biblioteca == ident and p.nome == "Topo do escritório" and p.valores["espessura"] == 31.5
    responder(monkeypatch, "Topo novo", "U250")
    v.categorias.editarPadrao.emit(ident)
    assert v.painel_ligacao.titulo.text() == "U250 Topo novo" and pl.abrir(arquivo)[0].valores["espessura"] == 31.5
    monkeypatch.setattr(QMessageBox, "question", lambda *_a: QMessageBox.StandardButton.No)
    assert not v.apagar_padrao(ident) and len(pl.abrir(arquivo)) == 1
    monkeypatch.setattr(QMessageBox, "question", lambda *_a: QMessageBox.StandardButton.Yes)
    assert v.apagar_padrao(ident) and pl.abrir(arquivo) == [] and v.modelo is None
    assert v.categorias.favoritas == [] and ident not in v.categorias.mostrados()
    v.usar(ident)                                                           # o Enter repetiria o apagado
    assert v.modelo is None and "não existe mais" in v.statusBar().currentMessage()


def test_a_janela_recusa_codigo_repetido(com_arquivo):
    from estructo_ui.vista_trabalho.salvar_padrao import JanelaPadrao
    _e, v, _arquivo = com_arquivo
    w = JanelaPadrao(pl.do_painel(ct.POR_ID["topo-pilar"], ct.POR_ID["topo-pilar"].parametros(), "", "U201"), ct.POR_ID["topo-pilar"], v.categorias.padroes, None, v)
    assert not w.salvar.isEnabled() and not w.aviso.text()
    w.nome.setText("A")
    assert w.salvar.isEnabled()
    w.codigo.setText("101")
    assert not w.salvar.isEnabled() and "101 já é de" in w.aviso.text()


def test_arquivo_estragado_avisa_e_a_biblioteca_segue(com_arquivo):
    _e, v, arquivo = com_arquivo
    arquivo.write_text("{", encoding="utf-8")
    v.categorias.abrir_categoria(ct.BASES)
    v.categorias._reler()
    assert "Sem os seus padrões" in v.categorias.vazio.text() and len(v.categorias.mostrados()) == sum(m.categoria == ct.BASES for m in ct.MODELOS)
