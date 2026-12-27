"""VI.11i: modelo-padrão de FUNDAÇÕES da validação Estructo × TQS (pedido do Eng. Rodrigo de 26/12/2026, mais edifícios
padrão). As obras-padrão anteriores só têm sapata isolada centrada e bloco em malha sob um pilar; esta reúne, num prédio baixo e
simples, os outros tipos que a ponte leva ao TQS:

- Malha 4 × 2 vãos de 5 m (x 0–20, y 0–10); Fundação (0,00), Piso 1 (3,00), Tipo com 2 repetições e Cobertura (12,00), pé-direito
  de 3,00 m. Vigas 15 × 50, lajes maciças de 12 cm, Modelo IV, vento da obra-padrão.
- SAPATAS (x ≤ 11,5): de DIVISA sob P1, P6 e P11, com VIGA ALAVANCA até as sapatas de P2, P7 e P12; EXCÊNTRICA e rebaixada 50 cm
  sob o P3; de ALTURA CONSTANTE sob o P13; ASSOCIADA sob P8 e P16, a 1,50 m um do outro.
- BLOCOS (x ≥ 15), estacas ø30 de 12 m: 2 estacas (P4), 1 estaca (P5), 4 estacas com 10 cm de EXCENTRICIDADE (P10), 3 em triângulo
  (P14), 3 em linha (P15) e 6 estacas sob DOIS PILARES (P9 e P17, a 1,50 m um do outro).
- CINTAS 15 × 50 na Fundação, ligando os blocos, com 0,50 tf/m de parede.

Valores redondos em tf. Nada aqui é projeto: são dados de entrada de validação.

Uso: python -m tools.obra_padrao_fundacoes_tqs [destino.estr]
"""
from __future__ import annotations

import dataclasses
import sys
from pathlib import Path

from estructo.modelo import Criterio, Edificio, Obra, Projeto, arquivo
from estructo.modelo.elementos import CargaAplicada, Pilar, Viga, sincronizar_lances
from tools.obra_padrao_comum import TF, empilhar, laje_painel, vento_padrao

DESTINO = Path(__file__).resolve().parents[1] / "exemplos" / ("Obra-padrao-fundacoes-TQS" + arquivo.EXTENSAO)
NOME = "OP Fundacoes"                         # no TQS: EST-OP-FUNDACOES
XS = (0.0, 5.0, 10.0, 15.0, 20.0)             # m
YS = (0.0, 5.0, 10.0)
VIZINHOS = {"P16": (11.5, 5.0), "P17": (16.5, 5.0)}
LADO, B, H, H_LAJE = 0.30, 0.15, 0.50, 0.12
ALVENARIA = 0.50                              # tf/m nas vigas de borda dos pisos e nas cintas
CARGAS = {"Piso 1": (0.10, 0.15), "Tipo": (0.10, 0.15), "Cobertura": (0.10, 0.10)}       # tf/m²
DIVISAS = {"P1": "P2", "P6": "P7", "P11": "P12"}                  # sapata de divisa e a do equilíbrio
DIVISA_B, DIVISA_L = 1.40, 2.00               # m
EXCENTRICIDADE_SAPATA, REBAIXO = 0.20, 0.50   # m, S do P3
ESTACA_D, ESTACA_L, EXCENTRICIDADE_BLOCO = 0.30, 12.0, 0.10       # m
BLOCOS = {("P4",): (2, "2 em linha"), ("P5",): (1, "1 estaca"), ("P10",): (4, "Quadrado 2 × 2"), ("P14",): (3, "Triangular"),
          ("P15",): (3, "3 em linha"), ("P9", "P17"): (6, "2 × 3")}


def _pilares(e: Edificio, fund, cob) -> dict[str, str]:
    lugares = {f"P{k}": (x, y) for k, (y, x) in enumerate(((y, x) for y in YS for x in XS), start=1)} | VIZINHOS
    for nome, (x, y) in lugares.items():
        p = Pilar(nome, x=x, y=y, nasce_pavimento_id=fund.id, morre_pavimento_id=cob.id)
        p.nasce_em = "Pilar, sapata, bloco, tubulão ou cortina"
        sincronizar_lances(e, p)
        for lc in p.lances:
            lc.b = lc.h = LADO
        e.pilares.append(p)
    return {p.nome: p.id for p in e.pilares}


