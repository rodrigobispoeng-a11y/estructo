"""CT.1 (22/12/2026, pedido do Eng. Rodrigo: «trazer exatamente os mesmos catálogos de cargas, enchimentos de lajes, tipo
de vigotas, do TQS»): leitura e uso das cargas por código, das tabelas de norma, das treliças e das vigotas metálicas.

Os arquivos do TQS não entram no repositório: aqui, arquivos sintéticos no mesmo formato, com os números à mão. Os testes
do fim conferem item a item os arquivos reais e só rodam onde eles existem (`ESTRUCTO_CATALOGOS_TQS_TESTE` = a pasta
FORMAS da instalação)."""
import os
import struct
from pathlib import Path

import pytest

from estructo.cargas import alvenarias as alv
from estructo.lajes import trelicada as tl
from estructo.modelo import elementos as el
from estructo.modelo import enchimentos as en
from estructo.tqs import catalogos as ct

TF = 9.80665                                            # kN por tf, por definição

NBR = "[Tabela 1 - Pisos],kN/m2,1\r\n   {Residencial}\r\n      Salas=1.5000\r\n      Escadas=3.0000\r\n"
ARMTRE = ('[Treliças Alfa]60B\x00\x00\r\n'
          '"TR06644",    6.00,    8.00,    6.00,    4.20,    4.20,   0.711,   20.00\r\n'
          '"TR12645",   12.00,    8.00,    6.00,    4.20,    5.00,   0.890,   20.00\r\n').encode("cp1252")


def _registro(tipo, codigo, descricao, perm, var):
    # a sobra de texto depois do zero aparece no arquivo real e não pode vazar para a tela
    cod = (codigo.encode() + b"\0" + b"T" * 10)[:10]
    desc = (descricao.encode("cp1252") + b"\0" + b"X" * 40)[:40]
    return struct.pack("<h", tipo) + cod + desc + struct.pack("<2f", perm, var) + b"\0" * 68


def tabcar():
    vazio = b"\0" * 128
    regs = [struct.pack("<4h", 2, 2, 1, 1) + b"\0" * 120, struct.pack("<4h", 3, 6, 8, 9) + b"\0" * 120,
            _registro(0, "SALA1", "SALA DE AULA", 0.10, 0.15), _registro(0, "COB1", "COBERTURA DE AÇO", 0.15, 0.0),
            _registro(0, "VELHA", "CARGA APAGADA", 9.0, 9.0),      # fora dos trechos: apagada
            _registro(1, "BLOCO14", "PAREDE DE BLOCO 14", 0.26, 0.0),
            _registro(1, "MOVEL", "DIVISORIA COM ACIDENTAL", 0.05, 0.05),
            _registro(2, "PARAP", "PARAPEITO", 0.15, 0.02), _registro(3, "COFRE", "COFRE", 1.0, 0.5), vazio]
    return b"".join(regs)


@pytest.fixture
def pasta(tmp_path, monkeypatch):
    """Uma instalação sintética: …/SUPORTE/FORMAS e …/SUPORTE/NORMAS/CARGAS."""
    monkeypatch.setattr(alv, "_DO_CATALOGO", {})
    formas, cargas = tmp_path / "SUPORTE" / "FORMAS", tmp_path / "SUPORTE" / "NORMAS" / "CARGAS"
    formas.mkdir(parents=True)
    cargas.mkdir(parents=True)
    (formas / "TABCAR.DAT").write_bytes(tabcar())
    (formas / "ARMTRE.DAT").write_bytes(ARMTRE)
    (cargas / "NBR-6120-2018.DAT").write_bytes(NBR.encode("cp1252"))
    return formas


