"""M3, M4 e M6 (12/12/2026, Eng. Rodrigo: mover viga, pilar e laje no modelador sempre abaixo de 100 ms).

- M3a: as vigas do pavimento ativo refeitas só perto do que mudou (`planta._vigas_da_planta_guardadas`). Oráculo: a
  conta inteira (`planta._vigas_da_planta`) com o mesmo edifício, depois de cada comando.
- M3b: as cargas da planta guardadas por grupo (`CargasPlantaMixin._desenhar_cargas`). Oráculo: a mesma planta desenhada
  inteira numa vista nova (o retrato do teste MS.2: tipo, Z, dados, caixa, caneta, pincel e texto, na ordem).
- M4: o instantâneo do rollback só com os objetos da diferença; o comando recusado devolve o edifício igual, com os
  mesmos objetos.
- M6: o `problemas` logo depois do `validar_agora(logo_a_seguir=True)` não tira o retrato de novo.
"""
from __future__ import annotations

import copy

import pytest

from estructo import planta as pl
from test_planta_por_partes_ms2 import EXEMPLO, _desenhada_inteira, _pavimento_cheio, _retrato


@pytest.fixture()
def obra():
    if not EXEMPLO.exists():
        pytest.skip("edifício-modelo ausente")
    from estructo.modelo import arquivo
    return arquivo.abrir(str(EXEMPLO))


def _pilares_da_planta(ed, pav):
    return [p for p in ed.pilares if any(l.pavimento_id == pav.id for l in p.lances)]


def _aceito(h, *difs):
    from estructo.modelo import comandos as cm
    for dif in difs:
        try:
            return h.executar(dif)
        except cm.ComandoRecusado:
            continue
    raise AssertionError("nenhum comando aceito")


def _copias_lado_a_lado(h, ed, pav):
    """A planta do modelo tem 8 vigas: com 4 cópias lado a lado (40 vigas) a vizinhança de um comando é bem menor."""
    from estructo.modelo import comandos as cm
    ids = [v.id for v in pav.vigas] + [p.id for p in _pilares_da_planta(ed, pav)]
    xs = [q[0] for v in pav.vigas for q in v.pontos]
    h.executar(cm.matriz(ed, ids, max(xs) - min(xs) + 5.0, 4, 0.0, 1))


