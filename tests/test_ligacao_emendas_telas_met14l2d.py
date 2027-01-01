"""MET.14l2d: as emendas de tubo, com chapa divisória e com chapa no meio de duas cantoneiras, na calculadora e no detalhe. O cálculo é conferido em test_ligacao_emenda_tubo_met14l2.py e
test_ligacao_emenda_chapa_met14l2b.py."""
from __future__ import annotations

import math
from dataclasses import replace

import numpy as np
import pytest

from estructo.aco import ligacao_emenda_chapa as emc
from estructo.aco import ligacao_emenda_tubo as et
from estructo.aco import ligacao_emendas as em
from estructo.aco import ligacao_mef as lm
from estructo.aco import ligacao_tipos as lt
from estructo.aco import secoes as se
from estructo.aplicacoes import ajustar_ligacao as aj
from estructo.aplicacoes import ligacao_metalica_desenho as de
from estructo_ui.janelas import calculadora_ligacao_emendas as ce
from estructo_ui.janelas import calculadora_ligacao_metalica as cj
from estructo_ui.janelas import vista_ligacao as vl

ACO = lm.Aco("ASTM A572 Gr. 50", 345.0, 450.0)
TQ, W = "TQ 200 × 9,50", "W 250 × 73,0"
CASOS = {"caixa": (TQ, TQ, {"como": et.CAIXA}), "caixa_folga": (TQ, TQ, {"como": et.CAIXA, "encostadas": False}), "caixa_fina": ("TQ 100 × 4,75", "TQ 100 × 4,75", {"como": et.CAIXA}),
         "montagem": (TQ, TQ, {"como": et.OBRA, "etapa": et.MONTAGEM, "recuo": 30.0}), "montagem_frente": (TQ, TQ, {"como": et.OBRA, "etapa": et.MONTAGEM, "nas_mesas": False}),
         "montagem_4": ("TR 300 × 200 × 9,50", "TR 300 × 200 × 9,50", {"como": et.OBRA, "etapa": et.MONTAGEM, "faces": 4}), "pronta": ("TQ 200 × 8,00", TQ, {"como": et.OBRA}),
         "tubo_chapas": ("TQ 150 × 8,00", TQ, {"como": em.CHAPAS}), "divisoria": (W, W, {"divisoria": 25.0}), "divisoria_degrau": (W, "W 250 × 89,0", {"divisoria": 19.0, "alinhado": em.DIREITA}),
         "l_meio": ('L 3" × 5/16"', "", {"barra": emc.L_MEIO}), "l_meio_livre": ('L 4" × 3/8"', "", {"barra": emc.L_MEIO, "na_livre": True})}


@pytest.fixture()
def janela(qapp):
    c = cj.CalculadoraLigacaoMetalica(calcular_ao_abrir=False)
    yield c
    c.deleteLater()


def sugerida(qual: str) -> lt.Parametros:
    cima, baixo, escolhas = CASOS[qual]
    tipo = lt.EMENDA_PILAR if baixo else lt.EMENDA_L
    b = lambda n, s: lt.Barra(n, se.secao(s), ACO)  # noqa: E731
    p = lt.sugerir(tipo, b(ce.NOMES[tipo][0], cima), b(ce.NOMES[tipo][1], baixo) if baixo else None, emenda=em.Emenda(**escolhas))
    p.casos = {"ELU 1": (-200.0, 0.0, 10.0, 0.0, 20.0, 0.0) if baixo else (55.0,)}
    return p


def _por(w, dado) -> None:
    w.setCurrentIndex(next(i for i in range(w.count()) if w.itemData(i) == dado))
    assert w.currentData() == dado


def _form(c, secao: str):
    return c.secoes[secao].layout_conteudo.itemAt(0).layout()


def _rotulo(c, secao: str, w) -> str:
    return _form(c, secao).labelForField(w).text()


