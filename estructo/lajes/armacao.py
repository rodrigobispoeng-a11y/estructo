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
from dataclasses import dataclass, field, replace

from estructo.desenho import distribuicao as ds
from estructo.lajes import dimensionamento as dm

# L.10n5 (D-504 item 10) e L.10n7b (D-507): as 2 barras ao longo da borda livre, nos cantos do U (NBR 6118, figura 20.1)
PAPEL_BORDA_LIVRE = "barras da borda livre"
PAPEL_U_BORDA_LIVRE = "U da borda livre"



@dataclass
class Faixa:
    """Uma região de distribuição (o TQS desenha uma barra por faixa, D-140)."""
    eixo: list                 # planta, m: pontos da barra representativa no plano (só o trecho reto)
    inicio: tuple              # planta, m: primeira barra (na linha da distribuição)
    fim: tuple
    quantidade: int
    lado: str = ""
    direcao: str = ""          # das barras (posições iguais em direções diferentes dividem a marca)
    chave: str = ""            # a faixa de esforços de origem: "x"/"y" (positivos) ou o lado (negativos; fatia 4)
    parcial: bool = False      # L.7c1 (D-1031): distribuída só de `inicio` a `fim`, não de face a face
    regiao: tuple = ()         # D-2468: (t0, t1) da faixa de esforços na outra direção, quando não é de face a face
    obliqua: bool = False      # TR.2b (D-1397): barra perpendicular a um lado inclinado (eixo e distribuição girados)
    linha_do_pilar: bool = False  # D-2644: barras curtas da faixa maciça da linha do pilar, com a chamada ao lado
    variavel: bool = False     # VI.10e5 (D-2914): barras de comprimento variável (C=VAR); os trechos têm o comprimento médio
    barras: tuple = ()         # VI.10e5: (coordenada transversal, início, fim) de cada barra, quando não são todas iguais à do eixo
    estreita: bool = False     # D-4330: faixa do capitel da nervurada, com a chamada posicionada em conjunto com as vizinhas
    junto_da_viga: bool = False   # D-2643: a faixa maciça junto da viga, com as barras contadas (4 φ 8), não uma largura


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
    # fatia 6 de lajes (nervurada, 22/11/2026, D-500): barras em cada nervura (0 = maciça, distribuída por espaçamento);
    # a faixa conta as nervuras e a chamada leva «C/NERV» (TQS)
    por_nervura: int = 0
    # L.10n5 (D-504, pedido de 28/11/2026): na borda livre o ferro de cima dobra para baixo (a dobra de `trechos`) e
    # volta para dentro; cm do retorno em cada ponta (0 = sem retorno)
    retornos: tuple = (0, 0)

    @property
    def nome(self) -> str:
        return f"N{self.marca}"

    @property
    def comprimento_cm(self) -> int:
        return int(sum(self.trechos) + sum(self.retornos))

    @property
    def quantidade(self) -> int:
        return sum(f.quantidade for f in self.faixas) * max(self.por_nervura, 1)


@dataclass
class ArmacaoLaje:
    painel: object
    dimensionamento: object
    posicoes: list = field(default_factory=list)
    avisos: list = field(default_factory=list)

    def da_face(self, face: str) -> list:
        return [p for p in self.posicoes if p.face == face]


def alem_do_eixo_continuidade(ap, bitola_mm: float, lb: float = 0.0) -> float:
    """Quanto (m) a positiva passa do eixo da viga comum com a laje vizinha (D-552, opção do Eng. Rodrigo em
    24/11/2026): o maior entre 4 cm além do eixo (20.1) e 10ø além da face do apoio (18.3.2.4.1, por analogia com a
    viga, hipótese conservadora), sem passar da face de fora menos o cobrimento da viga. Na junta sem viga da rampa com o
    patamar (VI.10e5, D-2915), a ancoragem reta inteira `lb` (m) dentro da laje vizinha."""
    if not ap.viga_id:
        return lb
    return min(max(0.04, 10 * bitola_mm / 1000 - ap.b / 2), ap.b / 2 - ap.cobrimento)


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


