"""RS.3 e RS.4: a calculadora de reservatórios, o lançamento no modelador e a volta (pedidos do Eng. Rodrigo, 23/12/2026)."""
import math
from types import SimpleNamespace

import pytest

from estructo.modelo import Edificio, Pavimento
from estructo.modelo import comandos as cm
from estructo.modelo import comandos_reservatorio as cr
from estructo.modelo import modelos_reservatorio as mr
from tests.test_lancamento import (
    janela_planta,  # noqa: F401  (fixture: Tipo do exemplo)
)


def _edificio(cota=0.0):
    pav = Pavimento(nome="Térreo", cota=cota)
    return Edificio(pavimentos=[pav]), pav


# --- domínio -------------------------------------------------------------------------------------------------------------
@pytest.mark.parametrize("nome", list(mr.MODELOS))
def test_modelo_lancado_volta_igual_e_reaplicar_nao_muda_nada(nome):
    e, pav = _edificio(3.0)
    d = mr.modelo(nome)
    cm.aplicar(e, cr.lancar(e, pav.id, d, (2.0, 5.0)))
    volta = mr.dados_do_modelo(e, pav, pav.piscinas[0])
    if d.situacao != "Semienterrado":
        volta.enterrado = d.enterrado                    # só o semienterrado usa o campo
    assert volta == d
    assert cr.atualizar(e, pav.piscinas[0].id, volta).vazia


def test_segundo_reservatorio_continua_a_numeracao_e_desfazer_tira_tudo():
    e, pav = _edificio()
    a, b = (cr.lancar(e, pav.id, mr.modelo("Enterrado, 1 célula"), (0, 0)), None)
    cm.aplicar(e, a)
    b = cr.lancar(e, pav.id, mr.modelo("Enterrado, 1 célula"), (10, 0), {"PAR.2|a|externa": [10.0, 0.1], "LR1|a|inferior": [8.0, 0.1]})
    cm.aplicar(e, b)
    assert [p.nome for p in pav.paredes] == [f"PAR.{k}" for k in range(1, 9)]
    assert [p.nome for p in pav.piscinas] == ["RES1", "RES2"] and [x.nome for x in pav.lajes] == ["LR1", "LR2"]
    assert pav.piscinas[1].barras_adotadas == {"PAR.6|a|externa": [10.0, 0.1], "LR2|a|inferior": [8.0, 0.1]}
    cm.reverter(e, b)
    assert len(pav.paredes) == 4 and len(pav.piscinas) == len(pav.lajes) == 1


def test_medidas_novas_no_mesmo_lugar_com_os_mesmos_ids():
    """Células 3,00 → 4,00 m: comprimento externo 0,20 + 4,00 + 0,20 = 4,40; eixo da parede da direita em 2,0 + 4,30."""
    e, pav = _edificio()
    cm.aplicar(e, cr.lancar(e, pav.id, mr.modelo("Enterrado, 1 célula"), (2.0, 5.0)))
    pis = pav.piscinas[0]
    pis.escadas, ids = [], [p.id for p in pav.paredes]
    d = mr.dados_do_modelo(e, pav, pis)
    d.vaos_x = [4.0]
    dif = cr.atualizar(e, pis.id, d)
    assert not dif.criados and not dif.apagados
    cm.aplicar(e, dif)
    assert [p.id for p in pav.paredes] == ids and pav.piscinas[0].paredes == ids
    assert max(x for p in pav.paredes for x, _y in p.pontos) == pytest.approx(2.0 + 0.2 + 4.0 + 0.1)
    assert max(x for x, _y in pav.lajes[0].contorno) == pytest.approx(6.4)
    # outra célula: paredes novas, a laje e a piscina são as mesmas; o desfazer volta
    laje, d2 = pav.lajes[0].id, mr.dados_do_modelo(e, pav, pis)
    d2.vaos_x = [4.0, 3.0]
    dif = cr.atualizar(e, pis.id, d2)
    cm.aplicar(e, dif)
    assert len(pav.paredes) == 5 and pav.lajes[0].id == laje and len(pav.piscinas) == 1
    assert mr.dados_do_modelo(e, pav, pav.piscinas[0]).vaos_x == [4.0, 3.0]
    cm.reverter(e, dif)
    assert [p.id for p in pav.paredes] == ids


