"""IU.F123 (15/12/2026, cortar os tempos do modelador): o plano do redesenho por partes em blocos.

Oráculo: o laço figura a figura de sempre (`_plano_figura_a_figura`, o de IU.F122), rodado no mesmo estado da vista
antes do plano em blocos. Em cada redesenho de uma série de comandos (mover pilar e viga, vértice, apagar, desfazer,
refazer, zoom, elemento sujo como o do grip, vizinhos ligados), o plano em blocos, aberto figura a figura, tem de dar as
mesmas figuras, chaves, valores e segmentos mantidos, e tirar da cena os mesmos itens. E a planta tem de ficar igual à
desenhada inteira (o retrato do MS.2).
"""
from __future__ import annotations

from pathlib import Path

import pytest

EXEMPLO = Path(__file__).resolve().parents[1] / "exemplos" / "Edificio-exemplo-completo.estr"


@pytest.fixture(scope="module")
def obra():
    if not EXEMPLO.exists():
        pytest.skip("edifício-modelo ausente")
    from estructo.modelo import arquivo
    return arquivo.abrir(str(EXEMPLO))


def _aberto(plano, visiveis, segs) -> list:
    """O plano figura a figura: cada bloco `("b", início, fim)` são os segmentos início:fim, um para cada figura."""
    saida = []
    for op in plano:
        if op[0] == "b":
            for k in range(op[1], op[2]):
                f = visiveis[len(saida)]
                saida.append((f, segs[k][0], segs[k][1], segs[k]))
        else:
            saida.append(op[1:])
    return saida


def _conferir_planos(vista, monkeypatch) -> dict:
    """Troca `_plano_em_blocos` por um que confere com o laço figura a figura; conta os planos em blocos."""
    from estructo_ui.planta.desenho import DesenhoPlantaMixin
    original = DesenhoPlantaMixin._plano_em_blocos
    conta = {"blocos": 0, "conferidos": 0}

    def conferido(self, visiveis, partes, apoios_iguais, partes_iguais):
        tirados_laco, tirados_blocos = [], []
        self._tirar_itens = lambda itens: tirados_laco.append(id(itens))
        try:
            laco = self._plano_figura_a_figura(visiveis, partes, apoios_iguais, partes_iguais)
            self._tirar_itens = lambda itens: tirados_blocos.append(id(itens))
            plano = original(self, visiveis, partes, apoios_iguais, partes_iguais)
        finally:
            del self._tirar_itens
        if plano is not None:
            conta["blocos"] += any(op[0] == "b" for op in plano)
            aberto = _aberto(plano, visiveis, partes["figuras"])
            assert len(aberto) == len(laco)
            for a, b in zip(aberto, laco):
                assert a[0] is b[0] and a[1] == b[1] and a[2] == b[2] and a[3] is b[3]
            assert sorted(tirados_blocos) == sorted(tirados_laco)
        conta["conferidos"] += 1
        if plano is None:
            return None
        segs = partes["figuras"]
        # tira de verdade o que o plano tira (o mesmo do laço, conferido acima)
        por_id = {id(s[2]): s[2] for s in segs}
        for ident in tirados_blocos:
            self._tirar_itens(por_id[ident])
        return plano
    monkeypatch.setattr(DesenhoPlantaMixin, "_plano_em_blocos", conferido)
    return conta


