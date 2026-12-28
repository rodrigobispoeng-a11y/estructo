"""BP.4: parafusos, eletrodos e chumbadores do escritório. Oráculos: contas à mão da NBR 8800:2024 e da EN 1992-4, e o item de fábrica, que a cópia
com os mesmos valores tem de repetir."""
from __future__ import annotations

import json
import math
import multiprocessing
from dataclasses import replace

import pytest
from PySide6.QtWidgets import QDialog, QMessageBox

from estructo import criterios as cr
from estructo.aco import ancoragem as an
from estructo.aco import biblioteca as bb
from estructo.aco import ligacao_guardada as gd
from estructo.aco import ligacao_mef as lm
from estructo.aco import ligacao_tipos as lt
from estructo.aco import ligacoes as lig
from estructo.aco import materiais as mt
from estructo.aco import meios_proprios as mp
from estructo.aco import parafusos_transpasse as pt
from estructo.modelo import Edificio, Pavimento, Projeto, arquivo_provisorio
from estructo.modelo import ligacoes_modelo as lgm
from estructo.modelo import pecas_soldadas as ps
from estructo_ui.janelas import central_materiais as cm
from estructo_ui.janelas import central_perfis as cp
from estructo_ui.janelas.central_meios import JanelaMeio

PARAFUSO = mp.Meio("Parafuso 10.9 do lote", mp.PARAFUSO, 900, 1000, 24, "ASTM A325")
ELETRODO = mp.Meio("E7018 do lote", mp.ELETRODO, fub=500)
GANCHO = mp.Meio("SAE 1045 em J", mp.BARRA_GANCHO, 310, 565, 38.1)
RESINA = mp.Meio("Resina X com 8.8", mp.HASTE_QUIMICA, 640, 800, 30, tau=(12.0, 7.5), gama_inst=1.4)
PARABOLT = mp.Meio("Parabolt Y", mp.PARABOLT, gama_inst=1.0, medidas=((12, 80, 14, 45, 25, 15, 28, 90, 200, 65, 60, 160, 1.5, 1.25),
                                                                  (16, 95, 18, 80, 40, 28, 50, 210, 240, 70, 75, 190, 1.6, 1.5)))
TODOS = (PARAFUSO, ELETRODO, GANCHO, RESINA, PARABOLT)


@pytest.fixture(autouse=True)
def _limpa():
    yield
    bb.assumir(None)
    bb.usar(bb.Biblioteca())


def _com(*meios) -> bb.Biblioteca:
    b = bb.Biblioteca()
    for m in meios:
        bb.guardar_meio(b, m)
    bb.usar(b)
    return b


def _da_base(m: mp.Meio) -> lt.Parametros:
    from estructo.aco.secoes import secao
    p = lt.sugerir(lt.BASE, None, lt.Barra("Pilar", secao("W 250 × 73,0"), lm.Aco("ASTM A572 Gr. 50", 345, 450)))
    tipo = mp.CHUMBADORES[m.tipo]
    lt.ancorar(p, tipo)
    d = an.diametros(tipo, m.nome)[1]
    p.ancoragem = replace(p.ancoragem, aco=an.aco_do(tipo, m.nome), d=d)
    p.furos.d, p.furos.classe = d, m.nome
    p.casos = {"ELU": (-50.0, 0.0, -10.0, 0.0, 20.0, 0.0)}
    return p


# --- cálculo ------------------------------------------------------------------------------------------------------------
def test_parafuso_proprio_a_mao():
    """Ø20 com fub 1000: Ab = 314,16 mm²; tração 0,75·Ab·fub/1,35 = 174,5 kN; corte com a rosca no plano 0,4·Ab·fub/1,35 = 93,1 kN; protensão
    do A325 na Tabela 19: 142 kN."""
    _com(PARAFUSO)
    c = lig.classe(PARAFUSO.nome)
    assert lig.tracao(0, 20, c).rd == pytest.approx(174.53, rel=1e-4)
    assert lig.corte(0, 20, c).rd == pytest.approx(93.08, rel=1e-4)
    assert lig.protensao(20.0, c) == 142
    assert pt.corte(0.012, PARAFUSO.nome).rd == pytest.approx(0.4 * math.pi * 144 / 4 * 1000 / 1.35 / 1000, rel=1e-6)
    with pytest.raises(ValueError, match="não existe com 25,4 mm"):
        pt.fub(PARAFUSO.nome, 0.0254)


