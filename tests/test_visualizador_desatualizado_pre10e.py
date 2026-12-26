"""PRE.10e: o visualizador de esforços avisa que qualquer modelo da lista ficou desatualizado e o recalcula.

Oráculo: o que a janela mostra depois de recalcular é o que uma janela aberta de novo, sobre o modelo mudado, mostra."""
import numpy as np
import pytest
from PySide6.QtCore import QSettings

from estructo.modelo import comandos as cm
from estructo_ui.janelas import visualizador_esforcos as jv
from tests.test_etapas_no_calculo_pre10 import _etapa, _resolver
from tests.test_etapas_nas_listas_pre10d import _conferir


@pytest.fixture
def nova(qtbot, tmp_path):
    QSettings.setPath(QSettings.Format.IniFormat, QSettings.Scope.UserScope, str(tmp_path))
    p, e, _r = _resolver(_etapa({"A": 3, "B": 3}, {"A": 1, "B": 1}))

    def abrir():
        j = jv.VisualizadorEsforcos(p, e, "", "Fx", em_segundo_plano=False)
        qtbot.addWidget(j)
        return j
    return abrir


def _altear(j, h=0.90):
    """Vigas mais altas: outro peso e outra rigidez em todos os modelos. Devolve como desfazer."""
    vigas = [v for p in j.edificio.pavimentos for v in p.vigas]
    antes = [v.h for v in vigas]

    def por(alturas):
        for v, x in zip(vigas, alturas):
            v.h = x
        j.projeto.registrar_alteracao()
    por([h] * len(vigas))
    return lambda: por(antes)


def _grelha(j):
    return next(i for i in range(j.modelo.count()) if j.modelo.itemData(i) and not str(j.modelo.itemData(i)).startswith("@"))


def _iguais(a, b):
    ra, rb = a.dados[1], b.dados[1]
    assert set(ra) == set(rb) and ra
    for caso in ra:
        da, db = ra[caso].deslocamentos, rb[caso].deslocamentos
        assert set(da) == set(db)
        for no in da:
            assert np.allclose(da[no], db[no], rtol=1e-9, atol=1e-12)


@pytest.mark.parametrize("qual", ["portico", "grelha"])
def test_avisa_e_recalcula(nova, qual):
    j = nova()
    indice = 0 if qual == "portico" else _grelha(j)
    j.modelo.setCurrentIndex(indice)
    j.combinacao.setCurrentIndex(j.combinacao.count() - 1)
    antes, combinacao = j.dados, j.combinacao.currentText()
    _altear(j)
    j._tempo_do_conteudo = 0.0
    j.conferir_modelos()
    assert j.botao_recalcular.isHidden()                       # os comandos podem estar vindo em sequência
    j.conferir_modelos()
    assert not j.botao_recalcular.isHidden() and j.dados is antes
    assert ("o pórtico" if qual == "portico" else "a grelha") in j.botao_recalcular.text()
    j.botao_recalcular.click()
    assert j.dados is not antes and j.botao_recalcular.isHidden() and j.combinacao.currentText() == combinacao
    outra = nova()
    outra.modelo.setCurrentIndex(indice)
    _iguais(j, outra)


def test_desfeita_a_mudanca_o_aviso_some_sem_calcular(nova):
    j = nova()
    antes = j.dados
    desfazer = _altear(j)
    _conferir(j)
    assert not j.botao_recalcular.isHidden()
    desfazer()
    _conferir(j)
    assert j.botao_recalcular.isHidden() and j.dados is antes


def test_comando_que_a_analise_nao_le_nao_avisa(nova):
    j = nova()
    j.projeto.registrar_alteracao()
    _conferir(j)
    assert j.botao_recalcular.isHidden()


def test_modelo_guardado_e_desatualizado_se_refaz_ao_ser_escolhido(nova):
    """Do pórtico recalculado para a grelha vista antes da mudança: os dois são do mesmo modelo."""
    j = nova()
    g = _grelha(j)
    j.modelo.setCurrentIndex(g)
    velha = j.dados
    j.modelo.setCurrentIndex(0)
    portico = j.dados
    j.modelo.setCurrentIndex(g)
    assert j.dados is velha                                    # sem mudança, vale a guardada
    j.modelo.setCurrentIndex(0)
    assert j.dados is portico
    _altear(j)
    j.modelo.setCurrentIndex(g)
    outra = nova()
    outra.modelo.setCurrentIndex(g)
    assert j.dados is not velha
    _iguais(j, outra)


