"""T.10l (VI.10, OBRA-1): peso próprio da laje treliçada importada do TQS.

Achado: no LDF do TQS V26 o centro negativo vem colado no comando («VNERV-4833.941555, -249.569982 …») e o tamanho do
bloco de 100 cm colado na chave («ESX100.0000»). O leitor separava o comando por espaço e não reconhecia o VNERV:
nenhum bloco entrava, e as 14 treliçadas da OBRA-1 pesavam como maciças (D-57), +712,65 kN (+51 %) no PP.
LDF inventado; oráculos à mão no próprio teste."""
import pytest

from estructo.cargas import somatorios as som
from estructo.modelo import Obra, Projeto
from estructo.tqs.importar_ldf import PlantaTQS, edificio_de_ldf
from estructo.tqs.ldf import ler_ldf

FATOR = 9.80665          # kN por tf

BASE = """GEOMETRIA
 1 -5000.0, -300.0
 2 -4500.0, -300.0
 3 -4500.0, 100.0
 4 -5000.0, 100.0
  PA 1 NAS
  PB 2 NAS
  PC 3 NAS
  PD 4 NAS
FIM
DIMENSOES
  PA R 20.000/20.000 BASE 10.000000,10.000000
  PB R 20.000/20.000 BASE 10.000000,10.000000
  PC R 20.000/20.000 BASE 10.000000,10.000000
  PD R 20.000/20.000 BASE 10.000000,10.000000
FIM
"""

TOPO = """GEOMETRIA
 1 -5000.0, -300.0
 2 -4500.0, -300.0
 3 -4500.0, 100.0
 4 -5000.0, 100.0
  V1 EIXO 1PA 2PB
  V2 EIXO 2PB 3PC
  V3 EIXO 4PD 3PC
  V4 EIXO 1PA 4PD
  PA 1 MOR
  PB 2 MOR
  PC 3 MOR
  PD 4 MOR
  L1 GRE AREA 20.0 1 2 3 4 ANG 0.000
VNERV-4800.000000, -100.000000 ANG   0.00000 ESX100.0000 ESY 40.0000 NVD 208
VNERV-4700.000000, -100.000000 ANG   0.00000 ESX100.0000 ESY 40.0000 NVD 208
VNERV-4600.000000, -100.000000 ANG   0.00000 ESX 60.0000 ESY 40.0000 NVD 208
FIM
DIMENSOES
  V1 S1 20.0/50.0
  V2 S1 20.0/50.0
  V3 S1 20.0/50.0
  V4 S1 20.0/50.0
  PA R 20.000/20.000 BASE 10.000000,10.000000
  PB R 20.000/20.000 BASE 10.000000,10.000000
  PC R 20.000/20.000 BASE 10.000000,10.000000
  PD R 20.000/20.000 BASE 10.000000,10.000000
  L1 NERV CAPA 4.00 HN 12.00 ENCH 0.018 LNX 9.00 DNX 40.00 LSX 0.00 -
         LNY 0.00 DNY 0.00 LSY 0.00 -
         TRELICADA 'EPS Unidirecional' 'H12/40/100' 1 0.0 3.0 13.0 3.0 0 -
         LARM 2 2
FIM
"""


def test_vnerv_com_o_centro_e_o_tamanho_colados():
    """«VNERV-4800.000000, -100.000000 … ESX100.0000 ESY 40.0000»: centro (−48,00; −1,00) m, ESX 1,00 m, ESY 0,40 m,
    sem aviso de comando não lido. O VNERV com espaço continua igual (ESX 60 → 0,60 m)."""
    p = ler_ldf(TOPO, FATOR, tolerante=True)
    assert not [a for a in p.avisos if "VNERV" in a]
    assert [(v.centro, v.angulo, v.dx, v.dy) for v in p.vazios_nervura] == [
        ((pytest.approx(-48.0), pytest.approx(-1.0)), 0.0, pytest.approx(1.0), pytest.approx(0.40)),
        ((pytest.approx(-47.0), pytest.approx(-1.0)), 0.0, pytest.approx(1.0), pytest.approx(0.40)),
        ((pytest.approx(-46.0), pytest.approx(-1.0)), 0.0, pytest.approx(0.60), pytest.approx(0.40))]