def _mesma_geometria(p: lt.Parametros, q: lt.Parametros, tol: float = 6e-4) -> None:
    g, h = lt.montar(p), lt.montar(q)
    assert [x.nome for x in g.pecas] == [x.nome for x in h.pecas] and [b.nome for b in g.parafusos] == [b.nome for b in h.parafusos] and [s.nome for s in g.soldas] == [s.nome for s in h.soldas]
    for a, b in zip(g.pecas, h.pecas):
        assert a.t == pytest.approx(b.t, abs=6e-5) and np.concatenate(a.poligonos) == pytest.approx(np.concatenate(b.poligonos), abs=tol), a.nome
    onde = lambda g: np.array(sorted((b.d, *np.round(b.centro, 3) + 0.0) for b in g.parafusos))  # noqa: E731
    assert not g.parafusos or onde(g) == pytest.approx(onde(h), abs=1e-3 + tol)
    assert [s.garganta for s in g.soldas] == pytest.approx([s.garganta for s in h.soldas], abs=0.05)


@pytest.mark.parametrize("qual", CASOS)
def test_a_ligacao_aberta_na_tela_volta_igual(janela, qual):
    p = sugerida(qual)
    janela.abrir_dados(p, 5.0, 6.0)
    q = janela.dados()
    assert q.emenda == p.emenda and q.casos == p.casos
    _mesma_geometria(p, q)
    assert janela.atualizar_previa(), janela.erro.text()


def test_escolher_um_tubo_leva_o_outro_pilar_e_troca_os_tipos(janela):
    _por(janela.tipo, lt.EMENDA_PILAR)
    assert [janela.emenda.como.itemData(i) for i in range(janela.emenda.como.count())] == list(em.COMO)
    janela.pilar.setCurrentText(TQ)
    assert janela.viga.currentText() == TQ and [janela.emenda.como.itemData(i) for i in range(janela.emenda.como.count())] == list(et.COMO)
    p = janela.dados()
    assert p.emenda.como == et.CAIXA and janela.atualizar_previa(), janela.erro.text()
    _mesma_geometria(p, replace(lt.sugerir(lt.EMENDA_PILAR, p.viga, p.pilar, emenda=em.Emenda(como=et.CAIXA)), casos=p.casos))
    janela.viga.setCurrentText("TQ 200 × 8,00")                              # outro tubo: o de baixo fica
    assert janela.pilar.currentText() == TQ
    janela.viga.setCurrentText(W)
    assert janela.pilar.currentText() == W and janela.dados().emenda.como == em.TALAS and janela.atualizar_previa(), janela.erro.text()
    _por(janela.tipo, lt.TOPO)
    assert all(se.secao(janela.pilar.itemText(i)).forma == "I" for i in range(0, janela.pilar.count(), 40)) and janela.dados().pilar.secao.forma == "I"


@pytest.mark.parametrize("outro", [lt.TOPO, lt.BASE, lt.EMENDA_TALAS, lt.TRELICA, lt.EMENDA_L, lt.SOLDADA])
def test_os_dois_tubos_voltam_depois_de_passar_por_outro_modelo(janela, outro):
    _por(janela.tipo, lt.EMENDA_PILAR)
    janela.pilar.setCurrentText(TQ)
    janela.viga.setCurrentText("TQ 200 × 8,00")
    _por(janela.tipo, outro)
    assert janela.atualizar_previa(), janela.erro.text()                     # o tubo não vai junto para o modelo que não o aceita
    _por(janela.tipo, lt.EMENDA_PILAR)
    assert (janela.viga.currentText(), janela.pilar.currentText()) == ("TQ 200 × 8,00", TQ)
    assert janela.emenda.como.itemData(0) == list(et.COMO)[0] and janela.atualizar_previa(), janela.erro.text()


