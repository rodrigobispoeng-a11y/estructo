"""Edifício de exemplo para testar a vista 3D à mão (pedido do Eng. Rodrigo, 09/11/2026).

Gera `exemplos/Edificio-exemplo-3D.estr`, que abre direto no Estructo (≡ Arquivo › Abrir projeto). É só geometria
para o roteiro do aceite do G02 (seleção, ocultar, isolar, transparência, cor, cortes, pavimento tipo): nenhuma
seção foi dimensionada e nada aqui é resultado de engenharia.

Edifício residencial de 14,0 × 10,5 m em planta:
- Fundação (−1,00), Térreo (0,00) com vigas baldrame, Tipo (3,00) com 6 repetições, Cobertura e Reservatório;
- 12 pilares numa malha de 3 × 4 vãos, com seções diferentes (fachada 20×50 girada, canto 20×40, centro 30×60);
  os 4 pilares do núcleo sobem até o fundo do reservatório, os outros param na cobertura;
- vigas em todas as linhas da malha, uma viga em L na fachada e uma viga invertida na cobertura;
- lajes por painel, com furo (shaft) numa laje do tipo, abertura na laje do térreo, sacada rebaixada em balanço.

Uso: python -m tools.exemplo_3d [caminho.estr]
"""
from __future__ import annotations

import math
import sys
from pathlib import Path

from estructo.modelo import Edificio, Obra, Pavimento, Projeto
from estructo.modelo import arquivo
from estructo.modelo.elementos import Abertura, Laje, Pilar, Viga, sincronizar_lances

DESTINO = Path(__file__).resolve().parents[1] / "exemplos" / ("Edificio-exemplo-3D" + arquivo.EXTENSAO)

XS = (0.0, 4.5, 9.5, 14.0)        # m, eixos dos pilares em x
YS = (0.0, 5.0, 10.5)             # m, eixos dos pilares em y
NUCLEO = {(1, 1), (2, 1), (1, 2), (2, 2)}   # pilares que sobem até o reservatório (índices em XS, YS)


def _retangulo(x0, y0, x1, y1):
    return [(x0, y0), (x1, y0), (x1, y1), (x0, y1)]