def _piso(pav, chave: str) -> None:
    eixos = [((XS[0], y), (XS[-1], y)) for y in (YS[0], YS[-1])] + [((x, YS[0]), (x, YS[-1])) for x in (XS[0], XS[-1])]
    eixos += [((XS[0], YS[1]), (XS[-1], YS[1]))] + [((x, YS[0]), (x, YS[-1])) for x in XS[1:-1]]
    for k, (a, z) in enumerate(eixos, start=1):
        v = Viga(f"V{k}", b=B, h=H, pontos=[a, z])
        if chave != "Cobertura" and k <= 4:
            v.cargas.append(CargaAplicada("Permanente", ALVENARIA * TF))
        pav.vigas.append(v)
    g, q = CARGAS[chave]
    for x0, x1 in zip(XS, XS[1:]):
        for y0, y1 in zip(YS, YS[1:]):
            pav.lajes.append(laje_painel(f"L{len(pav.lajes) + 1}", x0, y0, x1, y1, H_LAJE, g, q))


def _sapatas(e: Edificio, fund, ids: dict[str, str]) -> None:
    from estructo.modelo import sapatas as sp

    def sapata(nomes, tipo="Isolada", **k):
        s = sp.sapata_sob_pilares(e, fund.id, [ids[n] for n in nomes], tipo, altura=0.60, nome=f"S{len(fund.sapatas) + 1}", **k)
        fund.sapatas.append(s)
        return s
    for divisa, interno in DIVISAS.items():
        a = sapata([divisa], "Divisa", dimensoes=(DIVISA_B, DIVISA_L), lado_divisa="Esquerda")
        b = sapata([interno], aba=0.80)
        fund.vigas_alavanca.append(sp.viga_alavanca_entre(e, fund, a.id, b.id, b=0.30, h=0.60, nome=f"VA{len(fund.vigas_alavanca) + 1}"))
    s = sapata(["P3"], aba=0.80)
    s.contorno = [(x + EXCENTRICIDADE_SAPATA, y) for x, y in s.contorno]
    s.desnivel_topo = REBAIXO
    sapata(["P13"], aba=0.80, altura_borda=0.60)
    sapata(["P8", "P16"], "Associada", aba=0.80)


def _blocos(e: Edificio, fund, ids: dict[str, str]) -> None:
    from estructo.fundacoes.blocos import arranjos as ar
    from estructo.modelo.blocos import bloco_sob_pilares
    for pilares, (n, nome) in BLOCOS.items():
        arranjo = next(a for a in ar.CATALOGO[n] if a.nome == nome)
        k = f"B{len(fund.blocos) + 1}"
        origem = (XS[-1] + EXCENTRICIDADE_BLOCO, YS[1]) if pilares == ("P10",) else None
        b = bloco_sob_pilares(e, fund.id, [ids[p] for p in pilares], arranjo, ESTACA_D, nome=k, origem=origem)
        b.estacas = [dataclasses.replace(est, comprimento=ESTACA_L) for est in b.estacas]
        fund.blocos.append(b)
    for k, (a, z) in enumerate((((15.0, 0.0), (20.0, 0.0)), ((15.0, 10.0), (20.0, 10.0)), ((15.0, 0.0), (15.0, 10.0)),
                                ((20.0, 0.0), (20.0, 10.0))), start=1):
        v = Viga(f"V{k}", b=B, h=H, pontos=[a, z])
        v.cargas.append(CargaAplicada("Permanente", ALVENARIA * TF))
        fund.vigas.append(v)


def obra_fundacoes() -> Edificio:
    pavs = empilhar([("Fundação", 1, "Fundação"), ("Piso 1", 1, "Tipo"), ("Tipo", 2, "Tipo"),
                     ("Cobertura", 1, "Cobertura")])
    fund, piso1, tipo, cob = pavs
    e = Edificio(NOME, "Residencial", pavimentos=pavs)
    ids = _pilares(e, fund, cob)
    for pav, chave in ((piso1, "Piso 1"), (tipo, "Tipo"), (cob, "Cobertura")):
        _piso(pav, chave)
    _sapatas(e, fund, ids)
    _blocos(e, fund, ids)
    vento_padrao(e)
    return e


def projeto_fundacoes() -> Projeto:
    e = obra_fundacoes()
    proj = Projeto(obra=Obra("Obra-padrão de fundações (validação TQS)"), edificios=[e])
    proj.criterios.append(Criterio("analise_acoes_horizontais", 1.0, "edifício", e.id))
    proj.criterios.append(Criterio("els_fator_modulo", 1.1, "edifício", e.id))          # como o TQS (D-2603)
    return proj


def main(argv: list[str]) -> int:
    destino = Path(argv[1]) if len(argv) > 1 else DESTINO
    destino.parent.mkdir(parents=True, exist_ok=True)
    destino.unlink(missing_ok=True)
    print(f"Gravado: {arquivo.salvar(projeto_fundacoes(), destino)}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main(sys.argv))