@pytest.mark.parametrize("perfil", ["CVS 150 × 22", "VS 250 × 24"])
def test_a_divisoria_de_perfil_pequeno_parte_de_um_parafuso_so(janela, perfil):
    b = [lt.Barra(n, se.secao(perfil), ACO) for n in ce.NOMES[lt.EMENDA_PILAR]]
    p = lt.sugerir(lt.EMENDA_PILAR, *b, emenda=em.Emenda(divisoria=19.0))
    p.casos = {"ELU 1": (-100.0, 0.0, 0.0, 0.0, 0.0, 0.0)}
    assert p.furos.d == p.furos_mesa.d == 12.7
    janela.abrir_dados(p, 5.0, 6.0)
    _mesma_geometria(p, janela.dados())


def test_cada_emenda_mostra_os_campos_dela_e_devolve_os_rotulos(janela):
    """Cada campo de `CAMPOS` aparece com o nome dele, e só eles; depois, na emenda de talas, tudo volta ao que era."""
    _por(janela.tipo, lt.EMENDA_PILAR)
    campos = sorted({k for v in ce.CAMPOS.values() for k in v})
    onde = {k: next(s for s in (cj.CHAPA, cj.PARAFUSOS, cj.SOLDAS) if _form(janela, s).labelForField(getattr(janela, k)) is not None) for k in campos}
    foto = lambda: {k: (_rotulo(janela, onde[k], getattr(janela, k)), getattr(janela, k).toolTip(), _form(janela, onde[k]).isRowVisible(getattr(janela, k))) for k in campos}  # noqa: E731
    antes = foto()
    janela.emenda.divisoria.setChecked(True)
    escolhas = [(ce.DIVISORIA, lambda: None), (et.CAIXA, lambda: janela.pilar.setCurrentText(TQ)), (et.PRONTA, lambda: _por(janela.emenda.como, et.OBRA)), (ce.MONTAGEM, lambda: _por(janela.emenda.etapa, et.MONTAGEM))]
    for qual, escolher in escolhas:
        escolher()
        assert janela.emenda.qual(lt.EMENDA_PILAR) == qual
        somem = {"folga"} if qual == et.CAIXA else set()
        for k, (rotulo, _, visivel) in foto().items():
            assert visivel is (k in ce.CAMPOS[qual] and k not in somem), (qual, k)
            assert not visivel or rotulo == ce.CAMPOS[qual][k]
        assert (cj.CHAPA in janela._itens, cj.PARAFUSOS in janela._itens) == (qual != et.PRONTA,) * 2
        assert (cj.SOLDAS in janela._itens) is (qual in (et.CAIXA, ce.MONTAGEM))
        assert janela.atualizar_previa(), janela.erro.text()
    janela.viga.setCurrentText(W)
    janela.emenda.divisoria.setChecked(False)
    assert foto() == antes


def test_a_montagem_parte_dos_esforcos_dela(janela):
    """O exemplo da montagem não é o da emenda pronta; o que se digitou fica."""
    _por(janela.tipo, lt.EMENDA_PILAR)
    janela.pilar.setCurrentText(TQ)
    _por(janela.emenda.como, et.OBRA)
    assert janela.dados().casos["ELU 1"][0] == pytest.approx(-300, rel=1e-3)
    _por(janela.emenda.etapa, et.MONTAGEM)
    assert janela.dados().casos["ELU 1"][0] == pytest.approx(-50, rel=1e-3)
    janela.casos.item(0, 1).setText("-7")
    _por(janela.emenda.orelhas, (4, True))
    assert janela.casos.item(0, 1).text() == "-7"


def test_a_divisoria_escolhida_prende_as_pontas_e_as_talas_de_fora(janela):
    _por(janela.tipo, lt.EMENDA_PILAR)
    q = janela.emenda
    _por(q.mesas, em.DENTRO)
    q.encostadas.setChecked(False)
    q.divisoria.setChecked(True)
    p = janela.dados()
    assert (p.emenda.mesas, p.emenda.encostadas, p.emenda.alma, p.emenda.divisoria) == (em.FORA, True, True, 19.0)
    assert not _form(janela, ce.EMENDA).isRowVisible(q.mesas) and _form(janela, ce.EMENDA).isRowVisible(q.t_divisoria)
    q.t_divisoria.setValue(25.0)
    assert janela.atualizar_previa(), janela.erro.text()
    assert next(x for x in janela._malha[0].pecas if x.nome == emc.DIVISORIA).t == pytest.approx(0.025)


