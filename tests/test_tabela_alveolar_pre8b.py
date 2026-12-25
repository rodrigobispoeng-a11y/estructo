"""PRE.8b: painéis alveolares pela tabela do fabricante. A tabela é inventada; os valores esperados são contas à mão sobre a laje de
`test_laje_alveolar_pre8`: 6,70 × 4,70 m entre faces, painéis de 1,20 × 0,20 m com capa de 5 cm e 10 cm de apoio.

Vão: 4,70 + 2 × 0,3 × 0,25 = 4,85 m. Sobrecarga: 1,0 permanente + 3,0 variável = 4,0 kN/m². Os dois painéis das pontas da laje têm o
recorte do pilar, 6 cm para dentro do vão livre: sobram 1,14 de 1,20 m no primeiro e 0,64 de 0,70 m no último, e a carga total deles
cresce nessa razão.
"""
import copy

import pytest

from estructo.lajes import paineis_alveolares as lpa
from estructo.modelo import alveolares as al
from estructo.modelo import comandos as cm
from estructo.modelo import pecas_alveolares as pal
from estructo.modelo import tabelas_alveolares as ta
from estructo.modelo.elementos import Abertura, ArmacaoPainel, CargaAplicada, CargaLinearLaje, CargaPontual, TabelaPainel
from tests.test_laje_alveolar_pre8 import FIXA, area_da_secao_na_mao, edificio_com_laje, secao

VAO = 4.85


def tabela(**troca):
    dados = dict(fabricante="Fábrica Teste", painel="T20", altura=0.20, capa=0.05, apoio_minimo=0.08, fonte="inventada", armacoes=[
        ArmacaoPainel("leve", False, [(4.0, 8.0), (5.0, 3.5), (6.0, 1.0)]),
        ArmacaoPainel("leve", True, [(4.0, 14.0), (5.0, 8.0)]),
        ArmacaoPainel("pesada", False, [(4.0, 12.0), (5.0, 9.0), (6.0, 5.0)])])
    return TabelaPainel(**{**dados, **troca})


def com_tabela(armacao="", t=None, capa=0.05, permanente=1.0, variavel=3.0, antes=None):
    projeto, e, pav = edificio_com_laje()
    pav.lajes[0].cargas = [CargaAplicada("Permanente", permanente), CargaAplicada("Variável", variavel)]
    if antes:
        antes(pav)
    cm.Historico(projeto).executar(al.distribuir_nas_lajes(e, [pav.lajes[0].id], secao(), capa, criterios=FIXA, tabela=t or tabela(), armacao=armacao))
    return projeto, e, pav


def no_recorte(sobrecarga, largura, sobra):
    """O peso do painel com a capa também passa pela largura que sobra."""
    proprio = 25.0 * (area_da_secao_na_mao() / 1.20 + 0.05)
    return (proprio + sobrecarga) * largura / sobra - proprio


def verificada(e, pav):
    return lpa.verificar(e, pav.id, pav.lajes[0])


# --- a tabela ------------------------------------------------------------------------------------------------------------
def test_limite_vale_o_vao_tabelado_acima():
    a = tabela().armacoes[0]
    assert [ta.limite(a, v) for v in (3.0, 4.0, 4.01, 5.0, 5.2, 6.0, 6.01)] == [8.0, 8.0, 3.5, 3.5, 1.0, 1.0, None]


def test_exemplo_do_catalogo_da_tatu():
    """Catálogo de lajes alveolares da Tatu, exemplo de escolha: vão de 6,95 m e 5 kN/m² no painel PA20 dão a classe 3. Os três pontos
    em volta do exemplo: a classe 2 leva 5 kN/m² só até 6,59 m; a classe 3 leva 6 kN/m² além de 6,95 m."""
    classe_2 = ArmacaoPainel("classe 2", False, [(6.59, 5.0), (7.02, 4.0)])
    classe_3 = ArmacaoPainel("classe 3", False, [(7.17, 6.0)])
    assert ta.limite(classe_2, 6.95) < 5.0 <= ta.limite(classe_3, 6.95)


