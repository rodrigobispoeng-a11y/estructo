"""R.12: a planta e o 3D coloridos pelo aproveitamento. Oráculo: notas, faixas e cores escritas à mão (o lance de pilar a 95 %
fica laranja, a viga a 40 % verde-clara, a laje sem uma razão única sai sem cor)."""
from __future__ import annotations

from types import SimpleNamespace as NS

import pytest

from estructo import mapa_aproveitamento as ma
from estructo import resultados_grupos as rgp
from estructo.cena3d import Cena3D

VERDE_CLARO, LARANJA, VERMELHO, ROXO = "#9AD6A6", "#EE8A1D", "#D32F2F", "#8E5CC9"


def _el(chave, ident, situacao=rgp.ATENDE, motivos=(), valores=()):
    return rgp.ElementoConferido(chave, ident, ident, "", situacao, tuple(motivos), "", valores, ())


def _contexto(pilar, viga, lajes=()):
    """Um pilar de três lances (nasce na fundação, sobe por 2 tipos e pela cobertura), uma viga e lajes."""
    lance = lambda planta, z, f, s=rgp.ATENDE: (NS(lance_id=planta, cota_base=z), NS(aproveitamento=f, situacao=s))
    pares = [lance("tipo#1", 0.0, 0.95), lance("tipo#2", 3.0, 0.60), lance("cobertura", 6.0, 0.30)]
    return NS(grupos=[rgp.GrupoConferido(rgp.PILARES, (_el(rgp.PILARES, pilar),), ()),
                      rgp.GrupoConferido(rgp.VIGAS, (_el(rgp.VIGAS, viga),), ()),
                      rgp.GrupoConferido(rgp.LAJES, tuple(_el(rgp.LAJES, i, s) for i, s in lajes), ())],
              pilar=lambda _i: NS(lances=[p for p, _r in reversed(pares)]), lances=lambda _i: [r for _p, r in pares],
              resumo_viga=lambda _i: NS(erro=None, vsd_vrd2_max=0.25, torcao_max=None, flecha_rel_max=0.4))


@pytest.mark.parametrize("fracao, situacao, esperada", [
    (0.50, rgp.ATENDE, "ate_50"), (0.501, rgp.ATENDE, "ate_70"), (0.90, rgp.COM_AVISOS, "ate_90"), (1.0, rgp.ATENDE, "ate_100"),
    (1.01, rgp.ATENDE, "acima"), (0.2, rgp.NAO_ATENDE, "acima"), (None, rgp.ATENDE, "sem_indice"),
    (0.2, rgp.SEM_DIMENSIONAMENTO, rgp.SEM_DIMENSIONAMENTO)])
def test_faixas(fracao, situacao, esperada):
    assert ma.classe(ma.Nota(situacao, fracao), ma.APROVEITAMENTO) == esperada
    assert ma.classe(ma.Nota(situacao, fracao), ma.SITUACAO) == situacao


def test_mapa_do_pavimento_e_das_pecas():
    m = ma.montar(_contexto("p", "v", [("ok", rgp.ATENDE), ("ruim", rgp.NAO_ATENDE), ("sem", rgp.SEM_DIMENSIONAMENTO)]))
    tipo = m.da_planta("tipo")
    assert tipo["p"].fracao == 0.95 and tipo["v"].fracao == 0.4             # o pior dos dois tipos; a flecha manda na viga
    assert m.da_planta("cobertura")["p"].fracao == 0.30
    assert m.da_planta("fundacao")["p"].fracao == 0.95                      # onde nasce, o primeiro lance
    edificio = NS(instancias=lambda: [NS(pavimento_id="tipo", indice=1), NS(pavimento_id="tipo", indice=2),
                                      NS(pavimento_id="cobertura", indice=1)])
    pecas = m.das_pecas(edificio)
    assert {k: n.fracao for k, n in pecas.items() if k.startswith("p@")} == {
        "p@tipo#1": 0.95, "p@tipo#2": 0.60, "p@cobertura#1": 0.30}
    assert ma.contar(tipo.values(), ma.APROVEITAMENTO) == {
        "ate_50": 1, "ate_70": 0, "ate_90": 0, "ate_100": 1, "acima": 1, rgp.SEM_DIMENSIONAMENTO: 1, "sem_indice": 1}
    assert ma.cores(tipo, ma.APROVEITAMENTO, ma.DESLIGADAS[ma.APROVEITAMENTO]) == {
        "p": LARANJA, "v": VERDE_CLARO, "ruim": VERMELHO, "sem": ROXO}
    assert ma.cores(tipo, ma.APROVEITAMENTO, frozenset({"ate_50", "ate_100", "sem_indice", rgp.SEM_DIMENSIONAMENTO})) == {
        "ruim": VERMELHO}


