"""VI.11d3: modelo-padrão de CARGAS ESPECIAIS da validação Estructo × TQS (pedidos do Eng. Rodrigo: 13/12/2026,
«cargas especiais: redutor de sobrecarga, vento, empuxo» na fila dos modelos-padrão especiais; 21/12/2026, frente
«Cargas especiais contra o TQS»: redutor de sobrecarga, empuxo no subsolo e vento forte num prédio alto). Complementa a
obra-padrão (`tools/obra_padrao_tqs.py`) e a de transição (`tools/obra_padrao_trans_tqs.py`), só com o que a ponte leva
ao TQS:

- Malha 4 × 2 vãos de 6 m (x 0–24, y 0–12): o prédio é esbelto em y (altura / 12 m ≈ 4,8 na versão alta). Plantas:
  Fundação (0,00), Subsolo (3,00), Térreo (6,00), Tipo com N repetições (16 na versão alta, padrão, o máximo que o TQS
  do notebook aceita com as outras plantas: 20 pavimentos acima da fundação; em três plantas Tipo 1/2/3 para os pilares
  afinarem) e Cobertura; pé-direito de 3,00 m. Modelo IV.
- EMPUXO NO SUBSOLO (carga de empuxo solta, `CargaEmpuxo`, EMP.1/EMP.2): do topo da Fundação ao Térreo (6 m de terra)
  nas faces y = 0, x = 0 e x = 24, 25 cm para fora do eixo das vigas de borda (os pilares da face ficam a menos de 1 m
  da linha; sobre o eixo, o FXEXTME do TQS para);
  a face y = 12 fica livre (rampa), para o empuxo da face y = 0 não se equilibrar dentro do prédio e descer ao pórtico.
  Repouso com K0 = 0,5 e solo de 18 kN/m³: 0 no Térreo e 54 kN/m² na Fundação; sobrecarga de 10 kN/m² no aterro →
  5 kN/m² constante na parte acidental.
- REDUTOR DE SOBRECARGA (`Pavimento.redutor_sobrecarga`, caso «Variável reduzida» dos pilares e fundações, D-2079): por
  pavimento, crescendo para baixo como na NBR 6120:2019, 6.12 (Cobertura 0; Tipo 3 20 %, Tipo 2 40 %, Tipo 1, Térreo e
  Subsolo 60 % na versão alta; Tipo 20 %, Térreo 40 % e Subsolo 60 % na curta). É dado de entrada de validação, igual
  nos dois programas: o Estructo guarda um redutor por pavimento (todas as repetições), e a ponte o leva a cada piso.
- VENTO FORTE: V0 45 m/s, S1 = S3 = 1, categoria II (terreno aberto), classe pela altura, 4 ângulos com o Ca da
  obra-padrão, sem excentricidade, a partir do Térreo (cota inicial 6,00: o subsolo está enterrado).
- Pilares pré-dimensionados pela carga de cada lance (`tools/obra_padrao_comum.lado_pela_carga`), com o lado maior em
  y nos internos e nas bordas x = 0/24, contra o vento na direção esbelta; fck 40 nos pilares da alta e 30 na curta.
  Vigas 20 × 60 no Subsolo e no Térreo, 15 × 50 nas demais; lajes maciças por painel (15 cm no Subsolo e no Térreo,
  12 nas outras). Alvenaria de 0,50 tf/m nas vigas de borda dos Tipos.
- Fundações: um bloco de estacas ø40 sob cada pilar, com o menor arranjo do catálogo que leva a carga.

Valores redondos em tf. Nada aqui é projeto: são dados de entrada de validação.

Uso: python -m tools.obra_padrao_cargas_tqs [--tipos N] [destino.estr]
"""
from __future__ import annotations

import math
import sys
from pathlib import Path

from estructo.modelo import Criterio, Edificio, Obra, Projeto, arquivo
from estructo.modelo.elementos import CargaAplicada, CargaEmpuxo, Pilar, Viga, sincronizar_lances
from estructo.modelo.vento import CasoVento
from tools.obra_padrao_comum import (
    PE_DIREITO, TF, argumentos, blocos_pela_carga, carga_lance, empilhar, grupos_tipo, lado_pela_carga, laje_painel,
)
from tools.obra_padrao_tqs import CA_X, CA_Y