# --- leitura -------------------------------------------------------------------------------------------------------
def test_cargas_por_codigo_so_as_vivas_com_as_duas_parcelas():
    itens = ct.ler_cargas_por_codigo(tabcar())
    assert [(c.codigo, c.descricao, c.tipo) for c in itens] == [
        ("SALA1", "SALA DE AULA", ct.AREA), ("COB1", "COBERTURA DE AÇO", ct.AREA),
        ("BLOCO14", "PAREDE DE BLOCO 14", ct.PAREDE), ("MOVEL", "DIVISORIA COM ACIDENTAL", ct.PAREDE),
        ("PARAP", "PARAPEITO", ct.LINEAR), ("COFRE", "COFRE", ct.CONCENTRADA)]
    s = itens[0]
    # à mão: 0,10 tf/m² = 0,980665 kN/m²; 0,15 tf/m² = 1,4709975 kN/m²
    assert s.permanente == pytest.approx(0.980665, rel=1e-12) and s.variavel == pytest.approx(1.4709975, rel=1e-12)
    assert (s.permanente_tf, s.variavel_tf, s.unidade_arquivo, s.aplicacao) == (0.10, 0.15, "tf/m2", "por área")


def test_tabcar_fora_do_formato_e_recusado():
    with pytest.raises(ValueError, match="tamanho"):
        ct.ler_cargas_por_codigo(b"\0" * 200)
    ruim = bytearray(tabcar())
    struct.pack_into("<h", ruim, 128, 90)
    with pytest.raises(ValueError, match="registro 90"):
        ct.ler_cargas_por_codigo(bytes(ruim))
    ruim = bytearray(tabcar())
    struct.pack_into("<h", ruim, 2 * 128, 1)
    with pytest.raises(ValueError, match="não é do tipo 0"):
        ct.ler_cargas_por_codigo(bytes(ruim))


def test_parcelas_guardam_o_codigo_e_o_valor_do_arquivo():
    sala, cob = ct.ler_cargas_por_codigo(tabcar())[:2]
    (n1, v1, o1), (n2, v2, _o2) = sala.parcelas()
    assert (n1, n2) == ("Permanente", "Variável") and v1 == pytest.approx(0.10 * TF) and v2 == pytest.approx(0.15 * TF)
    assert (o1["categoria"], o1["valor_arquivo"], o1["unidade_arquivo"]) == ("SALA1", 0.10, "tf/m2")
    assert [p[0] for p in cob.parcelas()] == ["Permanente"]         # variável nula não vira linha


def test_trelicas_do_armtre():
    a, b = ct.ler_trelicas(ARMTRE)
    assert (a.nome, a.fabricante, a.altura, a.base, a.phi_superior, a.phi_diagonal, a.phi_inferior, a.massa,
            a.passo) == ("TR06644", "Treliças Alfa", 0.06, 0.08, 6.0, 4.2, 4.2, 0.711, 0.20)
    assert b.phi_inferior == 5.0


def _dwg(textos) -> bytes:
    """DWG R10 mínimo: só a seção de entidades com TEXT (tipo 7)."""
    ents = b""
    for t in textos:
        dados = struct.pack("<3d", 0.0, 0.0, 0.8) + struct.pack("<H", len(t) + 1) + t.encode() + b"\0"
        ents += struct.pack("<BBHHH", 7, 0, 8 + len(dados), 0, 0) + dados
    inicio = 0x40
    return (b"AC1006".ljust(0x14, b"\0") + struct.pack("<2i", inicio, inicio + len(ents))).ljust(inicio, b"\0") + ents


def test_vigota_metalica_pelos_textos_da_secao():
    textos = ["IX= 5.5", "IY= 51.0", "IZ= 0.0", "AX= 2.5", "ESPN= 0.080", "ESPC= 0.076", "PPM= 2.20", "BNER= 10.0",
              "HP= 5.0", "BFOL= 4.0", "VPRD= 1.3"]
    v = ct.ler_vigota_metalica(_dwg(textos), "Vigota 0,80 mm")
    assert (v.altura, v.largura, v.alma, v.espessura_nominal, v.espessura_calculo, v.area, v.inercia_x, v.inercia_y,
            v.massa, v.vprd) == (5.0, 10.0, 4.0, 0.080, 0.076, 2.5, 5.5, 51.0, 2.20, 1.3)
    with pytest.raises(ValueError, match="AX"):
        ct.ler_vigota_metalica(_dwg([t for t in textos if not t.startswith("AX")]), "Vigota")


