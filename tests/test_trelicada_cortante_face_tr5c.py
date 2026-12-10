"""TR.5c (D-1452): cortante das vigotas verificado em cada apoio, com o VSd das seções da NBR 6118:2023.

- 19.4.1 (laje sem armadura transversal): VSd a d da face do apoio ≤ VRd1;
- com a treliça colaborando (19.4.2 → 17.4.1.2.1): a) cortante da carga distribuída constante da face até d/2;
  b) carga concentrada a a ≤ 2d do eixo do apoio reduzida por a/(2d); a biela (VRd2) com o V na face.

Oráculo: cálculo à mão numa linha de grelha sintética (cortante linear dado), passo a passo em cada teste."""
from dataclasses import dataclass, field

import pytest

from estructo.analitico import combinacoes as cm
from estructo.fundacoes.blocos import cargas as cb
from estructo.lajes import esforcos as es
from estructo.lajes import trelicada as tl

TR = tl.trelica_do_nome("TR12645")
SEC = tl.SecaoVigota(bw=0.09, bw_inferior=0.09, h=0.16, hf=0.04, bf=0.49, intereixo=0.49, area_por_metro=0.0)
COB = 0.025
D = 0.1325                       # 0,16 − (0,025 + 0,005/2)


# --- verificação de uma vigota ------------------------------------------------------------------------------------
def test_vrd1_com_o_v_a_d_da_face_ignora_o_pico_junto_do_apoio():
    """V a d da face 8 kN < VRd1; o V na face (40 kN, carga a 3 cm do apoio) não entra na 19.4.1."""
    vig = tl.dimensionar_vigota(5.0, 8.0, SEC, TR, 25.0, COB, m_no_v=-3.0, tolerancia_ln=0.10, v_face=40.0)
    assert vig.v == pytest.approx(8.0) and vig.v < vig.vrd1
    assert vig.ok and vig.vrd_trelica == 0.0 and not vig.avisos


def test_com_a_trelica_v_a_d_meios_contra_vrd3_e_v_na_face_contra_vrd2():
    vrd3, vrd2 = tl.vrd_com_trelica(SEC, TR, D, 25.0)          # 15,04 e 51,7 kN (teste TR.5b)
    base = dict(m_no_v=-3.0, tolerancia_ln=0.10)
    # V a d acima do VRd1; V a d/2 ≤ VRd3; V na face acima do VRd3 mas ≤ VRd2: passa (17.4.1.2.1 a)
    ok = tl.dimensionar_vigota(5.0, 14.0, SEC, TR, 25.0, COB, v_face=vrd3 + 5.0, v_meio_d=vrd3 - 0.5, **base)
    assert ok.v > ok.vrd1 and ok.vrd3 == pytest.approx(vrd3) and ok.vrd2 == pytest.approx(vrd2) and ok.ok
    # V a d/2 acima do VRd3: não passa
    assert not tl.dimensionar_vigota(5.0, 14.0, SEC, TR, 25.0, COB, v_face=vrd3 + 5.0, v_meio_d=vrd3 + 0.5,
                                     **base).ok
    # V na face acima do VRd2 (a biela não tem redução): não passa
    assert not tl.dimensionar_vigota(5.0, 14.0, SEC, TR, 25.0, COB, v_face=vrd2 + 1.0, v_meio_d=vrd3 - 0.5,
                                     **base).ok
    # sem v_face/v_meio_d: o próprio V, como antes (TR.5b)
    assert tl.dimensionar_vigota(5.0, vrd3 - 0.1, SEC, TR, 25.0, COB, **base).ok


# --- esforço de cada apoio na linha da grelha -----------------------------------------------------------------------
@dataclass(frozen=True)
class _Orig:
    elemento_id: str
    motivo: str


@dataclass(frozen=True)
class _Barra:
    id: str
    no_i: str
    no_j: str
    motivo: str = "malha_x"
    tipo: str = "grelha_laje"
    largura_tributaria: float = 0.5
    laje: str = "L1"

    @property
    def origem(self):
        return (_Orig(self.laje, self.motivo),)


@dataclass(frozen=True)
class _No:
    id: str
    x: float
    y: float = 0.0


@dataclass
class _Snap:
    nos: list
    barras: list


@dataclass
class _Comb:
    parcelas: list
    finalidade: str = cb.ELU


