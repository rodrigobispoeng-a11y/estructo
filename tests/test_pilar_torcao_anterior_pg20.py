"""PG.20 (29/11/2026, decisão do Eng. Rodrigo: «Sim, começar do anterior»): nas voltas da torção do pilar
retangular (U.10b2a) a busca do arranjo começa pelo arranjo da volta anterior; os mais leves continuam recusados,
com o motivo daquela volta. Oráculo: a busca completa desde o mais leve (a de antes), feita no próprio teste."""
from estructo.pilares.arranjos import menor_arranjo
from estructo.pilares.obliqua import METODO_CURVATURA

from test_pilar_arranjos import esf, lance


def test_volta_da_torcao_a_partir_da_anterior_escolhe_o_mesmo_arranjo():
    e = esf("C1", 900.0, 30.0, 8.0, -20.0, 6.0) + esf("C2", 700.0, 10.0, 25.0, -8.0, -18.0)
    kw = dict(metodo=METODO_CURVATURA, n_pontos_envoltoria=8, envoltoria_circunscrita=True)
    sem = menor_arranjo(lance(), e, 0.0, **kw)
    assert sem.recusados                                          # há arranjos mais leves para pular
    escolhidos = []
    for asl in (1.0e-4, 2.0e-4, 4.0e-4):                          # Asl/ue crescendo, como nas voltas
        torcao = {"C1": (asl, (0.12, 0.42))}
        completa = menor_arranjo(lance(), e, 0.0, torcao=torcao, **kw)
        rapida = menor_arranjo(lance(), e, 0.0, torcao=torcao, anterior=sem, **kw)
        assert rapida.arranjo == completa.arranjo
        assert [(v.secao, v.aproveitamento) for v in rapida.resultado.verificadas] == \
            [(v.secao, v.aproveitamento) for v in completa.resultado.verificadas]
        # os mesmos arranjos recusados; os pulados com o motivo da volta anterior
        assert [a for a, _m in rapida.recusados] == [a for a, _m in completa.recusados]
        pulados = [r for r in sem.recusados]
        assert list(rapida.recusados[:len(pulados)]) == pulados
        sem = rapida
        escolhidos.append(rapida.arranjo)
    assert len(set(escolhidos)) > 1                               # a torção muda o arranjo entre as voltas