def test_csv_ida_e_volta_e_unidades():
    texto = ta.para_texto([tabela()])
    volta, = ta.do_texto(texto)
    assert volta == tabela()
    em_kgf = "\ufeff" + ";".join(ta.COLUNAS) + "\nF;P;15;5;;4 fios;;5,50;1000;kgf/m²;\nF;P;15;5;;4 fios;;4;1500,5;kgf/m²;\n"
    lida, = ta.do_texto(em_kgf)
    assert lida.apoio_minimo == 0.0 and not lida.armacoes[0].preenchido
    assert lida.armacoes[0].pontos == [(4.0, pytest.approx(1500.5 * 9.80665e-3)), (5.5, pytest.approx(9.80665))]


@pytest.mark.parametrize("troca, erro", [
    (("5,5", "cinco"), "não é número"), (("kN/m²", "psi"), "unidade"), (("vão (m)", "vao"), "falta a coluna"), ((";não;", ";talvez;"), "sim ou não"),
    ((";9;", ";30;"), "não pode crescer"), ((";12;", ";1.200;"), "ponto de milhar")])
def test_csv_com_erro_diz_onde(troca, erro):
    bom = ";".join(ta.COLUNAS) + "\nF;P;20;5;8;x;não;4;12;kN/m²;\nF;P;20;5;8;x;não;5,5;9;kN/m²;\n"
    assert ta.do_texto(bom)
    with pytest.raises(ValueError, match=erro):
        ta.do_texto(bom.replace(*troca))


def test_tabelas_da_secao_pela_altura():
    outra, alta = tabela(fabricante="Outra"), tabela(altura=0.25)
    s = secao()
    s.fabricante = "TESTE"
    assert ta.da_secao([outra, alta, tabela()], s) == [tabela(), outra]


# --- o painel ------------------------------------------------------------------------------------------------------------
def test_vao_e_sobrecarga():
    _p, e, pav = com_tabela("pesada")
    v = verificada(e, pav)
    assert len(v.paineis) == 6 and v.ok
    p = v.paineis[2]
    assert (p.vao, p.sobrecarga, p.limite, p.apoio) == (pytest.approx(VAO), pytest.approx(4.0), 9.0, pytest.approx(0.10))
    assert p.aproveitamento == pytest.approx(4 / 9)
    assert v.paineis[0].sobrecarga == pytest.approx(no_recorte(4.0, 1.20, 1.14))
    assert v.pior is v.paineis[5] and v.pior.sobrecarga == pytest.approx(no_recorte(4.0, 0.70, 0.64))


def test_escolha_da_mais_leve():
    """Em 4,85 m: a leve aceita 3,5; a pesada, 9; a leve com alvéolos preenchidos, 8, mas fica por último."""
    assert com_tabela()[2].lajes[0].nervura.armacao == "pesada"
    assert com_tabela(variavel=1.5)[2].lajes[0].nervura.armacao == "leve"
    # nenhuma atende 20: fica a que chega mais perto
    assert com_tabela(variavel=19.0)[2].lajes[0].nervura.armacao == "pesada"


def test_capa_a_mais_entra_na_sobrecarga():
    """8 cm na laje e 5 na tabela: 3 cm × 25 = 0,75 kN/m²."""
    _p, e, pav = com_tabela("pesada", capa=0.08)
    assert verificada(e, pav).paineis[2].sobrecarga == pytest.approx(4.75)


def test_parede_atravessada_no_meio():
    """2 kN/m no meio do vão: P = 2 × 1,20 em cada painel; a uniforme de mesmo momento é 2P/l por metro de largura. Com todos carregados,
    ninguém fica com menos que o dele (D-3085); os do meio recebem um pouco mais, pela soma das figuras da norma."""
    def parede(pav):
        pav.lajes[0].cargas_lineares = [CargaLinearLaje([(0.15, 2.5), (6.85, 2.5)], valor=2.0)]
    _p, e, pav = com_tabela("pesada", antes=parede)
    propria = 2 * 2.4 / VAO / 1.20
    v = verificada(e, pav).paineis
    assert v[0].sobrecarga == pytest.approx(no_recorte(4.0 + propria, 1.20, 1.14), rel=1e-4)
    assert v[4].concentradas == pytest.approx(propria, rel=0.01) and all(propria < p.concentradas < 1.15 * propria for p in v[1:4])


