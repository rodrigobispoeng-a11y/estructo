"""D-2945: o nó do apoio G11 alguns micrômetros fora da face do pilar (P36 da OBRA-10 limpa, pilar a 45° com a planta
gravada em cm: 1,004 µm) ficava sem a corda do pilar, sem mola, e o solver bloqueava a grelha das plantas inteiras.

Oráculo: 3 µm não mudam a mola; os coeficientes são os do nó na face, a menos de 1e-4 relativo (a mola vai com d³, e
3·3e-6/0,20 = 4,5e-5). A 1 mm o nó não é o da face, e a mola continua sem fórmula, como antes."""
from __future__ import annotations

import pytest

from estructo.analitico import grelha as gr
from tests.test_grelha_g11_canto_lp9 import caso

CLASSE = next(c for c in vars(gr).values() if isinstance(c, type) and hasattr(c, "molas_g11"))


def _molas(monkeypatch, afastar: float):
    """Coeficientes das molas G11 com os nós das faces afastados do centro do pilar."""
    original, saida = CLASSE.molas_g11, {}

    def molas(self):
        for no, (_pilar, poli) in self._g11_pilar.items():
            cx, cy = (sum(q[k] for q in poli) / len(poli) for k in (0, 1))
            x, y, *z = self.nos[no]["xyz"]
            faces = (min(q[1] for q in poli), max(q[1] for q in poli))
            vertical = [b for b in self.barras if b.tipo == "grelha_laje" and no in (b.no_i, b.no_j)
                        and abs(self.nos[b.no_i]["xyz"][0] - self.nos[b.no_j]["xyz"][0]) <= 1e-9]
            if len(vertical) == 1 and abs(x - cx) < 0.09 and min(abs(y - f) for f in faces) <= 1e-9:
                self.nos[no]["xyz"] = (x, y + (afastar if y > cy else -afastar), *z)
                saida[no] = (_pilar.nome, round(x, 3), round(y, 3))
        original(self)
        for no, chave in list(saida.items()):
            v = next((v for v in self.vinculos.values() if v.no == no), None)
            saida[chave] = {(a, b): k for a, b, k in v.mola_regra.coeficientes} if v is not None else None
            del saida[no]
    monkeypatch.setattr(CLASSE, "molas_g11", molas)
    proj, ed, cob = caso()
    s = gr.gerar(proj, ed, cob.id)
    monkeypatch.setattr(CLASSE, "molas_g11", original)
    return saida, [d for d in s.diagnosticos if d.codigo == "K3-G11-SEM-REGRA"]


def test_no_a_micrometros_da_face_tem_a_mesma_mola(monkeypatch):
    na_face, sem_regra = _molas(monkeypatch, 0.0)
    assert na_face and not sem_regra
    fora, sem_regra = _molas(monkeypatch, 3e-6)
    assert not sem_regra
    assert fora.keys() == na_face.keys()
    for no, molas in na_face.items():
        if molas is None:                        # a outra face da linha que atravessa o pilar: a mola fica numa só
            assert fora[no] is None
            continue
        for par, k in molas.items():
            assert fora[no][par] == pytest.approx(k, rel=1e-4, abs=1e-6 * max(map(abs, molas.values())))


def test_no_longe_da_face_continua_sem_mola(monkeypatch):
    _saida, sem_regra = _molas(monkeypatch, 1e-3)
    assert sem_regra