def test_o_que_o_edificio_da_continua_herdado():
    e, pav = _edificio()
    cm.aplicar(e, cr.lancar(e, pav.id, mr.modelo("Enterrado, 1 célula"), (0, 0)))
    pis = pav.piscinas[0]
    pis.gama = pis.phi = pis.fck = pis.kv = None
    # o topo 0,50 m abaixo da planta, com o terreno na planta (solo sobre a tampa)
    for p in pav.paredes:
        p.dfs = 0.50
    pav.lajes[0].rebaixo += 0.50
    d = mr.dados_do_modelo(e, pav, pis)
    d.altura += 0.30
    cm.aplicar(e, cr.atualizar(e, pis.id, d))
    assert pis.gama is None and pis.phi is None and pis.fck is None and pis.kv is None
    assert [p.dfs for p in pav.paredes] == pytest.approx([0.50] * 4)
    assert pav.lajes[0].rebaixo == pytest.approx(0.50 + 2.65 + 0.30 - 0.20)


def test_previa_nao_toca_no_edificio():
    e, pav = _edificio()
    cm.aplicar(e, cr.lancar(e, pav.id, mr.modelo("Enterrado, 1 célula"), (0, 0)))
    pis = pav.piscinas[0]
    d = mr.dados_do_modelo(e, pav, pis)
    d.parede = 0.25
    e2, pav2, pis2 = cr.previa(e, cr.atualizar(e, pis.id, d))
    assert {p.espessura for p in pav2.paredes} == {0.25} and {p.espessura for p in pav.paredes} == {0.20}
    assert pis2.id == pis.id and e2.pavimentos[0] is pav2


def test_reacoes_do_suspenso_levam_as_sobrecargas():
    """Suspenso de 1 célula 3 × 3 m, sem vigas: externo 3,40 × 3,40. PP: fundo 25·0,20·3,40² = 57,80; tampa
    25·0,12·3,40² = 34,68; paredes, da superfície média do fundo (0,10) ao topo (2,20), 25·0,20·2,10·4·3,20 = 134,40;
    soma 226,88. Variável: água 10·9·(2,20 − 0,05 − 0,12 − 0,20 − 0,15 = 1,68) = 151,20; SC 5·3,40² + 10·9 = 147,80;
    soma 299,00."""
    from estructo.piscinas import cargas_edificio as ce
    e, pav = _edificio(6.0)
    cm.aplicar(e, cr.lancar(e, pav.id, mr.modelo("Suspenso, 1 célula"), (0, 0)))
    cargas = ce.parcelas(None, e, pav)
    assert sum(c.permanente[2] for c in cargas) == pytest.approx(226.88, rel=1e-3)
    assert sum(c.variavel[2] for c in cargas) == pytest.approx(299.00, rel=1e-3)