def test_erro_ao_recalcular_deixa_a_tela_e_o_aviso(nova):
    j = nova()
    antes = j.dados
    _altear(j)
    _conferir(j)
    resolver = j._resolver

    def falha(*_a):
        raise ValueError("viga sem apoio")
    j._resolver = falha
    j.botao_recalcular.click()
    assert j.dados is antes and not j.botao_recalcular.isHidden() and "viga sem apoio" in j.titulo_dados.text()
    j.modelo.setCurrentIndex(_grelha(j))                       # outro modelo também não calcula: a lista volta ao da tela
    assert j.dados is antes and j.modelo.currentIndex() == 0
    j._resolver = resolver
    j.botao_recalcular.click()
    assert j.dados is not antes and j.botao_recalcular.isHidden() and j.titulo_dados.text() == jv.SEM_ELEMENTO
    j._resolver = falha                                        # sem mudança nenhuma, a grelha que não calcula também não troca a lista
    j.modelo.setCurrentIndex(_grelha(j))
    assert j.modelo.currentIndex() == 0 and j.modelo.currentData() == j._chave_aberta


def _pisos(j):
    return [[(c.itemText(i), c.itemData(i)) for i in range(c.count())] for c in (j.piso_inicial, j.piso_final)]


@pytest.mark.parametrize("campo, valor", [("pe_direito", 5.0), ("repeticoes", 6), ("repeticoes", 2)])
def test_pisos_de_agora_ao_recalcular(nova, campo, valor):
    """Edifício mais alto, com mais ou com menos repetições: os mesmos pisos e as mesmas barras de uma janela aberta de novo."""
    j = nova()
    tipo = next(p for p in j.edificio.pavimentos if p.repeticoes > 1)
    antes = len(j._barras_visiveis())
    setattr(tipo, campo, valor)
    j.edificio.encadear_cotas()
    j.projeto.registrar_alteracao()
    _conferir(j)
    j.botao_recalcular.click()
    outra = nova()
    assert _pisos(j) == _pisos(outra) and j.piso_final.currentIndex() == outra.piso_final.currentIndex()
    assert len(j._barras_visiveis()) == len(outra._barras_visiveis())
    assert (len(j._barras_visiveis()) == antes) == (campo == "pe_direito")


def test_piso_escolhido_fica_ao_recalcular(nova):
    j = nova()
    tipo = next(p for p in j.edificio.pavimentos if p.repeticoes > 1)
    j.piso_final.setCurrentIndex(2)
    nome = j.piso_final.currentText()
    tipo.pe_direito += 1.0
    j.edificio.encadear_cotas()
    j.projeto.registrar_alteracao()
    j.carregar()
    assert j.piso_final.currentText() == nome and j.piso_final.currentData() == pytest.approx(j.edificio.instancias()[2].cota)


def test_piso_inserido_embaixo_entra_nos_diagramas(nova):
    from estructo.modelo import Pavimento
    from estructo.modelo.elementos import sincronizar_lances
    j = nova()
    e = j.edificio
    base = min(e.pavimentos, key=lambda p: p.cota)
    subsolo = Pavimento("Subsolo", base.cota - 3.0, 3.0, "Subsolo")
    e.pavimentos.insert(0, subsolo)
    for p in e.pilares:
        p.nasce_pavimento_id = subsolo.id
        sincronizar_lances(e, p)
    j.projeto.registrar_alteracao()
    antes = len(j._barras_visiveis())
    j.carregar()
    outra = nova()
    assert j.piso_inicial.currentText() == "Subsolo" and _pisos(j) == _pisos(outra)
    assert len(j._barras_visiveis()) == len(outra._barras_visiveis()) > antes


def test_elemento_apagado_sai_da_selecao(nova):
    j = nova()
    pav = next(p for p in j.edificio.pavimentos if p.vigas)
    viga = pav.vigas[0]
    j.escolher(viga.id)
    pav.vigas.remove(viga)
    j._resolver = lambda *_a, dados=j.dados: dados             # só a seleção interessa aqui
    j.projeto.registrar_alteracao()
    j.carregar()
    assert j.selecionado == "" and j.titulo_dados.text() == jv.SEM_ELEMENTO


def test_conteudo_pesado_espera_a_janela_em_uso(nova, monkeypatch):
    j = nova()
    _altear(j)
    j._tempo_do_conteudo = 1.0
    monkeypatch.setattr(j, "isActiveWindow", lambda: False)
    j.conferir_modelos()
    j.conferir_modelos()
    assert j.botao_recalcular.isHidden()
    monkeypatch.setattr(j, "isActiveWindow", lambda: True)
    j.conferir_modelos()
    assert not j.botao_recalcular.isHidden()


