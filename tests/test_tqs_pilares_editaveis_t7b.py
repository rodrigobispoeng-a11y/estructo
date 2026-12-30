"""T.7b — a armadura dos pilares lida do TQS confere com a tabela de ferros dele e fica editável.

Dados sintéticos no formato conferido em três obras (nenhum arquivo do TQS no repositório). Oráculos à mão:

- a tabela do TQS intitula o pilar com os lances do desenho: «P1 Lances 1 - 4», «P301 Lance 5», «P102=P110 Lances 3 - 4
  (X2)» (8 ø10 dos dois juntos → 4 de cada, total 2560 / 2 = 1280) e «P11-P13 Lance 6   (X3)» (P11, P12 e P13);
- o desenho ``<projeto><lance><nn>.DWG`` tem o pilar no título: o 00010328 é o P101, embora o NUMPIL.DAT diga outra coisa;
- P101 «Lances 3 - 4» com as marcas «2» em y = 0 e «3» em y = 150 (Cobertura, o piso 4 do edifício; o Hall não tem marca): 300 cm em
  150 unidades = escala 2; os 21 estribos: 18 no pilar e 3 no apoio (faixa c/18 de −27 a 0 = 54 cm / 18 = 3);
- o C do estribo é o da tabela: 45 × 15 ø5, 2 · (45 + 15) + 15 = 135 no TQS (o Estructo calcula 137, D-524).
"""
from __future__ import annotations

import copy
import math

import pytest
from test_faixa_estribos_viga import janela  # noqa: F401 (fixture)
from test_tqs_armadura_pilares import DADOS, EST, _f, _lances, _poligonal
from test_tqs_dwg_ferros import _dwg, _texto
from test_tqs_editor_t7 import N2_DIVERGE, _doc_s1
from test_tqs_tabela_central_t6b import DIVERGENTE, _com_detalhes

from estructo.aplicacoes import pilar_detalhe as pdt
from estructo.desenho import relacao_ferros as rf
from estructo.modelo import comandos as cm
from estructo.pilares import armacao as ap
from estructo.tqs import armadura_pilares as tp
from estructo.tqs import editor as ed
from estructo.tqs import tabela_ferros as tf
from estructo.tqs.dwg_ferros import ler_dwg_tqs

CABECALHO = """ Tabela de Ferros
 ================

  Planta 005-XXX  25/07/26  22:01:17
 ELEM    AÇO   POS     BIT   QUANT                  COMPRIMENTO
"""


def _lst(pasta, nome, corpo):
    (pasta / f"{nome}_TB.LST").write_bytes((CABECALHO + corpo + "\n                   RESUMO DE AÇO\n").encode("cp1252"))


# --- a tabela de ferros ---------------------------------------------------------------------------------------------
@pytest.mark.parametrize("texto, nomes, lances", [
    ("P1 Lances 1 - 4", ("P1",), (1, 4)), ("P301 Lance 5", ("P301",), (5, 5)), ("PB1 Lance 1", ("PB1",), (1, 1)),
    ("P102=P110 Lances 3 - 4   (X2)", ("P102", "P110"), (3, 4)),
    ("P11-P13 Lance 6   (X3)", ("P11", "P12", "P13"), (6, 6)), ("P7-A Lance 2", ("P7-A",), (2, 2))])
def test_titulo_do_pilar(texto, nomes, lances):
    t = tf.titulo_do_pilar(texto)
    assert (t.nomes, (t.inicio, t.fim)) == (nomes, lances)


def test_titulos_que_nao_sao_de_pilar():
    assert [tf.titulo_do_pilar(t) for t in ("S1", "V201", "02-TERREO - ARMADURA POSITIVA", "B5=B6 (X2)")] == [None] * 4


def test_tabela_do_pilar_pelo_nome(tmp_path):
    _lst(tmp_path, "005", " P1 Lances 1 - 4\n         50A    1       10      6              195             1170\n"
                          " P102=P110 Lances 3 - 4   (X2)\n         50A    1       10      8              320             2560\n"
                          " P11-P13 Lance 6   (X3)\n         60B    3        5     72               75             5400\n")
    t = tf.tabelas_da_pasta(tmp_path)
    assert [(p.pos, p.quantidade, p.unitario) for p in t["P1"]] == [(1, 6, 195)]
    assert [(p.quantidade, p.total) for p in t["P102"]] == [(p.quantidade, p.total) for p in t["P110"]] == [(4, 1280)]
    assert [t[n][0].quantidade for n in ("P11", "P12", "P13")] == [24, 24, 24]


