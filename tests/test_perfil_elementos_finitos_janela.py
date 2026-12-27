"""MET.24b: a janela «Perfil metálico por elementos finitos». O cálculo tem os oráculos em test_aco_perfil_mef.py; aqui se confere a ligação com a
tela: botão, opções, unidades, tabelas, vista 3D, cancelar e memorial."""
from __future__ import annotations

import numpy as np
import pytest

from estructo import unidades as un
from estructo.aco import barra_carregada as bc
from estructo.aco import perfil_malha as pm
from estructo.aco import perfil_mef as pf
from estructo_ui.ferramenta_isolada import ATUALIZADO, DESATUALIZADO, FALHA
from estructo_ui.janelas import perfil_elementos_finitos as pj

VIGA = bc.DadosBarra(nome="V7", perfil="VS 250 × 27", vao=2.0, travamentos=0, permanente=bc.Carga(q=10.0), variavel=bc.Carga(q=30.0, p=4.0), posicao_p=1.0)


def _textos(t) -> list[list[str]]:
    return [[t.item(i, j).text() for j in range(t.columnCount())] for i in range(t.rowCount())]


@pytest.fixture(scope="module")
def pronto():
    return pf.verificar(VIGA, pf.Opcoes(finura=4, perna=3.0, ponto_da_carga=pm.SOBRE_A_ALMA))


@pytest.fixture
def janela(qtbot):
    j = pj.JanelaPerfilMEF(VIGA)
    qtbot.addWidget(j)
    return j


def test_botao_da_calculadora_abre_com_a_barra_da_tela(qtbot):
    from estructo_ui.janelas.calculadora_perfil_metalico import (
        CalculadoraPerfilMetalico,
    )
    c = CalculadoraPerfilMetalico(calcular_ao_abrir=False)
    qtbot.addWidget(c)
    c.vao.setValue(4.5)
    c.mef_bt.click()
    j = c._mef
    assert j.dados == c.dados() and j.dados.vao == 4.5 and j.resultado is None and j.isVisible()
    c.close()
    assert not j.isVisible()


def test_perfil_que_nao_cabe_avisa_na_calculadora(qtbot):
    from estructo_ui.janelas.calculadora_perfil_metalico import (
        CalculadoraPerfilMetalico,
    )
    c = CalculadoraPerfilMetalico(calcular_ao_abrir=False)
    qtbot.addWidget(c)
    c.esquema.setCurrentText(bc.CONTINUA)                                            # laminado: a contínua é só de dobrado
    assert c.abrir_elementos_finitos() is None and c.erro.text().startswith("⚠")


def test_opcoes_da_tela_chegam_ao_calculo(janela, monkeypatch, pronto):
    assert janela.opcoes() == pf.Opcoes(ponto_da_carga=pm.SOBRE_A_ALMA, perna=3.0)
    assert not janela.travada.isEnabled()                                            # a barra não tem travamento
    janela.ponto.setCurrentText(pm.NA_MESA_DE_BAIXO)
    janela.malha.setCurrentText("Rápida")
    janela.torta.setValue(500)
    janela.ondulada.setValue(100)
    janela.residual.setChecked(False)
    janela.perna.setValue(6)
    janela.eletrodo.setCurrentIndex(janela.eletrodo.findData("E60"))
    recebido = []
    monkeypatch.setattr(pf, "verificar", lambda d, op, avanco, cancelar: recebido.append((d, op)) or pronto)
    assert janela.calcular()
    assert recebido == [(VIGA, pf.Opcoes(ponto_da_carga=pm.NA_MESA_DE_BAIXO, finura=5.0, torta=1 / 500, ondulada=1 / 100, residual=False, perna=6.0,
                                         eletrodo="E60"))]
    assert janela.estado.estado == ATUALIZADO
    janela.perna.setValue(5)
    assert janela.estado.estado == DESATUALIZADO


def test_resultado_nas_tabelas(janela, pronto):
    janela._mostrar(pronto)
    c, n = pronto.critica, un.formatar_numero
    linhas = _textos(janela.combinacoes)
    assert [x[0] for x in linhas] == [x.nome for x in pronto.combinacoes]
    assert janela.combinacao.currentText() == c.nome
    assert next(x for x in linhas if x[0] == c.nome)[4] == f"{n(c.colapso.fator, 2)} ×"
    fe, norma = _textos(janela.comparacao)
    assert fe[1] == f"{100 / c.colapso.fator:.0f} %"
    pior = max(v.aproveitamento for v in bc.calcular(VIGA).verificacoes if v.nome not in ("Flecha", "Esbeltez"))
    assert norma[1] == f"{100 * pior:.0f} %"
    s = pronto.soldas[0]
    solda = _textos(janela.soldas)
    assert solda[0][:3] == [s.mesa, "Ao longo do cordão", f"{n(un.de_interna(s.longitudinal, 'forca_por_comprimento', janela.u_q), 2)} {janela.u_q}"]
    assert [x[1] for x in _textos(janela.modos_tab)] == [m.tipo for m in c.modos]