def test_parede_ao_longo_da_junta():
    """Junta em x = 4,45: 2 kN/m em 4,70 m de painel livre, centrados no vão de 4,85 m. R = 4,7; M = 4,7 × 2,425 − 2 × 2,35²/2;
    a cortante manda: 2R/l = 1,938 contra 8M/l² = 1,998: vale a flexão. Metade para o segundo painel e metade para o terceiro, cada uma
    repartida pela Figura 25 da NBR 14861 no vão de 4,85 m (0,425 entre 4 e 6 m), a 2,40 m da lateral: 0,8 do centro e 0,2 da lateral."""
    def parede(pav):
        pav.lajes[0].cargas_lineares = [CargaLinearLaje([(4.45, 0.15), (4.45, 4.85)], valor=2.0)]
    _p, e, pav = com_tabela("pesada", antes=parede)
    v = verificada(e, pav).paineis
    momento = 4.7 * VAO / 2 - 2 * 2.35 ** 2 / 2
    inteira = 8 * momento / VAO ** 2 / 1.20
    centro, lateral = (26.965, 21.4, 14.1675), (46.225, 25.0, 13.635, 8.2275, 6.2875)
    carregado = 0.8 * centro[0] + 0.2 * lateral[0]
    um, dois = 0.8 * centro[1] + 0.2 * lateral[1], 0.8 * centro[2] + 0.2 * lateral[2]                      # do lado de dentro
    tres, quatro = 0.2 * lateral[3], 0.2 * lateral[4]
    do_2 = [0.8 * centro[1], carregado, um, dois, tres, quatro * 0.7 / 1.2]
    do_3 = [0.8 * centro[2], 0.8 * centro[1], carregado, um, dois, tres * 0.7 / 1.2]
    esperado = [inteira * (a / sum(do_2) + b / sum(do_3)) / 2 for a, b in zip(do_2, do_3)]
    assert [p.concentradas for p in v[:5]] == [pytest.approx(x, rel=1e-3) for x in esperado[:5]]
    assert v[5].concentradas == pytest.approx(esperado[5] * 1.2 / 0.7, rel=1e-3)


def test_carga_equivalente():
    # P no meio: M = Pl/4 → 2P/l; P a 0,5 m do apoio num vão de 5: V = 0,9P manda: 2 × 0,9P/5 = 0,36P contra 8 × 0,45P/25 = 0,144P
    assert lpa.carga_equivalente([(2.5, 10.0)], 5.0) == pytest.approx(4.0)
    assert lpa.carga_equivalente([(0.5, 10.0)], 5.0) == pytest.approx(3.6)
    assert lpa.carga_equivalente([], 5.0) == 0.0


def test_recorte_aumenta_a_carga():
    """Recorte no meio do vão de um painel: a carga total cresce pela largura inteira sobre a que sobra."""
    def furo(pav):
        pav.aberturas = [Abertura("A1", laje_id=pav.lajes[0].id, contorno=[(4.0, 2.2), (4.3, 2.2), (4.3, 2.8), (4.0, 2.8)])]
    _p, e, pav = com_tabela("pesada", antes=furo)
    q = pav.lajes[0].nervura.paineis[2]
    v = verificada(e, pav).paineis
    xs = sorted({round(x, 4) for anel in (q.contorno, *q.furos) for x, y in anel if 2.0 < y < 3.0})
    furo_na_mao = xs[-1] - xs[0]
    assert furo_na_mao == pytest.approx(0.30, abs=0.03)
    assert v[2].sobrecarga == pytest.approx(no_recorte(4.0, 1.20, 1.20 - furo_na_mao), rel=1e-3)
    assert v[3].sobrecarga == pytest.approx(4.0)