# --- onde os arquivos estão ------------------------------------------------------------------------------------------
def test_instalacao_vem_antes_da_copia_do_escritorio(pasta, tmp_path, monkeypatch):
    copia = tmp_path / "copia"
    copia.mkdir()
    (copia / "ARMTRE.DAT").write_bytes(b"copia")
    (copia / "ENCHTRE.DAT").write_bytes(b"so na copia")
    monkeypatch.setenv(ct.VARIAVEL_COPIA, str(copia))
    assert ct.localizar("ARMTRE.DAT", pasta) == pasta / "ARMTRE.DAT"
    assert ct.ler_bytes("ENCHTRE.DAT", pasta) == b"so na copia"
    assert ct.localizar("NBR-6120-2018.DAT", pasta).read_bytes() == NBR.encode("cp1252")
    assert ct.localizar("ASCE-07-2016.DAT", pasta) is None
    monkeypatch.setenv(ct.VARIAVEL_COPIA, "")
    assert ct.localizar("ENCHTRE.DAT", pasta) is None


def test_sem_o_tqs_o_catalogo_fica_vazio_e_o_ilegivel_avisa(tmp_path, pasta):
    assert ct.cargas(tmp_path / "nada").vazio and ct.cargas("").vazio
    (pasta / "TABCAR.DAT").write_bytes(b"xx")
    lido = ct.cargas(pasta)
    assert len(lido.tabelas) == 1 and not lido.por_codigo and "TABCAR.DAT" in lido.avisos[0]


# --- treliças no dimensionamento -------------------------------------------------------------------------------------
# kg/m das 20 treliças do catálogo do TQS V25 (ARMTRE.DAT da instalação, lido em 22/12/2026)
PESOS_V25 = {"TR06644": 0.711, "TR08644": 0.735, "TR08645": 0.825, "TR08646": 0.961, "TR08844": 0.907,
             "TR10644": 0.762, "TR10646": 0.989, "TR12645": 0.890, "TR12646": 1.019, "TR16745": 1.032,
             "TR16747": 1.328, "TR16856": 1.436, "TR20745": 1.106, "TR20746": 1.242, "TR20756": 1.500,
             "TR25855": 1.544, "TR25856": 1.700, "TR30856": 1.830, "TR30857": 1.983, "TR30858": 2.168}


def _criterio(chave):
    from estructo import criterios as cr
    return cr.POR_CHAVE[chave]


def test_todas_as_trelicas_do_catalogo_sao_opcao_e_pesam_como_nele():
    d = _criterio("lajes_trelicas")
    assert set(PESOS_V25) <= set(d.opcoes) and set(PESOS_V25) - set(d.padrao) == {"TR25855"}       # D-2540
    assert set(d.padrao) <= set(d.opcoes)
    for nome, kg in PESOS_V25.items():
        assert tl.massa_trelica(nome) == kg
    # as que o catálogo V25 não tem: TR16645 do catálogo das obras (D-1441) e TR16746 do Belgo (D-449)
    assert tl.massa_trelica("TR16645") == 0.954 and tl.massa_trelica("TR16746") == 1.168


def test_criterio_do_peso_tem_o_belgo_como_opcao():
    d = _criterio("lajes_trelicas_peso")
    assert d.padrao == tl.PESO_TQS and d.opcoes == (tl.PESO_TQS, tl.PESO_BELGO)
    assert tl.massa_trelica("TR20756", tl.PESO_BELGO) == 1.446 and tl.massa_trelica("TR20756") == 1.500


def test_tabela_de_aco_pesa_pelo_catalogo_escolhido():
    """À mão: 100,00 m de TR12645 → 89,0 kgf (0,890) ou 88,6 kgf (Belgo, 0,886)."""
    from types import SimpleNamespace
    from estructo.aplicacoes import trelicada_desenho as td
    t = tl.TipoVigota("VT1A", [0.0] * 25, 10, 380, 10, "TR12645", (0, 0.0))
    lps = [SimpleNamespace(nome="L1", trelicada=SimpleNamespace(tipos=[t]))]
    assert td.tabela_aco_vigotas(lps)[1].linhas[0].peso_kgf == pytest.approx(89.0)
    assert td.tabela_aco_vigotas(lps, tl.PESO_BELGO)[1].linhas[0].peso_kgf == pytest.approx(88.6)