def _somatorio(topo):
    plantas = [PlantaTQS("Fundacao", "Fundação", 0.0, 3.0, ler_ldf(BASE, FATOR, tolerante=True)),
               PlantaTQS("Superior", "Superior", 3.0, 3.0, ler_ldf(topo, FATOR, tolerante=True))]
    e, _avisos = edificio_de_ldf("T10l", plantas, 25.0)      # fck 25 MPa; o γc sai do padrão dos critérios
    pav = next(p for p in e.pavimentos if p.nome == "Superior")
    laje = pav.lajes[0]
    s = som.somar(Projeto(obra=Obra("T.10l", autores=["x"]), edificios=[e]), e, pav.id, 1)
    pp = sum(p.total for p in s.parcelas if p.caso == "PP" and p.elemento_id == laje.id)
    return laje, s, pp


def test_peso_proprio_da_trelicada_desconta_os_blocos_lidos():
    """Oráculo à mão (somatório, S.5): cada bloco EPS H12/40/100 inteiro tira (γc − γEPS)·V do peso de maciça, com
    V = 1,00 × 0,40 × 0,12 = 0,048 m³ (LSX = 0 → nervura de faces verticais, D-521: vazio de 40 em cima e embaixo),
    γc = 25 kN/m³ (critério, NBR 6120:2019 tabela 1), γEPS = 0,018 tf/m³ × 9,80665 = 0,176520 kN/m³. O bloco cortado
    de 60 cm: V = 0,60 × 0,40 × 0,12 = 0,0288 m³. Os três ficam longe das vigas (faces em x = −49,90 e −45,10 m), sem
    recorte. Diferença para a mesma laje sem os VNERV (maciça de 16 cm, D-57):
    −(25 − 0,176520) × (2 × 0,048 + 0,0288) = −24,82348 × 0,1248 = −3,097970 kN."""
    sem = "\n".join(linha for linha in TOPO.splitlines() if not linha.startswith("VNERV")) + "\n"
    laje0, s0, pp0 = _somatorio(sem)
    laje, s, pp = _somatorio(TOPO)
    assert len(laje0.nervura.vazios) == 0 and any("maciça" in a for a in s0.avisos)
    assert [(v.medida_x, v.medida_y) for v in laje.nervura.vazios] == [(0.0, 0.0), (0.0, 0.0),
                                                                        (pytest.approx(0.60), 0.0)]
    assert not any("maciça" in a for a in s.avisos)
    gama_eps = 0.018 * FATOR
    assert pp - pp0 == pytest.approx(-(25.0 - gama_eps) * (2 * 0.048 + 0.0288), rel=1e-9)


def test_capitel_e_buraco_com_a_coordenada_colada():
    """A mesma colagem no CAPITEL e no BURACO (comandos de polígono da mesma seção): vértices em m pelas coordenadas
    em cm (÷ 100), sem aviso; o BURACO perde o último vértice repetido."""
    texto = TOPO.replace("FIM\nDIMENSOES", "CAPITEL-4990.0,-290.0; -4950.0,-290.0; -4950.0,-250.0;  NVD 207\n"
                         "BURACO-4700.0,0.0; -4660.0,0.0; -4660.0,40.0; -4700.0,40.0; -4700.0,0.0  NVD 208\n"
                         "FIM\nDIMENSOES", 1)
    p = ler_ldf(texto, FATOR, tolerante=True)
    assert not [a for a in p.avisos if "não lido" in a]
    assert p.capiteis == [[pytest.approx((-49.9, -2.9)), pytest.approx((-49.5, -2.9)), pytest.approx((-49.5, -2.5))]]
    assert p.buracos == [[pytest.approx((-47.0, 0.0)), pytest.approx((-46.6, 0.0)), pytest.approx((-46.6, 0.4)),
                          pytest.approx((-47.0, 0.4))]]