def test_pilar_detalhado_lance_a_lance_fica_sem_tabela(tmp_path):
    """Duas tabelas do mesmo pilar, cada uma com o seu N1: nenhuma vale para o pilar inteiro."""
    _lst(tmp_path, "005", " P1 Lance 1\n         50A    1       10      6              195             1170\n"
                          " P1 Lance 2\n         50A    1       10      4              375             1500\n")
    t = tf.tabelas_da_pasta(tmp_path)
    assert "P1" not in t and "P1 Lance 1" in t


# --- o desenho de cada pilar ----------------------------------------------------------------------------------------
def test_mapa_pelo_titulo_do_desenho(tmp_path):
    def grava(nome, titulo):
        (tmp_path / f"{nome}.DWG").write_bytes(_dwg([], extras=_texto(0.0, 100.0, 2.0, titulo)))
    (tmp_path / "NUMPIL.DAT").write_bytes(b"1\r\nP1\r\n2\r\nP2\r\n101\r\nP101\r\n901\r\nPB1\r\n")
    grava("00010101", "P1 Lances 1 - 4")
    grava("00010102", "P9 Lances 1 - 4")                 # o número diz P2, o desenho é do P9
    grava("00010139", "PB1 Lance 1")
    grava("00010328", "P101 Lances 3 - 4")
    grava("00010335", "P109=P110 Lances 3 - 4")
    grava("00010336", "P110 Lances 3 - 4")               # o próprio, antigo: vale o do grupo da prancha
    grava("00010337", "P111 Lances 3 - 4")
    grava("00010338", "P111 Lances 3 - 4")               # o último gravado
    grava("00010402", "P1 Lance 4")
    mapa = {k: v.stem for k, v in tp.mapa_de_pilares(tmp_path).items()}
    assert mapa == {"P1": "00010101", "P9": "00010102", "PB1": "00010139", "P101": "00010328", "P109": "00010335",
                    "P110": "00010335", "P111": "00010338"}


def test_niveis_do_pilar_que_nasce_acima():
    textos = b"".join(_texto(x, y, 2.0, s) for x, y, s in (
        (224.9, 0.0, "2"), (224.9, 150.0, "3"), (135.6, 64.4, "300"), (77.4, 9.8, "1o Andar"),
        (7.6, 167.5, "P101 Lances 3 - 4")))
    dados = tp.dados_do_pilar(ler_dwg_tqs(_dwg([_poligonal(3, 21, 5.0, EST, 60.4)], extras=textos)), "x.DWG")
    assert dados["niveis"] == [[2, 0.0], [3, 150.0]] and dados["lances_tqs"] == [3, 4]


# --- a armação do pilar que nasce acima da fundação -----------------------------------------------------------------
NIVEIS = ["Fundacao", "Terreo", "Superior", "Hall", "Cobertura", "Atico"]


def _acima(ferros, niveis, faixas, lances_tqs, **k):
    return {"arquivo": "00010328.DWG", "avisos": [], "cobrimento": 2.5, "niveis": niveis, "faixas": faixas,
            "ferros": ferros, "lances_tqs": lances_tqs, **k}


def _la(*trechos):
    return [ap.LanceArmacao(nv, z0, z1, 0.50, 0.20, 4, 12.5, 6.3, 0.15, arranjo=(2, 2)) for nv, z0, z1 in trechos]


P101 = _acima([_f(1, 0, 4, 10.0, 0.0, 320.0), _f(2, 0, 4, 10.0, -34.0, 110.0), _f(3, 4, 21, 5.0, 60.4, poligono=EST)],
              [[2, 0.0], [3, 150.0]], [[-27.0, 0.0, 18.0], [0.0, 150.0, 18.0]], [3, 4])