def test_faixa_concretada_no_local_descarrega_no_painel():
    """Painel de 1,30: cinco dão 6,50 e a sobra de 20 cm é concretada. O último leva a faixa, 0,20 × 4,70 m menos o
    canto do pilar de 6 × 6 cm: 0,9364 × (25 × 0,25 + 4,0) = w × 4,70, nos 4,70 m livres de um vão de 4,85: M = w (2,35 × 2,425 − 2,35²/2)."""
    projeto, e, pav = edificio_com_laje()
    pav.lajes[0].cargas = [CargaAplicada("Permanente", 4.0)]
    cm.Historico(projeto).executar(al.distribuir_nas_lajes(e, [pav.lajes[0].id], secao(1.30), 0.05, tabela=tabela(), armacao="pesada"))
    n = pav.lajes[0].nervura
    assert len(n.paineis) == 5 and len(n.faixas_moldadas) == 1
    p = [x.sobrecarga for x in verificada(e, pav).paineis]
    assert p[1:4] == [pytest.approx(4.0)] * 3
    w = 0.9364 * (25 * 0.25 + 4.0) / 4.70
    assert p[4] == pytest.approx(4.0 + 8 * w * (2.35 * 2.425 - 2.35 ** 2 / 2) / VAO ** 2 / 1.30, rel=1e-4)
    proprio = 25.0 * ((area_da_secao_na_mao() + 0.10 * 0.20) / 1.30 + 0.05)           # o primeiro só tem o recorte do pilar
    assert p[0] == pytest.approx((proprio + 4.0) * 1.30 / 1.24 - proprio)


def test_o_que_a_tabela_nao_cobre():
    def momento(pav):
        pav.cargas_pontuais = [CargaPontual("C1", pontos=[(3.8, 2.5)], permanente=[0.0, 0.0, 1.0, 2.0, 0.0])]
    _p, e, pav = com_tabela("pesada", antes=momento)
    v = verificada(e, pav)
    assert not v.ok and ["momento concentrado" in p.motivo for p in v.paineis] == [False, False, True, False, False, False]
    assert v.pior is v.paineis[2]
    _p, e, pav = com_tabela("pesada")
    pav.vigas = [x for x in pav.vigas if x.nome != "V1"]
    assert {p.motivo for p in verificada(e, pav).paineis} == {"ponta sem viga"}


def test_pe_de_rampa_no_painel(monkeypatch):
    from types import SimpleNamespace

    from estructo.analitico import rampas
    _p, e, pav = com_tabela("pesada")
    pe = SimpleNamespace(nome="LR1", pontos=[(3.3, 2.5), (4.3, 2.5)], fator=0.5, patamares=())
    monkeypatch.setattr(rampas, "pes_do_edificio", lambda _e: [pe])
    monkeypatch.setattr(rampas, "grelha_da_ponta", lambda _e, _p: (pav.id, 1, 0))
    assert [bool(p.motivo) for p in verificada(e, pav).paineis] == [False, False, True, False, False, False]


def test_viga_rebaixada_nao_e_apoio():
    """O fundo do painel está 25 cm abaixo do piso: a viga 20 cm abaixo ainda apoia, a 1 m abaixo não."""
    for dfs, motivos in ((0.20, {""}), (1.0, {"ponta sem viga"})):
        _p, e, pav = com_tabela("pesada")
        next(x for x in pav.vigas if x.nome == "V2").dfs = dfs
        assert {p.motivo for p in verificada(e, pav).paineis} == motivos


def test_vizinho_do_painel_partido():
    """A abertura parte o terceiro painel: as metades ficam sem apoio numa ponta e o suporte delas vai para os dois vizinhos."""
    def corte(pav):
        pav.aberturas = [Abertura("A1", laje_id=pav.lajes[0].id, contorno=[(3.25, 2.0), (4.45, 2.0), (4.45, 3.0), (3.25, 3.0)])]
    _p, e, pav = com_tabela("pesada", antes=corte)
    motivos = [p.motivo for p in verificada(e, pav).paineis]
    assert len(motivos) == 7 and motivos.count("ponta sem viga") == 2 and sum(m.startswith("ao lado") for m in motivos) == 2


def test_repeticoes_do_pavimento():
    from estructo.modelo import pavimento_tipo as pt
    from estructo_ui.janelas import elementos as jel
    projeto, e, pav = com_tabela("leve", permanente=0.5, variavel=1.0)
    pav.repeticoes = 2
    h, laje = cm.Historico(projeto), pav.lajes[0]
    propria = copy.deepcopy(laje.nervura)
    propria.capa = 0.08
    h.executar(pt.alterar_ocorrencia(e, laje.id, pav.id, 2, nervura=propria, espessura=0.28,
                                     cargas=[CargaAplicada("Permanente", 20.0)]))
    a = jel.AtributosLaje(pav.lajes[0], pav, e)
    assert a.get("nervura_verificacao").startswith("NÃO ATENDE")                                # a segunda, com 20 kN/m²
    a.pavimento_ocorrencia, a.ocorrencia = pav.id, 1
    assert a.get("nervura_verificacao").startswith("Atende")
    h.executar(al.alterar(e, laje.id, armacao="pesada"))
    lida = pt.ler(pav.lajes[0], pav.id, 2).nervura
    assert (lida.armacao, lida.capa) == ("pesada", 0.08)