def test_as_abas_livres_ligam_e_desligam_a_segunda_chapa(janela):
    _por(janela.tipo, lt.EMENDA_L)
    janela.viga.setCurrentText('L 4" × 3/8"')
    _por(janela.emenda.barra, emc.L_MEIO)
    assert "duas cantoneiras juntas" in janela.nota_esforcos.text()
    for livre in (True, False, True):
        janela.emenda.na_livre.setChecked(livre)
        assert janela.atualizar_previa(), janela.erro.text()
        assert any(x.nome == emc.NAS_LIVRES for x in janela._malha[0].pecas) is livre
        assert _form(janela, cj.PARAFUSOS).isRowVisible(janela.mesa_colunas) is livre


def test_tubo_estreito_avisa_e_deixa_trocar_o_tipo(janela):
    """Num tubo de 50 mm não cabem chapas parafusadas nas faces; com a solda de topo ele se emenda."""
    _por(janela.tipo, lt.EMENDA_PILAR)
    estreito = next(janela.pilar.itemText(i) for i in range(janela.pilar.count()) if janela.pilar.itemText(i).startswith("TQ 50 "))
    janela.pilar.setCurrentText(estreito)
    assert "estreito demais" in janela.erro.text() and not _form(janela, ce.EMENDA).isRowVisible(janela.emenda.mesas)
    _por(janela.emenda.como, et.OBRA)
    assert janela.atualizar_previa(), janela.erro.text()


@pytest.mark.parametrize("qual,diz", [("caixa", ("porca fica dentro do tubo", "lado que o momento abre são das chapas")), ("montagem", ("peso próprio, vento e desaprumo",)), ("pronta", ("metal-base",)),
                                      ("divisoria", ("usinadas ou planas", "são das talas")), ("l_meio", ("seção líquida das cantoneiras",))])
def test_as_notas_dizem_as_hipoteses(qual, diz):
    p = sugerida(qual)

    class Resultado:
        ligacao = lt.montar(p)
        casos: list = []
    texto = " ".join(ce.EmendaDaLigacao.notas(p, Resultado))
    assert all(t in texto for t in diz), texto


def test_o_contato_na_divisoria_conta_uma_face_so():
    """Os 180 de 200 kN passam do pilar de cima à chapa e da chapa ao de baixo: 90 %, e não 180 %."""
    p = sugerida("divisoria")

    class Resultado:
        ligacao = lt.montar(p)
        casos = [type("Caso", (), {"caso": "ELU 1", "encostos": {"cima": 180.0, "baixo": 180.0}})]
    assert "leva 90 % da compressão" in ce.EmendaDaLigacao.notas(p, Resultado)[0]


def test_a_solda_pronta_calcula_sem_parafuso_nem_rigidez(janela):
    janela.abrir_dados(sugerida("pronta"), 5.0, 6.0)
    assert janela.calcular(), janela.erro.text()
    visivel = lambda w: janela.abas.isTabVisible(janela.abas.indexOf(w))  # noqa: E731
    assert not any(map(visivel, (janela.pagina_rigidez, janela._tabelas[vl.PARAFUSOS], janela._tabelas[vl.SOLDAS])))
    assert any("metal-base" in t for _, t in janela._notas)
    nomes = [janela.chapas.item(i, 0).text() for i in range(janela.chapas.rowCount())]
    assert {"Pilar de cima", "Pilar de baixo"} <= set(nomes)
    janela.chapas.selectRow(nomes.index("Pilar de cima"))
    conta = " ".join(o.text() for i in range(janela.conta.rowCount()) for k in range(janela.conta.columnCount()) if (o := janela.conta.item(i, k)))
    assert "espessuras diferentes" in conta, conta