def test_enchimentos_de_10_cm_passam_a_ter_a_trelica_da_altura():
    """Antes o bloco de 10 cm levava a treliça de 8 cm (não havia de 10 na lista); as outras alturas não mudam."""
    padrao = _criterio("lajes_trelicas").padrao
    assert tl.escolher_trelica(padrao, 0.10).nome == "TR10644" and tl.escolher_trelica(padrao, 0.07).nome == "TR06644"
    for h in (0.08, 0.12, 0.16, 0.20, 0.24, 0.29, 0.30):
        assert tl.escolher_trelica(padrao, h) == tl.escolher_trelica(tl.CATALOGO_ESCRITORIO, h)


# --- paredes do catálogo ---------------------------------------------------------------------------------------------
def test_parede_do_catalogo_e_o_projeto_aberto_sem_ele(monkeypatch):
    monkeypatch.setattr(alv, "_DO_CATALOGO", {})
    antes = alv.paredes_disponiveis()
    alv.usar_catalogo([("BLOCO14", "PAREDE DE BLOCO 14", 0.26 * TF)])
    assert alv.paredes_disponiveis()[:len(antes)] == antes and len(alv.paredes_disponiveis()) == len(antes) + 1
    # à mão: 0,26 tf/m² × 2,80 m = 0,728 tf/m
    assert alv.carga_linear("CAT:BLOCO14", 2.80) == pytest.approx(0.728 * TF, rel=1e-12)
    origem = alv.origem("CAT:BLOCO14", 2.80)
    assert "descricao" not in alv.origem("CER14", 2.80)           # as origens de antes não mudam
    monkeypatch.setattr(alv, "_DO_CATALOGO", {})                  # outro computador, sem o catálogo
    assert alv.da_origem(origem) == ("CAT:BLOCO14", 2.80)
    assert alv.carga_linear("CAT:BLOCO14", 3.0) == pytest.approx(0.78 * TF, rel=1e-12)
    assert alv.alvenaria("CAT:BLOCO14").descricao == "PAREDE DE BLOCO 14"
    assert alv.da_origem({"alvenaria": "CAT:X", "altura": 2.0}) is None       # sem o peso não há como
    assert alv.da_origem({"alvenaria": "CAT:X", "altura": 2.0, "peso": -1.0}) is None


# --- telas -----------------------------------------------------------------------------------------------------------
def _janela_cargas(qtbot, pasta, **kw):
    from estructo_ui.janelas.tabela_cargas import JanelaTabelaCargas
    monkey = kw.pop("biblioteca", None)
    j = JanelaTabelaCargas(monkey, "TQS", catalogo=ct.cargas(pasta), **kw)
    qtbot.addWidget(j)
    return j


def _linha(t, r):
    return [t.item(r, c).text() for c in range(t.columnCount())]


def test_janela_de_cargas_abre_com_a_norma_sem_importar(qtbot, pasta):
    j = _janela_cargas(qtbot, pasta)
    assert [j.fonte.itemText(i) for i in range(j.fonte.count())] == ["NBR 6120:2018", "Cargas por código"]
    assert j.tabela.rowCount() == 2 and _linha(j.tabela, 0)[:2] == ["Salas", "0,153"]          # 1,5/9,80665
    assert not j.botao_remover.isEnabled() and not j.alterado       # a do catálogo não se remove nem se grava
    assert j.biblioteca is None
    j.fonte.setCurrentIndex(1)
    assert j.tabela.columnCount() == 6 and j.arvore.isHidden() and j.tabela.rowCount() == 6
    assert _linha(j.tabela, 0) == ["SALA1", "SALA DE AULA", "0,100", "0,150", "tf/m²", "por área"]
    assert j.carga_escolhida() is None and j.codigo_escolhido().codigo == "SALA1"
    j.busca.setText("aco")                                          # sem acento e sem caixa
    assert [_linha(j.tabela, r)[0] for r in range(j.tabela.rowCount())] == ["COB1"]
    j.busca.setText("")
    j.fonte.setCurrentIndex(0)
    assert j.tabela.columnCount() == 5 and not j.arvore.isHidden() and j.origem_escolhida().arquivo == "NBR-6120-2018.DAT"