def test_limite_zero_sem_carga():
    from estructo.aplicacoes import detalhar
    from estructo.lajes import memoria
    from estructo.lajes import processamento as lpr
    projeto, e, pav = com_tabela("z", tabela(armacoes=[ArmacaoPainel("z", False, [(4.0, 5.0), (5.0, 0.0)])]), permanente=0.0, variavel=0.0)
    pav.lajes[0].cargas = []
    # o recorte do pilar tira os painéis das pontas; os do meio têm 0 de 0
    assert verificada(e, pav).paineis[2].aproveitamento == 0.0
    res, = lpr.processar_pavimento(projeto, e, pav.id).lajes.values()
    assert memoria.memoria_laje(res) and detalhar._pecas(projeto, e)[0]


@pytest.mark.parametrize("dados", [b"a\rb\rc", "fabricante\n".encode("utf-16"), b'"' + b"a" * 140000, b"\x81\x00\xff", b""])
def test_arquivo_estragado_vira_mensagem(tmp_path, dados):
    (tmp_path / "x.csv").write_bytes(dados)
    with pytest.raises(ValueError):
        ta.do_arquivo(tmp_path / "x.csv")


def test_tabela_estragada_no_projeto():
    for a in (ArmacaoPainel(None, False, [(4.0, 1.0)]), ArmacaoPainel("x", False, [4.0, 5.0]), ArmacaoPainel("x", False, 3)):
        assert ta.problemas_da_tabela(tabela(armacoes=[a]))


def test_recusas_do_comando():
    for t, capa, armacao, texto in ((tabela(altura=0.25), 0.05, "", "painel de 25 cm"), (tabela(capa=0.06), 0.05, "", "pede capa de 6 cm"),
                                    (tabela(), 0.05, "outra", "armação"), (tabela(armacoes=[]), 0.05, "", "sem armação")):
        with pytest.raises(cm.ComandoRecusado, match=texto):
            com_tabela(armacao, t, capa)


# --- resultados ----------------------------------------------------------------------------------------------------------
def test_grava_e_le(tmp_path):
    from estructo.modelo import arquivo
    projeto, _e, pav = com_tabela()
    arquivo.salvar(projeto, tmp_path / "x.estructo")
    n = arquivo.abrir(tmp_path / "x.estructo").edificios[0].pavimentos[1].lajes[0].nervura
    assert n == pav.lajes[0].nervura and n.tabela == tabela() and n.armacao == "pesada"


def test_mudar_a_laje_mantem_a_tabela():
    projeto, e, pav = com_tabela("leve")
    h = cm.Historico(projeto)
    h.executar(al.alterar(e, pav.lajes[0].id, capa=0.06))
    assert (pav.lajes[0].nervura.tabela, pav.lajes[0].nervura.armacao) == (tabela(), "leve")
    h.executar(al.alterar(e, pav.lajes[0].id, armacao=""))
    assert pav.lajes[0].nervura.armacao == "pesada"


def test_processamento():
    from estructo.lajes import processamento as lpr
    projeto, e, pav = com_tabela()
    res, = lpr.processar_pavimento(projeto, e, pav.id).lajes.values()
    assert res.erro is None and res.alveolar.ok
    projeto, e, pav = com_tabela("leve")
    res, = lpr.processar_pavimento(projeto, e, pav.id).lajes.values()
    assert "não atende" in res.erro and "485 > 357 kgf/m² no vão de 4,85 m" in res.erro          # o de 0,70 m: 4,759 e 3,5 kN/m²