def test_so_vai_por_atrito_quem_recebe_a_protensao():
    _com(replace(PARAFUSO, protensao=""), replace(PARAFUSO, nome="ASTM A325 da casa", protensao=""))
    for nome in (PARAFUSO.nome, "ASTM A325 da casa"):                          # o nome não dá a protensão
        with pytest.raises(ValueError, match="protensão"):
            lig.protensao(20.0, lig.classe(nome))


def test_solda_com_o_eletrodo_proprio():
    """Filete de 100 mm com garganta de 4 mm ao longo da força: 0,6·500·400/1,35 = 88,9 kN."""
    _com(ELETRODO)
    assert lig.filete(0, 100, 4, 0, lig.fw_do_eletrodo(ELETRODO.nome)).rd == pytest.approx(88.89, rel=1e-4)
    assert lig.fw_do_eletrodo(ELETRODO.nome) == 500 and ELETRODO.nome in ps.ELETRODOS and ps.ELETRODOS[0] == "E70XX"
    with pytest.raises(ValueError, match="eletrodo fora"):
        lig.fw_do_eletrodo("E999")


def test_gancho_proprio_a_mao():
    """Ø25,4 com fy 310 e fu 565: As = 380,0 mm²; NRk,s = 214,7 kN; γMs = 1,2·565/310 = 2,187; no corte 565/310 = 1,823 e 0,5·As·fu. A barra
    nervurada tem 2,25 vezes a aderência da lisa (NBR 6118, 9.3.2.1)."""
    _com(GANCHO, replace(GANCHO, nome="Nervurada", nervurada=True))
    a = an.Ancoragem(an.GANCHO, 25.4, an.aco_do(an.GANCHO, GANCHO.nome), 600)
    assert a.nrk_s == pytest.approx(214.72, rel=1e-3) and a.gama_ms == pytest.approx((2.1871, 1.8226), rel=1e-4)
    assert a.vrk_s == pytest.approx(107.36, rel=1e-3)
    b = replace(a, aco=an.aco_do(an.GANCHO, "Nervurada"))
    assert an.aderencia(b, 25) == pytest.approx(2.25 * an.aderencia(a, 25))
    with pytest.raises(ValueError, match="fora da lista"):
        an.aco_do(an.QUIMICO, GANCHO.nome)                                       # cada um no seu tipo


@pytest.mark.parametrize("tipo", [mp.PARAFUSO, mp.ELETRODO, mp.BARRA_GANCHO, mp.HASTE_QUIMICA, mp.PARABOLT])
def test_copia_do_de_fabrica_da_o_mesmo(tipo):
    if tipo == mp.PARAFUSO:
        nomes = [c.nome for c in lig.CLASSES]
    else:
        nomes = list(lig.ELETRODOS) if tipo == mp.ELETRODO else [a.nome for a in an.ACOS[mp.CHUMBADORES[tipo]]]
    for nome in nomes:
        _com(mp.de_fabrica(tipo, nome, "Cópia"))
        if tipo == mp.ELETRODO:
            assert lig.fw_do_eletrodo("Cópia") == lig.ELETRODOS[nome]
        elif tipo == mp.PARAFUSO:
            a, b = lig.classe(nome), lig.classe("Cópia")
            assert (a.fyb, a.fub, a.d_max) == (b.fyb, b.fub, b.d_max), nome
            if "d > 25" not in nome:                                             # a cópia pede os 825 MPa em qualquer diâmetro
                assert lig.protensao_de(a) == lig.protensao_de(b), nome
        else:
            t = mp.CHUMBADORES[tipo]
            for d in an.diametros(t):
                a, b = (an.Ancoragem(t, d, an.aco_do(t, n), 400) for n in (nome, "Cópia"))
                assert a.catalogo == b.catalogo and an.aderencia(a, 25) == an.aderencia(b, 25)
                assert (a.nrk_s, a.vrk_s, a.gama_ms, a.furo) == (b.nrk_s, b.vrk_s, b.gama_ms, b.furo), nome