def edificio_exemplo() -> Edificio:
    fundacao = Pavimento("Fundação", -1.0, 1.0, "Fundação")
    terreo = Pavimento("Térreo", 0.0, 3.0, "Térreo")
    tipo = Pavimento("Tipo", 3.0, 2.88, "Tipo", repeticoes=6)
    cota_cob = 3.0 + 6 * 2.88
    cobertura = Pavimento("Cobertura", cota_cob, 2.0, "Cobertura")
    reservatorio = Pavimento("Reservatório", cota_cob + 2.0, 1.8, "Reservatório")
    pavs = [fundacao, terreo, tipo, cobertura, reservatorio]
    e = Edificio("Edifício Exemplo 3D", "Residencial", pavimentos=pavs)

    # pilares: P1..P12, linha a linha de y; seção conforme a posição
    n = 0
    for j, y in enumerate(YS):
        for i, x in enumerate(XS):
            n += 1
            canto = i in (0, len(XS) - 1) and j in (0, len(YS) - 1)
            fachada = (j in (0, len(YS) - 1)) and not canto
            centro = (i, j) in NUCLEO
            morre = cobertura if centro else tipo        # último lance: chega à planta de cima
            p = Pilar(f"P{n}", x=x, y=y, nasce_pavimento_id=fundacao.id, morre_pavimento_id=morre.id,
                      angulo=math.pi / 2 if fachada else 0.0)
            sincronizar_lances(e, p)
            b, h = (0.30, 0.60) if centro else (0.20, 0.40) if canto else (0.20, 0.50)
            for lc in p.lances:
                lc.b, lc.h = b, h
                if centro and lc.pavimento_id == cobertura.id:
                    lc.b, lc.h = 0.25, 0.50          # seção reduzida no topo
            e.pilares.append(p)

    def vigas_da_malha(pav, b, h, prefixo=1):
        k = prefixo
        for y in YS:
            pav.vigas.append(Viga(f"V{k}", b=b, h=h, pontos=[(XS[0], y), (XS[-1], y)]))
            k += 1
        for x in XS:
            pav.vigas.append(Viga(f"V{k}", b=b, h=h, pontos=[(x, YS[0]), (x, YS[-1])]))
            k += 1
        return k

    def lajes_da_malha(pav, espessura, pular=()):
        k = 1
        for i, (x0, x1) in enumerate(zip(XS, XS[1:])):
            for j, (y0, y1) in enumerate(zip(YS, YS[1:])):
                if (i, j) in pular:
                    continue
                pav.lajes.append(Laje(f"L{k}", contorno=_retangulo(x0, y0, x1, y1), espessura=espessura))
                k += 1
        return k

    # térreo: baldrame e laje de piso com uma abertura (passagem de tubulação)
    vigas_da_malha(terreo, 0.20, 0.60)
    lajes_da_malha(terreo, 0.10)
    laje_hall = terreo.lajes[3]          # painel x 4,5–9,5, y 5,0–10,5
    terreo.aberturas.append(Abertura("A1", laje_id=laje_hall.id,
                                     contorno=_retangulo(6.0, 6.5, 7.0, 7.5)))

    # tipo: malha, viga em L na sacada, shaft no painel central e sacada rebaixada em balanço
    k = vigas_da_malha(tipo, 0.15, 0.50)
    tipo.vigas.append(Viga(f"V{k}", b=0.15, h=0.40, pontos=[(4.5, 10.5), (4.5, 12.0), (9.5, 12.0), (9.5, 10.5)]))
    k_laje = lajes_da_malha(tipo, 0.12, pular={(1, 0)})
    tipo.lajes.append(Laje(f"L{k_laje}", contorno=_retangulo(4.5, 0.0, 9.5, 5.0), espessura=0.12,
                           furos=[_retangulo(6.5, 2.0, 7.5, 3.2)],
                           deslocamento_titulo=(0.0, -1.25)))   # J.15p: o título fora do shaft (C-08)
    tipo.lajes.append(Laje(f"L{k_laje + 1}", contorno=_retangulo(4.5, 10.5, 9.5, 12.0), espessura=0.10,
                           rebaixo=0.05))

    # cobertura: malha mais leve, com uma viga invertida (topo 50 cm acima do nível)
    vigas_da_malha(cobertura, 0.15, 0.40)
    cobertura.vigas.append(Viga("V20", b=0.15, h=0.60, dfs=-0.50, pontos=[(0.0, 7.5), (14.0, 7.5)]))
    lajes_da_malha(cobertura, 0.10)

    # reservatório sobre o núcleo
    x0, x1, y0, y1 = XS[1], XS[2], YS[1], YS[2]
    reservatorio.vigas += [
        Viga("V1", b=0.20, h=0.80, pontos=[(x0, y0), (x1, y0)]),
        Viga("V2", b=0.20, h=0.80, pontos=[(x0, y1), (x1, y1)]),
        Viga("V3", b=0.20, h=0.80, pontos=[(x0, y0), (x0, y1)]),
        Viga("V4", b=0.20, h=0.80, pontos=[(x1, y0), (x1, y1)]),
    ]
    reservatorio.lajes.append(Laje("L1", contorno=_retangulo(x0, y0, x1, y1), espessura=0.15))
    return e


def projeto_exemplo() -> Projeto:
    return Projeto(obra=Obra("Edifício Exemplo 3D", cliente="Exemplo (sem cliente)", cidade="São Paulo", uf="SP",
                             autores=["Eng. Rodrigo de Almeida Bispo"]),
                   edificios=[edificio_exemplo()])


def main(argv: list[str]) -> int:
    destino = Path(argv[1]) if len(argv) > 1 else DESTINO
    destino.parent.mkdir(parents=True, exist_ok=True)
    if destino.exists():
        destino.unlink()
    caminho = arquivo.salvar(projeto_exemplo(), destino)
    print(f"Gravado: {caminho}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main(sys.argv))