def test_avisos():
    projeto, e, _pav = com_tabela()
    assert not {"PRE-35", "PRE-37", "PRE-38", "PRE-39"} & set(dict(pal.avisos(e, projeto.criterios)))
    projeto, e, _pav = com_tabela("leve")
    assert "408 > 357" in dict(pal.avisos(e, projeto.criterios))["PRE-38"]
    curta = tabela(apoio_minimo=0.12, armacoes=[ArmacaoPainel("única", False, [(4.0, 30.0)])])
    projeto, e, pav = com_tabela("", curta)
    codigos = dict(pal.avisos(e, projeto.criterios))
    assert "a tabela vai até 4,00 m" in codigos["PRE-38"] and "pede 12" in codigos["PRE-39"]
    from estructo.aplicacoes import painel_alveolar_desenho as pad
    assert any("menor que o mínimo de 12" in x for x in pad._da_tabela(pal.posicoes(e)[0]))
    pav.vigas = [x for x in pav.vigas if x.nome != "V1"]
    assert "ponta sem viga" in dict(pal.avisos(e, projeto.criterios))["PRE-37"]


def test_armacao_separa_as_posicoes():
    _p, e, pav = com_tabela("leve")
    outra = copy.deepcopy(pav.lajes[0])
    outra.id, outra.nome, outra.nervura.armacao = "outra", "L2", "pesada"
    antes = len(pal.posicoes(e))
    pav.lajes.append(outra)
    assert len(pal.posicoes(e)) == 2 * antes


def test_prancha_e_relatorio():
    from estructo.aplicacoes import detalhar
    projeto, e, _pav = com_tabela()
    docs = [d for d in detalhar._pecas(projeto, e)[0] if d.aplicacao["tipo"] == "painel_alveolar"]
    textos = " ".join(o.anotacao.texto for o in docs[1].objetos if o.anotacao is not None)
    assert "Armação: pesada, tabela T20 Fábrica Teste." in textos and "408 de 918 kgf/m²" in textos and "NÃO" not in textos


def test_janela(qtbot, tmp_path):
    from estructo_ui.janelas.paineis_alveolares import JanelaPaineis
    s = secao()
    s.fabricante = "Fábrica Teste"
    j = JanelaPaineis([s, secao(altura=0.25)], [], [], 0.05, al.CriteriosPaineis())
    qtbot.addWidget(j)
    j.tabela.selectRow(0)
    assert j.escolha()[4:] == (None, "") and j.tabela_do_fabricante.count() == 1
    caminho = tmp_path / "t.csv"
    caminho.write_text("nada", encoding="utf-8")
    assert not j.importar_tabelas(str(caminho)) and "falta a coluna" in j.aviso.text()
    caminho.write_text(ta.para_texto([tabela()]), encoding="utf-8")
    assert j.importar_tabelas(str(caminho))
    assert j.escolha()[4:] == (tabela(), "") and j.armacao.count() == 4                # a do mesmo fabricante entra sozinha
    j.quadro_tabela.grab()
    j.armacao.setCurrentIndex(3)
    escolhida = j.escolha()
    assert escolhida[5] == "pesada"
    j.capa.definir_valor(0.04)
    j._sair()
    assert "pede capa de 5 cm" in j.aviso.text() and not j.result()
    j.tabela.selectRow(1)
    assert j.escolha()[4:] == (None, "")
    de_novo = JanelaPaineis([s], [], [], 0.05, al.CriteriosPaineis(), escolhida, tabelas=[tabela()])
    qtbot.addWidget(de_novo)
    assert de_novo.escolha()[4:] == (tabela(), "pesada")


def test_propriedades(qtbot):
    from estructo_ui.janelas import elementos as jel
    from tests.test_peca_pre_moldada_tela_pre4 import _janela_com
    projeto, e, pav = com_tabela("leve")
    laje = pav.lajes[0]
    a = jel.AtributosLaje(laje, pav, e)
    assert a.get("nervura_tabela") == "T20 Fábrica Teste" and a.get("nervura_armacao") == "leve"
    assert a.get("nervura_verificacao").startswith("NÃO ATENDE: 485 > 357")
    j = _janela_com(qtbot, projeto)
    j.selecionar_na_arvore(j.nos["Edifícios"].child(0).data())
    j.abrir_editor(j.vista_principal.alvo)
    j.barra_topo.pavimento.setCurrentIndex(j.barra_topo.pavimento.findData(pav.id))
    j._selecionar_do_3d([laje.id])
    j._aplicar_propriedades({"nervura_armacao": jel.ARMACAO_AUTOMATICA})
    assert pav.lajes[0].nervura.armacao == "pesada"
    assert jel.AtributosLaje(pav.lajes[0], pav, e).get("nervura_verificacao") == "Atende, 53 % da tabela"