# ------------------------------------------------------------------------------------------------ o detalhe
def _detalhe(qual: str):
    """O desenho não precisa da análise: só da geometria."""
    p = sugerida(qual)

    class Resultado:
        ligacao = lt.montar(p)
        ok, aproveitamento, casos, verificacoes = True, 0.5, [], []
    return de.documento(Resultado, "LM1", de.perfis_dos(p)), Resultado.ligacao


def _textos(doc) -> list[str]:
    return [o.anotacao.texto for o in doc.objetos if o.anotacao]


@pytest.mark.parametrize("qual,tem,nao_tem", [
    ("caixa", ("A porca fica dentro do tubo",), ("DET. P2", "PEN. TOTAL")),                                      # as quatro chapas são a mesma
    ("montagem_4", ("PEN. TOTAL", "Podem ser cortadas depois"), ("DET. P3",)),                                      # a orelha e a chapa de montagem
    ("pronta", ("PEN. TOTAL", "chapa de espera por dentro"), ("LISTA DE MATERIAIS", "DET. P1", "Soldas em filete")),
    ("divisoria", ("duas faces usinadas ou planas", "DET. P3"), ("DET. P4", "(atrás)", "(na frente)")),             # tala, divisória e uma cantoneira só
    ("l_meio", ("2 L 3\"x5/16\"",), ("DET. P2",)), ("l_meio_livre", ("2 L 4\"x3/8\"", "DET. P2"), ("DET. P3",)), ("tubo_chapas", ("CORTE A-A",), ("PEN. TOTAL",))])
def test_o_detalhe_traz_as_pecas_e_as_notas(qual, tem, nao_tem):
    textos = _textos(_detalhe(qual)[0])
    for t in tem:
        assert any(t in x for x in textos), (t, textos)
    for t in nao_tem:
        assert not any(t in x for x in textos), t


def test_a_lista_soma_as_pecas_iguais():
    """Divisória: 4 cantoneiras; montagem em quatro faces: 8 orelhas e 8 chapas."""
    g = _detalhe("divisoria")[1]
    assert {q.nome: q.n for q in de.posicoes(g)} == {"Tala de fora": 2, emc.DIVISORIA: 1, "Cantoneira": 4}
    g = lt.montar(sugerida("montagem_4"))
    assert {q.nome: q.n for q in de.posicoes(g)} == {"Orelha": 8, "Chapa de montagem": 8}


def test_a_cantoneira_com_furos_fora_do_meio_continua_com_mao():
    """Deslocados os furos ao longo da alma, a da esquerda de cima não serve na direita: são duas peças, e cada uma serve em cima de um lado e embaixo do outro."""
    p = sugerida("divisoria")
    p.furos = replace(p.furos, posicoes=[(x, z + 5) for x, z in p.furos.posicoes])
    assert sorted(q.n for q in de.posicoes(lt.montar(p)) if q.nome == "Cantoneira") == [2, 2]


# ------------------------------------------------------------------------------------------------ ajustar até passar
def test_os_parafusos_maiores_crescem_a_orelha():
    """De 3/4" para 7/8": a borda de 1,75·d passa de 35 a 40 mm, e a orelha cresce 5 mm para cada lado e para fora."""
    p = sugerida("montagem")
    a = aj._Ajustador(p)
    q = a._com_furos(22.2, p.furos.classe)
    borda = 5 * math.ceil(1.75 * 22.2 / 5)
    assert p.furos.d == 19.05 and borda == 40
    assert q.altura_chapa == p.altura_chapa + 10 and q.largura_chapa == p.largura_chapa + 10
    lt.montar(q)


@pytest.mark.parametrize("qual,campo,nome", [("caixa", "t_chapa", "Chapas da frente e de trás"), ("montagem", "t_tala", "Orelhas"), ("divisoria", "t_chapa", "Cantoneiras das almas"),
                                             ("divisoria", "emenda.divisoria", "Chapa divisória"), ("divisoria", "t_tala", "Talas das mesas"), ("l_meio", "t_chapa", "Chapa no meio")])
def test_o_ajuste_da_o_nome_da_peca(qual, campo, nome):
    assert aj._nome(sugerida(qual), campo) == nome
