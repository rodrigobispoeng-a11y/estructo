"""P.4c: C4 concretagem (abertura para o vibrador) e nó viga–pilar com prioridade de camadas (PLANEJAMENTO 12.2, 12.3).

Oráculos à mão. Envolvente 1,15ø (D-150): ø16 → 18,4 mm, ø12,5 → 14,375 mm, ø10 → 11,5 mm.
"""
import pytest

from estructo.colisao import barra3d as b3
from estructo.colisao import hospedeiro as hp
from estructo.colisao import ocorrencias as oc

VIGA = hp.Prisma("V1", contorno=((0, 0), (0.2, 0), (0.2, 0.5), (0, 0.5)), comprimento=4.0,
                 eixo_u=(0, 1, 0), eixo_v=(0, 0, 1))                         # 20 × 50 ao longo de x


def _reta(id_, a, b, bitola=10.0, elemento=None, papel="longitudinal"):
    return b3.Barra3D(id=id_, pontos=(a, b), bitola=bitola, elemento=elemento, papel=papel)


def _negativos(ys, z=0.45, bitola=16.0, prefixo="S"):
    return [_reta(f"{prefixo}{i}", (0.1, y, z), (3.9, y, z), bitola, "V1") for i, y in enumerate(ys)]


def test_c4_camada_de_cima_sem_abertura_para_o_vibrador():
    # 3 ø16 em y = 4,5 / 10 / 15,5 cm: vãos entre eixos de 5,5 cm; livres pelo envolvente 55 − 18,4 = 36,6 mm < 45 mm
    barras = _negativos([0.045, 0.10, 0.155])
    (o,) = oc.concretagem(barras, [VIGA])
    assert (o.classe, o.severidade, o.ids[0]) == ("C4", "media", "V1")
    assert set(o.ids[1:]) == {"S0", "S1", "S2"}
    assert o.distancia == pytest.approx(0.0366) and o.limite == pytest.approx(0.045)


def test_c4_com_abertura_suficiente_nao_avisa():
    # 2 ø16 em 4,5 e 15,5 cm: vão livre 110 − 18,4 = 91,6 mm ≥ 45
    assert oc.concretagem(_negativos([0.045, 0.155]), [VIGA]) == []
    # o vibrador é critério: com agulha de 100 mm, avisa
    (o,) = oc.concretagem(_negativos([0.045, 0.155]), [VIGA], vibrador=0.100)
    assert o.distancia == pytest.approx(0.0916)


def test_c4_so_olha_a_camada_de_cima():
    # camada de cima com abertura (2 ø16); 2ª camada 3 cm abaixo, apertada (3 ø16): não conta, o concreto entra por cima
    barras = _negativos([0.045, 0.155]) + _negativos([0.045, 0.10, 0.155], z=0.42, prefixo="T")
    assert oc.concretagem(barras, [VIGA]) == []


def test_c4_barra_corrida_por_dois_vaos():
    # revisão do P.4c: viga em dois hospedeiros (x 0–2 e 2,3–4,3) com pilar no meio (x 2–2,3); 3 ø16 corridos
    # com vãos livres de 36,6 mm: avisa nos dois vãos (uma ocorrência por hospedeiro)
    v1a = hp.Prisma("V1a", contorno=((0, 0), (0.2, 0), (0.2, 0.5), (0, 0.5)), comprimento=2.0,
                    eixo_u=(0, 1, 0), eixo_v=(0, 0, 1))
    v1b = hp.Prisma("V1b", contorno=((0, 0), (0.2, 0), (0.2, 0.5), (0, 0.5)), comprimento=2.0, origem=(2.3, 0, 0),
                    eixo_u=(0, 1, 0), eixo_v=(0, 0, 1))
    pil = hp.Prisma("P", contorno=((2.0, -0.05), (2.3, -0.05), (2.3, 0.25), (2.0, 0.25)), comprimento=3.5,
                    origem=(0, 0, -3.0))
    barras = [_reta(f"S{i}", (0.1, y, 0.45), (4.2, y, 0.45), 16.0, "V1") for i, y in enumerate((0.045, 0.10, 0.155))]
    oco = oc.concretagem(barras, [v1a, pil, v1b])
    assert sorted(o.ids[0] for o in oco) == ["V1a", "V1b"]
    assert all(o.distancia == pytest.approx(0.0366) for o in oco)


