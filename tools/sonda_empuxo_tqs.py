"""Rodada-sonda EST-EMPUXO-SONDA (VI.12 EMP.2, D-2274): como o TQS V26 reparte a carga de empuxo solta entre os pilares.

O manual só diz que a carga vira cargas trapezoidais nas barras dos pilares a até 100 cm da linha (PARFOR.DAT). Esta
obra pequena isola as perguntas da EMP.2 com valores redondos em tf (dados de validação, não projeto):

- Plantas Fundação (0,00), Subsolo (3,00) e Térreo (6,00). Pilares 20 × 40 na frente (y = 0: P1, P2, P3 em x = 0, 4, 8)
  e no fundo (y = 6: P4, P5, P6 em x = 0, 4, 8 e P9, P10 em x = 12, 16); P7 20 × 20 em (12; 0,5) e P8 20 × 20 em
  (16; 1,5). Vigas 15 × 50 ligando os pilares no Subsolo e no Térreo; sapatas sob todos.
- EMP1 (Térreo, base Fundação, dois níveis): frente y = −0,10, de x = 8 a 0 (aterro do lado de y < 0), três pilares a
  0,10 m da linha a 4 m um do outro; permanente 2,00 → 0,50 tf/m² (base → topo), acidental 0,30 → 0,30 tf/m².
- EMP2 (Subsolo, base Fundação, um nível): lateral x = 16,10, de y = 6 a 1,5 (aterro em x > 16), P10 e P8 nas pontas;
  permanente 1,50 → 0,00 tf/m² (triangular).
- EMP3 (Térreo, base Subsolo): y = 0, de x = 16 a 12 (aterro em y < 0); P7 a 0,50 m da linha (dentro de 1 m, do lado
  oposto ao aterro) e P8 a 1,50 m (fora); permanente 1,00 → 1,00 tf/m² (retangular).

O que ler no TQS: as cargas do caso EMPU nas barras de cada pilar no pórtico (FOR0001.POR ou listagem do pórtico) e as
reações na fundação no EMPU, para conferir a soma (resultante de cada trapézio × comprimento da linha).

Uso: python -m tools.sonda_empuxo_tqs <pasta>  → grava original.estr e ida.json (rodada_pb8._gravar_ida).
"""
from __future__ import annotations

import sys
from pathlib import Path

from estructo.modelo import Edificio, Obra, Pavimento, Projeto
from estructo.modelo.elementos import CargaEmpuxo, Pilar, Viga, sincronizar_lances

TF = 9.80665
NOME = "Empuxo Sonda"                         # no TQS: EST-EMPUXO-SONDA
PILARES = {"P1": (0.0, 0.0, 0.40, 0.20), "P2": (4.0, 0.0, 0.40, 0.20), "P3": (8.0, 0.0, 0.40, 0.20),
           "P4": (0.0, 6.0, 0.40, 0.20), "P5": (4.0, 6.0, 0.40, 0.20), "P6": (8.0, 6.0, 0.40, 0.20),
           "P7": (12.0, 0.5, 0.20, 0.20), "P8": (16.0, 1.5, 0.20, 0.20),
           "P9": (12.0, 6.0, 0.40, 0.20), "P10": (16.0, 6.0, 0.40, 0.20)}
VIGAS = (("P1", "P2"), ("P2", "P3"), ("P3", "P7"), ("P7", "P8"), ("P4", "P5"), ("P5", "P6"), ("P6", "P9"),
         ("P9", "P10"), ("P1", "P4"), ("P2", "P5"), ("P3", "P6"), ("P7", "P9"), ("P8", "P10"))


def obra_sonda() -> Edificio:
    from estructo.modelo import sapatas as sp
    fund = Pavimento("Fundação", 0.0, 0.0, "Fundação")
    sub = Pavimento("Subsolo", 3.0, 3.0, "Subsolo")
    ter = Pavimento("Térreo", 6.0, 3.0, "Térreo")
    e = Edificio(NOME, "Residencial", pavimentos=[fund, sub, ter])
    pil = {}
    for nome, (x, y, b, h) in PILARES.items():
        p = Pilar(nome, x=x, y=y, nasce_pavimento_id=fund.id, morre_pavimento_id=ter.id)
        p.nasce_em = "Pilar, sapata, bloco, tubulão ou cortina"
        sincronizar_lances(e, p)
        for lc in p.lances:
            lc.b, lc.h = b, h
        e.pilares.append(p)
        pil[nome] = p
    for pav in (sub, ter):
        for k, (a, z) in enumerate(VIGAS, start=1):
            pa, pz = pil[a], pil[z]
            pav.vigas.append(Viga(f"V{k}", b=0.15, h=0.50, pontos=[(pa.x, pa.y), (pz.x, pz.y)]))
    for k, p in enumerate(e.pilares, start=1):
        fund.sapatas.append(sp.sapata_sob_pilares(e, fund.id, [p.id], "Isolada", aba=0.60, altura=0.60, nome=f"S{k}"))
    ter.cargas_empuxo.append(CargaEmpuxo([(8.0, -0.10), (0.0, -0.10)], fund.id, g_base=2.00 * TF, g_topo=0.50 * TF,
                                         q_base=0.30 * TF, q_topo=0.30 * TF, nome="EMP1"))
    sub.cargas_empuxo.append(CargaEmpuxo([(16.10, 6.0), (16.10, 1.5)], fund.id, g_base=1.50 * TF, g_topo=0.0,
                                         nome="EMP2"))
    ter.cargas_empuxo.append(CargaEmpuxo([(16.0, 0.0), (12.0, 0.0)], sub.id, g_base=1.00 * TF, g_topo=1.00 * TF,
                                         nome="EMP3"))
    return e


def projeto_sonda() -> Projeto:
    return Projeto(obra=Obra("Sonda de empuxo (validação TQS)"), edificios=[obra_sonda()])


def main(argv: list[str]) -> int:
    from tools.tqs_ponte.rodada_pb8 import _gravar_ida
    destino = Path(argv[1]) if len(argv) > 1 else Path("sonda-empuxo")
    return _gravar_ida(projeto_sonda(), destino)


if __name__ == "__main__":
    raise SystemExit(main(sys.argv))
