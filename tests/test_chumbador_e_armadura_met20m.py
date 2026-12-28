"""MET.20m: o chumbador contra a armadura da fundação (D-3553). Oráculos à mão: chumbador de 1" (raio 12,7 mm) e barra de 12,5 com as nervuras
(1,15 × 12,5 / 2 = 7,19 mm): os eixos precisam de 19,89 mm."""
import pytest

from estructo import avisos as av
from estructo.aplicacoes import blocos_do_modelo as bdm
from estructo.aplicacoes import sapata as sa
from estructo.aplicacoes import sapata_desenho as sd
from estructo.colisao import barra3d as b3
from estructo.colisao import chumbadores as ch
from estructo.fundacoes.placa_de_base import Placa
from estructo.modelo import pecas_soldadas as ps
from tests.test_placa_na_prancha_met20l import _blocos, _sapata, _textos, com_placas, galpao

LIMITE = 12.7 + 1.15 * 12.5 / 2


def _placa(tipo=ps.QUIMICO, raio=0.0):
    """Dois chumbadores em x = ±150 mm, com 460 mm dentro do concreto."""
    return Placa(((-0.2, -0.1), (0.2, -0.1), (0.2, 0.1), (-0.2, 0.1)), ((-0.15, 0.0), (0.15, 0.0)), 25.0, 50.0, 25.4, '1"', 460.0, 180.0, tipo, raio)


def _barra(p, q, marca=1):
    return b3.Barra3D(f"N{marca}#1", (p, q), bitola=12.5, marca=marca)


def _em_x(y, z, marca=1):
    """Barra em mm, ao longo de x."""
    return _barra((-1.0, y / 1000, z / 1000), (1.0, y / 1000, z / 1000), marca)


def _em_y(x, z, marca=1):
    return _barra((x / 1000, -1.0, z / 1000), (x / 1000, 1.0, z / 1000), marca)


def _conferir(*barras, placa=None, h=0.8, c=0.04):
    return ch.conferir(barras, placa or _placa(), h, c)


def test_haste_contra_a_barra_a_mao():
    """Concreto de 80 cm: a haste vai de z = 340 a 800. A 15 mm do eixo, faltam 4,89 mm; a 20, passa."""
    r = _conferir(_em_x(15.0, 600.0), _em_x(20.0, 600.0, marca=2))
    assert r.marcas == (1,) and r.falta == pytest.approx(LIMITE - 15.0) and r.nomes == "N1" and r.sobra is None
    assert not _conferir(_em_x(0.0, 340.0 - 1.15 * 12.5 / 2 - 1.0)), "barra embaixo da ponta do chumbador"
    assert _conferir(_em_x(0.0, 600.0), _em_y(150.0, 500.0, marca=3), _em_y(-140.0, 700.0, marca=4)).nomes == "N1, N3 e N4"


def test_chapa_da_ponta():
    """Chapa de 4 d = 101,6 mm com o meio em 340 + 25,4 + 4,75 = 370,15: pega a barra a 45 mm do chumbador, que a haste sozinha não pega. Por cima, a
    barra passa a partir de 4,75 + 7,19 = 11,94 mm do meio da chapa."""
    na_chapa = _em_x(45.0, 370.15)
    assert _conferir(na_chapa, placa=_placa(ps.COM_PLACA)) and not _conferir(na_chapa)
    assert not _conferir(_em_x(45.0, 370.15 + 12.2), placa=_placa(ps.COM_PLACA)) and _conferir(_em_x(45.0, 370.15 + 11.5), placa=_placa(ps.COM_PLACA))
    assert not _conferir(_em_x(50.8 + 7.2, 370.15), placa=_placa(ps.COM_PLACA))


def test_gancho_em_j():
    """Raio de 76,2 mm: o centro da volta fica a 150 − 76,2 = 73,8 do meio, a 340 + 12,7 + 76,2 = 428,9 de altura. No centro cabe a barra; no fundo da
    volta (352,7) e na outra perna (x = −2,4) não."""
    p = _placa(ps.GANCHO, 0.0762)
    assert not _conferir(_em_y(73.8, 428.9), placa=p)
    assert _conferir(_em_y(73.8, 352.7), placa=p).falta == pytest.approx(LIMITE, abs=0.6)
    assert _conferir(_em_y(-2.4 + 10.0, 440.0), placa=p) and not _conferir(_em_y(-2.4 + 10.0, 440.0))


def test_chumbador_longo_demais():
    assert _conferir(h=0.50).sobra is None                                     # sobram 40 mm, o cobrimento
    assert _conferir(h=0.48).sobra == pytest.approx(20.0) and _conferir(h=0.48).na_prancha == ["ATENÇÃO: CHUMBADOR LONGO DEMAIS"]


def _documentos(g):
    docs = [sd.documento(sa.detalhar(_sapata(g)))]
    docs[0].nome = "S1"
    for b in _blocos(g):
        arm, documento = bdm._armar(b)
        docs.append(documento(b, arm))
    return docs


def test_central_e_prancha_dizem_o_mesmo():
    """Embutimento de 46 cm na sapata de 60: a chapa da ponta não chega à malha de baixo. Com 58 cm, a chapa fica entre 45 e 55 mm do fundo e cruza a N2
    (eixo a 30 + 12,5 + 6,25 = 48,75 mm, a 184 − 140 = 44 mm do chumbador, menos que os 50,8 dela); a N1, a 36,25 mm do fundo, passa por baixo."""
    curto, longo = com_placas(), com_placas(embutimento=580.0)
    for g, avisa in ((curto, False), (longo, True)):
        [doc, *_blocos_] = docs = _documentos(g)
        g.e.documentos = docs
        t = [x for x in _textos(doc) if x.startswith("ATENÇÃO")]
        dela = [a for a in ch.avisos_da_central(g.projeto, g.e) if a.elemento_id == g.e.pavimentos[0].sapatas[0].id]
        assert bool(t) == bool(dela) == avisa
        assert all(a.codigo == "CHB-01" and a.gravidade == av.AVISO and a.origem == av.DETALHES for a in ch.avisos_da_central(g.projeto, g.e))
    assert t == ["ATENÇÃO: CHUMBADOR BATE EM N2", "ATENÇÃO: CHUMBADOR LONGO DEMAIS"]
    assert "armadura N2" in dela[0].mensagem and "sobram 20 mm" in dela[1].mensagem
    central = av.montar_central(longo.projeto, longo.e)
    assert [a for a in central.avisos(origem=av.DETALHES) if a.codigo == "CHB-01"]


def test_a_armadura_nao_muda_por_causa_do_chumbador():
    """O aviso não mexe nas barras: as mesmas posições com e sem a placa."""
    com, sem = com_placas(embutimento=580.0), galpao()
    pos = lambda g: [(p.nome, p.phi, p.quantidade, p.reta, p.perna, p.coordenadas) for p in sa.detalhar(_sapata(g)).posicoes]  # noqa: E731
    assert pos(com) == pos(sem)
    pecas = lambda g: [[(q.marca, q.familia, q.bitola, q.quantidade, q.trechos) for q in bdm._armar(b)[0].pecas] for b in _blocos(g)]  # noqa: E731
    assert pecas(com) == pecas(sem)


def test_sem_placa_nao_ha_o_que_avisar():
    g = galpao()
    g.e.documentos = _documentos(g)
    assert ch.avisos_da_central(g.projeto, g.e) == []
