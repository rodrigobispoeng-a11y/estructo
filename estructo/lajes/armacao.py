"""Solução de barras da laje maciça retangular apoiada em vigas (fatia 1 de lajes; L.7a e L.7b no caso sem
continuidade). Sem Qt; m na planta, cm nos trechos.

Regras (NBR 6118:2023 e hipóteses marcadas da D-440):
- positivos (embaixo) levados até os apoios sem escalonamento e prolongados além do eixo do apoio (20.1, no mínimo
  4 cm): a ponta fica na face externa da viga menos o cobrimento da viga (D-440, item 2; confere os 4 cm e avisa);
- dobra nas pontas sobre apoio extremo (sem laje vizinha), para cima, com h − 2c (padrão do exemplo L_3_14 do TQS:
  «4/415/4», «5/215»; D-440, item 3; critério `lajes_positivo_dobra_extremo`);
- negativo de borda sem continuidade (19.3.3.2): da face externa da viga menos o cobrimento dela até 0,15·lx além da
  face interna (lx = menor vão), com as duas pontas dobradas para baixo com h − 2c (exemplo L_3_15: «5/100/5»);
- quantidade na faixa: a 1ª barra a s/2 da face da viga e a última a s/2 da outra face; n = teto((L − s)/s) + 1 pela
  regra da faixa do Estructo (`distribuicao.quantidade`, D-141), com L o vão livre entre as faces;
- comprimento C = soma dos trechos em cm, cada trecho arredondado para cima em cm inteiro (o TQS escreve «220»,
  «423»);
- marcas: N1 o principal, N2 o secundário, depois os negativos; posições iguais (bitola, espaçamento e trechos)
  dividem a marca e somam as quantidades.
"""
from __future__ import annotations

import math
from dataclasses import dataclass, field

from estructo.desenho import distribuicao as ds
from estructo.lajes import dimensionamento as dm

COMERCIAL = 12.0      # m (NBR 7480)


@dataclass
class Faixa:
    """Uma região de distribuição (o TQS desenha uma barra por faixa, D-140)."""
    eixo: list                 # planta, m: pontos da barra representativa no plano (só o trecho reto)
    inicio: tuple              # planta, m: primeira barra (na linha da distribuição)
    fim: tuple
    quantidade: int
    lado: str = ""
    direcao: str = ""          # das barras (posições iguais em direções diferentes dividem a marca)


@dataclass
class PosicaoLaje:
    marca: int
    papel: str
    face: str
    direcao: str
    bitola: float              # mm
    espacamento: float         # m
    trechos: list              # cm: [dobra, reta, dobra] (0 = sem dobra naquela ponta)
    faixas: list = field(default_factory=list)

    @property
    def nome(self) -> str:
        return f"N{self.marca}"

    @property
    def comprimento_cm(self) -> int:
        return int(sum(self.trechos))

    @property
    def quantidade(self) -> int:
        return sum(f.quantidade for f in self.faixas)


@dataclass
class ArmacaoLaje:
    painel: object
    dimensionamento: object
    posicoes: list = field(default_factory=list)
    avisos: list = field(default_factory=list)

    def da_face(self, face: str) -> list:
        return [p for p in self.posicoes if p.face == face]


def _cm(v_m: float) -> int:
    return int(math.ceil(v_m * 100 - 1e-6))


def _faixa_reta(painel, direcao: str, s: float, coord: float, a: float, b: float, lado: str = "") -> Faixa:
    """Barras na `direcao`, reta de a a b (coordenada na direção), distribuídas no vão livre da outra direção.
    `coord`: posição da barra representativa na outra direção (m)."""
    outra = "y" if direcao == "x" else "x"
    f0, f1 = painel.faces(outra)
    c0, c1 = f0 + s / 2, f1 - s / 2
    n = ds.quantidade(max(c1 - c0, 0.0), s)

    def pt(u, v):        # u na direção da barra, v na outra
        return (u, v) if direcao == "x" else (v, u)

    return Faixa([pt(a, coord), pt(b, coord)], pt(0.5 * (a + b), c0), pt(0.5 * (a + b), c1), n, lado, direcao)