def _importa(lances, dados):
    return tp.armacao_importada(lances, ap.ArmacaoPilar(posicoes=(), traspasses_cm={}), dados, NIVEIS)


def test_pilar_que_nasce_acima_com_um_lance():
    lances, arm, avisos = _importa(_la(("Cobertura", 6.0, 9.0)), P101)
    por_n = {p.numero: p for p in arm.posicoes}
    assert {n: (p.tipo, p.comprimento_cm, p.quantidade) for n, p in por_n.items() if n < 3} == {
        1: ("longitudinal", 320, 4), 2: ("arranque", 110, 4)}
    assert (por_n[3].quantidade, por_n[3].lances) == (21, ["Cobertura"])
    assert arm.estribos_fundacao == 3 and arm.embutimento_arranque == pytest.approx(0.68)          # 34 · 2 cm
    assert (lances[0].cota_base, lances[0].cota_topo) == (6.0, 9.0)
    assert not any("não importado" in a for a in avisos)


def test_a_ultima_marca_e_o_piso_do_ultimo_lance_do_titulo():
    """O Estructo corta no Hall (1 m) e na Cobertura (2 m); o TQS desenha um lance só, que vai aos dois: 18 estribos
    divididos por 1 : 2 e os 3 do apoio junto, 21 = 7 + 14."""
    _l, arm, _a = _importa(_la(("Hall", 6.0, 7.0), ("Cobertura", 7.0, 9.0)), P101)
    n1, n3 = (next(p for p in arm.posicoes if p.numero == n) for n in (1, 3))
    assert (n1.lances, n1.quantidade) == (["Hall", "Cobertura"], 4)
    assert (n3.lances, n3.quantidades, n3.quantidade) == (["Hall", "Cobertura"], [7, 14], 21)


def test_dois_lances_do_tqs_num_lance_do_estructo():
    """O TQS corta no Hall e desenha 12 e 6 estribos; no Estructo o lance passa direto: 18."""
    dados = _acima([_f(1, 0, 4, 10.0, 0.0, 320.0), _f(3, 4, 12, 5.0, 60.4, poligono=EST),
                    _f(3, 4, 6, 5.0, 120.0, poligono=EST)], [[2, 0.0], [3, 100.0], [4, 150.0]],
                   [[0.0, 150.0, 18.0]], [3, 4])
    _l, arm, _a = _importa(_la(("Cobertura", 6.0, 9.0)), dados)
    assert next(p for p in arm.posicoes if p.numero == 3).quantidade == 18


def test_marca_atravessada_pela_faixa_sem_ferro_acima():
    """Um estribo só, desenhado abaixo do Hall, com a faixa da base à Cobertura: vale nos dois lances (6 + 12)."""
    dados = _acima([_f(1, 0, 4, 10.0, 0.0, 320.0), _f(3, 4, 18, 5.0, 20.0, poligono=EST)],
                   [[2, 0.0], [3, 50.0], [4, 150.0]], [[0.0, 150.0, 18.0]], [3, 4])
    _l, arm, _a = _importa(_la(("Hall", 6.0, 7.0), ("Cobertura", 7.0, 9.0)), dados)
    n3 = next(p for p in arm.posicoes if p.numero == 3)
    assert (n3.lances, n3.quantidades) == (["Hall", "Cobertura"], [6, 12])


def test_base_do_pilar_pela_escala_do_desenho():
    """Marcas a 130 unidades com a elevação 1:50 num desenho 1:25: 260 cm; do Superior à Cobertura são 300, então o pilar
    nasce 40 cm acima do piso (numa viga alta), em 9,00 − 2,60 = 6,40; o arranque desce 34 · 2 = 68 cm."""
    textos = b"".join(_texto(x, y, 2.0, s) for x, y, s in ((29.0, -40.0, "1:25"), (228.0, -34.0, "1:50")))
    assert tp.dados_do_pilar(ler_dwg_tqs(_dwg([], extras=textos)))["escala"] == 2.0
    lances, arm, avisos = _importa(_la(("Cobertura", 6.0, 9.0)), {**P101, "niveis": [[2, 0.0], [3, 130.0]], "escala": 2.0})
    assert lances[0].cota_base == pytest.approx(6.40) and arm.embutimento_arranque == pytest.approx(0.68)
    assert any("nasce 40 cm acima" in a for a in avisos)


