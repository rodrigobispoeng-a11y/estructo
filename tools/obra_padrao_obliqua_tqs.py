"""VI.11i: modelo-padrão de PLANTA NÃO ORTOGONAL da validação Estructo × TQS (pedido do Eng. Rodrigo de 26/12/2026, mais
edifícios padrão). Reúne o que nenhuma das obras-padrão anteriores tem, todas de malha ortogonal com vento em 4 ângulos:

- Fundação (0,00), Piso 1 (3,00), Tipo com 3 repetições e Cobertura (15,00), pé-direito de 3,00 m, Modelo IV.
- FACHADA INCLINADA de (20; 0) a (15; 10), com os pilares P5, P9 e P11 alinhados com ela, e CANTO CORTADO a 45° entre (0; 5) e
  (5; 10): vigas oblíquas (V4 e V9), lajes TRIANGULARES (L7 e L10) e TRAPEZOIDAIS (L5 e L6).
- GRELHA DE VIGAS sem pilar nos cruzamentos: a V5 vence 12,50 m entre o P7 e o P9 e cruza a V7 e a V8, de 10 m.
- VIGA APOIADA EM VIGA, reta (V11) e na fachada inclinada (V10); pilar HEXAGONAL (P7).
- CARGAS LOCALIZADAS: parede oblíqua sobre a laje, concentradas na laje e na viga, carga numa região da laje num caso próprio
  («Equipamento», com os ψ dele) e carga em parte da viga.
- VENTO EM OITO ÂNGULOS (a cada 45°), com a excentricidade de 15 % nos dois sentidos: dezesseis casos.
- Sapatas isoladas, alinhadas com os pilares.

Valores redondos em tf. Nada aqui é projeto: são dados de entrada de validação.

Uso: python -m tools.obra_padrao_obliqua_tqs [destino.estr]
"""
from __future__ import annotations

import math
import sys
from pathlib import Path

from estructo.modelo import CasoCarga, Criterio, Edificio, Obra, Projeto, arquivo
from estructo.modelo.elementos import (
    CargaAplicada, CargaLinearLaje, CargaPontual, Laje, Pilar, Viga, sincronizar_lances,
)
from estructo.modelo.vento import CasoVento
from tools.obra_padrao_comum import TF, empilhar, vento_padrao
from tools.obra_padrao_tqs import CA_X, CA_Y

DESTINO = Path(__file__).resolve().parents[1] / "exemplos" / ("Obra-padrao-obliqua-TQS" + arquivo.EXTENSAO)
NOME = "OP Obliqua"                           # no TQS: EST-OP-OBLIQUA
FACHADA = ((20.0, 0.0), (17.5, 5.0), (15.0, 10.0))        # m
ANGULO_FACHADA = math.atan2(10.0, -5.0) - math.pi / 2     # do eixo y local do pilar (o lado maior) em relação ao y global
PILARES = {"P1": (0.0, 0.0), "P2": (5.0, 0.0), "P3": (10.0, 0.0), "P4": (15.0, 0.0), "P5": FACHADA[0], "P6": (0.0, 5.0),
           "P7": (5.0, 5.0), "P8": (5.0, 10.0), "P9": FACHADA[1], "P10": (10.0, 10.0), "P11": FACHADA[2]}
SECOES = {"P3": (0.60, 0.25), "P4": (0.60, 0.25), "P10": (0.60, 0.25), "P5": (0.20, 0.60), "P9": (0.30, 0.80),
          "P11": (0.20, 0.60)}                # b (x local) × h (y local), m; os demais 30 × 30
RAIO_HEXAGONO = 0.30                          # m, do centro ao vértice
B, H, H_GRELHA, H_LAJE = 0.20, 0.50, 0.70, 0.12
VIGAS = {"V1": ((0, 0), (20, 0)), "V2": ((5, 10), (15, 10)), "V3": ((0, 0), (0, 5)), "V4": (FACHADA[0], FACHADA[2]),
         "V5": ((0, 5), (17.5, 5)), "V6": ((5, 0), (5, 10)), "V7": ((10, 0), (10, 10)), "V8": ((15, 0), (15, 10)),
         "V9": ((0, 5), (5, 10)), "V10": ((15, 2.5), (18.75, 2.5)), "V11": ((2.5, 0), (2.5, 5))}
GRELHA = ("V5", "V7", "V8")
SOBRE_VIGAS = {"V7": ("V5",), "V8": ("V5",), "V10": ("V8", "V4"), "V11": ("V1", "V5")}
LAJES = {"L1": [(0, 0), (2.5, 0), (2.5, 5), (0, 5)], "L2": [(2.5, 0), (5, 0), (5, 5), (2.5, 5)],
         "L3": [(5, 0), (10, 0), (10, 5), (5, 5)], "L4": [(10, 0), (15, 0), (15, 5), (10, 5)],
         "L5": [(15, 0), (20, 0), (18.75, 2.5), (15, 2.5)], "L6": [(15, 2.5), (18.75, 2.5), (17.5, 5), (15, 5)],
         "L7": [(0, 5), (5, 5), (5, 10)], "L8": [(5, 5), (10, 5), (10, 10), (5, 10)],
         "L9": [(10, 5), (15, 5), (15, 10), (10, 10)], "L10": [(15, 5), (17.5, 5), (15, 10)]}
CARGAS = {"Piso 1": (0.10, 0.15), "Tipo": (0.10, 0.15), "Cobertura": (0.10, 0.10)}       # tf/m²
ALVENARIA = 0.50                              # tf/m nas vigas de contorno do Tipo
PSI_EQUIPAMENTO = (0.8, 0.7, 0.6)
CA_45 = 1.20
EXCENTRICIDADE = 15.0                         # %