@dataclass
class _Proc:
    snapshot: _Snap
    combinacoes: list = field(default_factory=lambda: [_Comb([("G", 1.0)])])
    resultados: dict = field(default_factory=lambda: {"G": None})


class _Painel:
    laje_id = "L1"

    def faces(self, _direcao):
        return (0.10, 4.10)


def _v(bid: str, u: float) -> float:
    """Cortante por metro dado (kN/m) da linha y = 0, faces em x = 0,10 e 4,10 (eixos das vigas em 0 e 4,20): carga
    distribuída de 20 kN/m² (V = 20·(2,10 − x)) e, em x = 0,13, uma barra transversal que traz 30 kN/m para o lado
    do apoio esquerdo (o V de F–C é 30 maior)."""
    v = 20.0 * (2.10 - u)
    return v + 30.0 if bid in ("AF", "FC") else v


@pytest.fixture
def linha(monkeypatch):
    nos = [_No("A", 0.0), _No("F", 0.10), _No("C", 0.13), _No("M", 2.10), _No("G", 4.10), _No("B", 4.20),
           _No("Z", 0.13, 0.5)]
    barras = [_Barra("AF", "A", "F", "malha_x_plastificada"), _Barra("FC", "F", "C"), _Barra("CM", "C", "M"),
              _Barra("MG", "M", "G"), _Barra("GB", "G", "B", "malha_x_plastificada"),
              _Barra("CZ", "C", "Z", "malha_y")]
    snap = _Snap(nos, barras)
    xs = {n.id: n.x for n in nos}

    def estacoes(_s, bid):
        b = next(b for b in barras if b.id == bid)
        a, c = xs[b.no_i], xs[b.no_j]
        n = round(abs(c - a) / 0.01)
        return [(bid, a + (c - a) * i / n) for i in range(n + 1)]

    monkeypatch.setattr(cm, "estacoes", estacoes)
    monkeypatch.setattr(cm, "ponto_da_estacao", lambda _s, e: (e[1], 0.0, 0.0))
    monkeypatch.setattr(cm, "esforcos_na_estacao", lambda _s, _r, e: (0.0, 0.0, -_v(e[0], e[1]) * 0.5, 0.0, 0.0, 0.0))
    monkeypatch.setattr(es, "_direcao", lambda b: b.motivo.split("_")[1])
    monkeypatch.setattr(es, "_alinhamento", lambda _s, _b, _d, _p: 0.0)
    return _Proc(snap)


def test_faces_e_trechos_dentro_das_vigas(linha):
    barras = [b for b in linha.snapshot.barras if b.id != "CZ"]
    faces, dentro = tl._faces_e_vigas_da_linha(linha.snapshot, barras, 0)
    assert faces == pytest.approx([0.10, 4.10])
    assert sorted(dentro) == [pytest.approx((0.0, 0.10)), pytest.approx((4.10, 4.20))]


def test_v_na_face_a_d_e_a_d_meios_de_cada_apoio(linha):
    d = 0.16
    (esq, dir_), = tl.cortantes_e_momentos(linha, _Painel(), "x", d).values()
    # apoio esquerdo (face 0,10): na face 20·2,00 + 30 = 70; a d (x ≥ 0,26): 20·1,84 = 36,8;
    # a d/2 (x ≥ 0,18): 20·1,92 = 38,4, mais o salto de 30 em x = 0,13 (a 0,03 < d/2 da face) reduzido por
    # a/(2d) = 0,13/0,32 (a do eixo da viga, x = 0): 38,4 + 30·0,40625 = 50,5875
    assert esq[0] == pytest.approx(70.0)
    assert esq[2] == pytest.approx(36.8)
    assert esq[3] == pytest.approx(38.4 + 30.0 * 0.13 / 0.32)
    # apoio direito (face 4,10): na face 20·2,00 = 40; a d (x ≤ 3,94): 20·1,84 = 36,8; a d/2 (x ≤ 4,02): 38,4
    assert dir_[0] == pytest.approx(40.0)
    assert dir_[2] == pytest.approx(36.8)
    assert dir_[3] == pytest.approx(38.4)


def test_cortantes_continua_o_maior_v_na_face(linha):
    assert tl.cortantes(linha, _Painel(), "x") == {0.0: pytest.approx(70.0)}