def test_parabolt_proprio_vai_pela_tabela_dele():
    """Ø12 do produto Y: NRk,s 45 kN com γMs 1,5; ccr,sp proporcional ao embutimento, 200·100/80 = 250 mm."""
    _com(PARABOLT)
    a = an.Ancoragem(an.PARABOLT, 12.0, an.aco_do(an.PARABOLT, PARABOLT.nome), 100, nrk_p=15)
    assert a.nrd_s == pytest.approx(30) and a.ccr_sp(300) == pytest.approx(250) and a.furo == 14
    assert an.diametros(an.PARABOLT, PARABOLT.nome) == (12.0, 16.0) and an.diametros(an.PARABOLT) == tuple(an.PARABOLTS)
    b = an.Ancoragem(an.PARABOLT, 16.0, a.aco, 95, nrk_p=28)                     # os coeficientes do aço são os do produto
    assert b.gama_ms == (1.6, 1.5) and b.nrd_s == pytest.approx(50)
    p = _da_base(PARABOLT)
    p.ancoragem = replace(p.ancoragem, nrk_p=28)
    lt.montar(p)
    p.furos.d = 24.0
    with pytest.raises(lm.LigacaoInvalida, match="diâmetros da lista"):
        lt.montar(p)


# --- conferência --------------------------------------------------------------------------------------------------------
@pytest.mark.parametrize(("m", "motivo"), [
    (replace(PARAFUSO, fub=800, fyb=640), "825 MPa"),
    (replace(PARAFUSO, protensao="ASTM A490"), "1035 MPa"),
    (replace(PARAFUSO, fyb=1000), "maior que fyb"),
    (replace(PARAFUSO, fyb=math.nan), "inválido"),
    (replace(PARAFUSO, tipo="Rebite"), "tipo"),
    (replace(ELETRODO, fub=100), "fw"),
    (replace(GANCHO, fyb=900, fub=1100), "EN 1992-4"),
    (replace(RESINA, tau=(5.0, 7.0)), "fissurado"),
    (replace(RESINA, gama_inst=2.0), "instalação"),
    (replace(PARABOLT, medidas=()), "ao menos um"),
    (replace(PARABOLT, medidas=((12, 80, 14),)), "inválido"),
    (replace(PARABOLT, medidas=(PARABOLT.medidas[0], PARABOLT.medidas[0])), "iguais"),
    (replace(PARABOLT, medidas=((12, 80, 14, 0, 25, 15, 28, 90, 200, 65, 60, 160, 1.5, 1.25),)), "NRk,s"),
    (replace(PARABOLT, medidas=((12, 80, 14, 45, 15, 25, 28, 90, 200, 65, 60, 160, 1.5, 1.25),)), "fissurado"),
    (replace(PARABOLT, medidas=((12, 80, 14, 45, 25, 15, 28, 90, 200, 65, 60, 160, 1.5, 1.0),)), "1,25 no corte"),
    (replace(PARAFUSO, fyb=300, fub=900), "fyb de ao menos 635"),
    (replace(PARAFUSO, nome="astm a325"), "já existe"),
    (replace(PARAFUSO, nome="E70"), "já existe"),
    (replace(PARAFUSO, nome="ASTM A36"), "já existe"),
    (replace(PARAFUSO, nome=" "), "nome"),
])
def test_valores_que_nao_servem(m, motivo):
    with pytest.raises(ValueError, match=motivo):
        bb.guardar_meio(bb.Biblioteca(), m)


def test_aco_e_meio_nao_repetem_o_nome():
    b = _com(PARAFUSO)
    with pytest.raises(ValueError, match="já existe"):
        bb.guardar_aco(b, mt.Aco(PARAFUSO.nome, 350, 500))
    assert bb.nome_livre(b, PARAFUSO.nome) == PARAFUSO.nome + " 2"