def _nas_regioes(painel, faixa: Faixa, cam) -> list[Faixa]:
    """D-2643: a faixa do lado inteiro repartida nas regiões da camada (`Camada.regioes`); sem elas, a própria."""
    if not cam.regioes:
        return [faixa]
    d, s, k = faixa.direcao, cam.espacamento, 0 if faixa.direcao == "x" else 1
    f0, f1 = painel.faces("y" if d == "x" else "x")
    (a, b), rep = sorted((faixa.eixo[0][k], faixa.eixo[-1][k])), faixa.eixo[0][1 - k]

    def pt(u, v):
        return (u, v) if d == "x" else (v, u)
    saida = []
    for t0, t1, n in cam.regioes:
        t0, t1, contadas = max(t0, f0), min(t1, f1), n > 0
        n = n or ds.quantidade(max(t1 - t0 - s, 0.0), s)
        meio = (t0 + t1) / 2
        meia = min((n - 1) * s, t1 - t0 - s) / 2 if n > 1 else 0.0
        em = rep if t0 + s < rep < t1 - s else meio
        saida.append(replace(faixa, eixo=[pt(a, em), pt(b, em)], inicio=pt((a + b) / 2, meio - meia), fim=pt((a + b) / 2, meio + meia),
                             quantidade=n, parcial=True, junto_da_viga=contadas))
    return saida