def test_parede_indicada_na_janela_nao_desatualiza(nova):
    from estructo.modelo.elementos import AlinhamentoAlvenaria
    j = nova()
    pav = next(p for p in j.edificio.pavimentos if p.vigas)
    parede = AlinhamentoAlvenaria("PAR1", pontos=[(0.0, 0.0), (2.0, 0.0)])
    assert j._executar(cm.criar(j.edificio, parede, pav.id))
    j.projeto.registrar_alteracao()
    _conferir(j)
    assert j.botao_recalcular.isHidden() and pav.alinhamentos_alvenaria == [parede]
    j._executar(cm.apagar(j.edificio, [parede.id]))            # retirada ou desfeita, também não
    j.projeto.registrar_alteracao()
    _conferir(j)
    assert j.botao_recalcular.isHidden()


def test_flechas_ligadas_com_o_modelo_mudado_e_desfeito(nova):
    """Ligar as flechas sobre esforços velhos recalcula antes; desfeita a mudança, o aviso volta e as flechas são as do modelo de agora."""
    j = nova()
    j.modelo.setCurrentIndex(_grelha(j))
    velha = j.dados
    desfazer = _altear(j)
    j.acao_flechas.setChecked(True)
    assert j.dados is not velha and j.flechas is not None and j.acao_flechas.isChecked()
    altas = j.flechas
    desfazer()
    _conferir(j)
    assert not j.botao_recalcular.isHidden()
    j.botao_recalcular.click()
    assert j.flechas is not altas and j.botao_recalcular.isHidden()
    outra = nova()
    outra.modelo.setCurrentIndex(_grelha(outra))
    outra.acao_flechas.setChecked(True)
    assert _maior(j.flechas) == pytest.approx(_maior(outra.flechas), rel=1e-9) and _maior(j.flechas) > 1.2 * _maior(altas)
    assert j.tabela.rowCount() == outra.tabela.rowCount() and j.titulo_dados.text() == outra.titulo_dados.text()


def _maior(flechas):
    return max(abs(d[2]) for r in flechas.processamento.resultados.values() for d in r.deslocamentos.values())


def test_flechas_que_nao_se_calculam_sobre_o_modelo_mudado(nova):
    j = nova()
    j.modelo.setCurrentIndex(_grelha(j))
    antes = j.dados
    _altear(j)

    def falha(*_a):
        raise ValueError("viga sem apoio")
    j._resolver = falha
    j.acao_flechas.setChecked(True)
    assert not j.acao_flechas.isChecked() and j.dados is antes and "viga sem apoio" in j.titulo_dados.text()
    _conferir(j)
    assert not j.botao_recalcular.isHidden()


def test_modelo_guardado_volta_sobre_as_pecas_e_os_nomes_de_agora(nova):
    j = nova()
    portico, pilar = j.dados, j.edificio.pilares[0]
    nome = pilar.nome
    pilar.nome = "P77"
    desfazer = _altear(j)
    j.modelo.setCurrentIndex(_grelha(j))
    assert j.vista.nomes_elementos[pilar.id] == "P77"
    cargas, original = [], j.vista.cena.carregar
    j.vista.cena.carregar = lambda e: (cargas.append(e), original(e))
    pilar.nome = nome
    desfazer()
    j.modelo.setCurrentIndex(0)
    assert j.dados is portico and cargas == [j.edificio] and j.vista.nomes_elementos[pilar.id] == nome


def _com_sapatas(nova):
    from estructo.modelo import elementos as el
    e = nova().edificio
    e.pavimentos[0].sapatas = [el.Sapata(f"S{k}", origem=(p.x, p.y), contorno=[(-1.0, -1.0), (1.0, -1.0), (1.0, 1.0), (-1.0, 1.0)], pilares=[p.id])
                               for k, p in enumerate(e.pilares, 1)]
    return nova()


def test_tensoes_no_solo_recalculadas_na_mesma_combinacao(nova):
    j = _com_sapatas(nova)
    j.acao_tensoes_solo.setChecked(True)
    assert j.tensoes_solo is not None and j.combinacao_solo.count() > 1, j.titulo_dados.text()
    j.combinacao_solo.setCurrentIndex(j.combinacao_solo.count() - 1)
    velhas, combinacao = j.tensoes_solo, j.combinacao_solo.currentData()
    _altear(j)
    _conferir(j)
    j.botao_recalcular.click()
    assert j.tensoes_solo is not velhas and j.combinacao_solo.currentData() == combinacao
    outra = nova()
    outra.acao_tensoes_solo.setChecked(True)

    def maximos(tensoes):
        return [t.maximo(combinacao)[0] for t in tensoes[0]]
    assert maximos(j.tensoes_solo) == pytest.approx(maximos(outra.tensoes_solo), rel=1e-9)
    assert max(maximos(j.tensoes_solo)) > max(maximos(velhas))


