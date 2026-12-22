"""D-1974 (11/12/2026, OBRA-9 × TQS V22): critérios da malha das lajes lidos do LAJEPLAN.DAT da raiz do edifício do TQS e
a linha de laje que passa por cima da viga até a face do pilar.

1. LAJEPLAN.DAT (só leitura, cp1252, valor nas primeiras colunas e a descrição depois; arquivo sintético no formato das
   obras): a malha vem da ÚLTIMA ocorrência positiva de «Espacamento vertical de malha» (linhas 30/31; as 18/19 com a
   mesma descrição ficam em 0), em cm → m; a distância mínima ao contorno (linha 15) em cm → m; a ponta plastificada no
   G11 pela linha 8 (0 nas obras, 1 no EST-CT-D4-P2 da D-1083).
2. Grelha: com o critério `grelha_laje_no_pilar_antes_da_viga`, a linha que chega à face da VIGA fora do pilar e só
   cruzaria o eixo dela DENTRO do pilar segue até a face do pilar e apoia nele pelo G11 (OBRA-9, P26 circular do Térreo,
   com a viga de 19 cm passando a 15 cm do centro; no FOR0003M.GRE do TQS a linha y = −4,40 vai ao nó 122 na face do
   pilar, RIGID ao 126 e ali a mola).

Caso do item 2: o da D-1972 (quadrado 6 × 6, P5 40 × 20 em (3; 0), laje de 12 cm, malha de 0,35, linha x = 3,15), com a
V1 de 30 cm: a face da viga do lado da laje fica em y = 0,15, fora do pilar (face em y = 0,10), e o eixo dela (y = 0) dentro.
Oráculos (à mão): a linha para em y = 0,10 (a face do pilar, 5 cm por cima da viga) com a mola G11 de b = 0,35,
d = mín(0,20; 1,5 × 0,12) = 0,18, L = 3,0, Σ = 1/L: kz/E = 0,35 × 0,18/3/4 = 5,25·10⁻³.
"""
import pytest

from estructo.analitico import grelha
from estructo.tqs.criterios_pasta import ler_criterios_modelo

from tests.test_vi_ligacao_p1_d1972 import _caso

pytestmark = pytest.mark.usefixtures("viga_apoiada_rotula_antes_d2302", "ponta_equivalente_antes_d2303")   # D-2302/D-2303: oráculos da regra anterior

LINHAS = [
    ("30.00", "Comprimento minimo de barra (cm)"),
    ("0", "(0) nao plastifica (1) plastifica extremos das barras"),
    (".01", "Comprimento da ponta plastificada (cm)"),
    ("10.00", "Distancia minima de barra a contorno (cm)"),
    (".00", "Espacamento vertical de malha"),
    (".00", "Espacamento horizontal de malha"),
    ("40.00", "Espacamento vertical de malha"),
    ("40.00", "Espacamento horizontal de malha"),
]


def _escrever(pasta, linhas):
    texto = "".join(f"{v:>10}\t\t{d}\r\n" for v, d in linhas)
    (pasta / "LAJEPLAN.DAT").write_bytes(texto.encode("cp1252"))


def test_lajeplan_malha_contorno_e_ponta(tmp_path):
    _escrever(tmp_path, LINHAS)
    r = ler_criterios_modelo(tmp_path)
    assert r.valores["grelha_espacamento_macica"] == (pytest.approx(0.40), "LAJEPLAN.DAT")
    assert r.valores["grelha_distancia_contorno"] == (pytest.approx(0.10), "LAJEPLAN.DAT")
    assert r.valores["grelha_ponta_plastificada_pilar_g11"] == (0.0, "LAJEPLAN.DAT")
    assert not r.avisos


def test_lajeplan_malha_diferente_nas_direcoes_fica_a_menor(tmp_path):
    _escrever(tmp_path, LINHAS[:-1] + [("35.00", "Espacamento horizontal de malha")])
    r = ler_criterios_modelo(tmp_path)
    assert r.valores["grelha_espacamento_macica"][0] == pytest.approx(0.35)
    assert any("40 × 35" in a for a in r.avisos)


def test_sem_lajeplan_nada_muda(tmp_path):
    assert not any(k.startswith("grelha_espacamento") for k in ler_criterios_modelo(tmp_path).valores)


def _grelha_viga_larga(regra):
    proj, ed, piso = _caso(regra)
    piso.vigas[0].b = 0.30
    pav, oc, nv = next(k for k in grelha.grelhas_da_transferencia(ed) if k[0] == piso.id)
    g = grelha.gerar(proj, ed, pav, oc, nv)
    return g, {n.id: n for n in g.nos}


def test_linha_passa_por_cima_da_viga_ate_a_face_do_pilar():
    g, nos = _grelha_viga_larga(1.0)
    pontas = [n for b in g.barras if b.tipo == "grelha_laje" for n in (nos[b.no_i], nos[b.no_j])
              if abs(n.x - 3.15) < 1e-6 and n.y < 0.30]
    face = min(pontas, key=lambda n: n.y)
    assert face.y == pytest.approx(0.10, abs=1e-5)
    v = next(v for v in g.vinculos if v.no == face.id)
    assert v.origem[0].motivo == "apoio_laje_grelha"
    k = {(a, b): c for a, b, c in v.mola_regra.coeficientes}
    assert k[("UZ", "UZ")] == pytest.approx(0.35 * 0.18 / 3.0 / 4.0, rel=1e-4)


def test_sem_o_criterio_a_linha_para_na_viga():
    g, nos = _grelha_viga_larga(0.0)
    pontas = [n for b in g.barras if b.tipo == "grelha_laje" for n in (nos[b.no_i], nos[b.no_j])
              if abs(n.x - 3.15) < 1e-6 and n.y < 0.30]
    # a linha para na face da viga (y = 0,15) e segue a regra antiga (D-91); a face do pilar não vira nó
    assert min(n.y for n in pontas) == pytest.approx(0.15, abs=1e-5)
    assert all(abs(n.y - 0.10) > 1e-3 for n in pontas)
