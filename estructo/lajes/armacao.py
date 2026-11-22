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
            if apa.vizinha_id:          # a barra da laje vizinha chega pelo mesmo eixo: esta fica 1/10 do vão
                frac += 0.1             # deslocada, para as duas não se emendarem no desenho (fatia 3, 22/11/2026)
            f0, f1 = painel.faces(outra)
            faixa = _faixa_reta(painel, d, cam.espacamento, f0 + frac * (f1 - f0), a, b)
            # as dobras vão sempre até o cobrimento de cima (Eng. Rodrigo, 22/11/2026): a camada de baixo (a 1ª, a
            # principal) dobra h − 2c; a de cima, apoiada nela, h − 2c − ø da de baixo, arredondada para baixo para
            # não furar o cobrimento
            alto = dobra
            if cam is not dim.camadas[0]:
                alto = int(math.floor((h - 2 * c) * 100 - dim.camadas[0].bitola / 10 + 1e-6))
            # dobra só na ponta sobre apoio extremo; na viga comum com a laje vizinha a barra acaba reta (fatia 3)
            pernas = tuple(alto if dobra_extremo and not painel.apoios[ld].vizinha_id else 0 for ld in (la, lb))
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
    arm.avisos += avisos_corte_dobra(arm.posicoes)
    return arm


def avisos_corte_dobra(posicoes) -> list:
    """Os avisos de corte, dobra e transporte comuns aos detalhes (`fundacoes.blocos.armacao.avisos_corte_dobra`:
    barra acima de 12 m, peça dobrada maior que a carreta), no lugar do aviso próprio de 12 m (22/11/2026)."""
    from types import SimpleNamespace

    from estructo.fundacoes.blocos.armacao import avisos_corte_dobra as avisos
    return list(avisos([SimpleNamespace(marca=p.marca, familia="laje", comprimento_cm=p.comprimento_cm,
                                        trechos=list(p.trechos)) for p in posicoes]))


def armar_continuidade(pa, lado_a: str, pb, cam, cobrimento: float, negativo_submultiplo: bool = True,
                       negativo_minimo_cm: int = 100, fracao_vao: float = 0.25) -> PosicaoLaje:
    """A barra do negativo de continuidade sobre a viga do lado `lado_a` de `pa` (com `pb` do outro lado), fatia 3
    (22/11/2026):
    - reta da face da viga até `fracao_vao` × o maior dos menores vãos das duas lajes além de cada face (critério
      `lajes_negativo_continuidade_fracao`, padrão 0,25: Carvalho e Figueiredo Filho, 4ª ed., 2014, item 3.11;
      a NBR 6118:2023 19.3.3.3 remete ao diagrama, hipótese da D-443);
    - as duas pontas dobradas para baixo, até o cobrimento de baixo de cada laje (h − 2c);
    - C submúltiplo de 1200 cm (D-441): a reta cresce igualmente para os dois lados;
    - distribuída no vão livre do lado, como o negativo de borda."""
    d = cam.direcao
    e = {"x0": pa.x0, "x1": pa.x1, "y0": pa.y0, "y1": pa.y1}[lado_a]
    b = pa.apoios[lado_a].b
    ext = fracao_vao * max(pa.lx, pb.lx)
    menor, maior = (pa, pb) if lado_a in ("x1", "y1") else (pb, pa)       # a laje de coordenada menor primeiro
    d0, d1 = _cm(menor.h - 2 * cobrimento), _cm(maior.h - 2 * cobrimento)
    a, z = e - b / 2 - ext, e + b / 2 + ext
    reta = _cm(z - a)
    if negativo_submultiplo:
        extra = submultiplo_usina(d0 + reta + d1, negativo_minimo_cm) - (d0 + reta + d1)
        a -= (extra // 2) / 100
        reta += extra
        z = a + reta / 100
    o0, o1 = pa.eixos("y" if d == "x" else "x")
    faixa = _faixa_reta(pa, d, cam.espacamento, o0 + 0.5 * (o1 - o0), a, z, "")
    return PosicaoLaje(0, cam.papel, cam.face, d, cam.bitola, cam.espacamento, [d0, reta, d1], [faixa])
