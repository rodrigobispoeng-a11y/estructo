"""VI.11k: modelo-padrão de ESCADAS E RESERVATÓRIO da validação Estructo × TQS (pedido do Eng. Rodrigo de 26/12/2026, mais
edifícios padrão). Nas obras-padrão anteriores a escada era um lance só, levado ao TQS como carga, e a água do reservatório, uma
carga na laje. Aqui os dois estão no pórtico, no MODELO VI:

- Malha de 16 × 9 m (x 0, 3, 8, 13, 16; y 0, 5, 9); Fundação (0,00), Piso 1 (3,40), Tipo com 3 repetições, Cobertura (17,00), Fundo do
  reservatório (19,00) e Tampa (21,00); C30 em tudo, sapatas isoladas e o vento da obra-padrão.
- ESCADA A (x 0–3, y 5–9), no Tipo: dois lances de 1,30 m e 10 espelhos de 17 cm, com o PATAMAR APOIADO NA VIGA V901 do nível
  auxiliar, a meia altura, entre o P11 e o P12.
- ESCADA B (x 13–16, y 5–9), no Tipo: os mesmos lances com o PATAMAR SOLTO, sustentado só por eles.
- RESERVATÓRIO ELEVADO de 5 × 4 m (x 3–8, y 5–9), sobre o P7, P8, P12 e P13: as paredes são VIGAS-PAREDE 20 × 185 invertidas na planta do Fundo (o fundo
  delas é o da laje de fundo), e a tampa tem vigas 20 × 30 que completam as paredes (D-3870). Água de 1,50 m como permanente na laje de fundo.

Valores redondos em tf. Nada aqui é projeto: são dados de entrada de validação.

Uso: python -m tools.obra_padrao_escada_tqs [destino.estr] [--ida ida.json]   (o pacote para o TQS, com a escada inteira, D-3871)
"""
from __future__ import annotations

import argparse
import sys
from pathlib import Path

from estructo.modelo import Criterio, Edificio, NivelAuxiliar, Obra, Pavimento, Projeto, arquivo
from estructo.modelo import sapatas as sp
from estructo.modelo.elementos import (
    ApoioEscada, CargaAplicada, Escada, Laje, Pilar, Viga, sincronizar_lances,
)
from estructo.tqs import ida
from tools.obra_padrao_comum import TF, laje_painel, vento_padrao

DESTINO = Path(__file__).resolve().parents[1] / "exemplos" / ("Obra-padrao-escada-TQS" + arquivo.EXTENSAO)
NOME = "OP Escada"                            # no TQS: EST-OP-ESCADA
XS = (0.0, 3.0, 8.0, 13.0, 16.0)              # m
YS = (0.0, 5.0, 9.0)
PE_DIREITO, TIPOS = 3.40, 3
PE_FUNDO, PE_TAMPA = 2.00, 2.00
B, H, H_LAJE = 0.20, 0.50, 0.12
CARGAS = {"Piso 1": (0.10, 0.20), "Tipo": (0.10, 0.20), "Cobertura": (0.10, 0.10)}       # tf/m²
ALVENARIA = 0.50                              # tf/m nas vigas de borda do Piso 1 e do Tipo
# escadas: dois lances de 10 espelhos entre o eixo da V5 (y = 5) e o patamar (y = 7,60)
LARGURA, ESPELHO, PISO, H_LANCE = 1.30, 0.17, 0.28, 0.15
Y_PATAMAR, Y_FIM_SOLTO, FOLGA_FACE = 7.60, 8.80, 0.10
CARGA_ESCADA = (0.10, 0.30)                   # tf/m²
VIGA_PATAMAR = (0.20, 0.40)
# reservatório (D-3870)
H_FUNDO, H_TAMPA, H_VIGA_TAMPA, LAMINA = 0.15, 0.10, 0.30, 1.50
H_PAREDE = PE_TAMPA - H_VIGA_TAMPA + H_FUNDO  # 1,85 m: do fundo da laje de fundo até a viga da tampa
TOPO_PAREDE = -(H_PAREDE - H_FUNDO)           # DFS (m, positivo para baixo)
RESERVATORIO = (XS[1], YS[1], XS[2], YS[2])