def test_falha_de_um_lance_nao_pinta_os_outros():
    c = _contexto("p", "v")
    c.grupos[0] = rgp.GrupoConferido(rgp.PILARES, (_el(rgp.PILARES, "p", rgp.NAO_ATENDE, ("lance 1",)),), ())
    lidos = [NS(aproveitamento=1.2, situacao=rgp.NAO_ATENDE), NS(aproveitamento=0.6, situacao=rgp.ATENDE),
             NS(aproveitamento=0.3, situacao=rgp.ATENDE)]
    c.lances = lambda _i: lidos
    assert [n.situacao for _p, _o, n in ma.montar(c).pilares["p"]] == [rgp.NAO_ATENDE, rgp.ATENDE, rgp.ATENDE]


def test_cena_3d_guarda_as_cores_do_usuario_e_apaga_quem_nao_tem_cor():
    from estructo.cena3d import RendererNulo
    from tools.exemplo_3d import edificio_exemplo
    e = edificio_exemplo()
    cena = Cena3D(RendererNulo())
    cena.carregar(e)
    ids = sorted(cena.por_elemento)
    cena.definir_cor({ids[0]}, (1.0, 0.0, 0.0))
    antes = cena.cores_efetivas()
    cena.definir_mapa({ids[1]: (0.0, 1.0, 0.0)})
    assert cena.cores_efetivas() == {ids[1]: (0.0, 1.0, 0.0)}
    assert cena.apagados() == frozenset(ids) - {ids[1]}
    cena.definir_mapa(None)
    assert cena.cores_efetivas() == antes and cena.apagados() == frozenset()


def test_janela_liga_pinta_filtra_e_desliga(qtbot):
    from PySide6.QtWidgets import QApplication

    from tests.test_cortes_edicao import _janela
    j, planta, e, pav = _janela(qtbot)
    QApplication.processEvents()
    viga, laje, pilar = pav.vigas[0].id, pav.lajes[0].id, e.pilares[0].id
    assert not planta.botao_mapa.isChecked()
    planta.botao_mapa.click()                               # sem processamento nesta sessão: diz o que falta e não liga
    assert not j.mapa_ligado and not planta.botao_mapa.isChecked()
    assert "Processe o edifício" in j.statusBar().currentMessage()

    resultado = object()
    j.resultado_global = (e.id, resultado, "", 0.0)
    j._contexto_do_painel = (resultado, _contexto(pilar, viga, [(laje, rgp.NAO_ATENDE)]), j._marca_do_calculo())
    pincel = lambda i: planta.itens[i][0].brush().color().name()
    antes = pincel(viga), pincel(laje)
    planta.botao_mapa.click()
    assert j.mapa_ligado and planta.botao_mapa.isChecked() and not planta.legenda_mapa.isHidden()
    assert pincel(laje) == VERMELHO.lower() and pincel(viga) != antes[0]
    assert planta.legenda_mapa.linhas["acima"][2].text() == "1" and planta.legenda_mapa.mudou.isHidden()
    planta.legenda_mapa.linhas["acima"][1].click()          # o filtro: a classe desligada sai da planta
    assert pincel(laje) != VERMELHO.lower()
    planta.legenda_mapa.linhas["acima"][1].click()
    assert pincel(laje) == VERMELHO.lower()

    j._contexto_do_painel = (*j._contexto_do_painel[:2], ("outra marca",))      # o modelo mudou depois do processamento
    j.avisar_mapa_do_modelo_mudado()
    assert not planta.legenda_mapa.mudou.isHidden()
    planta.botao_mapa.click()
    assert (pincel(viga), pincel(laje)) == antes and planta.legenda_mapa.isHidden() and not j.mapa_ligado
