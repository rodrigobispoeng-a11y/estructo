"""VI.10b3h (D-1857, OBRA-8 02-01_PAV-LAZER, 11/12/2026): viga apoiada no pilar declarado no LDF com o eixo fora da seção.

Oráculo: o pórtico do TQS da OBRA-8 (ESPACIAL/FOR0001.POR, rodada de 11/11/2026, lido barra a barra; números só na pasta
privada). No LDF do LAZER, «V110 EIXO 22AV151 206P948 204RV159»: a V110 (14/40, eixo em y = 61,67) apoia no P948 (19/50,
centro em y = 62,02, faces de 61,77 a 62,27; 3 cm entre a face da viga e a do pilar). No .POR a barra 603 da V110 chega
ao nó 450 do P948 (com o offset rígido do centro do pilar ao eixo): a viga apoia no pilar. O Estructo deixava a ponta
solta (nenhuma regra geométrica liga: eixo fora da seção, centro a 35 cm do eixo, mais que b/2) e a V159, apoiada na
V110, descia 10 mm no VTN de PP (TQS 1,6).

Caso (geometria à mão, LDF em cm): planta N0 (cota 0) e N1 (3 m). P1 (0; 0) e P2 (500; 35) 20 × 50 (50 em y: faces
y = 10 a 60). A V1 vai de (0; 0) a (500; 0), 14/40, com «P2» no nó 2 (500; 0): o eixo passa 10 cm fora da face do P2.
Esperado: o P2 entra nos `apoios` da V1 (D-1857) e, no pórtico, a V1 liga ao nó do P2 por trecho rígido de 35 cm em y
(do centro do pilar ao eixo da viga). Contraprova: o P2 em (500; 20) com o eixo dentro da seção não entra nos apoios.
"""
import pytest

from estructo.analitico import portico
from estructo.modelo import Projeto
from estructo.tqs.importar_ldf import PlantaTQS, edificio_de_ldf
from estructo.tqs.ldf import ler_ldf

FATOR = 9.80665


def _edificio(y_p2: float):
    nos = f" 1 0.0, 0.0\n 2 500.0, 0.0\n 3 500.0, {y_p2}\n"
    dims = ("  V1 S1 14.0/40.0\n  P1 R 20.000/20.000 BASE 10.000000,10.000000\n"
            "  P2 R 20.000/50.000 BASE 10.000000,25.000000\n")

    def planta(fim):
        return ("GEOMETRIA\n" + nos + "  V1 EIXO 1P1 2P2\n" + f"  P1 1 {fim}\n  P2 3 {fim}\nFIM\nDIMENSOES\n" + dims
                + "FIM\n")
    plantas = [PlantaTQS("N0", "Fundação", 0.0, 3.0, ler_ldf(planta("NAS"), FATOR, tolerante=True)),
               PlantaTQS("N1", "Outro", 3.0, 3.0, ler_ldf(planta("MOR"), FATOR, tolerante=True))]
    return edificio_de_ldf("D1857", plantas, 25.0)


def _v1(e):
    pav = next(p for p in e.pavimentos if p.nome == "N1")
    return next(v for v in pav.vigas if v.nome == "V1")


def test_pilar_declarado_com_o_eixo_fora_da_secao_vai_aos_apoios():
    e, avisos = _edificio(35.0)
    p2 = next(p for p in e.pilares if p.nome == "P2")
    assert p2.id in _v1(e).apoios
    assert any("V1" in a and "P2" in a and "D-1857" in a for a in avisos)


def test_eixo_dentro_da_secao_nao_muda_os_apoios():
    e, _ = _edificio(20.0)
    p2 = next(p for p in e.pilares if p.nome == "P2")
    assert p2.id not in _v1(e).apoios


def test_portico_liga_a_viga_ao_pilar_por_trecho_rigido():
    e, _ = _edificio(35.0)
    snap = portico.gerar(Projeto(edificios=[e]), e)
    p2 = next(p for p in e.pilares if p.nome == "P2")
    topo = max((n for n in snap.nos if n.origem and n.origem[0].elemento_id == p2.id), key=lambda n: n.z)
    assert topo.z == pytest.approx(3.0)
    lig = [o for o in snap.offsets if o.no_analitico == topo.id and o.motivo == "ligacao_viga_pilar"]
    assert len(lig) == 1
    assert lig[0].vetor[1] == pytest.approx(-0.35, abs=1e-6)
    assert any(d.codigo == "K2-PILAR-NA-LARGURA" and "D-1857" in d.mensagem for d in snap.diagnosticos)