def test_estribo_do_lance_1_acima_da_marca_quando_o_desenho_pula_um_piso():
    """Marcas 0, 1, 3 e 4 (o piso 2 não corta o pilar): os 8 estribos em y = 37,7, logo acima da marca 1 (35,7), são do
    lance 1, e os 24 em y = 124,6, do lance que vai da marca 1 à 3."""
    ferros = [{"n": 2, "codigo": 4, "y": 37.7}, {"n": 2, "codigo": 4, "y": 124.6}, {"n": 2, "codigo": 4, "y": 310.7}]
    marcas = [[0, 0.0], [1, 35.7], [3, 239.3], [4, 407.9]]
    assert tp._lances_dos_estribos(ferros, marcas, dict(marcas)) == {0: 1}


def test_estribo_do_lance_1_abaixo_do_piso_com_a_faixa_partida():
    """8 estribos em y = −6,8, na faixa de −25,7 a 0 que continua de 0 a 35,7: são do lance 1. Sem a continuação, não."""
    ferros = [{"n": 3, "codigo": 4, "y": 162.1}, {"n": 3, "codigo": 4, "y": -6.8}]
    marcas = [[0, 0.0], [1, 35.7], [2, 314.3]]
    faixas = [[-25.7, 0.0, 12.0], [0.0, 35.7, 12.0], [35.7, 314.3, 12.0]]
    assert tp._lances_dos_estribos(ferros, marcas, dict(marcas), faixas) == {1: 1}
    assert tp._lances_dos_estribos(ferros, marcas, dict(marcas), faixas[:1] + faixas[2:]) == {}


# --- as quantidades, o C e o aço da tabela --------------------------------------------------------------------------
TABELA = [["50A", 1, 10.0, 6, 375, 2250], ["50A", 2, 10.0, 6, 81, 486], ["60B", 3, 5.0, 56, 135, 7560],
          ["60B", 4, 5.0, 56, 30, 1680], ["50A", 5, 10.0, 6, 298, 1788], ["60B", 7, 5.0, 3, 95, 285]]


def _doc(dados, lances=None):
    lances, arm, _a = tp.armacao_importada(lances or _lances(), ap.ArmacaoPilar(posicoes=(), traspasses_cm={}), dados,
                                           ["Fundacao", "Tipo 1", "Tipo 2"])
    docs = pdt.documentos("P1", lances, arm, nivel_base="Fundacao", cobrimento=0.025)
    assert len(docs) == 1
    return docs[0], arm


def test_detalhe_igual_a_tabela_do_tqs():
    """Posição a posição como a tabela: N4 = 31 + 25 grampos, com os 3 da fundação (a chamada diz «3 N3 N4»; a tabela
    do detalhe contava 53)."""
    doc, _arm = _doc({**DADOS, "tabela": TABELA})
    achado = {p.marca: (p.aco, p.bitola_mm, p.quantidade * p.grupos, p.comprimento_cm) for p in rf.posicoes(doc)}
    assert achado == {n: (tf.ACO_DO_TQS.get(aco, aco), phi, q, c) for aco, n, phi, q, c, _t in TABELA}


def test_sem_a_tabela_o_c_e_o_do_estructo():
    _d, arm = _doc(DADOS)
    assert next(p for p in arm.posicoes if p.numero == 3).comprimento_cm == ap._comprimento_estribo_cm(0.45, 0.15, 5.0,
                                                                                                       "60A") == 137


@pytest.mark.parametrize("linha", [["60B", 3, 5.0, 56, 160, 8960], ["50A", 3, 6.3, 56, 135, 7560],
                                   ["60B", 3, 5.0, 56, 135, 7560, True]])
def test_c_da_tabela_so_na_folga_das_pontas_e_na_mesma_bitola(linha):
    """160 está fora da folga (2 · 5ø = 5 cm), a outra linha é de outra bitola e a última de comprimento variável: fica
    o C calculado, e a conferência aponta."""
    assert tf.c_da_tabela({"tabela": [linha]}, 3, 5.0, 137) == 137