def test_recalques_ligados_sobre_esforcos_velhos_tem_a_folga_calculada(nova):
    from tests.test_portico_blocos_vizinhos_se3d import furo
    fund = nova().edificio.pavimentos[0]
    fund.sondagens.append(furo("SP-01", 0.0, 10, fund.cota))
    j = _com_sapatas(nova)
    j.folga_recalques.setValue(1)
    _altear(j)
    j.acao_recalques.setChecked(True)
    outra = nova()
    outra.acao_recalques.setChecked(True)
    assert j.folga_recalques.value() == outra.folga_recalques.value() != 1


def test_recalques_recalculados_nas_mesmas_escolhas(nova):
    from tests.test_portico_blocos_vizinhos_se3d import furo
    fund = nova().edificio.pavimentos[0]
    fund.sondagens.append(furo("SP-01", 0.0, 10, fund.cota))
    j = _com_sapatas(nova)
    j.acao_recalques.setChecked(True)
    assert j.recalques is not None, j.titulo_dados.text()
    j.combinacao_bacia.setCurrentIndex(j.combinacao_bacia.count() - 1)
    j.folga_recalques.setValue(3)
    velhos, combinacao = j.recalques, j.combinacao_bacia.currentData()
    _altear(j)
    _conferir(j)
    j.botao_recalcular.click()
    assert j.recalques is not velhos and j.combinacao_bacia.currentData() == combinacao and j.folga_recalques.value() == 3
    outra = nova()
    outra.acao_recalques.setChecked(True)
    outra.combinacao_bacia.setCurrentIndex(outra.combinacao_bacia.findData(combinacao))

    def recalques(janela):
        return [p.ponto.w for p in janela.recalques.bacia.pilares]
    assert recalques(j) == pytest.approx(recalques(outra), rel=1e-9) and max(recalques(j)) > max(p.ponto.w for p in velhos.bacia.pilares)


@pytest.mark.parametrize("mapa", ["acao_tensoes_solo", "acao_recalques"])
def test_mapa_do_solo_acompanha_o_modelo(nova, monkeypatch, mapa):
    """Ligado sobre o modelo mudado, recalcula os esforços antes; recalculado, o mapa se refaz; sem fundação, o botão se desliga."""
    j = _com_sapatas(nova)
    fund = j.edificio.pavimentos[0]
    feitos = []
    nome = {"acao_tensoes_solo": "_tensoes_solo_mudou", "acao_recalques": "_recalques_mudou"}[mapa]
    acao = getattr(j, mapa)
    acao.toggled.disconnect()
    monkeypatch.setattr(j, nome, lambda ligado: feitos.append(j._conteudos[""]) if ligado and j._esforcos_em_dia(acao) else None)
    acao.toggled.connect(getattr(j, nome))
    velho = j._conteudos[""]
    desfazer = _altear(j)
    acao.setChecked(True)
    assert len(feitos) == 1 and feitos[0] != velho
    desfazer()
    j.botao_recalcular.click()
    assert feitos[1:] == [velho]
    fund.sapatas = []
    j.projeto.registrar_alteracao()
    j.carregar()
    assert not acao.isChecked() and not acao.isEnabled() and len(feitos) == 2


def test_etapa_mudada_so_desatualiza_os_modelos_das_etapas(nova):
    import copy

    from estructo_ui.janelas.etapas_montagem import DefinirEtapas
    from tests.test_etapas_nas_listas_pre10d import _mostrar
    j = nova()
    _mostrar(j, "Etapa 1")
    j.modelo.setCurrentIndex(0)
    pronto = j.dados
    etapa = copy.deepcopy(j.edificio.pre_moldado.etapas[0])
    etapa.montada = {"A": 1, "B": 1}
    DefinirEtapas(j.projeto, j.edificio, j.edificio.pre_moldado.regioes, [etapa]).redo()
    _conferir(j)
    assert j.botao_recalcular.isHidden()
    _mostrar(j, "Etapa 1")
    assert max(n.z for n in j.dados[0].nos) == pytest.approx(4.0)
    j.modelo.setCurrentIndex(0)
    assert j.dados is pronto