def test_barra_mudada_no_editor_vira_barra_adotada():
    import copy
    from estructo.aplicacoes import reservatorio_desenho as rd
    from estructo.piscinas import processamento as pp
    e, pav = _edificio()
    cm.aplicar(e, cr.lancar(e, pav.id, mr.modelo("Enterrado, 1 célula"), (0, 0)))
    docs = {d.nome: d for d in rd.documentos(pp.calcular(None, e, pav, pav.piscinas[0]))}
    folha = docs["RES1 PAR.1"]
    assert rd.barras_do_editor(folha, folha.objetos) == {}
    objetos = copy.deepcopy(folha.objetos)
    alvo = next(o.ferro for o in objetos if o.ferro is not None and folha.aplicacao["barras"].get(str(o.ferro.marca))
                == ["PAR.1|a|externa"])
    alvo.bitola, alvo.espacamento_chamada = 10.0, 0.125
    assert rd.barras_do_editor(folha, objetos) == {"PAR.1|a|externa": [10.0, 0.125]}
    planta = docs["RES1 LR1 - Armadura positiva"]
    objetos = copy.deepcopy(planta.objetos)
    alvo = next(o.ferro for o in objetos if o.ferro is not None and o.ferro.faixa
                and abs(o.ferro.pontos[0][0] - o.ferro.pontos[-1][0]) > 1)
    alvo.bitola = 8.0
    (chave, barra), = rd.barras_do_editor(planta, objetos).items()
    assert chave == "LR1|a|inferior" and barra[0] == 8.0
    # e a barra adotada é a que o cálculo usa e detalha
    pav.piscinas[0].barras_adotadas = {"PAR.1|a|externa": [10.0, 0.125]}
    c = pp.calcular(None, e, pav, pav.piscinas[0])
    face = next(a for a in c.dimensionamento.armaduras if (a.superficie, a.direcao, a.rotulo) == ("PAR.1", "a", "externa"))
    assert face.adotada and face.barra.area == pytest.approx(math.pi * 0.25 / 0.125)


# --- calculadora -----------------------------------------------------------------------------------------------------------
@pytest.fixture
def calculadora(qtbot):
    from estructo_ui.janelas.calculadora_reservatorio import CalculadoraReservatorio
    c = CalculadoraReservatorio(calcular_ao_abrir=False)
    qtbot.addWidget(c)
    return c


def test_modelos_prontos_nos_campos(calculadora):
    c = calculadora
    for nome in mr.MODELOS:
        c.escolher_modelo(nome)
        assert c.modelo_pronto.currentText() == nome
        assert vars(c.dados()) == vars(mr.modelo(nome))
        assert "Volume útil" in c.croqui.rodape()[0][0]
    c.vaos_x.numero.setValue(3)
    c.altura.setValue(3.1)
    assert c.modelo_pronto.currentText() == "Personalizado"
    assert len(c.dados().vaos_x) == 3 and c.croqui.d.altura == pytest.approx(3.1)


def test_entrada_invalida_avisa_na_hora(calculadora):
    c = calculadora
    c.altura.setValue(0.60)
    c.folga.setValue(0.30)
    assert "lâmina" in c.erro.text() and not c.erro.isHidden()
    assert not c.calcular() and c.resultado is None
    c.altura.setValue(2.60)
    assert c.erro.isHidden()


def test_calcular_adotar_barra_e_exportar(calculadora, tmp_path):
    c = calculadora
    assert c.calcular() and c.resultado.atende
    docs = c.documentos_do_detalhe()
    assert [d.nome for d in docs][:3] == ["RES1 - Fôrma", "RES1 PAR.1", "RES1 PAR.2"]
    # a barra trocada na aba «Barras» deixa o resultado velho; o Calcular confere
    k = next(i for i in range(c.tabela.rowCount()) if [c.tabela.item(i, j).text() for j in range(3)]
             == ["PAR.1", "vertical", "externa"])
    fi, esp = c.tabela.cellWidget(k, 4), c.tabela.cellWidget(k, 5)
    fi.setCurrentIndex(fi.findData(6.3))
    esp.setValue(25.0)
    assert c.barras == {"PAR.1|b|externa": [6.3, 0.25]} and c.estado.estado == "desatualizado"
    assert c.calcular() and not c.resultado.atende
    assert c.tabela.item(k, 7).text() == "Não atende (adotada)"
    fi = c.tabela.cellWidget(k, 4)
    fi.setCurrentIndex(0)
    assert c.barras == {} and c.calcular() and c.resultado.atende
    arqs = c.exportador.exportar_dxf(str(tmp_path / "res.dxf"))
    assert len(arqs) == len(docs)
    assert c.exportador.exportar_pdf(str(tmp_path / "res.pdf"))