def test_aco_da_tabela_quando_a_bitola_existe_nos_dois():
    ferros = [f if f["n"] not in (3, 4) else {**f, "phi": 8.0} for f in DADOS["ferros"]]
    tabela = [["50A", n, 8.0, 56, 0, 0] for n in (3, 4)]
    lances, _arm, _a = tp.armacao_importada(_lances(), ap.ArmacaoPilar(posicoes=(), traspasses_cm={}),
                                            {**DADOS, "ferros": ferros, "tabela": tabela},
                                            ["Fundacao", "Tipo 1", "Tipo 2"])
    assert {la.aco_estribo for la in lances} == {"CA-50"}


def test_pilar_de_um_lance_fica_com_a_numeracao_do_tqs():
    dados = {**DADOS, "niveis": DADOS["niveis"][:2], "faixas": DADOS["faixas"][:2],
             "ferros": [f for f in DADOS["ferros"] if f["y"] < 171.0]}
    doc, arm = _doc(dados, _lances()[:1])
    assert {p.numero: p.tipo for p in arm.posicoes} == {1: "longitudinal", 2: "arranque", 3: "estribo", 4: "grampo"}
    assert {p.marca: p.comprimento_cm for p in rf.posicoes(doc) if p.marca < 3} == {1: 375, 2: 81}


def test_elementos_pelo_titulo_do_tqs(tmp_path):
    """O pilar P901 do modelo é o «PB1» do TQS (`titulo_tqs`): a tabela dele é a do título."""
    from types import SimpleNamespace

    from estructo.tqs.edificio_pasta import tabelas_de_ferros
    _lst(tmp_path, "005", " PB1 Lance 1\n         50A    1       10      4              155              620\n")
    pilar = SimpleNamespace(nome="P901", titulo_tqs="PB1", armadura_tqs={"ferros": []})
    avisos = tabelas_de_ferros(SimpleNamespace(pasta=tmp_path), SimpleNamespace(pilares=[pilar], pavimentos=[]))
    assert pilar.armadura_tqs["tabela"] == [["50A", 1, 10.0, 4, 155, 620]]
    assert "sem tabela" not in avisos[0]


# --- «Tornar editável» no editor ------------------------------------------------------------------------------------
@pytest.mark.parametrize("tabela, apontadas, sem", [(N2_DIVERGE, [2], False), (DIVERGENTE, [1, 2], False), (None, [], True)])
def test_tornar_editavel_solta_o_detalhe_inteiro(tabela, apontadas, sem):
    """Ao contrário do «Ferros no editor», o divergente e o sem tabela também se soltam, apontados."""
    _p, e = _com_detalhes(tabela)
    doc = _doc_s1(e)
    cm.aplicar(e, ed.levar_ao_editor(e, [doc.id], todas=True).diferenca)
    doc = _doc_s1(e)
    te = doc.tqs_editor
    assert (te["posicoes"], te["travadas"], te.get("divergentes", []), bool(te.get("sem_tabela"))) == (
        [1, 2], [], apontadas, sem)
    livres = {o.id for o in doc.editaveis()}
    assert all(o.id in livres and o.ferro.origem == "tqs" for o in doc.objetos if o.ferro is not None)


def test_tornar_editavel_solta_as_que_o_lote_deixou_travadas():
    _p, e = _com_detalhes(N2_DIVERGE)
    cm.aplicar(e, ed.levar_ao_editor(e).diferenca)
    assert _doc_s1(e).tqs_editor["travadas"] == [2]
    cm.aplicar(e, ed.levar_ao_editor(e, [_doc_s1(e).id], todas=True).diferenca)
    assert _doc_s1(e).tqs_editor["travadas"] == []
    with pytest.raises(cm.ComandoRecusado):
        ed.levar_ao_editor(e, [_doc_s1(e).id], todas=True)