def test_janela_de_cargas_importada_vem_primeiro_e_so_ela_se_remove(qtbot, pasta, tmp_path):
    arq = tmp_path / "ESCRITORIO.DAT"
    arq.write_text("[T],kN/m2,0\n{C}\nPiso=1.0\n", encoding="cp1252")
    j = _janela_cargas(qtbot, pasta)
    assert j.importar(str(arq))
    assert j.fonte.currentText() == "ESCRITORIO.DAT (importada)" and j.fonte.currentIndex() == 0
    assert j.tabela.rowCount() == 1 and j.botao_remover.isEnabled()
    j.fonte.setCurrentIndex(1)
    assert not j.botao_remover.isEnabled() and j.biblioteca is not None
    j.fonte.setCurrentIndex(0)
    j.remover()
    assert j.biblioteca is None and j.fonte.currentText() == "NBR 6120:2018" and j.alterado


def test_escolha_reabre_na_ultima_tabela(qtbot, pasta, monkeypatch):
    from estructo_ui.janelas.tabela_cargas import JanelaTabelaCargas
    monkeypatch.setattr(JanelaTabelaCargas, "_ultima_tabela", "")
    j = _janela_cargas(qtbot, pasta, escolher=True)
    j.fonte.setCurrentIndex(1)
    j.accept()
    assert _janela_cargas(qtbot, pasta, escolher=True).por_codigo
    assert not _janela_cargas(qtbot, pasta).por_codigo              # a consulta não muda


def _laje():
    return el.Laje(nome="L1", contorno=[(0, 0), (4, 0), (4, 4), (0, 4)])


def _viga():
    return el.Viga(nome="V1", pontos=[(0, 0), (4, 0)])


def _cargas(qtbot, elemento, tipo, pasta):
    from estructo_ui.janelas.cargas_elemento import JanelaCargasElemento
    lido = ct.cargas(pasta)
    alv.usar_catalogo((c.codigo, c.descricao, c.permanente) for c in lido.por_codigo if c.tipo == ct.PAREDE)
    j = JanelaCargasElemento(elemento, tipo, catalogo=lido)
    qtbot.addWidget(j)
    return j, {c.codigo: c for c in lido.por_codigo}


def test_codigo_por_area_vira_permanente_e_variavel(qtbot, pasta):
    j, cod = _cargas(qtbot, _laje(), "Laje", pasta)
    assert j.adicionar_por_codigo(cod["SALA1"])
    a, b = j.cargas()
    assert (a.natureza, b.natureza) == ("Permanente", "Variável")
    assert a.valor == pytest.approx(0.10 * TF) and b.valor == pytest.approx(0.15 * TF)
    assert a.origem["categoria"] == "SALA1" and a.descricao == "SALA DE AULA"
    v, _ = _cargas(qtbot, _viga(), "Viga", pasta)
    assert v.adicionar_por_codigo(cod["COB1"]) and [c.por_area for c in v.cargas()] == [True]


def test_codigo_de_parede_pede_a_altura(qtbot, pasta):
    v, cod = _cargas(qtbot, _viga(), "Viga", pasta)
    pedidos = []
    v.perguntar_parede = lambda codigo="", altura=None: pedidos.append(codigo) or (codigo, 2.80)
    assert v.adicionar_por_codigo(cod["BLOCO14"]) and pedidos == ["CAT:BLOCO14"]
    (c,) = v.cargas()
    assert c.valor == pytest.approx(0.728 * TF) and c.descricao.startswith("PAREDE DE BLOCO 14")
    lj, _ = _cargas(qtbot, _laje(), "Laje", pasta)
    lj.perguntar_parede = lambda codigo="", altura=None: (codigo, 3.0)
    assert lj.adicionar_por_codigo(cod["BLOCO14"]) and lj.tabela_lineares.rowCount() == 1


