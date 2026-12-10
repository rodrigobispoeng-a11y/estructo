"""TR.5c (D-1452): o divisor da inércia à flexão da viga («FLE f» do TQS, `Viga.divisor_flexao`) vale na grelha.

Oráculo: o .GRE do TQS V26 (OBRA-11, 02-SUPERIOR, FOR0004M.GRE, seção de barras), lido à mão:
- V904 «S2 60.0/35.0 … FAI FLE 0.01»: seção 22 com I = 0,2144 m⁴ = 100 × 0,60 × 0,35³ / 12 (0,002144);
- V120 «S1 30.0/50.0 … FAI FLE 0.20»: seção 17 com I = 0,01562 m⁴ = 5 × 0,30 × 0,50³ / 12 (0,003125).
Logo a grelha do TQS usa I / f. Sem «FLE» (as demais vigas: seção 7, 19/35, I = 0,19 × 0,35³ / 12 = 6,789E-4) o I fica
como está. No Estructo, o fator multiplica a inércia à flexão (2.º e 3.º termos do modificador «grelha»), como o
divisor de flexão do capitel (K.3d8c).
"""
import pytest

from tests.test_grelha_pavimento import _caso, _de_tipo, _gerar


def _fatores(s, viga_id):
    return {dict(b.modificadores)["grelha"][1:3] for b in _de_tipo(s, "grelha_viga")
            if b.origem[0].elemento_id == viga_id}


@pytest.mark.parametrize("divisor, fator", [(0.01, 100.0), (0.20, 5.0)])
def test_divisor_de_flexao_da_viga_na_grelha(divisor, fator):
    proj, ed, cob, _laje = _caso()
    v1 = next(v for v in cob.vigas if v.nome == "V1")
    v1.divisor_flexao = divisor
    s = _gerar(proj, ed, cob)
    assert s.erros == []
    fatores = _fatores(s, v1.id)
    assert len(fatores) == 1 and next(iter(fatores)) == pytest.approx((fator, fator), rel=1e-12)
    outras = {f for v in cob.vigas if v.nome != "V1" for f in _fatores(s, v.id)}
    assert outras == {(1.0, 1.0)}


def test_viga_sem_divisor_de_flexao_continua_igual():
    proj, ed, cob, _laje = _caso()
    s = _gerar(proj, ed, cob)
    assert all(dict(b.modificadores)["grelha"][1:3] == (1.0, 1.0) for b in _de_tipo(s, "grelha_viga"))