def test_suspenso_mostra_as_reacoes(calculadora):
    c = calculadora
    c.escolher_modelo("Suspenso, 1 célula")
    assert c.calcular()
    abas = c.calculo.abas
    visiveis = [abas.tabText(k) for k in range(abas.count()) if abas.isTabVisible(k)]
    assert visiveis == ["Barras", "Reações", "Esforços", "Memória"] and c.calculo.reacoes.rowCount() == 4


# --- modelador -------------------------------------------------------------------------------------------------------------
def test_lancar_no_modelador_aplicar_e_desfazer(janela_planta):  # noqa: F811
    janela, planta, ed, tipo = janela_planta
    n_lajes = len(tipo.lajes)
    assert janela.registro.implementado("calculadora.reservatorio") and janela.registro.implementado("piscinas.reservatorio")
    from estructo_ui.janelas.calculadora_reservatorio import CalculadoraReservatorio
    c = CalculadoraReservatorio(janela.projeto.criterios, calcular_ao_abrir=False,
                                lancar=janela.lancar_reservatorio_da_calculadora)
    janela._calculadora_reservatorio = c
    c.show()
    c.escolher_modelo("Enterrado, 2 células")
    assert c.gravar_no_modelo() and planta.comando == "reservatorio_concreto"
    planta.ponto_escolhido((40.0, 40.0))
    (pis,) = tipo.piscinas
    assert pis.uso == "Reservatório" and len(tipo.paredes) == 5 and len(tipo.lajes) == n_lajes + 1
    assert planta.comando != "reservatorio_concreto"
    assert sum(f.tipo == "Parede" for f in planta.figuras) == 5
    # a mesma janela ficou vinculada: muda a parede e aplica
    assert c.vinculo is not None and c.modelo_bt.text() == "Aplicar no modelo"
    c.parede.setValue(0.25)
    c.barras["PAR.1|a|externa"] = [10.0, 0.10]
    assert c.gravar_no_modelo()
    assert {p.espessura for p in tipo.paredes} == {0.25} and pis.barras_adotadas == {"PAR.1|a|externa": [10.0, 0.10]}
    janela.pilha_desfazer.undo()
    assert {p.espessura for p in tipo.paredes} == {0.20} and pis.barras_adotadas == {}
    c.close()
    # «Calcular piscina» do reservatório selecionado reabre a calculadora com ele
    janela._selecionar_do_3d(frozenset({tipo.paredes[0].id}))
    outra = janela.calcular_piscina()
    assert isinstance(outra, CalculadoraReservatorio) and outra.vinculo[3] is pis
    outra.close()
    janela.pilha_desfazer.undo()
    assert not tipo.piscinas and not tipo.paredes and len(tipo.lajes) == n_lajes


def test_editor_grava_a_barra_no_reservatorio(janela_planta):  # noqa: F811
    import copy
    from estructo.aplicacoes import reservatorio_desenho as rd
    from estructo.piscinas import processamento as pp
    janela, _planta, ed, tipo = janela_planta
    assert janela._executar_dominio(cr.lancar(ed, tipo.id, mr.modelo("Enterrado, 1 célula"), (40.0, 40.0)))
    pis = tipo.piscinas[0]
    folha = rd.documentos(pp.calcular(janela.projeto, ed, tipo, pis))[1]
    folha.pavimento_id = tipo.id
    objetos = copy.deepcopy(folha.objetos)
    next(o.ferro for o in objetos if o.ferro is not None and o.ferro.marca == 2).bitola = 10.0
    assert janela._barras_do_editor_no_reservatorio(ed, folha, objetos)
    assert list(pis.barras_adotadas.values()) == [[10.0, 0.1]]
    janela.pilha_desfazer.undo()
    assert pis.barras_adotadas == {}
    assert not janela._barras_do_editor_no_reservatorio(ed, SimpleNamespace(aplicacao=None, objetos=[]), objetos)


