"""VI.11e3t3: na planta de lajes, a chamada que sobra em cima de outra ganha linha de chamada até um lugar livre."""
from estructo.aplicacoes import laje_desenho as ld
from estructo.desenho import documento as dd
from estructo.desenho import ferro_desenho as fd

MM = 0.05                                         # 1:50


def _barra(x, y0=0.0, y1=0.95):
    f = fd.Ferro(pontos=[(x, y0), (x, y1)], bitola=8.0, marca=2, quantidade=4, comprimento_cm=95)
    f.faixa = [[x - 0.1, 0.5], [x + 0.1, 0.5], 0.09, 4]
    f.meio_chamada = f.meio_reta = [x, 0.5]
    return dd.ObjetoDesenho(nivel=ld.N_FERRO, ferro=f)


def _chamadas(o):
    rep = fd.representacao(o.ferro, MM * 1000.0, fd.FORMATO_LAJE)
    return [ld._caixa_do_texto(t, MM) for t in rep.textos if " N" in t.texto or "C/" in t.texto or "C=" in t.texto]


def _encostam(a, b):
    return any(ld._caixas_se_tocam(p, q) for p in _chamadas(a) for q in _chamadas(b))


def test_chamada_sobreposta_sai_para_lugar_livre():
    a, b = _barra(0.0), _barra(0.04)
    assert _encostam(a, b)
    ld._tirar_chamadas_sobre_textos([a, b], MM)
    assert not _encostam(a, b)
    assert a.ferro.chamada_externa is not None or b.ferro.chamada_externa is not None


def test_quem_nao_encosta_fica_como_estava():
    a, b = _barra(0.0), _barra(3.0)
    ld._tirar_chamadas_sobre_textos([a, b], MM)
    assert a.ferro.chamada_externa is None and b.ferro.chamada_externa is None