def submultiplo_usina(c_cm: int, minimo_cm: int = 100, barra_cm: int = 1200) -> int:
    """O menor submúltiplo exato da barra de usina (1200/n cm inteiro: 100, 120, 150, 200, 240, 300, 400, 600, 1200)
    que não é menor que `c_cm` nem que `minimo_cm` (critério do escritório, Eng. Rodrigo, 21/11/2026; D-441): a barra
    sai do corte sem sobra. Acima da barra de usina fica o comprimento calculado (emenda: L.7e)."""
    alvo = max(int(c_cm), int(minimo_cm))
    candidatos = sorted(barra_cm // n for n in range(1, barra_cm + 1) if barra_cm % n == 0 and barra_cm // n >= minimo_cm)
    return next((c for c in candidatos if c >= alvo), int(c_cm))


def armar(dim: dm.DimensionamentoLaje, dobra_extremo: bool = True, negativo_submultiplo: bool = True,
          negativo_minimo_cm: int = 100, negativo_dobra_viga_cm: int = 15,
          negativo_dobra_no_vao: bool = True, negativo_borda_fracao: float = 0.15,
          negativo_borda_ancoragem: bool = False) -> ArmacaoLaje:
    painel, par = dim.painel, dim.parametros
    h, c = painel.h, par.cobrimento
    arm = ArmacaoLaje(painel, dim)
    dobra = _cm(h - 2 * c)
    soltas: list[PosicaoLaje] = []

    def na_vizinha(ap, bitola):
        """Quanto a barra corrida passa do eixo do lado com laje vizinha."""
        from estructo.concreto import ancoragem as anc
        lb = 0.0 if ap.viga_id else anc.lb(par.fck, bitola, "CA-60" if par.fyk >= 600 else "CA-50") / 1000.0
        return min(alem_do_eixo_continuidade(ap, bitola, lb), lb or ap.b / 2 - ap.cobrimento)
    for cam in dim.camadas:
        d = cam.direcao
        e0, e1 = painel.eixos(d)
        la, lb = painel.lados_da_direcao(d)
        apa, apb = painel.apoios[la], painel.apoios[lb]
        outra = "y" if d == "x" else "x"
        o0, o1 = painel.eixos(outra)
        if cam.face == dm.INFERIOR:
            a, b = e0 - (apa.b / 2 - apa.cobrimento), e1 + (apb.b / 2 - apb.cobrimento)
            # na viga comum com a laje vizinha a barra para depois da ancoragem, não na face de fora (Eng. Rodrigo,
            # 24/11/2026, D-552): as positivas das duas lajes se cruzariam ponta com ponta dentro da viga
            if apa.vizinha_id:
                a = e0 - na_vizinha(apa, cam.bitola)
            if apb.vizinha_id:
                b = e1 + na_vizinha(apb, cam.bitola)
            for ap in (apa, apb):
                if ap.viga_id and ap.b / 2 - ap.cobrimento < 0.04 - 1e-9:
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
            faixa.chave = d
            # as dobras vão sempre até o cobrimento de cima (Eng. Rodrigo, 22/11/2026): a camada de baixo (a 1ª, a
            # principal) dobra h − 2c; a de cima, apoiada nela, h − 2c − ø da de baixo, arredondada para baixo para
            # não furar o cobrimento
            alto = dobra
            if cam is not dim.camadas[0]:
                alto = int(math.floor((h - 2 * c) * 100 - dim.camadas[0].bitola / 10 + 1e-6))
            # dobra só na ponta sobre apoio extremo; na viga comum com a laje vizinha a barra acaba reta (fatia 3)
            pernas = tuple(alto if dobra_extremo and not painel.apoios[ld].vizinha_id else 0 for ld in (la, lb))
            trechos = [pernas[0], _cm(b - a), pernas[1]]
        elif cam.papel == dm.MALHA_SUPERIOR:
            # FR.5c1 (procedimento França 9501, D-1240): malha de cima da casa de máquinas, corrida de viga a viga como
            # o positivo (na viga comum com a vizinha para depois da ancoragem, D-552) e dobrada para baixo dentro das
            # vigas como o negativo de borda (≥ `negativo_dobra_viga_cm`); na borda livre a dobra é h − 2c
            a, b = e0 - (apa.b / 2 - apa.cobrimento), e1 + (apb.b / 2 - apb.cobrimento)
            if apa.vizinha_id:
                a = e0 - na_vizinha(apa, cam.bitola)
            if apb.vizinha_id:
                b = e1 + na_vizinha(apb, cam.bitola)
            # a barra representativa a 0,3 (principal) e a 0,7 (secundária) do vão livre: longe das vigas e dos
            # títulos delas, e as chamadas não se cruzam
            frac = 0.7 if d == painel.direcao_secundaria else 0.3
            f0, f1 = painel.faces(outra)
            faixa = _faixa_reta(painel, d, cam.espacamento, f0 + frac * (f1 - f0), a, b)
            faixa.chave = f"malha {d}"
            pernas = tuple(dobra if painel.apoios[ld].livre else max(dobra, int(negativo_dobra_viga_cm))
                           for ld in (la, lb))
            trechos = [pernas[0], _cm(b - a), pernas[1]]
        else:                                         # negativo de borda: lado
            lado = cam.lado
            ap = painel.apoios[lado]
            # além da face: `negativo_borda_fracao` × lx (0,15 na regra antiga; critério `lajes_negativo_borda_fracao`)
            # e, com `negativo_borda_ancoragem` (D-1032, como o ARN0006 do TQS), + ℓb,nec da barra (9.4.2.5)
            alem = max(negativo_borda_fracao * painel.lx, ap.alem_minimo)
            if ap.acao_local == "Impacto de veículo":      # FR.3b2 (D-1163): reta além da face ≥ ℓx/4
                alem = max(alem, painel.lx / 4.0)
            if negativo_borda_ancoragem:
                from estructo.concreto import ancoragem as anc
                razao = min(cam.as_necessaria / cam.as_efetiva, 1.0) if cam.as_efetiva > 0 else 1.0
                alem += anc.lb_nec(par.fck, cam.bitola, razao, 1.0, "CA-60" if par.fyk >= 600 else "CA-50",
                                   True) / 1000.0
            if lado in ("x0", "y0"):
                a = e0 - (ap.b / 2 - ap.cobrimento)
                b = e0 + ap.b / 2 + alem
            else:
                a = e1 - ap.b / 2 - alem
                b = e1 + (ap.b / 2 - ap.cobrimento)
            reta = _cm(b - a)
            if ap.acao_local in ("Balancim", "Gancho de fachada"):     # FR.3b2 (D-1163): trecho reto mínimo
                reta = max(reta, _cm(par.acao_local.laje_reto_minimo))
            # a dobra que entra na viga fica com pelo menos `negativo_dobra_viga_cm` (critério do escritório, Eng.
            # Rodrigo, 22/11/2026: «pelo menos 15 cm»); a da ponta dentro da laje fica com h − 2c
            dobra_viga = max(dobra, int(negativo_dobra_viga_cm))
            # treliçada e nervurada (Eng. Rodrigo, 24/11/2026, D-553 item 2): a ponta dentro da laje fica reta, sem
            # dobra (ela desceria no enchimento ou na cubeta); só a dobra da viga de borda
            dobra_vao = dobra if negativo_dobra_no_vao else 0
            if negativo_submultiplo:           # a reta cresce para dentro da laje até o C submúltiplo de 1200 cm
                total = dobra_vao + dobra_viga + reta
                reta += submultiplo_usina(total, negativo_minimo_cm) - total
            if lado in ("x0", "y0"):
                b = a + reta / 100
            else:
                a = b - reta / 100
            # no meio do lado: a chamada fica longe das faixas das bordas vizinhas, que cruzam perto dos cantos
            frac = 0.5
            faixa = _faixa_reta(painel, d, cam.espacamento, o0 + frac * (o1 - o0), a, b, lado)
            faixa.chave = lado
            # [dobra na viga, reta, dobra na laje]; a planta vira a barra conforme o lado (as quatro bordas iguais
            # continuam com uma marca só)
            trechos = [dobra_viga, reta, dobra_vao]
        soltas.append(PosicaoLaje(0, cam.papel, cam.face, d, cam.bitola, cam.espacamento, trechos, _nas_regioes(painel, faixa, cam)))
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


def armar_borda_livre(arm: ArmacaoLaje, retorno_h: float = 2.0, fck: float | None = None, so_o_lado: str = "") -> list:
    """L.10n7b (D-507): a borda livre da laje maciça (NBR 6118, 20.2 e figura 20.1), como a da lisa nervurada (L.10n5,
    D-504 itens 9 e 10, pedido do Eng. Rodrigo de 28/11/2026):
    - U (grampo) perpendicular à borda, por cima e por baixo: perna h − 2c e as duas abas ≥ 2h e ≥ ℓb (9.4.2.4, boa
      aderência); `retorno_h`·h é o critério `lajes_borda_livre_retorno` (mínimo 2). Bitola e espaçamento: os do
      positivo perpendicular à borda (hipótese da D-507: o U tem pelo menos a armadura que chega na borda), distribuídos
      na borda entre as faces das vigas;
    - as 2 barras dos cantos do U, retas ao longo da borda, com a bitola do U, até o cobrimento nas vigas das pontas
      (ou na outra borda livre); só na relação, desenhadas no detalhe típico «BORDA LIVRE».
    Acrescenta as posições em `arm` (marcas novas) e devolve os avisos. `so_o_lado`: só o U deste lado (o trecho da
    recortada, D-2914)."""
    from estructo.concreto import ancoragem as anc
    painel, par = arm.painel, arm.dimensionamento.parametros
    h, c = painel.h, par.cobrimento
    perna = _cm(h - 2 * c)
    aco = "CA-60" if par.fyk >= 600 else "CA-50"
    avisos = []
    for lado, ap in sorted(painel.apoios.items()):
        if not ap.livre or (so_o_lado and lado != so_o_lado):
            continue
        d = "x" if lado.startswith("x") else "y"           # o U é perpendicular à borda
        outra = "y" if d == "x" else "x"
        pos_ = next((cam for cam in arm.dimensionamento.camadas if cam.face == dm.INFERIOR and cam.direcao == d), None)
        if pos_ is None:
            continue
        phi, s = pos_.bitola, min(pos_.espacamento, 2 * h, 0.20)          # 20.1
        lb = anc.lb(fck, phi, aco) / 1000.0 if fck else 0.0
        aba = _cm(max(max(retorno_h, 2.0) * h, lb))
        e0, e1 = painel.eixos(d)
        if lado.endswith("0"):
            a = e0 + c
            b, trechos, retornos = a + aba / 100, [perna, aba, 0], (aba, 0)
        else:
            b = e1 - c
            a, trechos, retornos = b - aba / 100, [0, aba, perna], (0, aba)
        o0, o1 = painel.faces(outra)
        faixa = _faixa_reta(painel, d, s, o0 + 0.5 * (o1 - o0), a, b, lado)
        faixa.chave = lado
        u = PosicaoLaje(len(arm.posicoes) + 1, PAPEL_U_BORDA_LIVRE, dm.SUPERIOR, d, phi, s, trechos, [faixa],
                        retornos=retornos)
        arm.posicoes.append(u)
        # as 2 barras nos cantos do U, na linha da borda (a planta não as desenha)
        la, lb_ = painel.lados_da_direcao(outra)
        ea, eb = painel.eixos(outra)
        apa, apb = painel.apoios[la], painel.apoios[lb_]

        def fora(ap_, lb_=lb):
            """Da linha do lado para fora: um cobrimento antes na outra borda livre; ℓb na junta sem viga (D-2915)."""
            return -c if ap_.livre else ap_.b / 2 - ap_.cobrimento if ap_.viga_id else lb_
        ca, cb = ea - fora(apa), eb + fora(apb)
        u_borda = a if lado.endswith("0") else b

        def pt(v, u_=u_borda):
            return (u_, v) if d == "x" else (v, u_)
        meio = pt(0.5 * (ca + cb))
        fx = Faixa([pt(ca), pt(cb)], meio, meio, 2, lado, outra, f"{lado}:borda")   # fora das faixas de esforços
        arm.posicoes.append(PosicaoLaje(len(arm.posicoes) + 1, PAPEL_BORDA_LIVRE, dm.SUPERIOR, outra, phi, 0.0,
                                        [0, _cm(cb - ca), 0], [fx]))
        if any(q.viga_id and q.b / 2 - q.cobrimento < 0.04 - 1e-9 for q in (apa, apb)):
            avisos.append(f"barras da borda livre {lado}: passam menos de 4 cm do eixo da viga (20.1)")
    return avisos


def avisos_corte_dobra(posicoes) -> list:
    """Os avisos de corte, dobra e transporte comuns aos detalhes (`fundacoes.blocos.armacao.avisos_corte_dobra`:
    barra acima de 12 m, peça dobrada maior que a carreta), no lugar do aviso próprio de 12 m (22/11/2026)."""
    from types import SimpleNamespace

    from estructo.fundacoes.blocos.armacao import avisos_corte_dobra as avisos
    return list(avisos([SimpleNamespace(marca=p.marca, familia="laje", comprimento_cm=p.comprimento_cm,
                                        trechos=list(p.trechos)) for p in posicoes]))


def armar_continuidade(pa, lado_a: str, pb, cam, cobrimento: float, negativo_submultiplo: bool = True,
                       negativo_minimo_cm: int = 100, fracao_vao: float = 0.25,
                       dobra_no_vao: bool = True, ancoragem: float = 0.0) -> PosicaoLaje:
    """A barra do negativo de continuidade sobre a viga do lado `lado_a` de `pa` (com `pb` do outro lado), fatia 3
    (22/11/2026):
    - reta da face da viga até `fracao_vao` × o maior dos menores vãos das duas lajes além de cada face (critério
      `lajes_negativo_continuidade_fracao`, padrão 0,25: Carvalho e Figueiredo Filho, 4ª ed., 2014, item 3.11;
      a NBR 6118:2023 19.3.3.3 remete ao diagrama, hipótese da D-443);
    - as duas pontas dobradas para baixo, até o cobrimento de baixo de cada laje (h − 2c);
      treliçada e nervurada (`dobra_no_vao` falso, Eng. Rodrigo, 24/11/2026, D-553 item 2): as duas pontas retas;
    - com `ancoragem` (critério `lajes_negativo_continuidade_ancoragem`, D-1032): + ℓb,nec em cada ponta (9.4.2.5);
    - C submúltiplo de 1200 cm (D-441): a reta cresce igualmente para os dois lados;
    - distribuída no vão livre do lado, como o negativo de borda."""
    d = cam.direcao
    e = {"x0": pa.x0, "x1": pa.x1, "y0": pa.y0, "y1": pa.y1}[lado_a]
    b = pa.apoios[lado_a].b
    # D-1032: `ancoragem` (m) = ℓb,nec somado a cada ponta além da fração do vão, como o TQS (KL3)
    ext = fracao_vao * max(pa.lx, pb.lx) + ancoragem
    menor, maior = (pa, pb) if lado_a in ("x1", "y1") else (pb, pa)       # a laje de coordenada menor primeiro
    d0, d1 = (_cm(menor.h - 2 * cobrimento), _cm(maior.h - 2 * cobrimento)) if dobra_no_vao else (0, 0)
    a, z = e - b / 2 - ext, e + b / 2 + ext
    reta = _cm(z - a)
    if negativo_submultiplo:
        extra = submultiplo_usina(d0 + reta + d1, negativo_minimo_cm) - (d0 + reta + d1)
        a -= (extra // 2) / 100
        reta += extra
        z = a + reta / 100
    o0, o1 = pa.eixos("y" if d == "x" else "x")
    faixa = _faixa_reta(pa, d, cam.espacamento, o0 + 0.5 * (o1 - o0), a, z, "")
    faixa.chave = lado_a
    return PosicaoLaje(0, cam.papel, cam.face, d, cam.bitola, cam.espacamento, [d0, reta, d1], _nas_regioes(pa, faixa, cam))


def armar_continuidade_desnivel(pa, lado_a: str, pb, cams, cobrimento: float, ancoragens_viga,
                                dobra_viga_minima_cm: int, negativo_submultiplo: bool = True,
                                negativo_minimo_cm: int = 100, fracao_vao: float = 0.25, dobra_no_vao: bool = True,
                                ancoragens=(0.0, 0.0), faixas=((), ())) -> list:
    """FR.4c (procedimento França 9504, D-1166): sobre a viga de desnível entre `pa` (lado `lado_a`) e `pb`, o negativo
    de continuidade vira duas barras, uma em cada laje, como o negativo de borda de cada uma. `cams`, `ancoragens_viga` e
    `ancoragens`: os valores de `pa` e de `pb`, cada barra com a camada da laje dela (D-4170; None: laje sem a barra):
    - reta da face da viga para dentro da laje: o maior entre `fracao_vao` × o maior dos menores vãos (a regra da
      continuidade, D-443) e ℓx/4 da própria laje (procedimento), + `ancoragens` (D-1032) como na continuidade;
    - dentro da viga, reta até a face de fora menos o cobrimento da viga e dobra para baixo com o resto da ancoragem
      ℓb,nec (`ancoragens_viga`, 9.4.2.5) além do trecho horizontal na viga, nunca menor que h − 2c nem que
      `dobra_viga_minima_cm` (o mesmo mínimo do negativo de borda, 15 cm);
    - a ponta dentro da laje dobra h − 2c (maciça), como no negativo de borda; C submúltiplo de 1200 cm (D-441), a
      reta cresce para dentro da laje;
    - trechos na ordem da coordenada, como a continuidade ([dobra no vão, reta, dobra na viga] na laje de coordenada
      menor; o contrário na outra).
    - `faixas` (D-4175): [(camada, t0, t1)] de cada laje, quando o apoio se separa em faixas; uma posição por faixa, com a
      bitola e o espaçamento dela e a mesma barra em todas. Vazio: uma posição só, de face a face, com a camada de `cams`.
    Devolve as posições da laje `pa` e as da laje `pb`, sem as da camada None (todas ficam na armação de quem arma a continuidade)."""
    lado_b = {"x0": "x1", "x1": "x0", "y0": "y1", "y1": "y0"}[lado_a]
    d = lado_a[0]
    saida = []
    for painel, lado, cam, ancoragem_viga, ancoragem, partes in zip((pa, pb), (lado_a, lado_b), cams, ancoragens_viga, ancoragens, faixas):
        if cam is None:
            continue
        ap = painel.apoios[lado]
        e0, e1 = painel.eixos(d)
        ext = max(fracao_vao * max(pa.lx, pb.lx), painel.lx / 4.0) + ancoragem
        dobra = _cm(painel.h - 2 * cobrimento)
        horizontal = ap.b - ap.cobrimento                    # da face de dentro à face de fora menos o cobrimento
        dobra_viga = max(dobra, int(dobra_viga_minima_cm), _cm(max(ancoragem_viga - horizontal, 0.0)))
        dobra_vao = dobra if dobra_no_vao else 0
        if lado in ("x0", "y0"):
            a, b = e0 - (ap.b / 2 - ap.cobrimento), e0 + ap.b / 2 + ext
        else:
            a, b = e1 - ap.b / 2 - ext, e1 + (ap.b / 2 - ap.cobrimento)
        reta = _cm(b - a)
        if negativo_submultiplo:
            total = dobra_vao + dobra_viga + reta
            reta += submultiplo_usina(total, negativo_minimo_cm) - total
        if lado in ("x0", "y0"):
            b = a + reta / 100
        else:
            a = b - reta / 100
        # papel de continuidade: os trechos vão na ordem da coordenada (a ponta de coordenada menor primeiro, como em
        # `armar_continuidade`); a laje do lado de menor coordenada tem a viga na ponta de cima
        trechos = [dobra_vao, reta, dobra_viga] if lado in ("x1", "y1") else [dobra_viga, reta, dobra_vao]
        for c, t0, t1 in partes:
            faixa = _faixa_na_regiao(painel, d, c.espacamento, a, b, t0, t1, lado, lado_a)
            if faixa.quantidade == 0:                     # mais estreita que meio espaçamento: uma barra no meio, nunca sem barra
                meio = tuple((p + q) / 2 for p, q in zip(*faixa.eixo))
                faixa = replace(faixa, inicio=meio, fim=meio, quantidade=1)
            saida.append(PosicaoLaje(0, c.papel, c.face, d, c.bitola, c.espacamento, list(trechos), [faixa]))
        if not partes:
            o0, o1 = painel.eixos("y" if d == "x" else "x")
            faixa = _faixa_reta(painel, d, cam.espacamento, o0 + 0.5 * (o1 - o0), a, b, lado)
            faixa.chave = lado_a
            saida.append(PosicaoLaje(0, cam.papel, cam.face, d, cam.bitola, cam.espacamento, trechos, [faixa]))
    return saida


def _faixa_na_regiao(painel, direcao: str, s: float, a: float, b: float, t0: float, t1: float, lado: str,
                     chave: str) -> Faixa:
    """Barras na `direcao`, reta de a a b, distribuídas só na largura [t0, t1] da faixa de esforços (cortada no vão
    livre da outra direção): 1ª e última a s/2 das bordas, n pela regra da faixa (D-141)."""
    outra = "y" if direcao == "x" else "x"
    f0, f1 = painel.faces(outra)
    t0, t1 = max(t0, f0), min(t1, f1)
    c0, c1 = t0 + s / 2, t1 - s / 2
    n = ds.quantidade(max(c1 - c0, 0.0), s) if t1 - t0 > s / 2 else 0

    def pt(u, v):
        return (u, v) if direcao == "x" else (v, u)

    meio = 0.5 * (t0 + t1)
    return Faixa([pt(a, meio), pt(b, meio)], pt(0.5 * (a + b), c0), pt(0.5 * (a + b), max(c1, c0)), n, lado,
                 direcao, chave, regiao=() if t0 <= f0 + 1e-6 and t1 >= f1 - 1e-6 else (t0, t1))


def armar_pelas_faixas(lp, regioes) -> list:
    """Fatia 4 (22/11/2026): as posições das chaves com faixas separadas (homogeneização) ou editadas pelo usuário
    (explodir, juntar, cortar, grips) passam a seguir as faixas de esforços, uma posição por faixa:
    - bitola e espaçamento da faixa (Md dela);
    - distribuição só na largura da faixa;
    - positivo: a mesma barra de apoio a apoio quando a faixa cobre o vão; encurtada pelo grip, reta de a0 a a1;
    - negativo de borda: a ponta na viga fica; a da laje vai até o fim da faixa (comprimento do usuário, sem o
      submúltiplo);
    - negativo de continuidade: reta de a0 a a1, com as dobras de antes; nas faixas automáticas (D-2468), a barra de antes.
    Devolve os avisos. As marcas são refeitas (posições iguais dividem a marca)."""
    arm, pa = lp.armacao, lp.painel
    avisos = []
    chaves = {r.chave for r in regioes if r.laje_id == lp.laje_id and (r.editada or r.separada)}
    for chave in sorted(chaves):
        modelos = [(p, f) for p in arm.posicoes for f in p.faixas if f.chave == chave]
        no_desnivel = any(c.na_viga_de_desnivel and c.lado == chave for c in lp.dimensionamento.camadas)
        if not modelos and not no_desnivel:
            continue
        if no_desnivel and not any(r.editada for r in regioes if r.chave == chave and r.laje_id == lp.laje_id):
            continue                                       # D-4175: as faixas da viga de desnível já saíram armadas
        if no_desnivel or len({id(p) for p, _f in modelos if p.papel == dm.NEGATIVA_CONTINUIDADE}) > 1:
            # FR.4c1 (D-1166): sobre a viga de desnível o negativo são duas barras ancoradas; a faixa editada faria
            # de novo uma barra reta sobre o degrau. Fica o detalhe das duas barras, com aviso
            avisos.append(f"faixa editada ou homogeneizada {chave} sobre a viga de desnível não aplicada: o negativo continua em duas "
                          "barras ancoradas na viga (procedimento França 9504)")
            continue
        pos0, f0 = modelos[0]
        (ma, mb) = (f0.eixo[0][0], f0.eixo[1][0]) if pos0.direcao == "x" else (f0.eixo[0][1], f0.eixo[1][1])
        novas = []
        for r in sorted((r for r in regioes if r.chave == chave and r.laje_id == lp.laje_id),
                        key=lambda r: r.intervalos[1][0]):
            (a0, a1), (t0, t1) = r.intervalos
            trechos = list(pos0.trechos)
            a, b = ma, mb
            if pos0.face == dm.INFERIOR:
                fa, fb = pa.faces(pos0.direcao)
                if a0 > fa + 0.02 or a1 < fb - 0.02:          # encurtada pelo grip: reta, sem dobras
                    a, b, trechos = a0, a1, [0, _cm(a1 - a0), 0]
            elif pos0.papel == dm.NEGATIVA_CONTINUIDADE and not r.editada:
                pass                                           # D-2468: a barra do apoio, só repartida na largura
            elif pos0.papel == dm.NEGATIVA_CONTINUIDADE:
                a, b = a0, a1
                trechos = [trechos[0], _cm(b - a), trechos[2]]
            else:                                              # borda: a ponta na viga fica
                if chave in ("x0", "y0"):
                    b = a1
                else:
                    a = a0
                trechos = [trechos[0], _cm(b - a), trechos[2]]
            fx_ = _faixa_na_regiao(pa, pos0.direcao, r.espacamento, a, b, t0, t1, f0.lado, chave)
            if fx_.quantidade == 0:
                avisos.append(f"faixa {chave} de {t0:.2f} a {t1:.2f} m sem barra (mais estreita que o espaçamento)")
                continue
            novas.append(PosicaoLaje(0, pos0.papel, pos0.face, pos0.direcao, r.bitola, r.espacamento, trechos, [fx_]))
        for p, f in modelos:
            p.faixas.remove(f)
        arm.posicoes = [p for p in arm.posicoes if p.faixas] + novas
    if chaves:
        todas, arm.posicoes = arm.posicoes, []
        for p in todas:
            igual = next((q for q in arm.posicoes if (q.face, q.bitola, q.espacamento, q.trechos, q.papel)
                          == (p.face, p.bitola, p.espacamento, p.trechos, p.papel)), None)
            if igual is not None:
                igual.faixas += p.faixas
                continue
            p.marca = len(arm.posicoes) + 1
            arm.posicoes.append(p)
        avisos += avisos_corte_dobra(arm.posicoes)
    return avisos