def test_vigas_por_partes_iguais_a_conta_inteira(obra, monkeypatch):
    """Depois de cada comando, as vigas por partes = a conta inteira; e a conta por partes roda com MENOS vigas que a
    planta (prova de que só a vizinhança foi refeita)."""
    from estructo.modelo import comandos as cm
    monkeypatch.setenv("ESTRUCTO_CONFERIR_PLANTA", "0")
    ed = obra.edificios[0]
    pav = _pavimento_cheio(ed)
    h = cm.Historico(obra)
    _copias_lado_a_lado(h, ed, pav)
    pl._VIGAS_GUARDADAS.clear()
    tamanhos = []
    original = pl._vigas_da_planta

    def contar(pavimento, pilares, **kw):
        tamanhos.append(len(pavimento.vigas))
        return original(pavimento, pilares, **kw)
    monkeypatch.setattr(pl, "_vigas_da_planta", contar)

    def conferir():
        tamanhos.clear()
        figuras = [f for f in pl.figuras_da_planta(ed, pav.id) if f.camada == "ativo" and f.tipo == "Viga"]
        partes = list(tamanhos)
        pilares = pl._figuras_pilares(ed, pav)
        assert figuras == original(pav, pilares)
        return partes
    conferir()                                        # a primeira vez é inteira e guarda
    pilar = _pilares_da_planta(ed, pav)[0]
    viga = pav.vigas[len(pav.vigas) // 2]
    parciais = 0
    passos = [lambda: h.executar(cm.mover(ed, [pilar.id], 0.05, 0.0)),
              lambda: _aceito(h, *(cm.mover(ed, [viga.id], dx, dy) for dx, dy in ((0.0, 0.03), (0.03, 0.0)))),
              lambda: h.desfazer(), lambda: h.refazer(),
              lambda: h.executar(cm.alterar(ed, viga.id, b=round(viga.b + 0.05, 3))),
              lambda: h.executar(cm.apagar(ed, [viga.id])), lambda: h.desfazer(), lambda: h.desfazer()]
    for passo in passos:
        passo()
        partes = conferir()
        if partes and partes[0] < len(pav.vigas):
            parciais += 1
    assert parciais >= len(passos) // 2


def test_vigas_sem_mudanca_voltam_as_mesmas(obra, monkeypatch):
    monkeypatch.setenv("ESTRUCTO_CONFERIR_PLANTA", "0")
    ed = obra.edificios[0]
    pav = _pavimento_cheio(ed)
    pl._VIGAS_GUARDADAS.clear()
    a = [f for f in pl.figuras_da_planta(ed, pav.id) if f.tipo == "Viga" and f.camada == "ativo"]
    b = [f for f in pl.figuras_da_planta(ed, pav.id) if f.tipo == "Viga" and f.camada == "ativo"]
    assert all(x is y for x, y in zip(a, b)) and len(a) == len(b)


def test_conferencia_acusa_diferenca(obra, monkeypatch):
    """Com ESTRUCTO_CONFERIR_PLANTA=1, a conta por partes que não bate com a inteira levanta o erro."""
    from dataclasses import replace
    from estructo.modelo import comandos as cm
    monkeypatch.setenv("ESTRUCTO_CONFERIR_PLANTA", "1")
    ed = obra.edificios[0]
    pav = _pavimento_cheio(ed)
    h = cm.Historico(obra)
    _copias_lado_a_lado(h, ed, pav)
    pl._VIGAS_GUARDADAS.clear()
    pl.figuras_da_planta(ed, pav.id)
    original = pl._vigas_perto_do_que_mudou

    def errada(*a, **k):
        saida = original(*a, **k)
        return None if saida is None else [replace(saida[0], titulo="XXX"), *saida[1:]]
    monkeypatch.setattr(pl, "_vigas_perto_do_que_mudou", errada)
    h.executar(cm.mover(ed, [_pilares_da_planta(ed, pav)[0].id], 0.05, 0.0))
    with pytest.raises(AssertionError):
        pl.figuras_da_planta(ed, pav.id)


def test_cargas_guardadas_por_grupo_igual_a_desenhada_inteira(qtbot, obra):
    from estructo.modelo import comandos as cm
    from estructo.modelo.elementos import CargaAplicada
    from estructo_ui.planta import VistaPlanta
    ed = obra.edificios[0]
    pav = _pavimento_cheio(ed)
    h = cm.Historico(obra)
    vigas = pav.vigas[:2]
    for v in vigas:                                    # duas vigas carregadas (grupos próprios)
        h.executar(cm.alterar(ed, v.id, cargas=[*v.cargas, CargaAplicada(valor=10.0)]))
    vista = VistaPlanta(None)
    qtbot.addWidget(vista)
    vista.resize(1200, 800)
    vista.show()
    vista.carregar(ed, pav.id)
    vista.redesenhar()                                 # o 1º redesenho por partes guarda os grupos
    assert vista._cargas_guardadas is not None

    def itens_da_viga(vid):
        return [i for k, itens in vista.itens_desenho.items() if k.startswith(vid) for i in itens]
    antes = {v.id: itens_da_viga(v.id) for v in vigas}
    assert all(antes.values())
    pilar = _pilares_da_planta(ed, pav)[0]
    vista.aplicar(h.executar(cm.mover(ed, [pilar.id], 0.05, 0.0)))
    assert all(itens_da_viga(v.id) == antes[v.id] for v in vigas)        # os mesmos itens voltaram
    inteira = _desenhada_inteira(vista)
    qtbot.addWidget(inteira)
    assert _retrato(vista) == _retrato(inteira)
    vista.aplicar(_aceito(h, *(cm.mover(ed, [vigas[0].id], dx, dy) for dx, dy in ((0.0, 0.03), (0.03, 0.0)))))
    assert itens_da_viga(vigas[0].id) != antes[vigas[0].id]             # o grupo que mudou foi refeito
    assert itens_da_viga(vigas[1].id) == antes[vigas[1].id]
    inteira = _desenhada_inteira(vista)
    qtbot.addWidget(inteira)
    assert _retrato(vista) == _retrato(inteira)
    vista.aplicar(h.desfazer())
    inteira = _desenhada_inteira(vista)
    qtbot.addWidget(inteira)
    assert _retrato(vista) == _retrato(inteira)


def test_instantaneo_so_da_diferenca_e_rollback_igual(obra):
    from estructo.modelo import comandos as cm
    ed = obra.edificios[0]
    pav = _pavimento_cheio(ed)
    viga = pav.vigas[0]
    dif = cm.mover(ed, [viga.id], 0.1, 0.0)
    listas, campos = cm._instantaneo(ed, dif)
    assert [obj for obj, _v in campos] == [viga]
    assert len(listas) == len(cm._containers(ed))
    _l, todos = cm._instantaneo(ed)
    assert len(todos) > 10 * len(campos)
    # comando recusado: o edifício volta com os mesmos objetos e os mesmos valores
    h = cm.Historico(obra)
    pontos, objetos = list(viga.pontos), [list(lista) for lista in cm._containers(ed)]
    ruim = cm.Diferenca("estraga", ed.id, alterados=(cm.Entrada(viga.id, "Viga", pav.id, antes=copy.deepcopy(viga),
                                                                depois=copy.deepcopy(viga)),))
    ruim.alterados[0].depois.pontos = [(float("nan"), 0.0), (1.0, 0.0)]
    with pytest.raises(cm.ComandoRecusado):
        h.executar(ruim)
    assert viga.pontos == pontos
    assert all(a == b and all(x is y for x, y in zip(a, b)) for a, b in zip(objetos, cm._containers(ed)))


def test_instantaneo_completo_com_titulos_e_cotas(obra):
    from estructo.modelo import comandos as cm
    ed = obra.edificios[0]
    pav = next((p for p in ed.pavimentos if p.desenhos), None)
    if pav is None:
        pytest.skip("sem desenhos no modelo")
    d = pav.desenhos[0]
    dif = cm.mover(ed, [d.id], 0.1, 0.0)
    _listas, campos = cm._instantaneo(ed, dif)
    _l, todos = cm._instantaneo(ed)
    assert len(campos) == len(todos)


def test_problemas_logo_depois_do_validar_agora_sem_retrato(obra, monkeypatch):
    from estructo.modelo import comandos as cm
    h = cm.Historico(obra)
    chamadas = []
    original = cm._retrato
    monkeypatch.setattr(cm, "_retrato", lambda *a, **k: chamadas.append(1) or original(*a, **k))
    h.validar_agora(logo_a_seguir=True)
    assert len(chamadas) == 1
    assert h.problemas() is not None and len(chamadas) == 1        # a primeira vez não confere de novo
    assert h.problemas() is not None and len(chamadas) == 2        # a segunda confere
    h.validar_agora()
    assert h.problemas() is not None and len(chamadas) == 4        # sem o aviso, confere como antes