def test_codigo_linear_e_os_que_nao_entram_direto(qtbot, pasta, monkeypatch):
    from estructo_ui.janelas import cargas_elemento as ce
    v, cod = _cargas(qtbot, _viga(), "Viga", pasta)
    assert v.adicionar_por_codigo(cod["PARAP"])
    assert [(c.natureza, c.por_area) for c in v.cargas()] == [("Permanente", False), ("Variável", False)]
    lj, _ = _cargas(qtbot, _laje(), "Laje", pasta)
    assert lj.adicionar_por_codigo(cod["PARAP"]) and lj.tabela_lineares.rowCount() == 2 and lj.tabela.rowCount() == 0
    avisos = []
    monkeypatch.setattr(ce.QMessageBox, "warning", lambda *a: avisos.append(a[2]))
    assert not v.adicionar_por_codigo(cod["COFRE"]) and "Carga pontual" in avisos[0]
    assert not v.adicionar_por_codigo(cod["MOVEL"]) and "variável" in avisos[1]


def test_paredes_do_catalogo_nas_janelas_de_parede(qtbot, pasta):
    from estructo_ui.janelas.carga_linear import JanelaCargaLinear
    from estructo_ui.janelas.parede import JanelaParede
    alv.usar_catalogo([("BLOCO14", "PAREDE DE BLOCO 14", 0.26 * TF)])
    j = JanelaParede("CAT:BLOCO14", 2.80)
    qtbot.addWidget(j)
    assert j.tipo.currentText() == "BLOCO14: PAREDE DE BLOCO 14 (2,55 kN/m²)" and "0,728 tf/m" in j.conta.text()
    c = JanelaCargaLinear()
    qtbot.addWidget(c)
    c.tipo.setCurrentIndex(c.tipo.findData("CAT:BLOCO14"))
    c.altura.setText("2,80")
    assert c.carga()[1] == pytest.approx(0.728 * TF)


def test_editar_parede_de_outro_catalogo_mantem_o_peso_da_carga(qtbot, monkeypatch):
    """À mão: 2,0 × 2,80 = 5,60 kN/m e 3,0 × 2,80 = 8,40 kN/m; abrir a edição não pode trocar nenhuma das duas."""
    from estructo_ui.janelas.carga_linear import JanelaCargaLinear
    from estructo_ui.janelas.cargas_elemento import JanelaCargasElemento
    monkeypatch.setattr(alv, "_DO_CATALOGO", {})

    def carga(peso):
        o = {"alvenaria": "CAT:X", "altura": 2.80, "peso": peso, "fonte": "f", "descricao": "PAREDE X"}
        return el.CargaLinearLaje([(0, 0), (1, 0)], "Permanente", peso * 2.80, "PAREDE X", o)
    for peso, q in ((2.0, 5.60), (3.0, 8.40), (2.0, 5.60)):          # sem o catálogo; depois, o código com outro peso
        j = JanelaCargaLinear(anterior=carga(peso), editando=True)
        qtbot.addWidget(j)
        _n, valor, _d, origem, _c = j.carga()
        assert valor == pytest.approx(q) and origem["peso"] == peso
        monkeypatch.setattr(alv, "_DO_CATALOGO", dict(alv._DO_CATALOGO))
        assert alv.carga_linear(*alv.da_origem(origem)) == pytest.approx(q)      # gravada de novo, ida e volta
    c = carga(3.0)
    v = JanelaCargasElemento(el.Viga(nome="V1", pontos=[(0, 0), (4, 0)],
                                     cargas=[el.CargaAplicada("Permanente", c.valor, c.descricao, c.origem)]), "Viga")
    qtbot.addWidget(v)
    v.perguntar_parede = lambda codigo="", altura=None: (codigo, altura)
    assert v.editar_parede(0) and v.cargas()[0].valor == pytest.approx(8.40)