def test_comando_recusado_nao_deixa_parede_nem_piscina_no_modelo():
    """O rollback cobria só parte das listas da planta: a laje voltava e as paredes e a piscina ficavam."""
    from estructo.modelo import Projeto
    e, pav = _edificio()
    h = cm.Historico(Projeto(edificios=[e]))
    dif = cr.lancar(e, pav.id, mr.modelo("Enterrado, 1 célula"), (0, 0))
    dif.criados[-1].objeto.folga_agua = -1.0             # inválida: a validação recusa
    with pytest.raises(cm.ComandoRecusado):
        h.executar(dif)
    assert not pav.paredes and not pav.piscinas and not pav.lajes


# --- modelo: fora da grelha, tampa no 3D, painel ---------------------------------------------------------------------------
@pytest.mark.parametrize("modelo", ["Enterrado, 1 célula", "Suspenso, 1 célula"])
def test_fundo_fora_da_grelha_e_do_somatorio(modelo):
    """O fundo no solo descarrega no terreno: a grelha e a carga do pavimento ficam iguais às de antes. O suspenso
    chega ao edifício pelas reações das cascas, não pela laje de fundo."""
    from estructo.analitico import grelha
    from estructo.cargas import somatorios as som
    from tests.test_cargas_k4a import _caso
    proj, ed, tipo, _laje = _caso()
    antes = grelha.gerar(proj, ed, tipo.id, 1)
    cm.aplicar(ed, cr.lancar(ed, tipo.id, mr.modelo(modelo), (20.0, 0.0)))
    fundo = tipo.piscinas[0].lajes[0]
    depois = grelha.gerar(proj, ed, tipo.id, 1)
    assert len(depois.barras) == len(antes.barras)
    codigos = {d.codigo for d in depois.diagnosticos}
    assert ("K3-PISCINA-ELEVADA" if modelo.startswith("Suspenso") else "K3-PISCINA-NO-SOLO") in codigos
    assert "K6-DESCONEXO" not in codigos - {d.codigo for d in antes.diagnosticos}
    assert not any(p.elemento_id == fundo for p in som.somar(proj, ed, tipo.id).parcelas)


def test_tampa_no_3d_segue_as_paredes():
    """Volume à mão, 2 células de 3,00 × 3,60 m por dentro, tampa de 15 cm, uma inspeção de 60 × 60 cm em cada:
    2 × (3,00 × 3,60 − 0,36) × 0,15 = 3,132 m³ (o encontro com as paredes é delas)."""
    from estructo.cena3d import Cena3D
    from estructo.geometria import solidos as sl
    e, pav = _edificio()
    d = mr.modelo("Enterrado, 2 células")
    d.vaos_x, d.vaos_y = [3.0, 3.0], [3.6]
    cm.aplicar(e, cr.lancar(e, pav.id, d, (0.0, 0.0)))
    pis = pav.piscinas[0]
    tampa = sl.solidos_do_edificio(e)[pis.id]
    assert len(tampa) == 2 and all(len(p.furos) == 1 for p in tampa)
    assert sum(p.volume for p in tampa) == pytest.approx(3.132, abs=1e-6)
    cena = Cena3D()
    cena.carregar(e)
    h = cm.alterar(e, pav.paredes[0].id, espessura=0.30)
    cm.aplicar(e, h)
    assert pis.id in cena.aplicar(h)                       # mudar a parede refaz a tampa
    cm.aplicar(e, cm.alterar(e, pis.id, tampa_espessura=0.0))
    assert sl.solidos_do_elemento(e, pis.id) == []