# --- arquivo, projeto e processos ---------------------------------------------------------------------------------------
def test_arquivo_vai_e_volta_e_o_antigo_abre(tmp_path):
    b = _com(*TODOS)
    bb.gravar(b, tmp_path / bb.NOME_ARQUIVO)
    assert bb.abrir(tmp_path / bb.NOME_ARQUIVO) == b
    dados = bb.para_dados(b)
    dados.pop("meios")                                                           # o de antes da BP.4
    (tmp_path / "antigo.json").write_text(json.dumps(dados), encoding="utf-8")
    assert bb.abrir(tmp_path / "antigo.json").meios == []
    assert bb.juntar(b, bb.copia(b)) == ([], [m.nome for m in TODOS])


def _projeto() -> Projeto:
    e = Edificio(nome="Galpão", pavimentos=[Pavimento(nome="Cobertura")])
    e.parafusos_metalicos = [ps.ParafusosMetalicos(nome="G1", classe=PARAFUSO.nome)]
    e.soldas_metalicas = [ps.SoldaMetalica(nome="S1", eletrodo=ELETRODO.nome)]
    return Projeto(edificios=[e])


def test_o_projeto_leva_os_que_usa(tmp_path):
    _com(*TODOS)
    p = _projeto()
    assert bb.usados(p) == {PARAFUSO.nome, ELETRODO.nome}
    arquivo_provisorio.salvar(p, tmp_path / "obra.json")
    bb.usar(bb.Biblioteca())
    assert PARAFUSO.nome not in lgm.CLASSES
    lido = arquivo_provisorio.abrir(tmp_path / "obra.json")
    assert sorted(d["nome"] for d in lido.meios_proprios) == sorted((PARAFUSO.nome, ELETRODO.nome))
    assert lig.classe(PARAFUSO.nome).fub == 1000 and lig.fw_do_eletrodo(ELETRODO.nome) == 500


def test_no_projeto_aberto_vale_o_valor_dele():
    _com(PARAFUSO)
    p = _projeto()
    bb.sincronizar(p)
    bb.assumir(p)
    _com(replace(PARAFUSO, fub=1030))
    assert lig.classe(PARAFUSO.nome).fub == 1000 and list(bb.so_do_projeto().meios) == [PARAFUSO.nome]


def _no_processo(parafuso: str, eletrodo: str, produto: str):
    return lig.classe(parafuso).fub, lig.fw_do_eletrodo(eletrodo), an.diametros(an.PARABOLT, produto)


def test_processo_de_trabalho_do_windows_conhece_os_meios():
    _com(*TODOS)
    with multiprocessing.get_context("spawn").Pool(1) as pool:
        assert pool.apply(_no_processo, (PARAFUSO.nome, ELETRODO.nome, PARABOLT.nome)) == (1000, 500, (12.0, 16.0))


def test_entram_nas_listas_do_3d_e_nos_criterios():
    d = cr.POR_CHAVE["metalicas_detalhe_classe_parafuso"]
    assert not d.valido(PARAFUSO.nome)
    _com(*TODOS)
    assert d.valido(PARAFUSO.nome) and not d.valido(ELETRODO.nome)
    assert list(lgm.CLASSES)[-1] == PARAFUSO.nome
    assert {GANCHO.nome, RESINA.nome, PARABOLT.nome} <= set(lgm.CLASSES_DE_CHUMBADOR) and PARAFUSO.nome not in lgm.CLASSES_DE_CHUMBADOR


@pytest.mark.parametrize("m", [GANCHO, RESINA, PARABOLT])
def test_ligacao_guardada_le_o_chumbador_proprio(m):
    from estructo.aplicacoes import importar_ligacoes as il
    _com(*TODOS)
    p = _da_base(m)
    d = json.loads(json.dumps(gd.guardar(p)))
    assert "eletrodo" not in d and gd.ler(d).ancoragem == p.ancoragem
    if m is GANCHO:                                                              # os outros têm diâmetro em mm, que a macro não tem
        assert il.parametros(p)["classe"] == GANCHO.nome