def _pilares(e: Edificio, fund, cob) -> None:
    for nome, (x, y) in PILARES.items():
        p = Pilar(nome, x=x, y=y, nasce_pavimento_id=fund.id, morre_pavimento_id=cob.id)
        p.nasce_em = "Pilar, sapata, bloco, tubulão ou cortina"
        if (x, y) in FACHADA:
            p.angulo = ANGULO_FACHADA
        if nome == "P7":
            p.forma = "Poligonal"
        sincronizar_lances(e, p)
        for lc in p.lances:
            lc.b, lc.h = SECOES.get(nome, (0.30, 0.30))
            if nome == "P7":
                lc.poligono = [(RAIO_HEXAGONO * math.cos(math.radians(a)), RAIO_HEXAGONO * math.sin(math.radians(a)))
                               for a in range(0, 360, 60)]
                lc.b, lc.h = 2 * RAIO_HEXAGONO, math.sqrt(3.0) * RAIO_HEXAGONO
        e.pilares.append(p)


def _planta(pav, chave: str) -> None:
    for nome, eixo in VIGAS.items():
        v = Viga(nome, b=B, h=H_GRELHA if nome in GRELHA else H, pontos=[(float(x), float(y)) for x, y in eixo])
        if chave == "Tipo" and nome in ("V1", "V2", "V3", "V4", "V9"):
            v.cargas.append(CargaAplicada("Permanente", ALVENARIA * TF))
        pav.vigas.append(v)
    ids = {v.nome: v.id for v in pav.vigas}
    for v in pav.vigas:
        v.apoios = [ids[n] for n in SOBRE_VIGAS.get(v.nome, ())]
    g, q = CARGAS[chave]
    for nome, contorno in LAJES.items():
        laje = Laje(nome, contorno=[(float(x), float(y)) for x, y in contorno], espessura=H_LAJE)
        laje.cargas += [CargaAplicada("Permanente", g * TF), CargaAplicada("Variável", q * TF)]
        pav.lajes.append(laje)


def _cargas_localizadas(e: Edificio, tipo) -> None:
    equipamento = CasoCarga("Equipamento", "Variável", psi=PSI_EQUIPAMENTO)
    e.casos_carga.append(equipamento)
    lajes = {x.nome: x for x in tipo.lajes}
    lajes["L3"].cargas_lineares.append(CargaLinearLaje([(6.0, 1.0), (9.0, 4.0)], "Permanente", 0.40 * TF, "parede oblíqua"))
    lajes["L4"].cargas.append(CargaAplicada("Variável", 0.50 * TF, caso=equipamento.id,
                                            regiao=[(11.0, 1.0), (14.0, 1.0), (14.0, 4.0), (11.0, 4.0)]))
    v1 = next(v for v in tipo.vigas if v.nome == "V1")
    v1.cargas.append(CargaAplicada("Permanente", 0.60 * TF, trecho=(6.0, 12.0)))
    tipo.cargas_pontuais += [
        CargaPontual("C1", pontos=[(12.5, 7.5)], permanente=[0.0, 0.0, 1.00 * TF, 0.0, 0.0],
                     variavel=[0.0, 0.0, 0.50 * TF, 0.0, 0.0]),
        CargaPontual("C2", pontos=[(7.5, 10.0)], permanente=[0.0, 0.0, 2.00 * TF, 0.0, 0.0])]


def obra_obliqua() -> Edificio:
    from estructo.modelo import sapatas as sp
    pavs = empilhar([("Fundação", 1, "Fundação"), ("Piso 1", 1, "Tipo"), ("Tipo", 3, "Tipo"),
                     ("Cobertura", 1, "Cobertura")])
    fund, piso1, tipo, cob = pavs
    e = Edificio(NOME, "Residencial", pavimentos=pavs)
    _pilares(e, fund, cob)
    for pav, chave in ((piso1, "Piso 1"), (tipo, "Tipo"), (cob, "Cobertura")):
        _planta(pav, chave)
    _cargas_localizadas(e, tipo)
    for k, p in enumerate(e.pilares, start=1):
        base = {"dimensoes": (2.0, 2.0)} if p.nome == "P7" else {"aba": 0.70}
        fund.sapatas.append(sp.sapata_sob_pilares(e, fund.id, [p.id], "Isolada", altura=0.70, nome=f"S{k}", **base))
    vento_padrao(e)
    ca = {0: CA_X, 180: CA_X, 90: CA_Y, 270: CA_Y}
    e.vento.casos = [CasoVento(math.radians(a), ca=ca.get(a, CA_45)) for a in (90, 270, 0, 180, 45, 225, 135, 315)]
    e.vento.excentricidade = EXCENTRICIDADE
    return e


def projeto_obliqua() -> Projeto:
    e = obra_obliqua()
    proj = Projeto(obra=Obra("Obra-padrão de planta não ortogonal (validação TQS)"), edificios=[e])
    proj.criterios.append(Criterio("analise_acoes_horizontais", 1.0, "edifício", e.id))
    proj.criterios.append(Criterio("els_fator_modulo", 1.1, "edifício", e.id))          # como o TQS (D-2603)
    return proj


def main(argv: list[str]) -> int:
    destino = Path(argv[1]) if len(argv) > 1 else DESTINO
    destino.parent.mkdir(parents=True, exist_ok=True)
    destino.unlink(missing_ok=True)
    print(f"Gravado: {arquivo.salvar(projeto_obliqua(), destino)}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main(sys.argv))