def test_painel_do_reservatorio(janela_planta):  # noqa: F811
    janela, _planta, ed, tipo = janela_planta
    assert janela._executar_dominio(cr.lancar(ed, tipo.id, mr.modelo("Semienterrado, 1 célula"), (40.0, 40.0)))
    pis = tipo.piscinas[0]
    from estructo_ui.janelas import elementos as jel
    a = jel.AtributosPiscina(pis, tipo, ed)
    assert a.get("situacao") == "Semienterrado"
    assert jel.descricao_da_piscina([pis]) is jel.DESCRICAO_RESERVATORIO
    janela._selecionar_do_3d(frozenset({pis.id}))
    assert janela.inspector.descricao is jel.DESCRICAO_RESERVATORIO


def test_processamento_detalha_e_preserva_a_edicao():
    """O detalhe sai no processamento, o editado à mão fica como o engenheiro deixou e ganha a marca de desatualizado
    quando o reservatório muda; o que não foi editado é refeito."""
    from estructo.aplicacoes import detalhar as dtl
    from estructo.modelo import Projeto
    from estructo.desenho import verificacao as vf
    e, pav = _edificio()
    proj = Projeto(edificios=[e])
    cm.aplicar(e, cr.lancar(e, pav.id, mr.modelo("Enterrado, 1 célula"), (0.0, 0.0)))
    r = dtl.detalhar(proj, e, ("piscinas",))
    cm.aplicar(e, r.diferenca)
    docs = [d for d in e.documentos if d.pavimento_id == pav.id]
    assert docs and len(docs) == len(r.novos)
    assert not dtl.detalhar(proj, e, ("piscinas",)).diferenca.alterados          # sem mudança, nada é refeito
    folha = next(d for d in docs if (d.aplicacao or {}).get("barras"))
    folha.verificacao = vf.EDITADA
    folha.objetos.pop()
    n = len(folha.objetos)
    # a barra trocada no editor vira adotada: as outras folhas seguem, e a editada não fica desatualizada por isso
    chave = next(iter(folha.aplicacao["barras"].values()))[0]
    cm.aplicar(e, cm.alterar(e, pav.piscinas[0].id, barras_adotadas={chave: [10.0, 0.10]}))
    r = dtl.detalhar(proj, e, ("piscinas",))
    cm.aplicar(e, r.diferenca)
    atual = next(d for d in e.documentos if d.id == folha.id)
    assert len(atual.objetos) == n and not atual.desatualizado
    memoria = next(d for d in e.documentos if (d.aplicacao or {}).get("memoria"))
    assert memoria.nome in r.refeitos and "10" in str(memoria.aplicacao["memoria"])
    cm.aplicar(e, cm.alterar(e, pav.piscinas[0].id, sobrecarga=40.0))
    r = dtl.detalhar(proj, e, ("piscinas",))
    cm.aplicar(e, r.diferenca)
    atual = next(d for d in e.documentos if d.id == folha.id)
    assert len(atual.objetos) == n and atual.desatualizado and atual.nome in r.desatualizados
    assert r.refeitos


@pytest.mark.parametrize("modelo", ["Enterrado, 2 células", "Suspenso, 1 célula"])
def test_resumo_do_reservatorio_nos_relatorios(modelo):
    """R.9: o detalhamento do reservatório deixa o resumo dele para os Relatórios, sem erro e com as verificações."""
    from estructo.aplicacoes import detalhar as dtl
    from estructo.modelo import Projeto
    e, pav = _edificio()
    cm.aplicar(e, cr.lancar(e, pav.id, mr.modelo(modelo), (0.0, 0.0)))
    resumos = {}
    dtl._piscinas(Projeto(edificios=[e]), e, resumos)
    r = resumos[pav.piscinas[0].id]
    assert r.ok and r.armaduras
    # base e topo de cada parede: 5 paredes com 2 células, 4 com 1
    assert sum(v.nome == "Viga-parede" for v in r.verificacoes) == (10 if "2" in modelo else 8)
    assert {a.posicao for a in r.armaduras if a.posicao.startswith("Tampa")} >= {"Tampa x, inferior", "Tampa y, inferior"}
