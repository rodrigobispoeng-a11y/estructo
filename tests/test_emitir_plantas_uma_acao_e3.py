"""E3 (11/12/2026): ao emitir, a planta de fôrmas e o corte refeitos entram juntos numa ação só (um desfazer), com os
mesmos desenhos que as trocas uma a uma dariam (oráculo: `plf.trocar_dxf` de cada desenho, aplicado sozinho)."""
from __future__ import annotations

from types import SimpleNamespace as NS

from estructo.desenho import planta_folha as plf
from estructo.modelo.pranchas import CriteriosPranchas
from estructo_ui.principal.referencias import ReferenciasExternasMixin
from tests.test_planta_corte_na_folha_27_11 import _edificio, _gerar, _retangulo


def _janela(ed, hist, executadas):
    def executar(dif):
        executadas.append(dif)
        hist.executar(dif)
        return True
    return NS(planta_para_folha=lambda e, pav, escala, locacao="": (_retangulo(12000, 6000), escala),
              corte_para_folha=lambda e, pav, escala, fator=1.0: _retangulo(30000, 45000, "CORTE"),
              statusBar=lambda: NS(showMessage=lambda *a: None), _executar_dominio=executar)


def test_planta_e_corte_numa_acao_so():
    projeto, ed, pav, hist = _edificio()
    r, _ = _gerar(ed, pav, hist, CriteriosPranchas())
    folha = r.novas[0]
    executadas = []
    janela = _janela(ed, hist, executadas)
    planta = next(d for d in ed.documentos if plf.e_planta(d))
    corte = next(d for d in ed.documentos if plf.e_corte(d))
    esperado_planta = plf.trocar_dxf(ed, planta.id, _retangulo(12000, 6000)).alterados[0].depois
    esperado_corte = plf.trocar_dxf(ed, corte.id, _retangulo(30000, 45000, "CORTE")).alterados[0].depois
    assert ReferenciasExternasMixin.refazer_plantas_das_folhas(janela, ed, [folha.id]) == 2
    assert len(executadas) == 1 and {a.id for a in executadas[0].alterados} == {planta.id, corte.id}
    for doc, esperado in ((planta, esperado_planta), (corte, esperado_corte)):
        assert plf._assinatura(plf.dxf_do_documento(doc)) == plf._assinatura(plf.dxf_do_documento(esperado))
        assert [o.primitiva for o in doc.objetos] == [o.primitiva for o in esperado.objetos]
    hist.desfazer()                                   # um Ctrl+Z volta os dois
    assert not plf.mesmo_desenho(planta, _retangulo(12000, 6000))
    assert not plf.mesmo_desenho(corte, _retangulo(30000, 45000, "CORTE"))
    executadas.clear()
    assert ReferenciasExternasMixin.refazer_plantas_das_folhas(janela, ed, [folha.id]) == 2
    assert ReferenciasExternasMixin.refazer_plantas_das_folhas(janela, ed, [folha.id]) == 0    # iguais: nada a trocar
    assert len(executadas) == 1