def test_plano_em_blocos_igual_ao_laco(qtbot, obra, monkeypatch):
    from estructo.modelo import comandos as cm
    from estructo_ui.planta import VistaPlanta
    from test_planta_por_partes_ms2 import _desenhada_inteira, _pavimento_cheio, _retrato
    ed = obra.edificios[0]
    pav = _pavimento_cheio(ed)
    h = cm.Historico(obra)
    vista = VistaPlanta(None)
    qtbot.addWidget(vista)
    vista.resize(1200, 800)
    vista.show()
    vista.carregar(ed, pav.id)
    conta = _conferir_planos(vista, monkeypatch)
    pilares = [p for p in ed.pilares if any(f.elemento_id == p.id and f.camada == "ativo" for f in vista.figuras)]
    viga = pav.vigas[len(pav.vigas) // 2]
    outra = pav.vigas[len(pav.vigas) // 3]
    pilar = pilares[len(pilares) // 2]

    def executar(*difs):
        for dif in difs:
            try:
                return vista.aplicar(h.executar(dif))
            except cm.ComandoRecusado:
                continue
        raise AssertionError("nenhum comando aceito")

    def sujo_e_redesenho():                 # o grip marca a viga mexida (o 1º quadro a desenhou sozinha)
        vista.marcar_sujo(outra.id)
        vista.redesenhar()
    passos = [
        lambda: vista.redesenhar(),
        lambda: vista.aplicar(h.executar(cm.mover(ed, [pilar.id], 0.05, 0.0))),
        lambda: executar(*(cm.mover(ed, [viga.id], dx, dy) for dx, dy in ((0.0, 0.03), (0.03, 0.0), (0.0, -0.03)))),
        sujo_e_redesenho,
        lambda: vista.aplicar(h.desfazer()),
        lambda: vista.aplicar(h.refazer()),
        lambda: vista.aplicar(h.executar(cm.mover_vertice(ed, viga.id, 0, (viga.pontos[0][0] + 0.03,
                                                                             viga.pontos[0][1]), pav.id))),
        lambda: vista.aplicar(h.executar(cm.apagar(ed, [viga.id]))),      # figuras a menos
        lambda: vista.aplicar(h.desfazer()),                               # figuras a mais
        lambda: (vista._aplicar_escala(vista._escala * 1.7), vista.redesenhar()),
        lambda: vista.aplicar(h.desfazer()),
    ]
    for k, passo in enumerate(passos):
        passo()
        assert vista._partes is not None, f"passo {k}"
        inteira = _desenhada_inteira(vista)
        qtbot.addWidget(inteira)
        assert _retrato(vista) == _retrato(inteira), f"passo {k}"
    assert conta["blocos"] >= len(passos) - 1          # todos em blocos (o 1º pode vir sem as marcas)


def test_plano_em_blocos_com_vizinhos(qtbot, obra, monkeypatch):
    """Com os vizinhos ligados, as figuras deles passam pelo laço (o valor lê as linhas visíveis)."""
    from estructo.modelo import comandos as cm
    from estructo_ui.planta import VistaPlanta
    from test_planta_por_partes_ms2 import _retrato
    ed = obra.edificios[0]
    pav = max(ed.pavimentos[1:], key=lambda p: len(p.vigas)) if len(ed.pavimentos) > 1 else ed.pavimentos[0]
    h = cm.Historico(obra)
    vista = VistaPlanta(None)
    qtbot.addWidget(vista)
    vista.resize(1200, 800)
    vista.show()
    vista.vizinhos = "Abaixo e acima"
    vista.carregar(ed, pav.id)
    conta = _conferir_planos(vista, monkeypatch)
    viga = pav.vigas[len(pav.vigas) // 2]
    for dx in (0.04, -0.04):
        try:
            vista.aplicar(h.executar(cm.mover(ed, [viga.id], dx, 0.0)))
        except cm.ComandoRecusado:
            continue
        inteira = VistaPlanta(None)
        qtbot.addWidget(inteira)
        inteira.resize(vista.width(), vista.height())
        inteira._aplicar_escala(vista._escala)
        inteira.selecao = frozenset(vista.selecao)
        inteira.vizinhos = vista.vizinhos
        inteira.carregar(vista.edificio, vista.pavimento_ativo, enquadrar=False)
        assert _retrato(vista) == _retrato(inteira)
    assert conta["blocos"] >= 1
    assert any(f.camada != "ativo" for f in vista.figuras)


def test_chave_repetida_volta_ao_laco(qtbot, obra):
    """Segmentos com a mesma chave no desenho anterior: a fila dela muda o plano, o laço de sempre decide."""
    from estructo_ui.planta import VistaPlanta
    ed = obra.edificios[0]
    vista = VistaPlanta(None)
    qtbot.addWidget(vista)
    vista.carregar(ed, ed.pavimentos[0].id)
    partes = vista._partes
    assert partes is not None and partes.get("marcas") is not None
    objetos, lentos, chaves, contagens, prefixo = partes["marcas"]
    partes["marcas"] = (objetos, lentos, [chaves[0]] * len(chaves), contagens, prefixo)
    assert vista._plano_em_blocos(vista.figuras, partes, True, lambda _l: True) is None