def test_botao_tornar_editavel_e_desfazer(janela, qtbot):  # noqa: F811
    from estructo_ui.folha.editor_documento import JanelaDocumentoProjeto
    proj, e = _com_detalhes(N2_DIVERGE)
    janela.definir_projeto(proj)
    doc = _doc_s1(e)
    ed_j = JanelaDocumentoProjeto(doc, janela, projeto=proj, edificio=e)
    qtbot.addWidget(ed_j)
    ed_j.aplicar_no_modelo = lambda j: janela.aplicar_no_editor(e, j)
    assert "«Tornar editável»" in ed_j.mensagem.text() and ed_j.usar("Ferro reto") is False
    ed_j._acionar("TQS.tornar_editavel_tqs", {})
    qtbot.waitUntil(lambda: ed_j.levado_ao_editor(), timeout=5000)
    assert "Conferir (divergem da tabela do TQS): N2" in ed_j.mensagem.text()
    assert ed_j.usar("Ferro reto") is True and ed_j.usar("Juntar ferros") is False
    assert ed_j.armadura_tqs()                                       # a importada continua no elemento
    assert _doc_s1(e).tqs_editor["posicoes"] == [1, 2]
    janela.pilha_desfazer.undo()
    assert not _doc_s1(e).tqs_editor


# --- editar o ferro muda a chamada dele ------------------------------------------------------------------------------
def _linhas(doc):
    """As linhas de texto do desenho, palavra a palavra, por altura e ângulo."""
    g = {}
    for o in doc.objetos:
        a = o.anotacao
        if a is not None and a.tipo == "Texto" and a.texto:
            vert = abs(a.angulo) > 0.1
            x, y = a.pontos[0]
            g.setdefault((o.conjunto, vert, round(x if vert else y, 4)), []).append((y if vert else x, a.texto))
    return sorted(" ".join(t for _x, t in sorted(v)) for v in g.values())


def _ferro(doc, marca):
    return next(o for o in doc.objetos if o.ferro is not None and o.ferro.marca == marca)


def test_bitola_e_quantidade_novas_na_chamada_do_pilar():
    """N2 6 ø 10 vira 8 ø 12.5 na elevação e na seção; o resto do desenho não muda. Antes só o ferro e a tabela mudavam."""
    from estructo.desenho import comandos_documento as cd
    doc, _a = _doc({**DADOS, "tabela": TABELA})
    antes = _linhas(doc)
    do_n2 = [t for t in antes if t.startswith("6 N2 ø 10")]
    assert len(do_n2) >= 1
    h = cd.HistoricoDocumento(doc)
    h.executar(cd.editar_forma_ferro(doc, _ferro(doc, 2).id, bitola=12.5))
    h.executar(cd.editar_ferro(doc, _ferro(doc, 2).id, quantidade=8))
    esperado = sorted(t.replace("6 N2 ø 10", "8 N2 ø 12.5") if t in do_n2 else t for t in antes)
    assert _linhas(doc) == esperado
    h.desfazer()
    h.desfazer()
    assert _linhas(doc) == antes


@pytest.mark.parametrize("texto, novo", [("16 N2 ø16 C=81", "8 N2 ø12.5 C=81"), ("16 N2 ø 16", "8 N2 ø 12.5"),
                                         ("16 N3 ø 16", "16 N3 ø 16"), ("116 N2 ø 1.6", "116 N2 ø 1.6")])
def test_chamada_num_texto_so(texto, novo):
    """A quantidade e a bitola iguais (16) não se confundem; outra posição e outro número não mudam."""
    from estructo.desenho import comandos_documento as cd
    from estructo.desenho import documento as dd
    from estructo.desenho.ferro_desenho import Ferro
    from estructo.modelo.elementos import DesenhoPlanta
    doc = dd.DocumentoDesenho(nome="D", escala=25)
    doc.objetos = [dd.ObjetoDesenho(ferro=Ferro(pontos=[(0, 0), (0, 0.81)], bitola=16.0, aco="50A", marca=2,
                                                     uso="longitudinal", quantidade=16), conjunto="N2"),
                   dd.ObjetoDesenho(anotacao=DesenhoPlanta("Texto", pontos=[(0.1, 0.2)], texto=texto), conjunto="N2")]
    cd.HistoricoDocumento(doc).executar(cd.editar_ferro(doc, doc.objetos[0].id, quantidade=8, bitola=12.5))
    assert doc.objetos[1].anotacao.texto == novo


