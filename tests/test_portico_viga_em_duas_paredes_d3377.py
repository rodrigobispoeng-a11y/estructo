"""D-3377 (VI.11g3): viga que cruza as duas paredes de um núcleo em U, com nós no trecho do meio, como o TQS.

Origem: EST-OP-NUCLEO no TQS V26.8, V5 na porta do núcleo P13. No .POR e no FOR0003MSE.GRE cada parede tem o seu nó da viga, no
eixo dela, com o braço rígido e a ligação P1 do lado do pilar. O Estructo fazia isso só quando o trecho da porta era uma barra única.

Oráculo à mão (Timoshenko & Gere, método dos deslocamentos): pilar engastado; paredes em x = −1 e x = +1; ligação P1 = mola de
rotação k = 1,4·G·I_f/a (D-1935) e apoio vertical rígido. Carga P na ponta do balanço esquerdo de comprimento Lf; vão da porta L = 2:
- nó 1: (k + 4EI/L)·θ1 + (2EI/L)·θ2 = P·Lf;  nó 2: (2EI/L)·θ1 + (k + 4EI/L)·θ2 = 0;
- ponta esquerda desce θ1·Lf + P·Lf³/(3EI); a direita, sem carga, anda θ2·Lr."""
from dataclasses import replace

import pytest

from estructo.analitico import contrato as ct
from estructo.analitico.solver import snapshot as ss
from test_solver_snapshot import E_POR, _pilar_isolado

LF, LR, L, A_P1, P = 2.0, 1.5, 2.0, 0.10, 10.0
I_VIGA = 0.20 * 0.60 ** 3 / 12
I_F = I_VIGA / 50
K_P1 = 1.4 * (E_POR / 2.4) * I_F / A_P1


def _portico(nos_na_porta: int):
    s = _pilar_isolado()
    base = next(n for n in s.nos if abs(n.z) < 1e-9)
    topo = next(n for n in s.nos if abs(n.z - 3.0) < 1e-9)
    na, nb = replace(topo, id="NA", x=-1.0 - LF, z=0.0), replace(topo, id="NB", x=1.0 + LR, z=0.0)
    meio = [replace(topo, id=f"M{k}", x=-1.0 + L * k / (nos_na_porta + 1), z=0.0) for k in range(1, nos_na_porta + 1)]
    sec = replace(s.secoes[0], iy=I_VIGA, iz=I_VIGA, iyz=0.0)
    mola = ct.MolaLigacao("teste", 1.5, 1.0, True, comprimento=A_P1, inercia=I_F, fator_torcao=1.4)
    offs = tuple(ct.Offset(i, base.id, (x, 0.0, 0.0), "eixo_pilar", (x, 0.0, 0.0), "teste") for i, x in (("O1", -1.0), ("O2", 1.0)))

    def barra(ident, no_i, no_j, off_i=None, off_j=None):
        return replace(s.barras[0], id=ident, no_i=no_i, no_j=no_j, v_ref=(0.0, 0.0, 1.0), secao_id=sec.id, offset_i=off_i, offset_j=off_j,
                       mola_i=mola if off_i else None, mola_j=mola if off_j else None)
    cadeia = [base.id, *(m.id for m in meio), base.id]
    porta = [barra(f"P{k}", a, z, "O1" if k == 0 else None, "O2" if k == len(cadeia) - 2 else None)
             for k, (a, z) in enumerate(zip(cadeia, cadeia[1:]))]
    par = tuple(x for x in s.parametros if x.chave not in ("portico_p1_perpendicular", "portico_p1_braco_viga_continua"))
    par += (ct.Parametro("portico_p1_perpendicular", 1.0, "teste"), ct.Parametro("portico_p1_braco_viga_continua", 1.0, "teste"))
    return ct.com_hash(replace(
        s, nos=(base, na, nb, *meio), secoes=(sec,) + tuple(s.secoes[1:]), parametros=par, offsets=tuple(s.offsets) + offs,
        barras=(barra("BA", "NA", base.id, None, "O1"), *porta, barra("BB", base.id, "NB", "O2")),
        casos=(ct.CasoAnalise("V", "ELS", "teste"),), cargas=(),
        cargas_concentradas=(ct.CargaConcentrada("C1", "V", "BA", 0.0, (0.0, 0.0, -P), (0.0, 0.0, 0.0), ()),)))


@pytest.mark.parametrize("nos_na_porta", [0, 1, 4])
def test_cada_parede_com_o_seu_no(nos_na_porta):
    ei = E_POR * I_VIGA
    a, b = K_P1 + 4 * ei / L, 2 * ei / L
    t1, t2 = P * LF * a / (a * a - b * b), -P * LF * b / (a * a - b * b)
    r = ss.resolver_snapshot(_portico(nos_na_porta), "V")
    assert -r.deslocamentos["NA"][2] == pytest.approx(t1 * LF + P * LF ** 3 / (3 * ei), rel=1e-4)
    assert abs(r.deslocamentos["NB"][2]) == pytest.approx(abs(t2) * LR, rel=1e-3)
    assert sum(v[2] for v in r.reacoes.values()) == pytest.approx(P, rel=1e-9)
