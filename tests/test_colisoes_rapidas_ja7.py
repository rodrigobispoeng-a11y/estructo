"""JA.7 (15/12/2026): a verificação de colisões dos ferros em 3D só pergunta `intervalos_dentro`, `faces` e os furos
de cada face a quem está perto (caixas inchadas de folga muito acima das tolerâncias). Oráculo: a mesma verificação
com os filtros desligados (todo hospedeiro, todo vizinho e todo furo), como era antes; as ocorrências têm de sair
iguais, na mesma ordem e com os mesmos números."""
import dataclasses

import numpy as np
import pytest

from estructo.aplicacoes import laje_desenho as ld
from estructo.colisao import colocacao as co
from estructo.colisao import hospedeiro as hp
from estructo.colisao import ocorrencias as oc

pytestmark = pytest.mark.usefixtures("linha_na_face_antes_d2304", "faixas_d444", "plastifica_face_ao_eixo")


def _cenas():
    from test_fatia_laje_continuidade import caso_duas
    proj, ed, _ter = caso_duas(carga=2.0, hv=0.6)
    docs, _av = ld.documentos(proj, ed)
    cenas = []
    for d in docs:
        c = co.do_documento(d)
        barras = list(c.barras)
        # cópias deslocadas para fora e para perto das faces: dão C3 e C5 de verdade
        for k, b in enumerate(barras[:12]):
            dz = (-0.02, 0.05, -0.3)[k % 3]
            dx = (0.0, 0.7, -0.15)[k % 3]
            pts = np.asarray(b.pontos, dtype=float) + np.array([dx, 0.0, dz])
            barras.append(dataclasses.replace(b, id=f"{b.id}#x{k}", pontos=[tuple(p) for p in pts]))
        cenas.append((barras, list(c.hospedeiros), tuple(c.contatos)))
    return cenas


def _sem_filtros(monkeypatch):
    monkeypatch.setattr(oc, "_perto", lambda caixas, a, b: list(range(len(caixas[0]))))
    monkeypatch.setattr(oc, "faces_externas", lambda hs, viz: [hp.faces(h, viz) for h in hs])
    monkeypatch.setattr(hp.Face, "_furos_perto", lambda self, q: list(self.furos))


def test_ocorrencias_iguais_as_sem_filtro(monkeypatch):
    cenas = _cenas()
    novas = [repr(oc.verificar(*c)) for c in cenas]
    _sem_filtros(monkeypatch)
    antigas = [repr(oc.verificar(*c)) for c in cenas]
    assert novas == antigas
    classes = {o.classe for c in cenas for o in oc.verificar(*c)}
    assert {"C3", "C5"} <= classes                      # o caso exercita cobrimento e barra fora do concreto


def test_caixa_contem_o_prisma():
    h = hp.Prisma("P", ((0, 0), (0.4, 0), (0.4, 0.2), (0, 0.2)), 3.0, origem=(1.0, 2.0, 0.5),
                  eixo_u=(0.0, 1.0, 0.0), eixo_v=(0.0, 0.0, 1.0))
    (lo,), (hi,) = oc._caixas([h])
    for q in h.contorno:
        for z in (0.0, 1.5, 3.0):
            p = np.array(h.global_((q[0], q[1], z)))
            assert np.all(lo < p) and np.all(p < hi)
    assert oc._perto(oc._caixas([h]), (0.0, 0.0, 0.0), (0.5, 0.5, 0.5)) == []
    assert oc._perto(oc._caixas([h]), (0.0, 2.1, 0.6), (5.0, 2.1, 0.6)) == [0]