def submultiplo_usina(c_cm: int, minimo_cm: int = 100, barra_cm: int = 1200) -> int:
    """O menor submúltiplo exato da barra de usina (1200/n cm inteiro: 100, 120, 150, 200, 240, 300, 400, 600, 1200)
    que não é menor que `c_cm` nem que `minimo_cm` (critério do escritório, Eng. Rodrigo, 21/11/2026; D-441): a barra
    sai do corte sem sobra. Acima da barra de usina fica o comprimento calculado (emenda: L.7e)."""
    alvo = max(int(c_cm), int(minimo_cm))
    candidatos = sorted(barra_cm // n for n in range(1, barra_cm + 1) if barra_cm % n == 0 and barra_cm // n >= minimo_cm)
    return next((c for c in candidatos if c >= alvo), int(c_cm))


def armar(dim: dm.DimensionamentoLaje, dobra_extremo: bool = True, negativo_submultiplo: bool = True,
          negativo_minimo_cm: int = 100, negativo_dobra_viga_cm: int = 15) -> ArmacaoLaje:
    painel, par = dim.painel, dim.parametros
    h, c = painel.h, par.cobrimento
    arm = ArmacaoLaje(painel, dim)
    dobra = _cm(h - 2 * c)
    soltas: list[PosicaoLaje] = []
    for cam in dim.camadas:
        d = cam.direcao
        e0, e1 = painel.eixos(d)
        la, lb = painel.lados_da_direcao(d)
        apa, apb = painel.apoios[la], painel.apoios[lb]
        outra = "y" if d == "x" else "x"
        o0, o1 = painel.eixos(outra)
        if cam.face == dm.INFERIOR:
            a, b = e0 - (apa.b / 2 - apa.cobrimento), e1 + (apb.b / 2 - apb.cobrimento)
            for ap in (apa, apb):
                if ap.b / 2 - ap.cobrimento < 0.04 - 1e-9:
                    arm.avisos.append(f"{cam.papel}: a barra passa menos de 4 cm do eixo da viga {ap.viga} "
                                      "(20.1)")
            # principal a 1/3 do vão livre da outra direção, secundário a 2/3: as chamadas não se cruzam
            # (duas direções: a da direção secundária, o vão maior, a 2/3, como a secundária da fatia 1)
            frac = 2 / 3 if d == painel.direcao_secundaria else 1 / 3
            if not painel.uma_direcao:                 # duas direções: a 1/5 e a 4/5, as chamadas cabem entre os
                frac = 0.8 if d == painel.direcao_secundaria else 0.2        # cruzamentos (22/11/2026)
            f0, f1 = painel.faces(outra)
            faixa = _faixa_reta(painel, d, cam.espacamento, f0 + frac * (f1 - f0), a, b)
            # as dobras vão sempre até o cobrimento de cima (Eng. Rodrigo, 22/11/2026): a camada de baixo (a 1ª, a
            # principal) dobra h − 2c; a de cima, apoiada nela, h − 2c − ø da de baixo, arredondada para baixo para
            # não furar o cobrimento
            alto = dobra
            if cam is not dim.camadas[0]:
                alto = int(math.floor((h - 2 * c) * 100 - dim.camadas[0].bitola / 10 + 1e-6))
            pernas = (alto if dobra_extremo else 0, alto if dobra_extremo else 0)
            trechos = [pernas[0], _cm(b - a), pernas[1]]
        else:                                         # negativo de borda: lado
            lado = cam.lado
            ap = painel.apoios[lado]
            menor = painel.lx
            if lado in ("x0", "y0"):
                a = e0 - (ap.b / 2 - ap.cobrimento)
                b = e0 + ap.b / 2 + 0.15 * menor
            else:
                a = e1 - ap.b / 2 - 0.15 * menor
                b = e1 + (ap.b / 2 - ap.cobrimento)
            reta = _cm(b - a)
            # a dobra que entra na viga fica com pelo menos `negativo_dobra_viga_cm` (critério do escritório, Eng.
            # Rodrigo, 22/11/2026: «pelo menos 15 cm»); a da ponta dentro da laje fica com h − 2c
            dobra_viga = max(dobra, int(negativo_dobra_viga_cm))
            if negativo_submultiplo:           # a reta cresce para dentro da laje até o C submúltiplo de 1200 cm
                reta += submultiplo_usina(dobra + dobra_viga + reta, negativo_minimo_cm) - (dobra + dobra_viga + reta)
            if lado in ("x0", "y0"):
                b = a + reta / 100
            else:
                a = b - reta / 100
            # no meio do lado: a chamada fica longe das faixas das bordas vizinhas, que cruzam perto dos cantos
            frac = 0.5
            faixa = _faixa_reta(painel, d, cam.espacamento, o0 + frac * (o1 - o0), a, b, lado)
            # [dobra na viga, reta, dobra na laje]; a planta vira a barra conforme o lado (as quatro bordas iguais
            # continuam com uma marca só)
            trechos = [dobra_viga, reta, dobra]
        soltas.append(PosicaoLaje(0, cam.papel, cam.face, d, cam.bitola, cam.espacamento, trechos, [faixa]))
    # marcas: iguais (face, bitola, espaçamento, trechos) dividem a marca
    for p in soltas:
        igual = next((q for q in arm.posicoes if (q.face, q.bitola, q.espacamento, q.trechos, q.papel)
                      == (p.face, p.bitola, p.espacamento, p.trechos, p.papel)), None)
        if igual is not None:
            igual.faixas += p.faixas
            continue
        p.marca = len(arm.posicoes) + 1
        arm.posicoes.append(p)
    for p in arm.posicoes:
        if p.comprimento_cm > COMERCIAL * 100:
            arm.avisos.append(f"{p.nome}: C = {p.comprimento_cm} cm passa da barra comercial de 12 m (emenda: L.7e)")
    return arm