def test_eletrodo_proprio_na_ligacao_guardada_e_na_nota():
    from estructo.aplicacoes import importar_ligacoes as il
    _com(*TODOS)
    p = replace(_da_base(GANCHO), fw=500.0, eletrodo=ELETRODO.nome)
    assert gd.ler(gd.guardar(p)).eletrodo == ELETRODO.nome and lt.montar(p).eletrodos == {500.0: ELETRODO.nome}
    with pytest.raises(il.NaoVaiAo3D, match="E70"):
        il.parametros(p)


# --- telas --------------------------------------------------------------------------------------------------------------
def _responder(monkeypatch, ajustar):
    def exec_(janela):
        ajustar(janela)
        return QDialog.DialogCode.Accepted if janela.salvar.isEnabled() else QDialog.DialogCode.Rejected
    monkeypatch.setattr(JanelaMeio, "exec", exec_)


def _grupo(central, grupo: str, nome: str = ""):
    m = central.materiais
    m.grupos.setCurrentRow(list(cm.NOTAS).index(grupo))
    m.recarregar(nome)
    return m


def test_copiar_criar_e_apagar_na_central(qapp, tmp_path, monkeypatch):
    arquivo = tmp_path / bb.NOME_ARQUIVO
    c = cp.CentralDePerfis(arquivo)
    m = _grupo(c, cm.PARAFUSOS, "8.8")
    assert not m.editar.isEnabled()

    def ajustar(j):
        assert (j.campos["fyb"].value(), j.campos["fub"].value(), j.protensao.currentData()) == (640, 800, "")
        j.protensao.setCurrentIndex(1)
        assert "825" in j.motivo.text() and not j.salvar.isEnabled()
        j.campos["fub"].setValue(830)
        j.nome.setText("8.8 do lote")
    _responder(monkeypatch, ajustar)
    assert m.copiar_para_editar() and lig.protensao(20.0, lig.classe("8.8 do lote")) == 142
    assert m.selecionado() == "8.8 do lote" and m.editar.isEnabled() and "Escritório" in [m.tabela.item(m.tabela.currentRow(), 5).text()]

    m = _grupo(c, cm.CHUMBADORES)
    assert not m.copiar.isEnabled()                                              # Tabela 18: só ASTM A36

    def novo(j):
        j.tipo.setCurrentText(mp.PARABOLT)
        j.nome.setText("Parabolt Y")
        assert "falta" in j.motivo.text().lower()
        j.tabela.setCurrentCell(0, 0)
        j.tabela.colar("\n".join("\t".join(str(x[r]).replace(".", ",") for x in PARABOLT.medidas) for r in range(len(mp.COLUNAS))))
        j.campos["gama_inst"].setValue(1.0)
    _responder(monkeypatch, novo)
    assert m.criar() and bb.abrir(arquivo).meios[-1] == PARABOLT
    monkeypatch.setattr(QMessageBox, "question", lambda *a: QMessageBox.StandardButton.Yes)
    m.recarregar("Parabolt Y")
    assert m.apagar_proprio() and [x.nome for x in bb.abrir(arquivo).meios] == ["8.8 do lote"]


def test_celula_que_nao_e_numero_diz_qual(qapp):
    j = JanelaMeio(PARABOLT, "x", lambda m: "")
    assert j.meio() == PARABOLT and j.salvar.isEnabled()
    grande = replace(PARABOLT, medidas=((*PARABOLT.medidas[0][:7], 1250.0, *PARABOLT.medidas[0][8:]),))        # sem ponto de milhar na célula
    assert JanelaMeio(grande, "x", lambda m: "").meio() == grande
    j.tabela.item(3, 1).setText("oitenta")
    assert "oitenta" in j.motivo.text() and "NRk,s" in j.motivo.text() and not j.salvar.isEnabled()


def test_em_uso_no_projeto_entra_com_outro_nome(qapp, tmp_path, monkeypatch):
    b = _com(PARAFUSO)
    bb.gravar(b, tmp_path / bb.NOME_ARQUIVO)
    bb.assumir(_projeto())
    m = _grupo(cp.CentralDePerfis(tmp_path / bb.NOME_ARQUIVO), cm.PARAFUSOS, PARAFUSO.nome)

    def ajustar(j):
        assert not j.uso.isHidden() and j.nome.text() == PARAFUSO.nome + " 2"
        j.campos["fub"].setValue(1030)
    _responder(monkeypatch, ajustar)
    assert m.editar_proprio() and lig.classe(PARAFUSO.nome).fub == 1000 and lig.classe(PARAFUSO.nome + " 2").fub == 1030


