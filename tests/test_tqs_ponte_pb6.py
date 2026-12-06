"""PB.6 (T.13, ponte Estructo ↔ TQS sem perda): viga fictícia (FIC) e pilares fictícios (PF) gerados pelo TQS, pilar
fictício do usuário, apoios da escada, níveis auxiliares (PAX) e escadas nos dois sentidos (D-1174).
LDF inventados no formato dos reais (V904 e L8001 do edifício do escritório, EST-ENC-FICTICIA); oráculos à mão."""
import pytest

from estructo.modelo import ERRO, Obra, Projeto, validar
from estructo.tqs.importar_ldf import PlantaTQS, edificio_de_ldf
from estructo.tqs.ldf import ler_ldf

FATOR = 9.80665

# Planta de baixo (cota 0): V1 de 30/50 entre P1 (0; 0) e P2 (300; 0) cm, topo na planta.
BAIXO = """GEOMETRIA
 1 0.0, 0.0
 2 300.0, 0.0
  V1 EIXO 1P1 2P2
  P1 1 NAS
  P2 2 NAS
FIM
DIMENSOES
  V1 S1 30.0/50.0
  P1 R 30.000/30.000 BASE 15.000000,15.000000
  P2 R 30.000/30.000 BASE 15.000000,15.000000
FIM
"""

# Planta de cima (cota 2,80): V2 20/40 de (0; 400) a (300; 400) na planta; o lance E1 com o pé a 2,80 m abaixo (DFS
# 280 nos cantos 3 e 4, sobre a V1 de baixo, y = 0) e o topo na planta (DFS 0 nos cantos 1 e 2, sobre a V2, y = 400);
# o TQS gera a VF fictícia (FIC) a 2,80 m sobre a V1 com PF nas pontas.
CIMA = """GEOMETRIA
 1 0.0, 0.0
 2 300.0, 0.0
 3 100.0, 400.0
 4 200.0, 400.0
 5 0.0, 400.0
 6 300.0, 400.0
 7 100.0, 0.0
 8 200.0, 0.0
  V2 EIXO 5N 6N
  VF EIXO FIC 2 7    7 PF 0 0 30.00 30.00 0 DFS 280.00    8 PF 0 0 30.00 30.00 0 DFS 280.00
  P1 1 MOR
  P2 2 MOR
  P3 5 NAS
  L8001 'E1' GRE LANCE 25.00 17.50 16 AREA 40000.0 -
     INC 400.00 100.00 0.00 280.00 2 0 90.00    3 LIV DFS 0.00    4 -
     LIV DFS 0.00    8 LIV DFS 280.00    7 LIV DFS 280.00 ANG 0.000
FIM
DIMENSOES
  V2 S1 20.0/40.0
  VF S1 30.0/30.0
  P1 R 30.000/30.000 BASE 15.000000,15.000000
  P2 R 30.000/30.000 BASE 15.000000,15.000000
  P3 R 20.000/20.000 BASE 10.000000,10.000000
  L8001 12.000 PAX -1
FIM
"""

TOPO = """GEOMETRIA
 1 0.0, 400.0
  P3 1 MOR FICTICIO
FIM
DIMENSOES
  P3 R 20.000/20.000 BASE 10.000000,10.000000
FIM
"""


def _importar():
    plantas = [PlantaTQS("Baixo", "Outro", 0.0, 2.80, ler_ldf(BAIXO, FATOR)),
               PlantaTQS("Cima", "Outro", 2.80, 2.80, ler_ldf(CIMA, FATOR)),
               PlantaTQS("Topo", "Outro", 5.60, 2.80, ler_ldf(TOPO, FATOR))]
    return edificio_de_ldf("PB6", plantas, 25.0)


def test_ficticia_nao_entra_e_a_escada_apoia_na_viga_real():
    """A VF (FIC) não vira viga. O lance: pé no meio de 7–8 = (1,50; 0) a 2,80 abaixo de «Cima» = cota 0, sobre o eixo
    da V1 de «Baixo» (topo na cota 0, distância 0 ≤ 0,15 + 0,10): apoio Início na V1. Topo no meio de 3–4 = (1,50; 4)
    na cota 2,80, sobre o eixo da V2 (topo 2,80): apoio Fim na V2. Os dois articulados."""
    e, avisos = _importar()
    baixo, cima = e.pavimentos[0], e.pavimentos[1]
    assert [v.nome for v in cima.vigas] == ["V2"]
    (esc,) = cima.escadas
    assert esc.nome == "E1"
    assert [c for q in esc.pontos for c in q] == pytest.approx([1.5, 0.0, 1.5, 4.0])
    assert (esc.desnivel_inicio, esc.desnivel_fim) == pytest.approx((2.80, 0.0))
    v1 = next(v for v in baixo.vigas if v.nome == "V1")
    v2 = cima.vigas[0]
    assert [(a.elemento_id, a.tipo, a.extremo, a.ligacao) for a in esc.apoios] == [
        (v1.id, "Viga", "Início", "Articulada"), (v2.id, "Viga", "Fim", "Articulada")]
    assert any("Cima VF: viga fictícia (FIC) gerada pelo TQS" in a for a in avisos)
    assert any("Cima E1: pé apoiado na V1 de Baixo" in a for a in avisos)
    assert not [p for p in validar(Projeto(obra=Obra("PB6"), edificios=[e])) if p.severidade == ERRO]


def test_sem_viga_real_a_ponta_fica_sem_apoio_e_cita_a_ficticia():
    """Sem a V1 embaixo, o pé fica sem apoio; o aviso cita a VF, onde o TQS o apoia."""
    sem_v1 = BAIXO.replace("  V1 EIXO 1P1 2P2\n", "").replace("  V1 S1 30.0/50.0\n", "")
    plantas = [PlantaTQS("Baixo", "Outro", 0.0, 2.80, ler_ldf(sem_v1, FATOR)),
               PlantaTQS("Cima", "Outro", 2.80, 2.80, ler_ldf(CIMA, FATOR)),
               PlantaTQS("Topo", "Outro", 5.60, 2.80, ler_ldf(TOPO, FATOR))]
    e, avisos = edificio_de_ldf("PB6", plantas, 25.0)
    (esc,) = e.pavimentos[1].escadas
    assert [a.extremo for a in esc.apoios] == ["Fim"]
    assert any("Cima E1: pé sem viga de apoio no nível dele (o TQS o apoia na viga fictícia VF)" in a for a in avisos)


def test_pilar_ficticio_entra_sem_detalhar():
    """«P3 … MOR FICTICIO» (EST-ENC-FICTICIA): pilar fictício do TQS (ColumnDetailing.isFictitious) → Detalhar
    desligado; os outros seguem detalhados."""
    e, avisos = _importar()
    assert {p.nome: (p.ficticio, p.detalhar) for p in e.pilares} == {
        "P1": (False, True), "P2": (False, True), "P3": (True, False)}
    assert any("P3: pilar fictício do TQS; importado com «Detalhar» desligado" in a for a in avisos)
