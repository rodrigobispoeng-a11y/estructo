"""VI.11l (D-3879): sonda do EMPUXO DA ESCADA no TQS. Na EST-OP-ESCADA o empuxo da escada sai de 4 a 6 % menor que o do TQS em dois
pilares; aqui a escada está sozinha entre quatro pilares, sem laje de piso, no MODELO VI. Quatro células a cada 10 m em x, todas com
dois pisos do Tipo e pilares 30 × 30 nos cantos de 3 × 4 m, a viga V.1 (y = 0) no piso, a do patamar (y = 4) a meia altura e o patamar apoiado nela:

- A: um lance de 1,30 m encostado à esquerda e o patamar na largura toda (o empuxo entra excêntrico: conta a inércia no plano);
- B: um lance na largura toda, 2,80 m (simétrico: só a rigidez axial e a vertical);
- C: os dois lances de 1,30 m da EST-OP-ESCADA, o de baixo saindo da viga do piso inferior;
- D: a célula B sem o lance (referência do patamar e das vigas).

Uso: python -m tools.sonda_escada_tqs ida.json [projeto.estr]
"""
from __future__ import annotations

import sys

from estructo.modelo import (
    Criterio,
    Edificio,
    NivelAuxiliar,
    Obra,
    Pavimento,
    Projeto,
    arquivo,
)
from estructo.modelo import sapatas as sp
from estructo.modelo.elementos import (
    ApoioEscada,
    CargaAplicada,
    Escada,
    Laje,
    Pilar,
    Viga,
    sincronizar_lances,
)
from estructo.tqs import ida
from tools import obra_padrao_escada_tqs as op
from tools.obra_padrao_comum import TF, vento_padrao

NOME = "Sonda Escada"                         # no TQS: EST-SONDA-ESCADA
PASSO, LX, LY = 10.0, 3.0, 4.0
Y_PATAMAR = op.Y_PATAMAR - op.YS[1]           # 2,60 m, com os 10 pisos de 28 cm até a face do patamar na EST-OP-ESCADA
LADO = 0.30
LANCES = {"A": ("esquerda",), "B": ("inteiro",), "C": ("esquerda", "direita"), "D": ()}


def _escada(nome, x, largura, ys, desniveis, extremo, viga, patamar) -> Escada:
    g, q = op.CARGA_ESCADA
    return Escada(nome, pontos=[(x, y) for y in ys], largura=largura, espessura=op.H_LANCE, espelho=op.ESPELHO, piso=op.PISO,
                  desnivel_inicio=desniveis[0], desnivel_fim=desniveis[1],
                  cargas=[CargaAplicada("Permanente", g * TF), CargaAplicada("Variável", q * TF)],
                  apoios=[ApoioEscada(viga.id, "Viga", extremo, "Articulada"),
                          ApoioEscada(patamar.id, "Laje", "Fim" if extremo == "Início" else "Início", "Articulada")])


def _celula(e: Edificio, fund, base, piso, k: int, lances) -> None:
    x0, meio, folga = k * PASSO, op.PE_DIREITO / 2, op.FOLGA_FACE
    for dx, dy in ((0.0, 0.0), (LX, 0.0), (0.0, LY), (LX, LY)):
        p = Pilar(f"P{len(e.pilares) + 1}", x=x0 + dx, y=dy, nasce_pavimento_id=fund.id, morre_pavimento_id=piso.id)
        p.nasce_em = "Pilar, sapata, bloco, tubulão ou cortina"
        sincronizar_lances(e, p)
        for lc in p.lances:
            lc.b = lc.h = LADO
        e.pilares.append(p)
    n = 10 * (k + 1)
    for pav in (base, piso):
        for i, (a, z) in enumerate((((x0, 0.0), (x0 + LX, 0.0)), ((x0, LY), (x0 + LX, LY)), ((x0, 0.0), (x0, LY)),
                                    ((x0 + LX, 0.0), (x0 + LX, LY))), start=1):
            pav.vigas.append(Viga(f"V{n + i}", b=op.B, h=op.H, pontos=[a, z]))
    piso.vigas.append(Viga(f"V{900 + n}", b=op.VIGA_PATAMAR[0], h=op.VIGA_PATAMAR[1], pontos=[(x0, LY), (x0 + LX, LY)], nivel_auxiliar=1))
    g, q = op.CARGA_ESCADA
    patamar = Laje(f"L{900 + n}", contorno=[(x0 + folga, Y_PATAMAR), (x0 + LX - folga, Y_PATAMAR), (x0 + LX - folga, LY), (x0 + folga, LY)],
                   espessura=op.H_LANCE, nivel_auxiliar=1)
    patamar.cargas = [CargaAplicada("Permanente", g * TF), CargaAplicada("Variável", q * TF)]
    piso.lajes.append(patamar)
    viga = next(v for v in piso.vigas if v.nome == f"V{n + 1}")
    inteiro = LX - 2 * folga
    for i, lado in enumerate(lances, start=1):
        largura = inteiro if lado == "inteiro" else op.LARGURA
        x = x0 + (LX - folga - largura / 2 if lado == "direita" else folga + largura / 2)
        # um lance só desce do piso ao patamar; o outro sobe da viga do piso de baixo
        if lado == "direita":
            piso.escadas.append(_escada(f"E{n + i}", x, largura, (0.0, Y_PATAMAR), (op.PE_DIREITO, meio), "Início", viga, patamar))
        else:
            piso.escadas.append(_escada(f"E{n + i}", x, largura, (Y_PATAMAR, 0.0), (meio, 0.0), "Fim", viga, patamar))


def projeto() -> Projeto:
    z = op.PE_DIREITO
    fund = Pavimento("Fundação", 0.0, 0.0, "Fundação")
    base, piso = Pavimento("Piso 1", z, z, "Tipo"), Pavimento("Tipo", 2 * z, z, "Tipo", repeticoes=2)
    e = Edificio(NOME, "Residencial", pavimentos=[fund, base, piso])
    e.modelo_estrutural = "VI"
    piso.niveis_auxiliares.append(NivelAuxiliar(1, desnivel=z / 2))
    for k, lances in enumerate(LANCES.values()):
        _celula(e, fund, base, piso, k, lances)
    for k, p in enumerate(e.pilares, start=1):
        fund.sapatas.append(sp.sapata_sob_pilares(e, fund.id, [p.id], "Isolada", aba=0.40, altura=0.50, nome=f"S{k}"))
    vento_padrao(e)
    proj = Projeto(obra=Obra("Sonda do empuxo da escada (validação TQS)"), edificios=[e])
    proj.criterios.append(Criterio("analise_acoes_horizontais", 1.0, "edifício", e.id))
    return proj


def main(argv: list[str]) -> int:
    proj = projeto()
    ida.gravar(proj.edificios[0], argv[1], proj, escada_inteira=True)
    print(f"Gravado: {argv[1]}")
    if len(argv) > 2:
        print(f"Gravado: {arquivo.salvar(proj, argv[2])}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main(sys.argv))