def test_calculadora_usa_os_proprios(qtbot):
    from estructo_ui.janelas.calculadora_ligacao_metalica import CalculadoraLigacaoMetalica
    _com(*TODOS)
    c = CalculadoraLigacaoMetalica(calcular_ao_abrir=False)
    qtbot.addWidget(c)
    c.classe.setCurrentText(PARAFUSO.nome)
    c.eletrodo.setCurrentIndex(c.eletrodo.findData(ELETRODO.nome))
    p = c.dados()
    assert (p.furos.classe, p.fw, p.eletrodo) == (PARAFUSO.nome, 500, ELETRODO.nome)
    c.eletrodo.setCurrentIndex(c.eletrodo.findData("E70"))
    assert (c.dados().fw, c.dados().eletrodo) == (485, "")
    c.tipo.setCurrentIndex(c.tipo.findData(lt.BASE))
    c.tipo_chumbador.setCurrentIndex(c.tipo_chumbador.findData(an.QUIMICO))
    c.aco_chumbador.setCurrentIndex(c.aco_chumbador.findText(RESINA.nome))
    a = c.dados().ancoragem
    assert (a.aco.nome, a.tau, a.gama_inst) == (RESINA.nome, (12.0, 7.5), 1.4)
    c.aco_chumbador.setCurrentIndex(c.aco_chumbador.findText("ASTM A193 B7"))      # a aderência do produto não fica na haste comum
    assert (c.dados().ancoragem.tau, c.dados().ancoragem.gama_inst) == ((4.5, 1.4), 1.2)
    c.tipo_chumbador.setCurrentIndex(c.tipo_chumbador.findData(an.PARABOLT))
    assert not c.aco_chumbador.isHidden()
    c.aco_chumbador.setCurrentIndex(c.aco_chumbador.findText(PARABOLT.nome))
    assert [c.d_chumbador.itemData(k) for k in range(c.d_chumbador.count())] == [12.0, 16.0]
    p = c.dados()
    assert (p.ancoragem.d, p.embutimento, p.ancoragem.nrk_p, p.ancoragem.gama_inst) == (16.0, 95, 28, 1.0) and c.atualizar_previa(), c.erro.text()
    d = gd.guardar(p)
    c.tipo_chumbador.setCurrentIndex(c.tipo_chumbador.findData(an.NBR8800))
    c.abrir_dados(gd.ler(d), 5.0, 5.0)
    assert c.dados().ancoragem == replace(p.ancoragem, tau=an.Ancoragem.tau)     # a aderência não conta no parabolt
    bb.usar(bb.Biblioteca())                                                     # apagado com a janela aberta
    assert not c.atualizar_previa() and "fora da lista" in c.erro.text()


def test_calculadora_aberta_ve_o_que_se_cria_e_diz_o_que_saiu(qtbot):
    from PySide6.QtCore import QEvent

    from estructo_ui.janelas.calculadora_ligacao_metalica import CalculadoraLigacaoMetalica
    c = CalculadoraLigacaoMetalica(calcular_ao_abrir=False)
    qtbot.addWidget(c)
    c.show()
    c.isActiveWindow = lambda: True
    _com(*TODOS)
    c.changeEvent(QEvent(QEvent.Type.ActivationChange))
    c.classe.setCurrentText(PARAFUSO.nome)
    p = c.dados()
    bb.usar(bb.Biblioteca())
    c.changeEvent(QEvent(QEvent.Type.ActivationChange))
    with pytest.raises(lm.LigacaoInvalida, match=PARAFUSO.nome):                  # não troca por outro em silêncio
        c.dados()
    c.classe.setCurrentText("ASTM A325")
    assert c.dados().furos.classe == "ASTM A325"
    c.abrir_dados(p, 5.0, 5.0)
    with pytest.raises(lm.LigacaoInvalida, match=PARAFUSO.nome):
        c.dados()


