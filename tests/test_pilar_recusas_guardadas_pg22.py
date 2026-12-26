"""PG.22 (29/11/2026, «reduzir o tempo de processamento»): `menor_arranjo` guarda no processo o motivo de cada arranjo
recusado, pela impressão exata dos argumentos; a mesma chamada com outro filtro `aceita` (os lances refeitos pela
uniformização entre lances) não refaz a conta desses arranjos. Oráculo: a mesma chamada sem nada guardado."""
from estructo.pilares import arranjos as ar
from estructo.pilares.obliqua import METODO_CURVATURA

from test_pilar_arranjos import esf, lance


def _iguais(a, b):
    assert a.arranjo == b.arranjo and a.recusados == b.recusados
    assert [(v.secao, v.aproveitamento) for v in a.resultado.verificadas] == \
        [(v.secao, v.aproveitamento) for v in b.resultado.verificadas]


def test_refeito_com_filtro_igual_ao_sem_nada_guardado(monkeypatch):
    e = esf("C1", 900.0, 30.0, 8.0, -20.0, 6.0) + esf("C2", 700.0, 10.0, 25.0, -8.0, -18.0)
    kw = dict(metodo=METODO_CURVATURA, n_pontos_envoltoria=8, envoltoria_circunscrita=True,
              torcao={"C1": (1.0e-4, (0.12, 0.42))})
    ar._AVALIADOS.clear()
    pre = ar.menor_arranjo(lance(), e, 0.0, **kw)
    assert pre.recusados

    def mesma_bitola(x, phi=pre.arranjo.bitola_max_mm):
        return None if x.bitola_max_mm != phi else "filtro: outra bitola"

    def sem_guardar():
        ar._AVALIADOS.clear()
        monkeypatch.setattr(ar, "_avaliados", lambda *a: None)
        try:
            return ar.menor_arranjo(lance(), e, 0.0, aceita=mesma_bitola, **kw)
        finally:
            monkeypatch.undo()

    oraculo = sem_guardar()
    ar._AVALIADOS.clear()
    ar.menor_arranjo(lance(), e, 0.0, **kw)                       # a pré-seleção guarda as recusas
    contas = []
    from estructo.pilares import verificacao as vf
    orig = vf.verificar_arranjo                                   # uma chamada por arranjo verificado
    monkeypatch.setattr(vf, "verificar_arranjo", lambda *a, **k: contas.append(1) or orig(*a, **k))
    refeito = ar.menor_arranjo(lance(), e, 0.0, aceita=mesma_bitola, **kw)
    monkeypatch.undo()
    _iguais(refeito, oraculo)
    assert refeito.arranjo != pre.arranjo                         # o filtro muda o arranjo
    # só os arranjos ainda não recusados (e o que passa) foram verificados de novo
    novos = [a for a, _m in oraculo.recusados if a not in dict(pre.recusados) and mesma_bitola(a) is None]
    assert len(contas) == len(novos) + 1
    # argumentos diferentes (outra torção): nada aproveitado, mesmo resultado da conta completa
    kw2 = dict(kw, torcao={"C1": (4.0e-4, (0.12, 0.42))})
    com = ar.menor_arranjo(lance(), e, 0.0, **kw2)
    ar._AVALIADOS.clear()
    _iguais(com, ar.menor_arranjo(lance(), e, 0.0, **kw2))
