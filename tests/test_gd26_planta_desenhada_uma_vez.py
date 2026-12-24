"""GD.26 (24/12/2026): a planta de fôrmas da folha é desenhada uma vez, já no estado fôrmas e já com as cotas automáticas,
e o corte é gravado uma vez para todos os formatos que a folha tenta. Oráculo: o caminho de antes, refeito aqui (a planta
carregada no estado da tela e trocada pela exportação; a planta desenhada, cotada e desenhada de novo)."""
from __future__ import annotations

import re
from dataclasses import asdict

import pytest

from estructo.desenho import gerar_folhas as gf
from estructo.desenho import planta_folha as plf
from estructo.modelo import Obra, Projeto, adicionar_edificio
from estructo.modelo import comandos as cm
from estructo.modelo.pranchas import CriteriosPranchas
from estructo_ui.planta.vista import VistaPlanta
from estructo_ui.principal import desenhos_da_folha as ddf
from tests.test_elementos_fisicos import _modelo
from tests.test_planta_corte_na_folha_27_11 import _retangulo

ID = re.compile(r"[0-9a-f]{32}|[0-9a-f]{8}-[0-9a-f-]{27}|\b[0-9a-f]{12}\b")


@pytest.mark.parametrize("escala", [None, 75])
def test_planta_desenhada_uma_vez_e_igual(monkeypatch, qapp, escala):
    projeto = Projeto(obra=Obra("X", autores=["A"]))
    ed = adicionar_edificio(projeto, _modelo())
    pav = next(p for p in ed.pavimentos if p.vigas)
    desenhos = []
    redesenhar = VistaPlanta._redesenhar_sem_invalidar
    monkeypatch.setattr(VistaPlanta, "_redesenhar_sem_invalidar",
                        lambda self, *a, **k: desenhos.extend([1] if self.edificio is not None else [])
                        or redesenhar(self, *a, **k))
    nova, n = ddf.planta(projeto, ed, pav.id, escala)
    assert len(desenhos) == 1
    assert int(n) == (escala or ddf.escala_da_vista())          # a escala que o gerar usa sem desenhar a planta

    desenhos.clear()
    definir, carregada = VistaPlanta.definir_estado_plotagem, []
    carregar = VistaPlanta.carregar
    monkeypatch.setattr(VistaPlanta, "carregar", lambda self, *a: carregada.append(1) or carregar(self, *a))
    monkeypatch.setattr(VistaPlanta, "definir_estado_plotagem",
                        lambda self, *a, **k: definir(self, *a, **k) if carregada else None)
    antes, _n = ddf.planta(projeto, ed, pav.id, escala)
    assert len(desenhos) > 1
    # a assinatura do desenho (o texto traz a data e o GUID do arquivo)
    assert plf._assinatura(nova) == plf._assinatura(antes)


def _gerada(monkeypatch, novo: bool):
    projeto = Projeto(obra=Obra("X", autores=["A"]))
    ed = adicionar_edificio(projeto, _modelo())
    pav = next(p for p in ed.pavimentos if p.vigas)
    pedidas, gravados = [], []

    def planta(pid, escala=None):
        pedidas.append(len(pav.desenhos))
        return _retangulo(62000 + 1000 * len(pav.desenhos), 25000), escala or 50
    if novo:
        planta.escala_da_vista = lambda: 50
    original = plf._texto_e_assinatura
    with monkeypatch.context() as m:
        m.setattr(plf, "_texto_e_assinatura", lambda dxf: gravados.append("CORTE" in dxf.layers) or original(dxf))
        if not novo:
            no_formato = gf._planta_e_corte_no_formato

            def sem_textos(*a):
                a[-1].pop("textos")
                return no_formato(*a)
            m.setattr(gf, "_planta_e_corte_no_formato", sem_textos)
        r = gf.gerar(ed, {"formas"}, [pav.id], CriteriosPranchas(), planta=planta,
                     corte=lambda pid, escala=None: _retangulo(20000, 30000, "CORTE"))
    ed.folhas.extend(r.novas)
    cm.aplicar(ed, r.diferenca)
    docs = [asdict(d) for d in ed.documentos if plf.e_desenho_da_tela(d)]
    assert docs
    for d in docs:
        d["aplicacao"].update(dxf=None, assinatura=d["aplicacao"]["assinatura"][1])
    ordem = {}
    retrato = ID.sub(lambda x: f"#{ordem.setdefault(x[0], len(ordem))}", repr(
        [[asdict(f) for f in ed.folhas], docs, [asdict(v) for v in ed.vistas_folha],
         [asdict(d) for d in pav.desenhos], r.resumo, r.nao_couberam]))
    return retrato, pedidas, gravados


def test_cotada_antes_de_desenhar_e_corte_gravado_uma_vez(monkeypatch):
    nova, pedidas, gravados = _gerada(monkeypatch, True)
    antes, pedidas_antes, gravados_antes = _gerada(monkeypatch, False)
    assert nova == antes
    assert 0 in pedidas_antes and 0 not in pedidas      # a planta sem as cotas não é mais desenhada
    assert len(pedidas) == len(pedidas_antes) - 1
    assert gravados.count(True) == 1 < gravados_antes.count(True)
