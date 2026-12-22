"""D-2564 (VI.11d2s, 22/12/2026): no Modelo VI, a viga que termina no pilar com o nó fora do centro usa a P1 própria.

Oráculo: superelemento FOR0003MSE.GRE e esforços do caso 9 («- VTN») da Transição, TQS V25 (só no material privado):
- EST-OP-TRANS-16, pilares de 40 e vigas 20 × 60: o nó da V7 no P3 fica em (12; 0,02) e o da V6 no P12 em (6; 11,98),
  2 cm fora do centro. Trabalham as ligações próprias: V7 5073 com 6,289 tf·m; V1 5053; V6 5072 com 7,051 tf·m;
- EST-OP-TRANS-5, pilares de 25: o nó da V7 fica no centro (12; 0) e a V1 entra nele (5200 da V1 com zero).
A distância é a do apoio efetivo da NBR 6118:2023, 14.6.2.4: 0,40/2 − 0,3·0,60 = 0,02 m; 0,25/2 < 0,18 → no centro.
Caso à mão: o arranjo da D-2440 (VT passa e V7 20 × 50 termina no P2), com o P2 de 30 (0,15 − 0,15 = 0) e de 40
(0,20 − 0,15 = 0,05 m)."""
import pytest

from tests import test_portico_vi_transicao_no_do_superelemento_d2440 as base


def _monta(monkeypatch, lado):
    original = base._pilar

    def pilar(ed, nome, *a, **k):
        if nome == "P2":
            k.update(b=lado, h=lado)
        return original(ed, nome, *a, **k)

    monkeypatch.setattr(base, "_pilar", pilar)
    return base._vi(True)


def _no_p2(vi, tra, nome):
    nos = {n.id: n for n in vi.nos}
    barras = [b for b in base._vigas(vi, tra, nome)
              if any(abs(nos[n].x - 6.0) < 1e-9 and abs(nos[n].y) < 1e-9 for n in (b.no_i, b.no_j))]
    no = next(n for n in (barras[0].no_i, barras[0].no_j) if abs(nos[n].x - 6.0) < 1e-9 and abs(nos[n].y) < 1e-9)
    return no, barras


def _ligacoes(vi, no):
    return [b for b in vi.barras if b.no_j == no and any(o.motivo == "vi_viga_p1_central" for o in b.origem)]


def test_no_fora_do_centro_cada_viga_com_a_p1_propria(monkeypatch):
    _s, vi, tra = _monta(monkeypatch, 0.40)
    c, vt = _no_p2(vi, tra, "VT")
    p, v7 = _no_p2(vi, tra, "V7")
    assert len(vt) == 2 and len(v7) == 1
    assert c != p                                        # a V7 não hospeda a VT
    assert len(base._molas(vi, p, v7)) == 1              # e segue com a mola P1 dela no pilar
    lig = _ligacoes(vi, c)                               # a VT: a do superelemento e a do pórtico, em paralelo
    assert len(lig) == 2 and len({b.secao_id for b in lig}) == 1 and {b.no_i for b in lig} == {p}
    off = next(o for o in vi.offsets if o.id == (v7[0].offset_i if v7[0].no_i == p else v7[0].offset_j))
    assert abs(off.vetor[1]) == pytest.approx(0.20 - 0.3 * 0.50)


def test_no_no_centro_a_viga_de_transicao_entra_no_da_outra(monkeypatch):
    _s, vi, tra = _monta(monkeypatch, 0.30)
    c, vt = _no_p2(vi, tra, "VT")
    assert _no_p2(vi, tra, "V7")[0] == c and base._molas(vi, c, vt) == []
    assert len({b.secao_id for b in _ligacoes(vi, c)}) == 2
