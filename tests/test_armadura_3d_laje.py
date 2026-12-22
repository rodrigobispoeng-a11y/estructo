"""Lajes maciças no 3D (frente «Detalhe de armadura em 3D», P.4e3d2c, 24/11/2026): as plantas de armação positiva e
negativa colocadas em 3D (D-552). Oráculos à mão no próprio teste."""
import pytest

from estructo.aplicacoes import laje_desenho as ld
from estructo.colisao import colocacao as co
from estructo.colisao import ocorrencias as oc

from test_fatia_laje import caso


pytestmark = pytest.mark.usefixtures("lajes_materiais_classe_antes_d2430", "fundacoes_materiais_classe_antes_d2430", "linha_na_face_antes_d2304", "faixas_d444", "plastifica_face_ao_eixo")      # D-377: oráculos da regra anterior


@pytest.fixture(scope="module")
def l1():
    proj, ed, _ter, _laje = caso(carga=2.0)           # 7,00 × 3,00 (eixos), h = 10, c = 2,5, vigas 20 × 60
    docs, _av = ld.documentos(proj, ed)
    return [co.do_documento(d) for d in docs]


def test_positiva_a_mao(l1):
    """Laje 7,00 × 3,00 em uma direção (principal em y, o menor vão), h = 10 cm, c = 2,5 cm. À mão:
    - N1 ø6,3 (principal) embaixo: eixo em z = −10 + 2,5 + 0,315 = −7,185 cm; ponta (a face de fora da barra) na face
      de fora da viga menos o cobrimento dela, y = −(0,10 − 0,03) = −0,07 a 3,07 (reto 314, de fora a fora): o eixo
      da dobra fica ø/2 para dentro, y = −0,07 + 0,00315 = −0,06685 e 3,07 − 0,00315 = 3,06685 (correção de 24/11:
      antes o eixo estava na ponta); dobra h − 2c = 5 de fora a fora: no eixo 5 − 0,63 = 4,37 → topo em
      −7,185 + 4,37 = −2,815 = −(2,5 + 0,315) (o cobrimento de cima);
    - 53 barras de x = 0,165 a 6,835 (a faixa da armação);
    - N2 ø5 (secundária) apoiada na N1: z = −10 + 2,5 + 0,63 + 0,25 = −6,62; dobra 4 − 0,5 = 3,5 → topo em −3,12."""
    pos = l1[0]
    n1 = [b for b in pos.barras if b.marca == 1]
    n2 = [b for b in pos.barras if b.marca == 2]
    assert len(n1) == 53 and len(n2) == 14
    esperado = ((0.165, -0.06685, -0.02815), (0.165, -0.06685, -0.07185), (0.165, 3.06685, -0.07185),
                (0.165, 3.06685, -0.02815))
    assert [c for p in n1[0].pontos for c in p] == pytest.approx([c for p in esperado for c in p], abs=1e-9)
    assert n1[-1].pontos[1][0] == pytest.approx(6.835)
    assert n2[0].pontos[1][2] == pytest.approx(-0.0662) and n2[0].pontos[0][2] == pytest.approx(-0.0312)


def test_lajes_isoladas_sem_conflito_grave(l1):
    for c in l1:
        assert [o for o in oc.verificar(c.barras, c.hospedeiros, c.contatos) if o.severidade != "leve"] == []


def test_negativa_dobra_desce_na_viga_e_para_no_cobrimento_no_vao(l1):
    """Negativo de borda N3 ø5 [15, 80, 5]: a dobra de 15 do lado da viga desce no eixo 15 − 0,5 = 14,5 a partir de
    z = −(2,5 + 0,25) = −2,75 (ou −3,25, a camada de baixo), entrando na viga de 60; a de 5, no vão, desce 4,5 e para
    acima do cobrimento de baixo (−10 + 2,5 + 0,25 = −7,25)."""
    neg = l1[1]
    b = neg.barras[0]
    z_reto = b.pontos[1][2]
    assert z_reto in (pytest.approx(-0.0275), pytest.approx(-0.0325))
    assert b.pontos[0][2] == pytest.approx(z_reto - 0.145)
    assert b.pontos[-1][2] == pytest.approx(max(z_reto - 0.045, -0.0725))


@pytest.mark.usefixtures("padroes_antes_da_d2240")     # D-2240: a numeração das posições do oráculo
def test_continuidade_positivas_param_apos_a_ancoragem_e_encostam():
    """Duas lajes 3,00 × 12,00 contínuas sobre a V4 (20 × 60, eixo em x = 3,00). Opção do Eng. Rodrigo (D-552,
    24/11/2026): a positiva para depois da ancoragem na viga comum. À mão, ø6,3: máx(4 cm além do eixo (20.1);
    10ø − b/2 = 6,3 − 10 = −3,7 cm) = 4 cm → a N1 da L1 vai até x = 3,04 e a N3 da L2 começa em 2,96. Nos 8 cm em que
    as duas se sobrepõem, a da L2 desvia de lado (6,3 + 6,3)/2 = 6,3 mm e encosta na da L1 (y 0,165 → 0,1713).
    A positiva fica sem conflito grave; a negativa mostra, sem esconder, a dobra do negativo de continuidade N2
    cruzando a N1 de borda da camada de baixo (C1 N1 × N2)."""
    from test_fatia_laje_continuidade import caso_duas
    proj, ed, _ter = caso_duas(carga=2.0, hv=0.6)
    docs, _av = ld.documentos(proj, ed)
    cs = [co.do_documento(d) for d in docs]
    n1 = next(b for b in cs[0].barras if b.marca == 1)
    n3 = next(b for b in cs[0].barras if b.marca == 3)
    assert n1.pontos[-1][0] == pytest.approx(3.04) and n3.pontos[0][0] == pytest.approx(2.96)
    assert n1.pontos[-1][1] == pytest.approx(0.165) and n3.pontos[0][1] == pytest.approx(0.1713)
    achados = []
    for c in cs:
        occ = [o for o in oc.verificar(c.barras, c.hospedeiros, c.contatos) if o.severidade != "leve"]
        achados.append({(o.classe, tuple(sorted(i.split("#")[0] for i in o.ids))) for o in occ})
    assert achados == [set(), {("C1", ("N1", "N2"))}]