FABNER = ('[Alfa]\r\n"A 60",5.00,20.00,0.00,45.00,10.00,20.00,45.00,10.00,20.00,29711.00,29711.00,40500.00\r\n'
          '"A torta",5.00,20.00,0.00,45.00,10.00,20.00,10.00,45.00,-60.00,0.00,0.00,0.00\r\n'
          '[Beta]\r\n"B 60",7.50,20.00,0.00,45.00,10.00,20.00,45.00,10.00,20.00,29711.00,29711.00,40500.00\r\n')
ENCHTRE = ('[EPS Bidirecional]\r\n"H08/40/40", 8.00, 36.00, 40.00, 40.00, 4.50, 18.00\r\n'
           '[EPS Unidirecional]\r\n"H08/40/90", 8.00, 36.00, 40.00, 90.00, 0.00, 18.00\r\n')


def test_enchimentos_todos_na_lista_com_filtro_e_o_incoerente_so_para_consulta(qtbot):
    from estructo_ui.janelas.enchimentos import BIDIRECIONAL, JanelaEnchimentos
    arquivos = {"FABNER.DAT": FABNER.encode(), "ENCHTRE.DAT": ENCHTRE.encode()}
    itens, avisos = en.catalogo_tqs(arquivos.get, 0.13)
    assert [i.nome for i in itens] == ["A 60", "A torta", "B 60", "H08/40/40", "H08/40/90"]
    assert len(avisos) == 1 and "A torta" in avisos[0]
    j = JanelaEnchimentos(itens, [], avisos)
    qtbot.addWidget(j)
    j.tipo.setCurrentText("Nervurada")
    assert [j.fabricante.itemText(i) for i in range(j.fabricante.count())][1:] == ["Alfa", "Beta"]
    assert j.tabela.rowCount() == 3 and j.botao_distribuir.isEnabled()
    torta = next(i for i in itens if i.nome == "A torta")
    assert j.escolher(torta.chave)
    assert not j.botao_distribuir.isEnabled() and j.aviso.text().startswith("Só consulta")
    j.fabricante.setCurrentText("Beta")
    assert j.tabela.rowCount() == 1 and j.tabela.item(0, 6).text() == "7,5" and j.botao_inserir.isEnabled()
    j.tipo.setCurrentText("Treliçada")                              # o filtro volta para todos
    assert j.tabela.rowCount() == 2 and j.tabela.item(0, 7).text() == "18" and j.aviso.text() == BIDIRECIONAL.format(b="9", passo="49")


def test_janela_de_vigotas(qtbot, pasta):
    from estructo_ui.janelas.vigotas import JanelaVigotas
    v = ct.VigotaMetalica("Vigota 0,80 mm", "Tuper", 5.0, 10.0, 4.0, 0.080, 0.076, 2.5, 5.5, 51.0, 2.20, 1.3)
    j = JanelaVigotas(ct.CatalogoVigotas(ct.vigotas(pasta).trelicas, (v,)), ("TR12645",))
    qtbot.addWidget(j)
    assert _linha(j.trelicas, 0) == ["TR06644", "6", "8", "6,0", "4,2", "4,2", "0,711", "20", "não"]
    assert _linha(j.trelicas, 1)[-1] == "sim"
    assert _linha(j.metalicas, 0)[:6] == ["Tuper Vigota 0,80 mm", "5,0", "10,0", "4,0", "0,80", "0,76"]


def test_janela_principal_liga_os_catalogos(qtbot, pasta, monkeypatch):
    from estructo_ui import catalogos_tqs as ctq
    from estructo_ui.janela_principal import JanelaPrincipal
    from estructo_ui.janelas.vigotas import JanelaVigotas
    monkeypatch.setattr(ctq, "_GUARDADO", {})
    monkeypatch.setattr(ctq, "pasta", lambda _j: str(pasta))
    jp = JanelaPrincipal()
    qtbot.addWidget(jp)
    lido = ctq.cargas(jp)
    assert len(lido.por_codigo) == 6 and ctq.cargas(jp) is lido      # não relê sem o arquivo mudar
    # a parede com parcela variável não entra na lista de paredes
    assert [a.codigo for a in alv.paredes_disponiveis() if a.codigo.startswith("CAT:")] == ["CAT:BLOCO14"]
    abertas = []
    monkeypatch.setattr(JanelaVigotas, "exec", lambda s: abertas.append(s.trelicas.rowCount()))
    jp.ribbon.botoes["lajes.catalogo_vigotas"].click()
    assert abertas == [2]