PASTA = Path(__file__).resolve().parents[1] / "exemplos"
TIPOS_PADRAO = 16                             # versão alta: 20 pavimentos acima da fundação, o limite do TQS do notebook
XS = (0.0, 6.0, 12.0, 18.0, 24.0)             # m
YS = (0.0, 6.0, 12.0)
ALVENARIA = 0.50                              # tf/m nas vigas de borda dos Tipos
CARGAS = {"Subsolo": (0.10, 0.30), "Térreo": (0.15, 0.30), "Tipo": (0.10, 0.15), "Cobertura": (0.10, 0.10)}
ESPESSURA = {"Subsolo": 0.15, "Térreo": 0.15, "Tipo": 0.12, "Cobertura": 0.12}
# empuxo em repouso (kN/m²): K0·γ·z na base da terra (6 m) e K0·sobrecarga no aterro, constante
K0, GAMA_SOLO, SOBRECARGA_ATERRO = 0.5, 18.0, 10.0
# faces com terra, no sentido em que o aterro fica à ESQUERDA (o da carga de empuxo, EMP.1): y = 0, x = 0 e x = 24,
# 25 cm para fora do eixo das vigas de borda, como o exemplo TSTMODEL1.PY do TQS: com a linha sobre o eixo da viga e
# pelos centros dos pilares, o FXEXTME do TQS V25 parou no Térreo (EST-OP-CARGAS-16, 21/12/2026; como nas variantes
# EST-PB7A–D da D-1175)
AFASTAMENTO = 0.25                            # m
FACES_EMPUXO = (((24.0, -AFASTAMENTO), (0.0, -AFASTAMENTO)), ((-AFASTAMENTO, 0.0), (-AFASTAMENTO, 12.0)),
                ((24.0 + AFASTAMENTO, 12.0), (24.0 + AFASTAMENTO, 0.0)))
V0_FORTE = 45.0                               # m/s


def nome(tipos: int) -> str:
    return f"OP Cargas {tipos}"                   # no TQS: EST-OP-CARGAS-16


def _chave(pav_nome: str) -> str:
    return "Tipo" if pav_nome.startswith("Tipo") else pav_nome


def _area(x: float, y: float) -> float:
    interno = 0.0 < y < YS[-1] and 0.0 < x < XS[-1]
    canto = x in (XS[0], XS[-1]) and y in (YS[0], YS[-1])
    return 36.0 if interno else (9.0 if canto else 18.0)


def _pilares(e: Edificio, fund, cob, fck: float, alto: bool) -> dict[str, float]:
    """Os 15 pilares da malha e as áreas de influência. Lado fixo de 30/25/30 cm (interno, borda, canto) na curta e
    40/30/40 na alta; o outro sai da carga, em y nos internos e nas bordas x = 0/24, em x nas bordas y = 0/12."""
    bi, bb, bc = (0.40, 0.30, 0.40) if alto else (0.30, 0.25, 0.30)
    areas: dict[str, float] = {}
    n = 0
    for y in YS:
        for x in XS:
            n += 1
            p = Pilar(f"P{n}", x=x, y=y, nasce_pavimento_id=fund.id, morre_pavimento_id=cob.id)
            p.nasce_em = "Pilar, sapata, bloco, tubulão ou cortina"
            sincronizar_lances(e, p)
            interno = 0.0 < y < YS[-1] and 0.0 < x < XS[-1]
            canto = x in (XS[0], XS[-1]) and y in (YS[0], YS[-1])
            for lc in p.lances:
                nk = carga_lance(e, p, lc.pavimento_id, _area(x, y))
                if interno:
                    lc.b, lc.h = bi, lado_pela_carga(nk, bi, 0.60, fck)
                elif canto:
                    lc.b, lc.h = bc, lado_pela_carga(nk, bc, bc, fck)
                elif y in (YS[0], YS[-1]):
                    lc.b, lc.h = lado_pela_carga(nk, bb, 0.50, fck), bb
                else:
                    lc.b, lc.h = bb, lado_pela_carga(nk, bb, 0.50, fck)
            areas[p.nome] = _area(x, y)
            e.pilares.append(p)
    return areas


def _vigas(pav, b: float, h: float, alvenaria: bool) -> None:
    def viga(nome_v, a, z):
        v = Viga(nome_v, b=b, h=h, pontos=[a, z])
        pav.vigas.append(v)
        return v
    borda = [viga("V1", (XS[0], YS[0]), (XS[-1], YS[0])), viga("V2", (XS[0], YS[-1]), (XS[-1], YS[-1])),
             viga("V3", (XS[0], YS[0]), (XS[0], YS[-1])), viga("V4", (XS[-1], YS[0]), (XS[-1], YS[-1]))]
    viga("V5", (XS[0], YS[1]), (XS[-1], YS[1]))
    for k, x in enumerate(XS[1:-1], start=6):
        viga(f"V{k}", (x, YS[0]), (x, YS[-1]))
    if alvenaria:
        for v in borda:
            v.cargas.append(CargaAplicada("Permanente", ALVENARIA * TF))


def _lajes(pav, chave: str) -> None:
    g, q = CARGAS[chave]
    k = 0
    for x0, x1 in zip(XS, XS[1:]):
        for y0, y1 in zip(YS, YS[1:]):
            k += 1
            pav.lajes.append(laje_painel(f"L{k}", x0, y0, x1, y1, ESPESSURA[chave], g, q))