def _pilares(e: Edificio, fund, cob, tampa) -> None:
    for y in YS:
        for x in XS:
            do_reservatorio = x in (XS[1], XS[2]) and y in (YS[1], YS[2])
            p = Pilar(f"P{len(e.pilares) + 1}", x=x, y=y, nasce_pavimento_id=fund.id,
                      morre_pavimento_id=(tampa if do_reservatorio else cob).id)
            p.nasce_em = "Pilar, sapata, bloco, tubulão ou cortina"
            sincronizar_lances(e, p)
            for lc in p.lances:
                lc.b, lc.h = (0.30, 0.50) if y == YS[1] else ((0.50, 0.30) if x in XS[1:-1] else (0.30, 0.30))
            e.pilares.append(p)


def _vigas(pav, h: float, alvenaria: bool) -> dict[str, Viga]:
    eixos = {"V1": ((XS[0], YS[0]), (XS[-1], YS[0])), "V2": ((XS[0], YS[-1]), (XS[-1], YS[-1])),
             "V3": ((XS[0], YS[0]), (XS[0], YS[-1])), "V4": ((XS[-1], YS[0]), (XS[-1], YS[-1])),
             "V5": ((XS[0], YS[1]), (XS[-1], YS[1]))}
    eixos |= {f"V{k}": ((x, YS[0]), (x, YS[-1])) for k, x in enumerate(XS[1:-1], start=6)}
    vigas = {nome: Viga(nome, b=B, h=h, pontos=list(pts)) for nome, pts in eixos.items()}
    if alvenaria:
        for nome in ("V1", "V2", "V3", "V4"):
            vigas[nome].cargas.append(CargaAplicada("Permanente", ALVENARIA * TF))
    pav.vigas.extend(vigas.values())
    return vigas


def _lajes(pav, chave: str, menos=()) -> None:
    g, q = CARGAS[chave]
    for x0, x1 in zip(XS, XS[1:]):
        for y0, y1 in zip(YS, YS[1:]):
            if (x0, y0) not in menos:
                pav.lajes.append(laje_painel(f"L{len(pav.lajes) + 1}", x0, y0, x1, y1, H_LAJE, g, q))


def _escadas(tipo, v5: Viga) -> None:
    """Escada A no primeiro vão em x e escada B no último: o primeiro lance de cada uma sobe da V5 do piso de baixo ao patamar."""
    meio = PE_DIREITO / 2
    tipo.niveis_auxiliares.append(NivelAuxiliar(1, desnivel=meio))
    v901 = Viga("V901", b=VIGA_PATAMAR[0], h=VIGA_PATAMAR[1], pontos=[(XS[0], YS[-1]), (XS[1], YS[-1])], nivel_auxiliar=1)
    tipo.vigas.append(v901)
    g, q = CARGA_ESCADA
    for k, (x0, x1) in enumerate(((XS[0], XS[1]), (XS[-2], XS[-1]))):
        solto = k == 1
        dentro = (x0 + FOLGA_FACE, x1 - FOLGA_FACE)
        patamar = Laje(f"L{901 + k}", contorno=[(dentro[0], Y_PATAMAR), (dentro[1], Y_PATAMAR),
                                              (dentro[1], Y_FIM_SOLTO if solto else YS[-1]), (dentro[0], Y_FIM_SOLTO if solto else YS[-1])],
                       espessura=H_LANCE, nivel_auxiliar=1)
        patamar.cargas = [CargaAplicada("Permanente", g * TF), CargaAplicada("Variável", q * TF)]
        tipo.lajes.append(patamar)
        esquerda, direita = dentro[0] + LARGURA / 2, dentro[1] - LARGURA / 2
        base, chegada = (YS[1],), (Y_PATAMAR,)
        for nome, x, ys, desniveis, extremo in (
                (f"E{2 * k + 1}", esquerda, base + chegada, (PE_DIREITO, meio), "Início"),
                (f"E{2 * k + 2}", direita, chegada + base, (meio, 0.0), "Fim")):
            tipo.escadas.append(Escada(
                nome, pontos=[(x, y) for y in ys], largura=LARGURA, espessura=H_LANCE, espelho=ESPELHO, piso=PISO,
                desnivel_inicio=desniveis[0], desnivel_fim=desniveis[1],
                cargas=[CargaAplicada("Permanente", g * TF), CargaAplicada("Variável", q * TF)],
                apoios=[ApoioEscada(v5.id, "Viga", extremo, "Articulada"),
                        ApoioEscada(patamar.id, "Laje", "Fim" if extremo == "Início" else "Início", "Articulada")]))