def test_cada_vista_mostra_o_seu_campo(janela, pronto):
    janela._mostrar(pronto)
    faixa = {}
    for _, chave, _ in pj.VISTAS:
        janela.ver(chave)
        faixa[chave] = janela.vista._atores["campo"].GetMapper().GetScalarRange()[1]
    c = pronto.critica
    assert faixa[pj.FLAMBAGEM] == 1.0
    assert 0.7 * c.tensao.max() < faixa[pj.TENSAO] <= c.tensao.max() + 1e-6
    assert faixa[pj.COLAPSO] == pytest.approx(pronto.aco.fy, rel=0.06)
    # a escala nunca é menor que 0,1 %; o último passo do colapso muda com o processador e o máximo daqui cai dos dois lados desse piso
    assert faixa[pj.PLASTICA] == pytest.approx(max(100 * c.colapso.plastica.max(), 0.1), rel=1e-6)
    sem = next(i for i, x in enumerate(pronto.combinacoes) if x.colapso is None)
    janela.combinacao.setCurrentIndex(sem)                                           # sem colapso calculado: volta às tensões
    assert janela.qual == pj.TENSAO and not janela.botoes[pj.COLAPSO].isEnabled()


def test_deformada_real_e_ampliada(janela, pronto):
    janela._mostrar(pronto)
    janela.ver(pj.TENSAO)
    ampliada = np.ptp(janela.vista._xyz[:, 2])
    janela.ver_deformada.setChecked(False)
    assert np.ptp(janela.vista._xyz[:, 2]) == pytest.approx(pronto.secao.h, rel=1e-6)
    assert ampliada > np.ptp(janela.vista._xyz[:, 2])


def test_cancelar_e_erro_ficam_na_faixa(janela, monkeypatch):
    def cancelado(*_a, **_k):
        raise pf.Cancelado
    monkeypatch.setattr(pf, "verificar", cancelado)
    assert not janela.calcular() and janela.estado.estado == FALHA and janela.resultado is None


def test_memorial_leva_as_cargas_as_figuras_e_a_solda(janela, pronto, tmp_path):
    from estructo_ui.exportar_calculadora import paginas
    janela._mostrar(pronto)
    pags, imagens = paginas("Perfil", "V7", janela.pagina_modelo, janela.pagina_verificacao)
    texto = " ".join(h for _, h in pags)
    assert len(imagens) == 4 and len({i.constBits().tobytes() for i in imagens.values()}) == 4
    for trecho in ("VS 250 × 27", "Variável Q", "em x = 1,00 m", "Mesa de cima", "Alma junto da solda", "Pela conta da norma"):
        assert trecho in texto
    assert janela.qual == pj.TENSAO                                                  # a tela volta à vista em que estava


# ------------------------------------------------------------------------------------------------ MET.24c
def _abrir(qtbot, **k):
    j = pj.JanelaPerfilMEF(bc.DadosBarra(**({"aco": "NBR 6650 CF-30", "travamentos": 0, "permanente": bc.Carga(), "peso_proprio": False} | k)))
    qtbot.addWidget(j)
    return j


def test_comprimentos_de_apoio_da_janela(qtbot):
    j = _abrir(qtbot, perfil="Ue 200 × 75 × 20 × 2,00", vao=1.5, posicao_p=0.75, apoio=0.05, variavel=bc.Carga(p=4.0))
    assert j.apoio.value() == 50 and j.apoio_p.isEnabled() and j.barra_da_tela() == j.dados
    j.apoio_p.setValue(80)
    assert j.barra_da_tela().apoio_p == pytest.approx(0.08)
    i = _abrir(qtbot, perfil="VS 250 × 27", aco="ASTM A572 Gr. 50", vao=2.0, apoio=0.05, variavel=bc.Carga(q=4.0))      # a calculadora ignora no soldado
    assert i.apoio.value() == 0 and i.apoio.isEnabled() and not i.apoio_p.isEnabled()
    d = _abrir(qtbot, perfil='2L 3" × 1/4"', aco="ASTM A36", vao=2.0, variavel=bc.Carga(n=40.0))
    assert not d.apoio.isEnabled() and "Ligação entre as duas" in [x[0] for x in _textos(d.barra_tab)]


