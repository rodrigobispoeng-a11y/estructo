"""IU.F109 (15/12/2026, comandos ≤ 50 ms): no 1º quadro do apagar viga, as vigas vizinhas que o comando só muda na
lista de apoios (a viga apagada saía dos apoios delas) ficam como estão e se refazem na 2ª etapa, com a planta inteira.
Oráculos: os itens visíveis das vizinhas no 1º quadro são os mesmos objetos de antes; depois da 2ª etapa a planta é
igual à desenhada inteira (retrato do MS.2 de uma vista nova)."""
from __future__ import annotations

from tests.test_duas_etapas_iu_f105 import _igual_a_inteira, _visiveis, montado  # noqa: F401 (fixture)


def test_vizinhas_so_com_apoios_ficam_ate_a_2a_etapa(qtbot, montado):  # noqa: F811
    ed, pav, vista, h, cm = montado
    from estructo.modelo.contorno_lajes import ajustar_lajes
    from estructo.geometria import poligonos as pg
    alvo = dif = None
    for a in pav.vigas:                             # B com a ponta sobre A: A vira apoio de B (como no TQS)
        for b in pav.vigas:
            if b is a or len(a.pontos) != 2:
                continue
            if pg.distancia_ponto_segmento(b.pontos[0], a.pontos[0], a.pontos[1]) < 1e-6:
                b.apoios = [a.id] + [x for x in b.apoios if x != a.id]
                d = ajustar_lajes(ed, cm.apagar(ed, [a.id], propagar=True))
                tipos = {e.tipo for e in (*d.criados, *d.alterados, *d.apagados)}
                if tipos <= {"Viga", "Laje"} and any(e.tipo == "Viga" and vista._so_apoios(e) for e in d.alterados):
                    alvo, dif = a, d
                    break
        if alvo is not None:
            break
    assert alvo is not None
    vista.carregar(ed, pav.id)
    vista.enquadrar()
    qtbot.wait(50)
    vizinhas = {e.id for e in dif.alterados if e.tipo == "Viga" and vista._so_apoios(e)}
    itens_vizinhas = {i for i in vista._itens_dos_ids(vizinhas) if i.isVisible()}
    assert itens_vizinhas
    feita = h.executar(dif)
    vista.aplicar(feita)
    assert vista._etapa2_pendente
    assert itens_vizinhas <= _visiveis(vista)       # as mesmas, sem refazer
    assert not any(i.isVisible() for i in vista._itens_dos_ids({alvo.id}))   # a apagada saiu
    qtbot.waitUntil(lambda: not vista._etapa2_pendente, timeout=2000)
    _igual_a_inteira(vista)


def test_so_apoios_confere_os_outros_campos(montado):  # noqa: F811
    import copy
    ed, pav, vista, h, cm = montado
    from estructo.modelo.comandos import Entrada
    v = pav.vigas[0]
    d = copy.deepcopy(v)
    d.apoios = list(d.apoios)[:-1] if d.apoios else ["x"]
    assert vista._so_apoios(Entrada(v.id, "Viga", pav.id, antes=v, depois=d))
    d.b = v.b + 0.05
    assert not vista._so_apoios(Entrada(v.id, "Viga", pav.id, antes=v, depois=d))