def _empuxo(base, topo) -> None:
    """As três faces com terra, da Fundação (base) ao Térreo (topo), na planta do topo (como o TQS)."""
    altura = topo.cota - base.cota
    for k, (a, z) in enumerate(FACES_EMPUXO, start=1):
        topo.cargas_empuxo.append(CargaEmpuxo(
            [a, z], base.id, g_base=K0 * GAMA_SOLO * altura, g_topo=0.0,
            q_base=K0 * SOBRECARGA_ATERRO, q_topo=K0 * SOBRECARGA_ATERRO, nome=f"EMP{k}"))


def redutores(tipos: int) -> dict[str, float]:
    """Fração reduzida da carga variável por pavimento (dado de entrada; NBR 6120:2019, 6.12 como guia)."""
    if tipos <= 10:
        return {"Subsolo": 0.60, "Térreo": 0.40, "Tipo": 0.20}
    return {"Subsolo": 0.60, "Térreo": 0.60, "Tipo 1": 0.60, "Tipo 2": 0.40, "Tipo 3": 0.20}


def vento_forte(e: Edificio, cota_inicial: float) -> None:
    """V0 45 m/s, S1 = S3 = 1, categoria II, 4 ângulos com o Ca da obra-padrão, sem excentricidade, a partir do Térreo;
    classe pela maior dimensão (NBR 6123, 5.3.3: A até 20 m, B até 50 m, C acima)."""
    altura = max(p.cota + PE_DIREITO * (p.repeticoes - 1) for p in e.pavimentos) - cota_inicial
    e.vento.v0, e.vento.origem_v0 = V0_FORTE, "validação: vento forte"
    e.vento.s1, e.vento.s3, e.vento.categoria = 1.0, 1.0, "II"
    e.vento.classe = "C" if altura > 50.0 else "B"
    e.vento.excentricidade = 0.0
    e.vento.casos = [CasoVento(math.radians(a), ca=CA_Y if a in (90.0, 270.0) else CA_X, cota_inicial=cota_inicial)
                     for a in (90.0, 270.0, 0.0, 180.0)]


def obra_cargas(tipos: int = TIPOS_PADRAO) -> Edificio:
    grupos = grupos_tipo(tipos)
    pavs = empilhar([("Fundação", 1, "Fundação"), ("Subsolo", 1, "Tipo"), ("Térreo", 1, "Tipo"),
                     *[(g, r, "Tipo") for g, r in grupos], ("Cobertura", 1, "Cobertura")])
    fund, sub, terreo, *tipos_pavs, cob = pavs
    e = Edificio(nome(tipos), "Residencial", pavimentos=pavs)
    e.fck_pilares = 30.0 if tipos <= 10 else 40.0
    areas = _pilares(e, fund, cob, e.fck_pilares, tipos > 10)
    for pav in (sub, terreo):
        _vigas(pav, 0.20, 0.60, alvenaria=False)
        _lajes(pav, pav.nome)
    for pav in tipos_pavs:
        _vigas(pav, 0.15, 0.50, alvenaria=True)
        _lajes(pav, "Tipo")
    _vigas(cob, 0.15, 0.50, alvenaria=False)
    _lajes(cob, "Cobertura")
    _empuxo(fund, terreo)
    for pav in pavs:
        r = redutores(tipos).get(pav.nome)
        if r is not None:
            pav.redutor_sobrecarga = r
    blocos_pela_carga(e, fund, areas)
    vento_forte(e, terreo.cota)
    return e


def projeto_cargas(tipos: int = TIPOS_PADRAO) -> Projeto:
    e = obra_cargas(tipos)
    proj = Projeto(obra=Obra("Obra-padrão de cargas especiais (validação TQS)"), edificios=[e])
    proj.criterios.append(Criterio("analise_acoes_horizontais", 1.0, "edifício", e.id))
    proj.criterios.append(Criterio("els_fator_modulo", 1.1, "edifício", e.id))          # como o TQS (D-2603)
    return proj


def destino_padrao(tipos: int) -> Path:
    return PASTA / (f"Obra-padrao-cargas-{tipos}-TQS" + arquivo.EXTENSAO)


def main(argv: list[str]) -> int:
    tipos, args = argumentos(argv)
    if "--tipos" not in argv:
        tipos = TIPOS_PADRAO
    destino = Path(args[0]) if args else destino_padrao(tipos)
    destino.parent.mkdir(parents=True, exist_ok=True)
    if destino.exists():
        destino.unlink()
    print(f"Gravado: {arquivo.salvar(projeto_cargas(tipos), destino)}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main(sys.argv))