def _reservatorio(fundo, tampa) -> None:
    x0, y0, x1, y1 = RESERVATORIO
    lados = {"V1": ((x0, y0), (x1, y0)), "V2": ((x0, y1), (x1, y1)), "V3": ((x0, y0), (x0, y1)), "V4": ((x1, y0), (x1, y1))}
    for nome, pts in lados.items():
        fundo.vigas.append(Viga(nome, b=B, h=H_PAREDE, dfs=TOPO_PAREDE, pontos=list(pts)))
        tampa.vigas.append(Viga(nome, b=B, h=H_VIGA_TAMPA, pontos=list(pts)))
    fundo.lajes.append(laje_painel("L1", x0, y0, x1, y1, H_FUNDO, 0.10 + LAMINA, 0.05))      # impermeabilização e água
    tampa.lajes.append(laje_painel("L1", x0, y0, x1, y1, H_TAMPA, 0.10, 0.10))


def obra_escada() -> Edificio:
    z = PE_DIREITO
    fund = Pavimento("Fundação", 0.0, 0.0, "Fundação")
    piso1 = Pavimento("Piso 1", z, z, "Tipo")
    tipo = Pavimento("Tipo", 2 * z, z, "Tipo", repeticoes=TIPOS)
    cob = Pavimento("Cobertura", (TIPOS + 2) * z, z, "Cobertura")
    fundo = Pavimento("Fundo", cob.cota + PE_FUNDO, PE_FUNDO, "Reservatório")
    tampa = Pavimento("Tampa", fundo.cota + PE_TAMPA, PE_TAMPA, "Reservatório")
    e = Edificio(NOME, "Residencial", pavimentos=[fund, piso1, tipo, cob, fundo, tampa])
    e.modelo_estrutural = "VI"
    _pilares(e, fund, cob, tampa)
    _vigas(piso1, H, alvenaria=True)
    _lajes(piso1, "Piso 1")
    vigas = _vigas(tipo, H, alvenaria=True)
    _lajes(tipo, "Tipo", menos={(XS[0], YS[1]), (XS[-2], YS[1])})
    _escadas(tipo, vigas["V5"])
    _vigas(cob, H, alvenaria=False)
    _lajes(cob, "Cobertura")
    _reservatorio(fundo, tampa)
    for k, p in enumerate(e.pilares, start=1):
        fund.sapatas.append(sp.sapata_sob_pilares(e, fund.id, [p.id], "Isolada", aba=0.70, altura=0.60, nome=f"S{k}"))
    vento_padrao(e)
    return e


def projeto_escada() -> Projeto:
    e = obra_escada()
    proj = Projeto(obra=Obra("Obra-padrão de escadas e reservatório (validação TQS)"), edificios=[e])
    proj.criterios.append(Criterio("analise_acoes_horizontais", 1.0, "edifício", e.id))
    proj.criterios.append(Criterio("els_fator_modulo", 1.1, "edifício", e.id))          # como o TQS (D-2603)
    return proj


def main(argv: list[str]) -> int:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("destino", nargs="?", type=Path, default=DESTINO)
    ap.add_argument("--ida", type=Path, help="grava também o pacote de ida ao TQS")
    args = ap.parse_args(argv[1:])
    projeto = projeto_escada()
    args.destino.parent.mkdir(parents=True, exist_ok=True)
    args.destino.unlink(missing_ok=True)
    print(f"Gravado: {arquivo.salvar(projeto, args.destino)}")
    if args.ida:
        ida.gravar(projeto.edificios[0], args.ida, projeto, escada_inteira=True)
        print(f"Gravado: {args.ida}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main(sys.argv))