def test_c4_nao_mistura_negativos_de_apoios_diferentes():
    # revisão do P.4c: A0 e A1 (4,5 e 15,5 cm) no apoio da esquerda, B0 (10 cm) no da direita: em nenhuma seção há
    # vão menor que 91,6 mm
    barras = [_reta("A0", (0.1, 0.045, 0.45), (1.0, 0.045, 0.45), 16.0), _reta("A1", (0.1, 0.155, 0.45),
              (1.0, 0.155, 0.45), 16.0), _reta("B0", (3.0, 0.10, 0.45), (3.9, 0.10, 0.45), 16.0)]
    assert oc.concretagem(barras, [VIGA]) == []


# --- nó viga–pilar ------------------------------------------------------------------------------------------------
PILAR = hp.Prisma("P1", contorno=((0, 0), (0.3, 0), (0.3, 0.3), (0, 0.3)), comprimento=3.5, origem=(0, 0, -3.0))
VX = hp.Prisma("VX", contorno=((0.05, 0), (0.25, 0), (0.25, 0.5), (0.05, 0.5)), comprimento=2.3,
               origem=(-2.0, 0, 0), eixo_u=(0, 1, 0), eixo_v=(0, 0, 1))                     # ao longo de +x
VY = hp.Prisma("VY", contorno=((0.05, 0), (0.25, 0), (0.25, 0.5), (0.05, 0.5)), comprimento=2.3,
               origem=(0, 2.3, 0), eixo_u=(1, 0, 0), eixo_v=(0, 0, 1))                      # w = x × z = −y
HOSP = [PILAR, VX, VY]


def _no(z_y=0.45, alt_vy=None):
    vx = [_reta(f"X{i}", (-1.9, y, 0.45), (0.27, y, 0.45), 12.5, "VX") for i, y in enumerate((0.10, 0.20))]
    vy = [_reta(f"Y{i}", (x, 2.2, z_y), (x, 0.03, z_y), 10.0, "VY") for i, x in enumerate((0.10, 0.20))]
    return vx + vy


def test_no_viga_pilar_reconhecido_com_as_duas_opcoes():
    # negativos das duas vigas na mesma cota (z = 0,45) cruzando sobre o pilar: 4 cruzamentos C1.
    # Separação necessária entre eixos: (14,375 + 11,5)/2 = 12,9375 mm. Quem passa por baixo desce 12,9375 mm e perde
    # o mesmo tanto na altura útil d dos negativos.
    (no,) = oc.nos_viga_pilar(_no(), HOSP)
    assert (no.pilar, set(no.elementos)) == ("P1", {"VX", "VY"})
    assert len(no.cruzamentos) == 4
    assert no.descida["VX"] == pytest.approx(0.0129375) and no.descida["VY"] == pytest.approx(0.0129375)
    # prioridade padrão (D-152): mesma altura (50 cm) → fica por cima a de negativo mais grosso (ø12,5 da VX)
    assert no.por_cima == "VX" and no.por_baixo == "VY"
    assert "d" in no.mensagem and "12,9" in no.mensagem


def test_no_ja_resolvido_nao_aparece():
    # VY já desceu 13 mm: eixos a 13 mm ≥ 12,9375 → sem interpenetração, sem nó a resolver
    assert oc.nos_viga_pilar(_no(z_y=0.45 - 0.013), HOSP) == []


def test_no_com_desnivel_parcial_conta_o_que_falta():
    # VY 5 mm abaixo: por baixo ela desce mais 12,9375 − 5 = 7,9375 mm; se a VX for por baixo, desce 12,9375 + 5
    (no,) = oc.nos_viga_pilar(_no(z_y=0.445), HOSP)
    assert no.descida["VY"] == pytest.approx(0.0079375)
    assert no.descida["VX"] == pytest.approx(0.0179375)
    assert no.por_baixo == "VY"


def test_viga_mais_alta_fica_por_cima():
    # VY com 60 cm de altura: fica por cima mesmo com negativo mais fino (perde menos d em proporção)
    vy_alta = hp.Prisma("VY", contorno=((0.05, -0.1), (0.25, -0.1), (0.25, 0.5), (0.05, 0.5)), comprimento=2.3,
                        origem=(0, 2.3, 0), eixo_u=(1, 0, 0), eixo_v=(0, 0, 1))
    (no,) = oc.nos_viga_pilar(_no(), [PILAR, VX, vy_alta])
    assert no.por_cima == "VY"
