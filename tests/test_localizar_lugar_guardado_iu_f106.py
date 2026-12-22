"""IU.F106: `comandos.localizar` confere o lugar guardado do id antes da busca inteira. Oráculo: a busca inteira de
sempre (com os lugares guardados apagados), depois de cada comando, desfazer e refazer, para todos os ids."""
from __future__ import annotations

import random
from pathlib import Path

import pytest

EXEMPLO = Path(__file__).resolve().parents[1] / "exemplos" / "Edificio-exemplo-completo.estr"


def _todos_os_ids(ed) -> list:
    from estructo.modelo import comandos as cm
    from estructo.modelo.documentos_sob_demanda import ListaDocumentos, id_do_item, itens_crus
    ids = []
    for tipo in cm.DO_EDIFICIO:
        lista = getattr(ed, cm.LISTAS[tipo])
        ids += [id_do_item(x) for x in (itens_crus(lista) if isinstance(lista, ListaDocumentos) else lista)]
    for pav in ed.pavimentos:
        for tipo, nome in cm.LISTAS.items():
            if tipo not in cm.DO_EDIFICIO:
                ids += [x.id for x in getattr(pav, nome)]
    return ids


def _pela_busca_inteira(ed, ident):
    from estructo.modelo import comandos as cm
    guardados = dict(cm._LUGARES)
    cm._LUGARES.clear()
    try:
        tipo, pav, i, x = cm.localizar(ed, ident)
        return tipo, pav, i, id(x)
    finally:
        cm._LUGARES.clear()
        cm._LUGARES.update(guardados)


def test_lugar_guardado_igual_a_busca_inteira():
    if not EXEMPLO.exists():
        pytest.skip("edifício-modelo ausente")
    from estructo.modelo import arquivo
    from estructo.modelo import comandos as cm
    from estructo.modelo.contorno_lajes import ajustar_lajes
    obra = arquivo.abrir(str(EXEMPLO))
    ed = obra.edificios[0]
    h = cm.Historico(obra)
    sorteio = random.Random(15122026)
    conferidos = 0
    for passo in range(40):
        ids = _todos_os_ids(ed)
        for ident in ids:                         # todos pela memória (guarda os lugares) e conferidos pela busca
            tipo, pav, i, x = cm.localizar(ed, ident)
            assert (tipo, pav, i, id(x)) == _pela_busca_inteira(ed, ident)
            conferidos += 1
        pav = sorteio.choice([p for p in ed.pavimentos if p.vigas or p.lajes])
        acao = sorteio.random()
        try:
            if acao < 0.3 and h.desfazer_pilha:
                h.desfazer()
            elif acao < 0.4 and h.refazer_pilha:
                h.refazer()
            elif acao < 0.7:
                alvo = sorteio.choice(pav.vigas + pav.lajes)
                h.executar(ajustar_lajes(ed, cm.apagar(ed, [alvo.id], propagar=True)))
            else:
                alvo = sorteio.choice(pav.vigas or pav.lajes)
                h.executar(ajustar_lajes(ed, cm.mover(ed, [alvo.id], 0.0, 0.05)))
        except cm.ComandoRecusado:
            pass
        with pytest.raises(cm.ComandoRecusado):
            cm.localizar(ed, f"nao-existe-{passo}")
    assert conferidos > 1000