# --- os arquivos reais, item a item ------------------------------------------------------------------------------------
REAL = os.environ.get("ESTRUCTO_CATALOGOS_TQS_TESTE", "")
so_com_o_tqs = pytest.mark.skipif(not (REAL and Path(REAL).is_dir()), reason="sem os catálogos do TQS nesta máquina")


@so_com_o_tqs
def test_real_enchimentos_um_a_um():
    """Cada linha de dados do FABNER.DAT e do ENCHTRE.DAT, relida aqui sem o leitor, é um item com as mesmas medidas."""
    itens, _avisos = en.catalogo_tqs(lambda n: ct.ler_bytes(n, REAL), 0.13)
    cru = []
    for nome in ("FABNER.DAT", "ENCHTRE.DAT"):
        for linha in (Path(REAL) / nome).read_bytes().decode("latin-1").splitlines():
            if linha.startswith('"'):
                rotulo, resto = linha[1:].split('"', 1)
                cru.append((nome, rotulo.strip(), [float(x) for x in resto.strip(", ").split(",")]))
    assert len(itens) == len(cru) == 391 + 197
    for item, (arq, nome, v) in zip(itens, cru):
        assert item.nome == nome
        if arq == "FABNER.DAT":
            capa, h, peso = v[:3]
            assert (item.capa, item.forma.altura, item.peso_enchimento) == pytest.approx((capa / 100, h / 100, peso * TF))
            tm, ei, es = v[3:6]
            assert item.forma.intereixo_x == pytest.approx((tm + (ei + (es or ei)) / 2) / 100)
        else:
            h, inf, sup, comp, _c5, peso = v
            assert (item.forma.altura, item.forma.comprimento, item.peso_enchimento) == \
                pytest.approx((h / 100, comp / 100, peso / 1000 * TF))
            assert item.forma.intereixo_x == pytest.approx(inf / 100 + 0.13)
            assert (item.forma.vazio_inferior_x, item.forma.vazio_superior_x) == pytest.approx((inf / 100, sup / 100))


@so_com_o_tqs
def test_real_trelicas_e_vigotas():
    lido = ct.vigotas(REAL)
    assert {t.nome: t.massa for t in lido.trelicas} == PESOS_V25 and not lido.avisos
    for t in lido.trelicas:                          # a designação (NBR 14862) dá as mesmas medidas do catálogo
        d = tl.trelica_do_nome(t.nome)
        assert (d.altura, d.phi_superior, d.phi_diagonal, d.phi_inferior) == \
            pytest.approx((t.altura, t.phi_superior, t.phi_diagonal, t.phi_inferior))
    assert len(lido.metalicas) == 5 and all(a.massa < b.massa for a, b in zip(lido.metalicas, lido.metalicas[1:]))


@so_com_o_tqs
def test_real_cargas():
    lido = ct.cargas(REAL)
    assert [len(t.cargas()) for t in lido.tabelas] == [534, 443] and not lido.avisos
    assert [sum(c.tipo == t for c in lido.por_codigo) for t in range(4)] == [16, 4, 1, 0]
    # as cargas das tabelas, relidas aqui: toda linha «descrição=valor» do arquivo
    for t in lido.tabelas:
        linhas = [x.strip() for x in Path(t.arquivo).read_bytes().decode("cp1252").splitlines()]
        cru = [x.rpartition("=") for x in linhas if "=" in x and not x.startswith(("//", "[", "{"))]
        assert [(c.descricao, c.valor_arquivo) for c in t.cargas()] == [(d.strip(), float(v)) for d, _i, v in cru]