def _nativo(alturas, b=0.5, n=8, phi=12.5, arranjo=(4, 2), embutimento=0.6, **k):
    """Pilar do Estructo com os lances dados: a posição se repete neles."""
    lances, y = [], 0.0
    for i, a in enumerate(alturas):
        lances.append(ap.LanceArmacao(f"Tipo {i + 1}", y, y + a, b, 0.2, n, phi, 5.0, 0.12, arranjo=arranjo))
        y += a
    arm = ap.armar_pilar(lances, fck=30, cobrimento=0.025, prolongamento_topo=0, fim_no_topo=True,
                         embutimento_arranque=embutimento, estribos_fundacao=True, traspasse_escritorio=True,
                         estribos_traspasse=ap.TRASPASSE_CONSTANTE, **k)
    return pdt.documentos("P9", lances, arm, nivel_base="Fund", cobrimento=0.025)[0]


# emenda alternada: metade das barras nasce acima do nível, com a chamada abaixo do pé; lance de 60 cm: a seção e o
# croqui saem abaixo do nível dele
PILARES = {"normal": dict(alturas=[3.0] * 4),
           "alternada": dict(alturas=[3.0] * 5, b=0.6, n=14, phi=20.0, arranjo=(7, 2), embutimento=0.8,
                             arranque_junto=False, emenda_alternada=(6.5, 0.05, 0.08)),
           "curtos": dict(alturas=[3.0, 0.6, 0.6, 3.0]), "curto no pé": dict(alturas=[0.6, 3.0, 3.0]),
           "dois curtos no pé": dict(alturas=[0.6, 0.6, 3.0])}


@pytest.mark.parametrize("nome", PILARES)
def test_so_muda_a_chamada_do_lance_editado(nome):
    """Cada barra longitudinal repetida em lances: quantidade 40 → a chamada da elevação e a da seção do lance dela, e
    só elas. O lance vem do gerador: barra, elevação e seção na mesma ordem, de baixo para cima."""
    from estructo.desenho import comandos_documento as cd
    doc = _nativo(**PILARES[nome])
    lances = doc.aplicacao["pecas_dos_lances"]
    vistas = 0
    for f in [o for o in doc.objetos if o.ferro is not None and o.ferro.uso == "longitudinal"]:
        irmas = [o for o in doc.objetos if o.ferro is not None and o.ferro.marca == f.ferro.marca]
        d = copy.deepcopy(doc)
        cd.HistoricoDocumento(d).executar(cd.editar_ferro(d, f.id, quantidade=40))
        mudou = [a for a, b in zip(doc.objetos, d.objetos) if a.anotacao is not None and a.anotacao.texto != b.anotacao.texto]
        (lance,) = [ids for ids in lances if f.id in ids]
        assert mudou and {o.anotacao.texto for o in mudou} == {str(f.ferro.quantidade)}
        assert all(o.id in lance for o in mudou)
        em_pe = [o for o in mudou if abs(o.anotacao.angulo) > 0.1]
        x0, x1 = f.ferro.pontos[0][0], em_pe[0].anotacao.pontos[0][0]
        assert len(em_pe) == 1 and abs(x1 - x0) < 0.145                         # encostada na barra dela
        vistas += len(irmas) > 1
    assert vistas >= 2 or "no pé" in nome                        # com o 1º lance curto, nenhuma barra se repete


@pytest.mark.parametrize("nome", PILARES)
def test_renumerar_o_estribo_nao_muda_quantidade_nem_outro_lance(nome):
    from estructo.desenho import comandos_documento as cd
    doc = _nativo(**PILARES[nome])
    lances = doc.aplicacao["pecas_dos_lances"]
    for f in [o for o in doc.objetos if o.ferro is not None and o.ferro.faixa]:
        d = copy.deepcopy(doc)
        cd.HistoricoDocumento(d).executar(cd.editar_ferro(d, f.id, marca=90))
        mudou = [(a, b) for a, b in zip(doc.objetos, d.objetos) if a.ferro is None and a != b]
        assert {(a.anotacao.texto, b.anotacao.texto) for a, b in mudou if a.anotacao.texto != b.anotacao.texto} == {
            (f"N{f.ferro.marca}", "N90")}
        (lance,) = [ids for ids in lances if f.id in ids]
        assert all(a.id in lance for a, _b in mudou)