# --- onde o eletrodo e o chumbador próprios também contam ---------------------------------------------------------------
@pytest.mark.parametrize("nome, fw", [("E70XX", 485.0), ("E60", 415.0), (ELETRODO.nome, 500.0)])
def test_solda_do_modelo_e_da_escada_com_o_eletrodo_escolhido(nome, fw):
    """À mão: garganta de 8/√2 mm em 0,20 m de cordão, 0,6·fw·a·L/1,35."""
    import numpy as np

    from estructo.aco import cordoes, ligacoes_escada
    _com(ELETRODO)
    g = cordoes.Grupo([cordoes.Cordao(np.zeros(3), np.array([0.2, 0.0, 0.0]), np.array([0.0, 0.0, 1.0]), 8.0, (8.0, 8.0))], da_chapa=True)
    a = g.cordoes[0].garganta(8.0)
    assert cordoes.resistencia_do_metal_da_solda(g, 8.0, nome) == pytest.approx(0.6 * fw * a * g.cordoes[0].comprimento / 1.35)
    assert ligacoes_escada.eletrodo(nome) == fw


def test_ajuste_da_base_segue_a_tabela_do_parabolt_proprio():
    """O diâmetro seguinte e o arrancamento saem da tabela do produto, que não é a de fábrica."""
    from estructo.aplicacoes.ajustar_ligacao import _Ajustador
    maior = replace(PARABOLT, medidas=(*PARABOLT.medidas, (20, 120, 25, 157, 60, 40, 77, 280, 300, 80, 90, 240, 1.6, 1.5)))
    _com(maior)
    assert an.diametros(an.PARABOLT, maior.nome) == (12, 16, 20)
    p = _da_base(maior)
    p.ancoragem = replace(p.ancoragem, nrk_p=an.parabolts(maior.nome)[16].nrk_p[1])
    p.placa_x = p.placa_y = 600.0
    p.bloco_x = p.bloco_y = p.bloco_h = 1500.0
    a = _Ajustador(p)
    assert a._chumbador("teste"), a.recusa
    assert a.p.furos.d == 20 and a.p.ancoragem.nrk_p == an.parabolts(maior.nome)[20].nrk_p[1]


def test_perfil_do_arquivo_lido_entra_sem_tirar_os_meios_do_projeto():
    """AS.2i: `acrescentar` põe o perfil novo, e o aço, os meios e os produtos que o projeto traz continuam."""
    from estructo.modelo import perfis_metalicos as pf
    _com(PARAFUSO)
    p = _projeto()
    p.edificios[0].soldas_metalicas = []
    bb.sincronizar(p)
    bb.assumir(p)
    bb.usar(bb.Biblioteca())
    bb.acrescentar([bb.PerfilProprio("I do arquivo", bb.I_SOLDADO, h=300, b=150, tw=6.3, tf=9.5)])
    assert "I do arquivo" in pf.catalogo() and lig.classe(PARAFUSO.nome).fub == 1000


def test_eletrodo_e_classe_proprios_de_um_dos_lados_ficam_so_nele(qtbot):
    """Vigas dos dois lados do pilar: trocar de lado na tela não perde o eletrodo de cada um, e a nota do desenho o diz."""
    from estructo_ui.janelas.calculadora_ligacao_metalica import CalculadoraLigacaoMetalica
    _com(ELETRODO, PARAFUSO)
    c = CalculadoraLigacaoMetalica()
    qtbot.addWidget(c)
    c.tipo.setCurrentIndex(c.tipo.findData(lt.TOPO))
    c.dois_lados.setChecked(True)
    c.trocar_lado(True)
    c.eletrodo.setCurrentIndex(c.eletrodo.findData(ELETRODO.nome))
    p = c.dados()
    assert (p.fw, p.eletrodo, p.outra.fw, p.outra.eletrodo) == (485, "", 500, ELETRODO.nome)
    assert lt.montar(p).eletrodos == {500: ELETRODO.nome}
    for outro in (False, True):
        c.trocar_lado(outro)
        assert c.dados() == p and c.eletrodo.currentData() == (ELETRODO.nome if outro else "E70")
    assert c.contra.classe.findText(PARAFUSO.nome) >= 0