def test_solda_do_caixao_na_tela(qtbot):
    j = _abrir(qtbot, perfil="2U 150 × 50 × 3,00", vao=1.5, variavel=bc.Carga(qx=8.0))
    j.cordao.setValue(60)
    assert j.tem_solda and j.opcoes().cordao == pytest.approx(0.06) and j.opcoes().perna == 0
    r = pf.verificar(j.barra_da_tela(), pf.Opcoes(finura=4, cordao=0.06))
    j._mostrar(r)
    linhas = _textos(j.soldas)
    assert {x[0] for x in linhas} == {"Cima", "Baixo", ""} and any("10.2.2-b" == x[3] for x in linhas)
    assert any("Cordões de 60 mm" in j.avisos.item(i).text() for i in range(j.avisos.count()))
    assert len(r.soldas) == 2 and r.ok == (r.critica.colapso.fator >= 1 and max(s.aproveitamento for s in r.soldas) <= 1)


def test_ligacao_da_dupla_cantoneira_na_tela(qtbot):
    j = _abrir(qtbot, perfil='2L 3" × 1/4"', aco="ASTM A36", vao=2.0, ligacoes=2, variavel=bc.Carga(n=60.0))
    assert j.opcoes().parafuso == 15.9 and j.opcoes().perna == 0 and not j.perna.isEnabled()
    assert [j.classe.itemText(i) for i in range(j.classe.count())] == ["ASTM A325", "ASTM A490"]
    r = pf.verificar(j.barra_da_tela(), pf.Opcoes(finura=4, parafuso=15.9))
    j._mostrar(r)
    linhas = _textos(j.soldas)
    assert linhas[0][:2] == ["Parafuso", "Ao longo da barra, mínima"] and any(x[3] == "6.3.4.4" for x in linhas)
    assert "parafuso" in j.ind_solda.detalhe.text()
    j.tipo_ligacao.setCurrentIndex(1)
    assert j.opcoes().parafuso == 0 and j.opcoes().perna == 3 and j.perna.isEnabled() and not j.classe.isEnabled()
    k = _abrir(qtbot, perfil='2L 3" × 1/4"', aco="ASTM A36", vao=2.0, aperto_normal=True, afastamento=0.0, variavel=bc.Carga(n=60.0))
    assert k.classe.count() > 2 and k.tipo_ligacao.count() == 1


def _colapso_de_mentira(mod, fatores, e, modos, primeiro, avanco=None, ajudante=None):
    """Escoa no meio do primeiro vão."""
    onde = np.abs(mod.malha.nos[mod.malha.quads, 0].mean(axis=1) - 1.5) < 0.1
    return pf.Colapso(1.2, 1.1, pf.NAO_EQUILIBROU, np.zeros((len(mod.malha.nos), 6)), np.zeros(len(onde)), np.where(onde, 0.01, 0.0), ((0.0, 0.0), (1.2, 0.01)))


def test_terca_continua_mostra_a_linha_ou_um_trecho(qtbot, monkeypatch):
    monkeypatch.setattr(pf.Modelo, "pior_colapso", _colapso_de_mentira)                # a subida da carga leva minutos na linha inteira
    j = _abrir(qtbot, perfil="Cartola 100 × 80 × 20 × 2,00", esquema=bc.CONTINUA, vao=3.0, variavel=bc.Carga(q=2.0))
    assert [j.trecho.itemText(i) for i in range(j.trecho.count())] == ["Linha inteira", "Vão 1", "Vão 2", "Vão 3", "Apoio 2", "Apoio 3"]
    r = pf.verificar(j.barra_da_tela(), pf.Opcoes(finura=3))
    assert {"1,5·Q", "1,5·Q(ímpares)", "1,5·Q(pares)", "1,5·Q(apoio 2)"} == {c.nome for c in r.combinacoes}
    j._mostrar(r)
    assert j.trecho.currentText().startswith("Vão")                                 # abre onde a terça escoou
    assert np.ptp(j.vista._xyz[:, 0]) < 3.5
    j.trecho.setCurrentIndex(0)
    assert np.ptp(j.vista._xyz[:, 0]) == pytest.approx(9.0, abs=0.2)