def test_posicao_repetida_editada_leva_a_chamada_da_secao():
    """A barra de um lance que muda de bitola vira posição nova, com a elevação e a seção dela; sem o lance gravado
    (desenho antigo), nenhuma chamada muda, em vez de mudar a do vizinho."""
    from estructo.desenho import comandos_documento as cd
    for com_lance in (True, False):
        doc = _nativo([3.0] * 4)
        if not com_lance:
            del doc.aplicacao["pecas_dos_lances"]
        repetidas = [o for o in doc.objetos if o.ferro is not None and o.ferro.uso == "longitudinal"]
        f = next(o for o in repetidas if sum(x.ferro.marca == o.ferro.marca for x in repetidas) > 1)
        nova = 1 + max(o.ferro.marca for o in doc.objetos if o.ferro is not None)
        cd.HistoricoDocumento(doc).executar(cd.editar_ferro(doc, f.id, bitola=16.0))
        assert f"8 N{nova} ø 16" not in _linhas(doc) or com_lance
        if com_lance:
            assert sum(t.startswith(f"8 N{nova} ø 16") for t in _linhas(doc)) == 2


def test_grampo_de_topo_e_faixa_com_os_da_fundacao():
    """N7 ø 5 (3 peças) vira 6 N7 ø 4.2; renumerar o grampo N4 não soma os 3 da fundação no texto do lance (28)."""
    from estructo.desenho import comandos_documento as cd
    doc, _a = _doc({**DADOS, "tabela": TABELA})
    assert "3 N7 ø 5" in _linhas(doc)
    cd.HistoricoDocumento(doc).executar(cd.editar_ferro(doc, _ferro(doc, 7).id, quantidade=6, bitola=4.2))
    assert "6 N7 ø 4.2" in _linhas(doc) and "3 N7 ø 5" not in _linhas(doc)
    antes = [t for t in _linhas(doc) if "C/12" in t and "ø 5" in t]
    assert antes == ["3 ø 5 C/12 28 ø 5 C/12 25 ø 5 C/12"]
    cd.HistoricoDocumento(doc).executar(cd.editar_ferro(doc, _ferro(doc, 4).id, marca=40))
    assert [t for t in _linhas(doc) if "C/12" in t and "ø 5" in t] == antes


def test_sequencia_com_zero_a_esquerda():
    assert tf.titulo_do_pilar("P01-P03 Lances 1 - 2 (X3)").nomes == ("P01", "P02", "P03")
    assert tf.titulo_do_pilar("P8-P11 Lance 1 (X4)").nomes == ("P8", "P9", "P10", "P11")


def test_tornar_editavel_deixa_fora_o_ferro_do_engenheiro():
    """Depois do «Ferros no editor» (N2 travada), a N9 desenhada à mão não vira «importada do TQS»."""
    _p, e = _com_detalhes(N2_DIVERGE)
    cm.aplicar(e, ed.levar_ao_editor(e).diferenca)
    doc = _doc_s1(e)
    novo = copy.deepcopy(next(o for o in doc.objetos if o.ferro is not None and o.ferro.marca == 1))
    novo.id, novo.ferro.marca, novo.ferro.origem = "n9", 9, ""
    doc.objetos.append(novo)
    cm.aplicar(e, ed.levar_ao_editor(e, [doc.id], todas=True).diferenca)
    doc = _doc_s1(e)
    assert (doc.tqs_editor["posicoes"], doc.tqs_editor["divergentes"]) == ([1, 2], [2])
    assert next(o for o in doc.objetos if o.id == "n9").ferro.origem == ""


def test_escala_escrita_longe_da_dos_niveis_nao_vale():
    """Um «1:10» de outro detalhe na folha daria a escala 5 no lugar de 2: a base do pilar não muda."""
    lances, _arm, avisos = _importa(_la(("Cobertura", 6.0, 9.0)), {**P101, "escala": 5.0})
    assert lances[0].cota_base == 6.0 and not any("nasce" in a for a in avisos)
