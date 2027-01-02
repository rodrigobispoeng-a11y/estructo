"""Fatia 1 (V.7, primeira parte): detalhe de armação da viga de concreto armado no modelo da prancha de vigas do
escritório (`privado/REF-PRANCHAS/028-SCO-PE-ARM-VIG-TER-R00.DXF`, fora do repositório; V132 e V133 como modelo da
viga de um vão). Base: o `detalhe_tqs.py` do FNSvigas (elevação, barras rebatidas, distribuição dos estribos, corte e
forma do estribo), com as medidas, camadas e textos levados aos da 028. Sem Qt.

Medidas do modelo em cm de papel (o DXF da 028 está em cm de papel); elevação em 1:E (50) e o corte e a forma do
estribo em 1:S (25), dentro do mesmo documento (`Ferro.ampliacao` = E/S). Origem: x = 0 no ponto inicial do eixo da
viga (s = 0), y = 0 na face de baixo da viga, na elevação.

- título «V1» (0,68, TITULOS) e a seção «20/50» (0,3) 3,4 depois, 0,5 acima da ponta das linhas das faces;
- elevação (TEXTARM): faces de cima e de baixo entre as faces dos apoios; apoio em pilar descendo 0,8 (40 cm) com a
  quebra, apoio em viga como a seção dela na altura da viga, o nome do apoio 0,575 abaixo da face de baixo;
- barras na elevação (FERROLONG), na posição real (cobrimento, estribo e meia barra), com as pernas;
- linhas auxiliares das faces dos apoios em traço longo-traço curto (ESTILO_TQS_0003, TEXTARM), interrompidas onde estão os textos e a elevação;
- distribuição dos estribos 0,85 acima da viga (o ferro da forma do estribo, com a faixa no formato do modelo de
  pilares: linha passando 0,18 das pontas e dois círculos), «N3 C/22» em cima e «6 ø 5 (131)» embaixo (0,17);
- barras rebatidas (FERRO): negativos e porta-estribos 3,95 acima da face de cima, positivos 2,35 abaixo da de baixo,
  uma linha por barra, as mais longas mais longe da viga, 0,9 entre linhas; trecho reto em cima da barra e as pernas
  na vertical ao lado; chamada embaixo: em cima «2 N1 ø 10» e «C=225» em duas linhas, embaixo numa só;
- símbolo do corte (seta e letra) acima e abaixo da elevação, a 60 % do vão;
- «Corte A» (0,34) 2,4 depois da face do último apoio: seção na escala do corte (TEXTARM), estribo (FERROLONG),
  barras em círculos cheios de 1 mm (INDICACAO) e as chamadas «2 ø 10» com linha pontilhada (INDICACAO);
- forma do estribo embaixo do corte, com «46» e «10» e a chamada «6 N3 ø 5 C=127» embaixo.

Sem tabela e sem notas no detalhe: a tabela é a geral da folha (14/11/2026). Textos em Romans, uma palavra por TEXT
como no modelo (`pilar_detalhe._Det.palavras`). A distância entre os elementos é a medida na 028; o que a 028 não
decide (várias linhas de barras, vãos múltiplos) fica como hipótese na D-403.
"""
from __future__ import annotations

from estructo.desenho.titulos import TITULO_DETALHE_MM
import math
from dataclasses import asdict

from estructo.aplicacoes import pilar_detalhe as pd
from estructo.desenho import documento as dd
from estructo.desenho import estilos_cota as ec
from estructo.desenho.comandos_documento import chave_conjunto
from estructo.desenho.ferro_desenho import FORMATO_TQS, Ferro
from estructo.desenho.ferros import aco_da_bitola, texto_bitola
from estructo.modelo.elementos import DesenhoPlanta
from estructo.vigas import armacao as am

N_FERRO, N_TEXTOS, N_TITULO, N_ELEVACAO = 220, 221, 222, 223
N_NA_SECAO, N_PONTOS, N_CHAMADAS_CORTE, N_FACES, N_TEXTOS_ARMACAO = 230, 232, 233, 234, 229
N_ESTRIBOS_GABARITO = 235
N_COTA_PONTA, N_HACHURA_SECAO, N_COSTELA = 236, 237, 238
N_ESTRIBO_C = 239
N_NOTAS = 240
N_VER_DET = 241
N_COTAS = ec.NIVEL_COTAS            # as cotas no estilo dos detalhes (verdes na tela, TEXTARM no DXF; 06/12/2026)
# Os nomes decidem a camada do escritório (`saida_folha.categoria_do_nivel`) e o tipo de linha (`tipo_de_linha_do_nivel`)
NIVEIS = ((N_FERRO, "Armaduras"), (N_TEXTOS, "Contorno, cotas e textos"), (N_TITULO, "Título"),
          (N_ELEVACAO, "Barras na elevação (na seção longitudinal)"),
          (N_NA_SECAO, "Estribo na seção"), (N_PONTOS, "Barras cortadas no corte"),
          (N_CHAMADAS_CORTE, "Chamadas do corte - indicação"),
          (N_FACES, "Faces dos apoios (traço longo-traço curto TQS)"), (N_TEXTOS_ARMACAO, "Textos de armação"),
          (N_ESTRIBOS_GABARITO, "Estribos no gabarito"),
          # exemplo V255/V256 do escritório (18/11/2026): a linha da cota da ponta solta em INDICACAO, tracejada
          # (ESTILO_TQS_0002: 1 mm de traço e 3 mm de espaço); a seção do corte com a hachura do concreto
          (N_COTA_PONTA, "Indicação da cota da ponta (tracejada TQS)"), (N_HACHURA_SECAO, "Hachura do concreto"),
          (N_COSTELA, "Pele na seção: costela (tracejada longa TQS)"),
          # estribo em C (D-413, exemplo do escritório «2x9 N10», 18/11/2026): a peça oposta tracejada na forma
          (N_ESTRIBO_C, "Armaduras: a outra peça do estribo em C (tracejada longa TQS)"),
          # D-410 (resposta do Eng. Rodrigo, 18/11/2026): nota abaixo do detalhe da viga que recebe pilar nascendo; o nome
          # não começa por «Nota» para a folha não tirá-la com as notas gerais dos detalhes (pedido de 14/11/2026)
          (N_NOTAS, "Aviso de arranque de pilar nascendo (nota do detalhe)"),
          # V.6c4b2 (exemplo V5 do escritório): o retângulo «Ver Det. Fk» em TEXTARM, tracejado (ESTILO_TQS_0002)
          (N_VER_DET, "Região do detalhe do furo (tracejada TQS)"),
          (N_COTAS, ec.NOME_NIVEL_COTAS))
E, S = 50, 25                       # escala da elevação e do corte (028)
T = 0.2                             # textos do detalhe (cm de papel)
# título com 4 mm, o dos detalhes de pilares e da cortina (Eng. Rodrigo, 27/11/2026: «sim», igualar a 4 mm; antes 6,8 mm)
T_TITULO, T_SECAO, T_APOIO, T_CORTE, T_ROT_CORTE, T_ESTRIBO = TITULO_DETALHE_MM / 10.0, 0.3, 0.25, 0.34, 0.18, 0.17
# textos da faixa de estribos: 1,5 mm de papel da linha dela, acima e abaixo (pedido do Eng. Rodrigo, 23/11/2026: o «23 ø 5
# (455)» encostava na linha); era 0,9 mm acima e 1,0 mm abaixo
AFASTA_FAIXA_CIMA, AFASTA_FAIXA_BAIXO = 0.15, 0.15
# o vão de 1,5 mm é até o TRAÇO da letra, não até a base (pedido do Eng. Rodrigo, 23/11/2026 19h19: «ainda está pegando
# na linha»): na Romans a barra «/» desce 1/3 da altura abaixo da base e o parêntese sobe 0,19 acima das maiúsculas
# (`fonte_romans.tracos_do_texto`)
ROMANS_DESCE, ROMANS_SOBE = 1.0 / 3.0, 1.1904777777777777
Y_ESTRIBOS = 0.85                   # linha dos estribos acima da face de cima
LINHA_FAIXA_CURTA = 0.32           # cm de papel: passo das linhas do texto da faixa curta, acima da linha dela
DY_SUSPENSAO = 0.55                 # linha dos estribos de suspensão, acima da dos estribos da cortante
Y_SUP, Y_INF, PASSO = 3.95, -2.35, 0.9  # 1ª linha de negativos acima do topo, de positivos abaixo do fundo; entre linhas
CHAMADA_SUP_1, CHAMADA_SUP_2 = 0.35, 0.65   # bases das duas linhas da chamada abaixo da barra de cima
CHAMADA_ACIMA_1, CHAMADA_ACIMA_2 = 0.70, 0.40   # bases das duas linhas da chamada acima da barra curta de cima (CAL.21)
Y_TRACEJADA = 0.6                   # a tracejada da costela acima da barra da pele
Y_SIMBOLO = 2.37                    # base do símbolo do corte acima da face de cima
Y_SIMBOLO_BAIXO = 0.85              # base do símbolo do corte abaixo da face de baixo
T_LETRA_CORTE = 0.272               # altura da letra do símbolo do corte
X_LETRA, Y_LETRA_BAIXO = 0.081, 0.17   # a letra à esquerda do rabo e, no símbolo de baixo, abaixo da base dele
ALTURA_SIMBOLO = 0.42               # da base do símbolo à ponta aberta da seta: 0,3 + 0,12
QUEBRA = 0.19                       # meia altura da quebra do pilar
AFASTA_LETRA = 0.1                  # a letra do corte a 1 mm do nome e da quebra do pilar
DESCE_CHAMADA = 2 * (T + 0.07)      # a chamada (duas linhas) do grampo que cairia sobre a do outro
CHAMADA_INF = 0.35                  # base da chamada abaixo da barra de baixo
RETO_TEXTO = 0.1                    # base do valor do trecho reto acima da barra
PERNA_ESQ, PERNA_DIR = 0.1, 0.3     # inserção do valor da perna (vertical) à esquerda / direita da barra
PILAR_ABAIXO = 0.8                  # 40 cm de pilar abaixo da viga (1:50)
PILAR_ACIMA = 0.3                   # pilar que nasce na viga: 15 cm acima, abaixo da linha dos estribos (D-410)
NOME_APOIO = 0.575                  # base do nome do apoio abaixo da face de baixo
DX_CORTE = 2.4                      # da face do último apoio à face esquerda do corte
Y_SECAO_TRECHO = 2.8                # base da seção de cada trecho acima da face de cima (V40 do escritório)
TITULO_ACIMA = 0.5                  # base do título acima do topo das faces dos apoios
ALEM_DOS_FERROS = 0.6               # as linhas auxiliares passam da última fila de ferros (acima do valor/da chamada)
FACES_ACIMA = 4.95                  # topo das linhas das faces acima da face de cima (V132: 56,22 − 51,27)
# VT.1b (D-1633): a laje encostada aparece no corte como uma aba de 12,5 cm reais (0,50 na 028 do TQS a 1:25), com a
# espessura e o nível da laje e a ponta aberta
ABA_CORTE = 12.5
ROT_CORTE_DX, ROT_CORTE_BASE = 0.36, 0.09   # chamada «2 ø 10» depois da face do corte; base abaixo do centro da barra
PONTILHADO_TRACO, PONTILHADO_VAO = 0.03, 0.06   # linha de chamada pontilhada: traço e vão (cm de papel)
R_PONTO = 0.05                      # barra no corte: círculo cheio de 1 mm
ARRANQUE_ANTES = 0.1                # o arranque termina antes da quebra do pilar (cm de papel)
GANCHO_U = 0.06                     # gancho a 135° do estribo aberto (cm de papel), em cada perna
ESTRIBO_Y0 = 0.13                   # base da forma do estribo acima da face de baixo da viga
ESTRIBO_CHAMADA = 0.75              # base da chamada da forma do estribo abaixo da face de baixo
FOLGA_CORTE = 0.5                   # folga mínima entre o gancho do estribo e a face de baixo do corte
COTA_ALEM, COTA_SOBRE_BARRA = 0.18, 0.40   # cota da ponta solta (exemplo V256 do escritório, 18/11/2026)
# afastamento do texto das cotas (Eng. Rodrigo, 23/11/2026 12h53, regra de 22/11 «texto nunca colado na linha»): 1 mm
# de papel entre o texto e a linha da cota e entre o texto e a barra; antes 0,6 mm da linha (0,34 = 0,08 + 0,2 + 0,06)
AFASTA_COTA = ec.DETALHE.afastamento_texto_mm / 10
COTA_ENTRE_BARRAS = 0.30            # linha da cota abaixo da barra, com o valor ainda antes da fila de fora (D-2704)
CHAMADA_PONTA = 0.10                # a chamada da cota da ponta começa a 1 mm da barra (V256)
PONTA_AMARRADA = 0.05               # m: ponta a menos disso da extremidade da viga está amarrada nela (sem cota)
SETA = 0.35                         # símbolo do corte (028: seta de 0,35 × 0,24 e rabo de 0,3)


def _cm(v: float) -> str:
    return f"{math.ceil(v - 1e-6):d}" if abs(v - round(v)) > 1e-6 else f"{round(v):d}"


def _com_pontas(b, ini: list, reto: list, fim: list) -> list:
    """Pontos da barra com a 2ª dobra das pontas (T.5N2d, `BarraViga.ponta_e/ponta_d`, cm com sinal ao longo de s),
    paralela ao trecho reto, depois de cada perna."""
    if ini and getattr(b, "ponta_e", 0.0):
        ini = [(ini[0][0] + b.ponta_e / E, ini[0][1]), *ini]
    if fim and getattr(b, "ponta_d", 0.0):
        fim = [*fim, (fim[-1][0] + b.ponta_d / E, fim[-1][1])]
    return [*ini, *reto, *fim]


class _Viga:
    y_simbolo = Y_SIMBOLO

    def __init__(self, res, arm: am.ArmacaoViga):
        self.res, self.arm = res, arm
        self.ent, self.par = res.entrada, res.parametros
        self.d = pd._Det(E, S, pd.ESTILOS[pd.MODELO_LANCE])
        # D-411: com variação de seção o topo fica alinhado e H é a maior altura; a face de baixo de cada trecho fica
        # em `yb(s)` (0 na seção mais alta)
        self.H = max([self.ent.h] + [h for _s, _b, h in self.ent.secoes]) * 100.0 / E
        # D-798: com o desnível do topo por trecho, H é o topo mais alto acima do fundo mais baixo (desnível + h)
        self._pontos_desnivel = sorted({s for s, *_r in self.ent.secoes} | {s for s, _d in self.ent.desniveis})
        if self.ent.desniveis:
            self.H = max((self.ent.desnivel(s) + self.ent.secao(s)[1]) for s in self._pontos_desnivel) * 100.0 / E
        self.cortes = am.cortes(arm, res)
        self.ocupado: list[tuple] = []           # caixas (x0, x1, y0, y1) já ocupadas por barras rebatidas e cotas
        self._pontas: list = []
        self._textos_na_face: list[tuple] = []    # caixas dos textos que só `_sem_textos` evita
        self.cotas_pontas: list = []              # (s da ponta, s da face, valor cm, y da cota)

    def yt(self, s_m: float) -> float:
        """Face de cima da viga em s (cm de papel): H no topo mais alto, abaixo dele no trecho rebaixado (D-798)."""
        return self.H - self.ent.desnivel(s_m) * 100.0 / E

    def yt_min(self, s0: float, s1: float) -> float:
        """A face de cima mais baixa entre s0 e s1: a barra reta de cima que passa um degrau fica sob o topo mais baixo
        (V209 do TQS: o N1 do balanço rebaixado passa reto pelo P18)."""
        pontos = [s0 + 1e-4, s1 - 1e-4] + [s for s, _d in self.ent.desniveis if s0 < s < s1]
        return min(self.yt(s) for s in pontos)

    def yb(self, s_m: float) -> float:
        """Face de baixo da viga em s (cm de papel): 0 na seção mais alta (D-411)."""
        return self.yt(s_m) - self.ent.secao(s_m)[1] * 100.0 / E

    def yb_vao(self, v) -> float:
        if self.ent.desniveis:                    # D-798: o fundo do trecho do vão livre
            return self.yb(v.s0 + 1e-4)
        return self.H - self.ent.secao_vao(v)[1] * 100.0 / E

    def _topo(self, s_a: float, s_b: float) -> None:
        """Face de cima de s_a a s_b, com o degrau (vertical) onde o desnível muda (D-798)."""
        d = self.d
        cortes = [s_a] + [s for s, _d in self.ent.desniveis if s_a + 1e-6 < s < s_b - 1e-6] + [s_b]
        for a, b in zip(cortes, cortes[1:]):
            d.linha(N_TEXTOS, (self.X(a), self.yt(0.5 * (a + b))), (self.X(b), self.yt(0.5 * (a + b))))

    def degraus(self) -> None:
        """D-798: a face vertical de cada degrau do topo (e do fundo, se ele também muda), do topo mais baixo ao mais
        alto; peça monolítica, sem linha onde as duas seções se sobrepõem (NBR 10067; V209 do TQS)."""
        for s_d, _a, _b in self.ent.degraus:
            x = self.X(s_d)
            for f in (self.yt, self.yb):
                ya, yb_ = f(s_d - 1e-4), f(s_d + 1e-4)
                if abs(ya - yb_) > 1e-6:
                    self.d.linha(N_TEXTOS, (x, min(ya, yb_)), (x, max(ya, yb_)))

    def X(self, s_m: float) -> float:
        """s (m, ao longo do eixo) em cm de papel na elevação."""
        return s_m * 100.0 / E

    def sec(self, v_cm_real: float) -> float:
        """Medida real em cm na escala do corte, em cm de papel."""
        return v_cm_real / S

    # --------------------------------------------------------------------------------------------- elevação
    def elevacao(self) -> None:
        d, ent, H = self.d, self.ent, self.H
        apoios = sorted(ent.apoios, key=lambda a: a.s0)
        # pilar que nasce com a largura da viga: a face de cima não passa sob ele (pedido do Eng. Rodrigo, 18/11/2026)
        vazios = sorted((self.X(pn.s0), self.X(pn.s1)) for pn in getattr(self.arm, "pilares_nascendo", [])
                        if abs(pn.largura - self.ent.b) < 1e-3)
        for v in ent.vaos:
            a, b = self.X(v.s0), self.X(v.s1)
            d.linha(N_TEXTOS, (a, self.yb_vao(v)), (b, self.yb_vao(v)))
            x = a
            for va, vb in vazios:
                if vb <= x or va >= b:
                    continue
                if va > x:
                    self._topo(x * E / 100.0, va * E / 100.0)
                x = max(x, vb)
            if x < b:
                self._topo(x * E / 100.0, v.s1)
        # as extremidades da viga: a face de fora do pilar extremo (o vão é livre, de face a face) ou a ponta do balanço
        ini = self.X(min([v.s0 for v in ent.vaos] + [a.s0 for a in apoios]))
        fim = self.X(max([v.s1 for v in ent.vaos] + [a.s1 for a in apoios]))
        # a ponta além do eixo até a face de fora da viga da ponta (`VigaEntrada.pontas`; V207 da OBRA-5, Eng.
        # Rodrigo, 29/11/2026: o contorno parava no fim do eixo e as barras passavam dele)
        for s_a, s_b in ((ent.s_inicio, min([v.s0 for v in ent.vaos] + [a.s0 for a in apoios])),
                         (max([v.s1 for v in ent.vaos] + [a.s1 for a in apoios]), ent.s_fim)):
            if s_b - s_a > 1e-6:
                a, b = self.X(s_a), self.X(s_b)
                s_m = s_a + 1e-4 if s_a == ent.s_inicio else s_b - 1e-4
                d.linha(N_TEXTOS, (a, self.yb(s_m)), (b, self.yb(s_m)))
                self._topo(s_a, s_b)
        ini, fim = min(ini, self.X(ent.s_inicio)), max(fim, self.X(ent.s_fim))
        for i, ap in enumerate(apoios):
            a, b = self.X(ap.s0), self.X(ap.s1)
            if ap.tipo == "pilar":
                self._topo(ap.s0, ap.s1)
                # a face do pilar sobe até o topo só na extremidade da viga; no meio (ou antes do balanço) a viga de
                # largura constante passa sem linha (pedido do Eng. Rodrigo, 18/11/2026)
                for x, s_lado in ((a, ap.s0 - 1e-4), (b, ap.s1 + 1e-4)):
                    na_ponta = abs(x - ini) < 1e-6 or abs(x - fim) < 1e-6
                    # D-411: a face do pilar sobe até a face de baixo da viga daquele lado
                    d.linha(N_TEXTOS, (x, -PILAR_ABAIXO), (x, self.yt(0.5 * (ap.s0 + ap.s1)) if na_ponta
                                                         else self._fundo_lado(s_lado)))
                self._quebra(a, b, -PILAR_ABAIXO)
                d.texto(N_TEXTOS, ent.rotulo(ap.nome), (b + 0.1, -PILAR_ABAIXO), T_APOIO)
            else:
                d.poli(N_TEXTOS, [(a, 0.0), (b, 0.0), (b, H), (a, H)], fechada=True)
                d.texto(N_TEXTOS, ent.rotulo(ap.nome), (a, -NOME_APOIO), T_APOIO)
        # ponta livre (balanço): a linha de fechamento da extremidade (pedido do Eng. Rodrigo, 18/11/2026)
        for x in (ini, fim):
            if not any(self.X(ap.s0) - 1e-6 <= x <= self.X(ap.s1) + 1e-6 for ap in apoios):
                s_x = ent.s_inicio + 1e-6 if abs(x - ini) < 1e-6 else ent.s_fim - 1e-6
                d.linha(N_TEXTOS, (x, self.yb(s_x)), (x, self.yt(s_x)))
        # D-411: linha contínua onde a seção muda, do topo até a face de baixo da seção mais baixa das duas (o resto
        # fica dentro do apoio) (pedido do Eng. Rodrigo, 18/11/2026)
        for s_m, _b, _h in ent.secoes[1:]:
            x = self.X(s_m)
            if ent.desniveis:
                # D-798: com o desnível por trecho, a linha só onde a largura muda (a face lateral do trecho mais
                # largo), entre o fundo mais alto e o topo mais baixo; com a mesma largura a peça é monolítica
                if abs(ent.secao(s_m - 1e-4)[0] - ent.secao(s_m + 1e-4)[0]) > 1e-9:
                    d.linha(N_TEXTOS, (x, max(self.yb(s_m - 1e-4), self.yb(s_m + 1e-4))),
                            (x, min(self.yt(s_m - 1e-4), self.yt(s_m + 1e-4))))
                continue
            d.linha(N_TEXTOS, (x, max(self.yb(s_m - 1e-4), self.yb(s_m + 1e-4))), (x, H))
        self.degraus()
        # projeção de cada viga que se apoia nesta (linha contínua, topos alinhados) com o nome no canto inferior
        # direito (pedido do Eng. Rodrigo, 18/11/2026; exemplo VP2008 do escritório)
        for cg in getattr(self.arm, "apoiadas", []):
            a, b = self.X(cg.s - cg.bw / 2), self.X(cg.s + cg.bw / 2)
            yt = self.yt(cg.s)
            yb = max(yt - cg.h * 100 / E, self.yb(cg.s))
            d.poli(N_TEXTOS, [(a, yt), (a, yb), (b, yb), (b, yt)])
            d.texto(N_TEXTOS, self.ent.rotulo(cg.nome), (b + 0.04, yb - T_APOIO - 0.04), T_APOIO)   # junto do vértice, embaixo à direita
        # pilar que nasce na viga (D-410): o trecho de pilar acima da face de cima, espelho do pilar de apoio
        # (quebra no alto e nome à direita, no topo)
        for pn in getattr(self.arm, "pilares_nascendo", []):
            a, b = self.X(pn.s0), self.X(pn.s1)
            for x in (a, b):
                d.linha(N_TEXTOS, (x, H), (x, H + PILAR_ACIMA))
            self._quebra(a, b, H + PILAR_ACIMA)
            d.texto(N_TEXTOS, self.ent.rotulo(pn.nome), (b + 0.1, H + 0.05), T_APOIO)
            # arranque do pilar (pedido do Eng. Rodrigo, 18/11/2026, exemplo P109 do escritório): dois ferros em L,
            # só representativos (as barras são do detalhe do pilar), por dentro das faces com c + φt + φ/2, da
            # quebra até pouco acima dos positivos, com o pé para fora do pilar do tamanho da largura dele
            dc = (self.par.cobrimento * 100 + self.par.phi_estribo / 10 + self.par.phi_long / 20) / E
            y_pe = self.yb((pn.s0 + pn.s1) / 2) + 2 * dc               # acima dos positivos, sem encostar neles
            pe = b - a
            # o ferro «morre» um pouco antes da linha de interrupção (pedido do Eng. Rodrigo, 18/11/2026)
            for x, sentido in ((a + dc, -1.0), (b - dc, 1.0)):
                d.poli(N_FERRO, [(x, H + PILAR_ACIMA - ARRANQUE_ANTES), (x, y_pe), (x + sentido * pe, y_pe)])

    def _fundo_lado(self, s_m: float) -> float:
        """Face de baixo do vão que contém s (a do vão inteiro, como nas linhas da viga); fora dos vãos, a de s."""
        v = next((v for v in self.ent.vaos if v.s0 - 1e-3 <= s_m <= v.s1 + 1e-3), None)
        return self.yb_vao(v) if v is not None else self.yb(s_m)

    def _quebra(self, a: float, b: float, y: float) -> None:
        """Quebra do pilar (028: «_CORPIL» no pé do trecho desenhado)."""
        m, w = (a + b) / 2, min(0.19, (b - a) / 4)
        self.d.poli(N_TEXTOS, [(a, y), (m - w, y), (m - w / 3, y + QUEBRA), (m + w / 3, y - QUEBRA), (m + w, y), (b, y)])

    def faces(self, y_baixo: float, y_cima: float) -> None:
        """Linhas auxiliares (traço longo-traço curto, ESTILO_TQS_0003): faces internas dos apoios extremos (vão livre) e uma por apoio interno."""
        ent, H = self.ent, self.H
        xs = [self.X(ent.vaos[0].s0), self.X(ent.vaos[-1].s1)]
        ext = list(xs)
        # todo apoio interno (pilar ou viga; o pilar antes do balanço também) tem a linha auxiliar (pedido do Eng.
        # Rodrigo, 18/11/2026; exemplo V255/V256): uma só, na face a que mais cotas se referem (empate: a da direita)
        for a in ent.apoios:
            if all(abs(self.X(f) - o) > 0.05 for f in (a.s0, a.s1) for o in ext):
                n0 = sum(abs(c[1] - a.s0) < 1e-6 for c in self.cotas_pontas)
                n1 = sum(abs(c[1] - a.s1) < 1e-6 for c in self.cotas_pontas)
                xs.append(self.X(a.s0 if n0 > n1 else a.s1))
        # contínua de baixo até o alto, interrompida só na viga (com a linha dos estribos) e nos textos
        # as linhas passam além da última fila de ferros, em cima (com o valor do trecho reto) e embaixo (com a
        # chamada) (pedido do Eng. Rodrigo, 18/11/2026)
        ys = [y for _b, y, _c in self._pontas]
        topo = max([H + FACES_ACIMA] + [y + ALEM_DOS_FERROS for y in ys if y > H]
                   + [y + CHAMADA_ACIMA_1 + T + 0.1 for b, y, _c in self._pontas if self._chamada_acima(b)])
        fundo = min([y_baixo - 0.048] + [y - CHAMADA_INF - ALEM_DOS_FERROS for y in ys if y < 0]
                    + [y - ALEM_DOS_FERROS for y in getattr(self, "y_dobradas", [])])
        self.topo_faces = topo
        self.fundo_faces = fundo
        trechos = [(fundo, -1.2), (H + 1.7, topo)]
        for x in xs:
            for y0, y1 in trechos:
                for a, b in self._sem_textos(x, y0, y1):
                    self.d.linha(N_FACES, (x, a), (x, b))

    def _sem_textos(self, x: float, y0: float, y1: float) -> list[tuple[float, float]]:
        """Partes de [y0, y1] na abscissa x fora das caixas de texto (chamadas, valor do trecho reto, cotas)."""
        if y1 <= y0:
            return []
        cortes = sorted((max(y0, o[2] - 0.08), min(y1, o[3] + 0.08)) for o in self.ocupado + self._textos_na_face
                        if (len(o) == 4 or o[4] in ("cham", "reto")) and o[0] - 0.05 < x < o[1] + 0.05
                        and o[2] < y1 and o[3] > y0)
        partes, y = [], y0
        for a, b in cortes:
            if a > y:
                partes.append((y, a))
            y = max(y, b)
        if y < y1:
            partes.append((y, y1))
        return [(a, b) for a, b in partes if b - a > 0.1]

    def barras_na_elevacao(self) -> None:
        """As barras longitudinais na posição real, com as pernas (FERROLONG)."""
        c = self.par.cobrimento * 100 + self.par.phi_estribo / 10
        for b in self.arm.barras:
            with self.d.no_conjunto(*self.chave(b)):   # o desenho na elevação é do conjunto do ferro (23/11/2026)
                self._barra_na_elevacao(b, c)
        for dob in self._dobradas():                 # barras dobradas (suspensão, cortante) na posição real
            with self.d.no_conjunto(*self.chave(dob)):
                self.d.poli(N_ELEVACAO, [(self.X(sx), yc / E) for sx, yc in dob.pontos()])

    def chave(self, *pecas) -> list:
        """As chaves de conjunto («N1») das peças (barra, estribo, grampo; None fica de fora)."""
        return [f"N{self.arm.marca(p)}" for p in pecas if p is not None]

    def _barra_na_elevacao(self, b: am.BarraViga, c: float) -> None:
        if b.face == am.PELE:                # as linhas da pele na elevação, como no exemplo V256
            hb = self.ent.secao(0.5 * (b.s0 + b.s1))[1] * 100           # D-411: a altura do trecho da pele
            y0 = self.yb(0.5 * (b.s0 + b.s1))
            for a in am.alturas_da_pele(b, hb, c):
                yp = y0 + a / E
                self.d.linha(N_ELEVACAO, (self.X(b.s0), yp), (self.X(b.s1), yp))
            return
        y = (self.H + am._nivel_da_barra(b, self.ent) / E + (c + b.phi / 20) / E if b.face == am.INFERIOR
             else self.yt_min(b.s0, b.s1) - (c + b.phi / 20) / E)        # D-798: sob o topo mais baixo
        sinal = 1.0 if b.face == am.INFERIOR else -1.0
        x0, x1 = self.X(b.s0), self.X(b.s1)
        pts = _com_pontas(b, [(x0, y + sinal * b.gancho_e / E)] if b.gancho_e else [], [(x0, y), (x1, y)],
                          [(x1, y + sinal * b.gancho_d / E)] if b.gancho_d else [])
        self.d.poli(N_ELEVACAO, pts)

    def _trechos_rebatidos(self, dob, pts, n) -> None:
        """Os trechos da dobrada rebatida com o valor (cm, para cima) paralelo a cada um e a chamada sob o mais baixo."""
        d = self.d
        for (x0, y0), (x1, y1) in zip(pts, pts[1:]):
            dx, dy = x1 - x0, y1 - y0
            L = math.hypot(dx, dy)
            if L < 1e-9:
                continue
            txt = str(math.ceil(L * E - 1e-6))
            w = pd.largura(txt)
            rot = math.degrees(math.atan2(dy, dx))
            if rot > 90.0 or rot <= -90.0:
                rot -= math.copysign(180.0, rot)
            c, sn = math.cos(math.radians(rot)), math.sin(math.radians(rot))
            cx, cy = (x0 + x1) / 2 - sn * RETO_TEXTO, (y0 + y1) / 2 + c * RETO_TEXTO
            d.texto(N_TEXTOS_ARMACAO, txt, (cx - c * w / 2, cy - sn * w / 2), T, rot)
        q = [str(dob.qtd), f"N{n}", f"ø {texto_bitola(dob.phi)}", f"C={dob.comprimento}"]
        w = pd.comprimento_linha(q)
        x_b = sum(x for x, _y in pts) / len(pts)
        d.palavras(N_TEXTOS_ARMACAO, q, (x_b - w / 2, min(y for _x, y in pts) - CHAMADA_INF))

    def _dobradas(self) -> list:
        return sorted([*getattr(self.arm, "dobradas_cortante", []), *self.arm.dobradas], key=lambda d: d.s0)

    # ---------------------------------------------------------------------------------------------- estribos
    def estribos(self) -> list:
        """Linha de distribuição de cada trecho de estribos e os dois textos (028: «N3 C/22» e «6 ø 5 (131)»)."""
        d = self.d
        feitos = []
        for e in sorted(self.arm.estribos, key=lambda e: e.s0):
            if e.papel == "interno":             # D-406: a faixa do conjunto de 6 ramos sai com o externo
                continue
            interno = self.interno_de(e)
            with d.no_conjunto(*self.chave(e, interno)):        # a faixa e os textos dela (23/11/2026)
                feitos.append(self._faixa_estribo(e, interno))
        return feitos

    def _faixa_estribo(self, e: am.EstriboViga, interno) -> tuple:
        d = self.d
        y = self._y_faixa(e)
        a, b = self.X(e.s0), self.X(e.s1)
        n = self.arm.marca(e)
        s_txt = texto_bitola(e.s)
        marcas = f"N{n}" if interno is None else f"N{n}/N{self.arm.marca(interno)}"
        topo = [marcas, f"C/{s_txt}"] + ([f"(suspensão {e.suspensao})"] if e.suspensao else [])
        w = pd.comprimento_linha(topo, T_ESTRIBO)
        # embaixo, o número de posições (V131: «4 ø 8 (62)» com 2x4 estribos na chamada da forma)
        baixo = [str(e.posicoes), f"ø {texto_bitola(e.phi)}", f"({_cm((e.s1 - e.s0) * 100)})"]
        w_b = pd.comprimento_linha(baixo, T_ESTRIBO)
        meio = (a + b) / 2
        # pedido do Eng. Rodrigo (23/11/2026): os textos da faixa afastados da linha dela, acima e abaixo
        y_cima = y + AFASTA_FAIXA_CIMA + ROMANS_DESCE * T_ESTRIBO
        y_baixo = y_ponta = y - AFASTA_FAIXA_BAIXO - ROMANS_SOBE * T_ESTRIBO
        if max(w, w_b) > b - a:
            # faixa curta (VIEMF do TQS V26, 28/11/2026): o texto não cabe entre as pontas e sobe para fora da linha,
            # uma linha de texto acima das faixas vizinhas, com o «posições ø (comprimento)» embaixo do «N C/» e uma
            # chamada vertical até a faixa
            y_baixo = y_cima + LINHA_FAIXA_CURTA
            y_cima = y_baixo + LINHA_FAIXA_CURTA
            d.linha(N_TEXTOS, (meio, y + 0.05), (meio, y_baixo - ROMANS_DESCE * T_ESTRIBO - 0.05))
            # CAL.21: na viga mais curta que o texto, as linhas das faces param nele (`_sem_textos`)
            meia = max(w, w_b) / 2 + 0.05
            self.ocupado.append((meio - meia, meio + meia, y_baixo - 0.03, y_cima + T_ESTRIBO + 0.03, "cham"))
        d.palavras(N_TEXTOS_ARMACAO, topo, (meio - w / 2, y_cima), T_ESTRIBO)
        if e.ramos > 2:                      # «(4R)» acima do «N5 C/18», como no V131 da 028 do escritório
            r = f"({e.ramos}R)"
            d.texto(N_TEXTOS_ARMACAO, r, (meio - pd.largura(r, T_ESTRIBO) / 2, y_cima + 0.25),
                    T_ESTRIBO)
        d.palavras(N_TEXTOS_ARMACAO, baixo, (meio - w_b / 2, y_baixo), T_ESTRIBO)
        for x in (a, b):
            d.linha(N_TEXTOS, (x, y_ponta - 0.05), (x, y + 0.18))
        return (e, a, b, y)

    def interno_de(self, e: am.EstriboViga) -> am.EstriboViga | None:
        """D-406 e D-1768: o estribo interno do conjunto de 6 (ou 4) ramos do externo `e` (mesmo trecho), ou None."""
        if e.papel != "externo":
            return None
        return next((x for x in self.arm.estribos if x.papel == "interno" and x.vao == e.vao
                     and abs(x.s0 - e.s0) < 1e-9 and x.suspensao == e.suspensao), None)

    def _y_faixa(self, e: am.EstriboViga) -> float:
        """Linha da faixa: a dos estribos da cortante, ou uma acima para os de suspensão (18.3.6), que se somam aos da
        cortante no mesmo trecho e não podem cair sobre a mesma linha."""
        return self.H + Y_ESTRIBOS + (DY_SUSPENSAO if e.suspensao else 0.0)


    def estribos_no_gabarito(self) -> None:
        """Linha de cada estribo dentro da viga, entre as faces de baixo e de cima menos o cobrimento (pedido do Eng.
        Rodrigo, 18/11/2026): nível próprio, cinza claro e estilo de linha dos critérios de pranchas."""
        c = self.par.cobrimento * 100 / E
        for e in sorted(self.arm.estribos, key=lambda e: e.s0):
            if e.papel == "interno":             # mesmas posições do externo
                continue
            n = max(int(e.qtd), 1)
            with self.d.no_conjunto(*self.chave(e, self.interno_de(e))):
                for s in [e.s0 + (e.s1 - e.s0) * i / (n - 1) if n > 1 else (e.s0 + e.s1) / 2 for i in range(n)]:
                    x = self.X(s)
                    self.d.linha(N_ESTRIBOS_GABARITO, (x, self.yb(s) + c), (x, self.yt(s) - c))

    def faixas_sem_forma(self, desenhado: am.EstriboViga | list | None) -> None:
        """A faixa de cada trecho de estribos que não é o da forma embaixo do corte: o mesmo ferro (mesma marca, conta na
        tabela) só com a linha da faixa, sem a forma (pedido do Eng. Rodrigo, 18/11/2026)."""
        d = self.d
        desenhados = desenhado if isinstance(desenhado, list) else [desenhado]     # D-411: um por corte
        for e in self.arm.estribos:
            if any(e is x for x in desenhados):
                continue
            y_f = self._y_faixa(e)
            w, h = self.sec(e.b), self.sec(e.h)
            a, b = self.X(e.s0), self.X(e.s1)
            # não se desenha (só a faixa); a forma é a do croqui, com os ganchos, para a janela do estribo mostrar o
            # formato real (pedido do Eng. Rodrigo, 22/11/2026)
            pts = self._pontos_forma(e, a, y_f, w, h)
            with d.no_conjunto(*self.chave(e)):
                d.ferro(Ferro(pontos=pts, bitola=e.phi, aco=self.arm.aco_de(e), marca=self.arm.marca(e),
                              tipo="estribo", uso="estribo", faixa=_faixa_do_ferro(a, b, y_f, e, d.m),
                              comprimento_cm=e.comprimento, esquematico=True, ampliacao=E / S, forma_desenhada=False))

    # ------------------------------------------------------------------------------------------- rebatidas
    Y_CIMA_GRAMPOS = -PILAR_ABAIXO - RETO_TEXTO - T - 0.1   # perna de trás dos grampos dos positivos

    @property
    def y_cima_grampos(self) -> float:
        """Perna de trás dos grampos dos positivos: Y_CIMA_GRAMPOS, ou abaixo do símbolo do corte que cairia sobre eles (V302 da
        OBRA-3, 25/12/2026), como os dos negativos em `y_sup`."""
        fundos = [self.Y_CIMA_GRAMPOS]
        for c, letra in self.cortes_desenhados():
            x = self.X(c.s) + 0.3
            for g in getattr(self.arm, "grampos_ancoragem", []):
                xa, xb = self.X(g.s0), self.X(g.s1) + g.largura / E / math.sqrt(2.0)
                if g.face != am.SUPERIOR and xa - 0.1 < x and x - 0.3 - SETA < xb + 0.1:
                    fundos.append(self._y_simbolo_baixo(x, letra) - ALTURA_SIMBOLO - AFASTA_LETRA - T - RETO_TEXTO)
        return min(fundos)

    @property
    def y_inf(self) -> float:
        """Linha dos positivos mais perto da viga: Y_INF, ou mais abaixo quando os grampos de ancoragem dos positivos e
        as chamadas deles não cabem entre a elevação e ela (V204 da OBRA-5: o grampo N9 e a chamada dele
        cobriam o U de suspensão N6 de pernas de 43; pedido do Eng. Rodrigo, 29/11/2026)."""
        gs = [g for g in getattr(self.arm, "grampos_ancoragem", []) if g.face != am.SUPERIOR]
        if not gs:
            return Y_INF
        dd = max(g.largura / E / math.sqrt(2.0) for g in gs)
        fundo = self.y_cima_grampos - dd - 0.1 - T - T - 0.07 - 0.03        # o C= da chamada (`_grampos_iso`)
        fundo -= DESCE_CHAMADA * max(self._linhas_das_chamadas(gs))
        # a tracejada da costela também fica abaixo do «C=…» (V801 da OBRA-2, 25/12/2026)
        subida = max([RETO_TEXTO + T] + [max(b.gancho_e, b.gancho_d) / E for b in self.arm.barras
                                         if b.face == am.INFERIOR]
                     + [Y_TRACEJADA for b in self.arm.barras if b.face == am.PELE])
        return min(Y_INF, fundo - 0.15 - subida)

    @property
    def y_sup(self) -> float:
        """Linha dos negativos mais perto da viga: Y_SUP, ou mais acima quando a viga é tão curta que as chamadas dos grampos
        dos negativos caem uma sobre a outra ou sobre o símbolo do corte (V310 e V112 da OBRA-10, D-3132)."""
        gs = [g for g in getattr(self.arm, "grampos_ancoragem", []) if g.face == am.SUPERIOR]
        if not gs:
            return Y_SUP
        linhas = self._linhas_das_chamadas(gs)
        fundos = [Y_SUP - 1.0 - g.largura / E / math.sqrt(2.0) - 0.1 - T - T - 0.07 - DESCE_CHAMADA * k for g, k in zip(gs, linhas)]
        baixos = [f for g, f in zip(gs, fundos) for c in self.cortes_dos_vaos()
                  if self._faixa_do_grampo(g)[0] < self.X(c.s) + 0.4 and self.X(c.s) - 0.45 < self._faixa_do_grampo(g)[1]]
        minimo = max([Y_SIMBOLO + 0.45] if baixos else [0.0])
        return Y_SUP + max(0.0, max(linhas) * DESCE_CHAMADA, minimo - min(baixos, default=0.0) if baixos else 0.0)

    def _faixa_do_grampo(self, g) -> tuple[float, float]:
        """(x início, x fim) da chamada do grampo de ancoragem."""
        dd = g.largura / E / math.sqrt(2.0)
        xc, xp = self.X(g.s0 if g.sentido > 0 else g.s1), self.X(g.s1 if g.sentido > 0 else g.s0)
        w = pd.comprimento_linha([f"{g.qtd}x1" if g.qtd > 1 else "1", f"N{self.arm.marca(g)}", f"ø {texto_bitola(g.phi)}"])
        # centrada no grampo, sem passar da curva (onde fica a linha a 45° e o valor da largura)
        xm = (xc + xp) / 2 + dd / 2
        xm = min(xm, xc - 0.1 - w / 2) if g.sentido < 0 else max(xm, xc + 0.1 + w / 2)
        return xm - w / 2, xm + w / 2

    def _linhas_das_chamadas(self, gs: list) -> list[int]:
        """Linha (0, 1, …) da chamada de cada grampo: a que cairia sobre outra já posta desce uma linha."""
        postas: list = []
        for g in gs:
            a, b = self._faixa_do_grampo(g)
            k = 0
            while any(kk == k and a < bb + 0.1 and aa - 0.1 < b for kk, aa, bb in postas):
                k += 1
            postas.append((k, a, b))
        return [k for k, _a, _b in postas]

    def cortes_dos_vaos(self) -> list:
        """Os cortes automáticos do detalhe: no meio do vão com mais barras (a seção do maior momento positivo do V.5) ou, na viga
        de seção variável, um por seção diferente, no primeiro trecho de cada uma (V40, D-411)."""
        vaos = [c for c in self.cortes if c.barras and c.estribo is not None and c.secao != am.CORTE_PEDIDO]
        if not vaos or not self.ent.variavel:
            return [max(vaos, key=lambda c: len(c.barras))] if vaos else []
        por_secao: dict = {}
        for c in sorted(vaos, key=lambda c: c.s):
            por_secao.setdefault((round(c.bw, 1), round(c.h, 1)), c)
        return sorted(por_secao.values(), key=lambda c: c.s)

    def cortes_desenhados(self) -> list:
        """[(corte, letra)] do detalhe: os automáticos e, depois deles, os pedidos no «Adicionar corte» do editor (Eng. Rodrigo,
        23/11/2026), ao longo da viga. Sem corte no vão, nenhum."""
        automaticos = self.cortes_dos_vaos()
        if not automaticos:
            return []
        pedidos = sorted((c for c in self.cortes if c.secao == am.CORTE_PEDIDO and c.barras), key=lambda c: c.s)
        return [(c, chr(ord("A") + i)) for i, c in enumerate(automaticos)] + [(c, c.rotulo.split("-")[0]) for c in pedidos]

    def rebatidas(self) -> None:
        for face, y0, passo in ((am.SUPERIOR, self.H + self.y_sup, PASSO), (am.INFERIOR, self.y_inf, -PASSO)):
            # as barras de extremidade (amarradas na ponta da viga) por fora e as internas junto da viga; na mesma
            # classe, a mais longa por fora (pedido do Eng. Rodrigo, 18/11/2026: V2 com o N2 abaixo dos N1, V117)
            L = self.ent.comprimento
            barras = sorted((b for b in self.arm.barras if b.face == face),
                            key=lambda b: (not (b.s0 < PONTA_AMARRADA or b.s1 > L - PONTA_AMARRADA), -(b.s1 - b.s0)))
            linhas: list[list] = []
            for b in barras:                     # as mais longas mais longe da viga: a linha 0 é a mais longe
                for ln in linhas:
                    if all(b.s0 > o.s1 + 0.3 or b.s1 < o.s0 - 0.3 for o in ln):
                        ln.append(b)
                        break
                else:
                    linhas.append([b])
            pele = [b for b in self.arm.barras if b.face == am.PELE]
            if face == am.INFERIOR and pele:     # armadura de pele (17.3.5.2.3): sempre entre a viga e os positivos
                filas: list[list] = []           # (pedido do Eng. Rodrigo, 18/11/2026); a última linha é a mais perto
                for b in sorted(pele, key=lambda b: (b.s0 - b.s1, b.s0)):
                    # os níveis cortados num furo (D-2701) ficam noutra fila que os inteiros do mesmo trecho; as peças
                    # que só se emendam nos apoios (traspasse) seguem na mesma
                    fila = next((ln for ln in filas if not any(
                        max(b.s0, o.s0) < min(b.s1, o.s1) - 1e-6
                        and (o.s0 <= b.s0 + 1e-6 and b.s1 <= o.s1 + 1e-6 or b.s0 <= o.s0 + 1e-6 and o.s1 <= b.s1 + 1e-6)
                        for o in ln)), None)
                    if fila is None:
                        filas.append([b])
                    else:
                        fila.append(b)
                linhas += filas[::-1]
                # a tracejada da costela só na fila junto da viga: na de fora ela cortaria a chamada da fila de dentro
                self._sem_tracejada = {id(b) for ln in filas[1:] for b in ln}
            n = len(linhas)
            ys = [y0] * n
            for k in range(n - 2, -1, -1):          # de dentro para fora
                ys[k] = ys[k + 1] + passo
                if face == am.INFERIOR:
                    # a perna (para cima) de uma barra desta fila não sobe até a chamada da fila de dentro, centrada
                    # embaixo da barra (U de suspensão N6 da V204 sobre o gancho de 39 do N7; pedido do Eng. Rodrigo,
                    # 29/11/2026: «desloque a camada positiva mais para baixo»)
                    vaos_cham = [self._faixa_chamada(o) for o in linhas[k + 1] if o.face != am.PELE]
                    # nem até a própria barra da fila de dentro (V202: o U N4 de pernas de 43 sobre a ponta do N5)
                    vaos_cham += [(self.X(o.s0) - 0.2, self.X(o.s1) + 0.2, 0.15 - T) for o in linhas[k + 1]]
                    for b in linhas[k]:
                        for g, x in ((b.gancho_e, self.X(b.s0)), (b.gancho_d, self.X(b.s1))):
                            for a, c, fundo in vaos_cham:
                                if g and a - 0.3 <= x <= c + 0.3:
                                    ys[k] = min(ys[k], ys[k + 1] - fundo - T - 0.15 - g / E)
            if face == am.INFERIOR:
                self.y_inf_fora = min(ys) if ys else y0
            # as chamadas verticais das cotas das pontas soltas desta face (na ponta e na face do pilar), que as
            # chamadas das barras evitam (`_meio_da_chamada`)
            self._linhas_cota_face = sorted({self.X(v) for k, ln in enumerate(linhas) for b in ln
                                             for p in [self._cotas_das_pontas(b, ys[k], face == am.SUPERIOR)] if p
                                             for v in (p[4], p[5])})
            if face == am.SUPERIOR:
                # CAL.19: na barra curta sem lugar para o valor do trecho reto fora da chamada em duas linhas da fila de
                # fora (V125 e V134 da OBRA-2, «C=222» sobre «180»), as filas de fora sobem até o valor ficar livre
                for k in range(n - 2, -1, -1):
                    chamadas = [self._faixa_da_chamada_de_cima(o, ys[k]) for o in linhas[k]
                                if (o.gancho_e or o.gancho_d) and not self._chamada_acima(o)]
                    preciso = 0.0
                    if any(self._sem_lugar_para_o_valor(b, ys[k + 1], chamadas) for b in linhas[k + 1]):
                        preciso = CHAMADA_SUP_2 + AFASTA_COTA + T + RETO_TEXTO
                    # CAL.21: a chamada acima da barra curta fica livre da perna e da chamada das barras da fila de fora
                    for b in filter(self._chamada_acima, linhas[k + 1]):
                        c0, c1 = self._faixa_da_chamada_de_cima(b, ys[k + 1])
                        for o in linhas[k]:
                            # a perna e o valor dela, com o da 2ª dobra embaixo
                            desce = [g / E + (AFASTA_COTA + T if dobra else 0.0) for g, dobra, x in
                                     ((o.gancho_e, o.ponta_e, self.X(o.s0)), (o.gancho_d, o.ponta_d, self.X(o.s1))) if g and c0 - 0.35 < x < c1 + 0.35]
                            if not self._chamada_acima(o):
                                desce.append(CHAMADA_SUP_2 if o.gancho_e or o.gancho_d else CHAMADA_INF)
                            if self.X(o.s0) - 0.35 < c1 and c0 < self.X(o.s1) + 0.35:
                                preciso = max(preciso, CHAMADA_ACIMA_1 + T + AFASTA_COTA + max(desce, default=0.0))
                    falta = preciso - (ys[k] - ys[k + 1])
                    if falta > 0:
                        ys[:k + 1] = [y + falta for y in ys[:k + 1]]
            for k, ln in enumerate(linhas):
                y = ys[k]
                self._chamadas_de_dentro = [self._caixa_da_chamada(o, ys[k + 1]) for o in linhas[k + 1]
                                            if self._chamada_em_duas(o)] if k + 1 < n else []
                for b in ln:
                    with self.d.no_conjunto(*self.chave(b)):        # a barra rebatida e os textos dela
                        self._rebatida(b, y, face == am.SUPERIOR)
                    cima = face == am.SUPERIOR
                    # a linha da barra (com as pernas) é da própria barra; os textos dela entram em `_rebatida`
                    self.ocupado.append((self.X(b.s0) - 0.1, self.X(b.s1) + 0.1, y - 0.05, y + 0.05, id(b)))
                    self._pontas.append((b, y, cima))
        self._rebatidas_dobradas()
        self._rebatidas_grampos()
        self._rebatidas_grampos_ancoragem()
        # as cotas mais curtas primeiro, mais perto das barras; as mais longas por fora (como cotas encadeadas)
        planos = [p for p in (self._cotas_das_pontas(b, y, cima) for b, y, cima in self._pontas) if p]
        for p in sorted(planos, key=lambda p: p[3]):
            with self.d.no_conjunto(*self.chave(p[0])):            # a cota da ponta solta é da barra
                self._colocar_cota(*p)

    def _rebatidas_dobradas(self) -> None:
        """Barras dobradas (suspensão, 18.3.6; D-294) rebatidas abaixo da última fila de positivos, na escala da
        elevação: a forma inteira, o valor de cada trecho (os retos em cima, o de baixo dentro do «V», os inclinados ao
        lado) e a chamada embaixo com a viga suspensa («(suspensão V1)»)."""
        d = self.d
        self.y_dobradas = []
        y_lim = min([y for _b, y, _c in self._pontas if y < 0] + [self.y_inf + PASSO])
        for dob in self._dobradas():
            with d.no_conjunto(*self.chave(dob)):          # a dobrada rebatida e os textos dela
                altura = (dob.y_sup - dob.y_inf) / E
                y_cima = y_lim - CHAMADA_INF - 0.75                 # trechos retos de cima
                y_baixo = y_cima - altura                           # trecho reto de baixo
                pts = [(self.X(sx), y_cima + (yc - dob.y_sup) / E) for sx, yc in dob.pontos()]
                n = self.arm.marca(dob)
                d.ferro(Ferro(pontos=pts, bitola=dob.phi, aco=self.arm.aco_de(dob), marca=n, quantidade=dob.qtd, tipo="reto",
                              comprimento_cm=dob.comprimento, esquematico=True))
                if len(pts) != 6:
                    # dobrada da cortante (V.6c3c: reto de cima, inclinado, reto de baixo e o gancho opcional): o
                    # valor de cada trecho no meio dele e a chamada embaixo (antes o desenho quebrava, P.4e3d2e3)
                    self._trechos_rebatidos(dob, pts, n)
                    continue
                (xa, _), (xb, _), (xc, _), (xd, _), (xe, _), (xf, _) = pts
                for txt, xm in ((_cm(dob.reto_sup), (xa + xb) / 2), (_cm(dob.reto_sup), (xe + xf) / 2)):
                    d.texto(N_TEXTOS_ARMACAO, txt, (xm - pd.largura(txt) / 2, y_cima + RETO_TEXTO))
                txt = _cm(dob.reto_inf)
                d.texto(N_TEXTOS_ARMACAO, txt, ((xc + xd) / 2 - pd.largura(txt) / 2, y_baixo + RETO_TEXTO))
                inc = _cm(dob.inclinado)
                w = pd.largura(inc)
                # o valor de cada trecho inclinado paralelo a ele, do lado de fora do «V», centrado no meio do trecho
                for (x0, y0), (x1, y1) in (((xb, y_cima), (xc, y_baixo)), ((xd, y_baixo), (xe, y_cima))):
                    dx, dy = x1 - x0, y1 - y0
                    L = math.hypot(dx, dy)
                    rot = math.degrees(math.atan2(dy, dx))
                    nx, ny = dy / L, -dx / L   # para fora (embaixo do trecho)
                    cx, cy = (x0 + x1) / 2 + nx * (0.1 + T / 2), (y0 + y1) / 2 + ny * (0.1 + T / 2)
                    c, sn = math.cos(math.radians(rot)), math.sin(math.radians(rot))
                    d.texto(N_TEXTOS_ARMACAO, inc, (cx - c * w / 2 + sn * T / 2, cy - sn * w / 2 - c * T / 2), T, rot)
                q = [str(dob.qtd), f"N{n}", f"ø {texto_bitola(dob.phi)}", f"C={dob.comprimento}"]
                w = pd.comprimento_linha(q)
                xm = (xc + xd) / 2
                d.palavras(N_TEXTOS_ARMACAO, q, (xm - w / 2, y_baixo - CHAMADA_INF))
                sub = f"(suspensão {dob.suspensao})" if dob.suspensao else ""
                if sub:
                    d.texto(N_TEXTOS_ARMACAO, sub, (xm - pd.largura(sub) / 2, y_baixo - CHAMADA_INF - 0.3))
                w = max(w, pd.largura(sub))
                self.ocupado.append((xm - w / 2 - 0.05, xm + w / 2 + 0.05, y_baixo - CHAMADA_INF - 0.33, y_baixo - 0.08,
                                     "cham"))
                self.ocupado.append((xa - 0.1, xf + 0.1, y_baixo - 0.05, y_cima + RETO_TEXTO + T + 0.03, "dobrada"))
                self.y_dobradas.append(y_baixo - CHAMADA_INF - 0.3)
                y_lim = y_baixo - CHAMADA_INF - 0.3 - 0.4

    def _rebatidas_grampos(self) -> None:
        """Grampos de suspensão (18.3.6; D-405) rebatidos abaixo da última fila (positivos, pele ou dobradas), na
        escala da elevação e no eixo da zona, como no TQS e nos exemplos do escritório (VP2008): o U aberto em cima, o
        valor de cada perna na vertical do lado de fora, o do fundo dentro do U e a chamada embaixo
        («10 N4 ø 10 C=185»)."""
        d = self.d
        y_lim = min([y for _b, y, _c in self._pontas if y < 0] + [self.y_inf + PASSO]
                    + [y - 0.4 for y in getattr(self, "y_dobradas", [])])
        if not hasattr(self, "y_dobradas"):
            self.y_dobradas = []
        for g in sorted(getattr(self.arm, "grampos", []), key=lambda g: g.s0):
            with d.no_conjunto(*self.chave(g)):
                xm = self.X((g.s0 + g.s1) / 2)
                w2, alt = g.largura / E / 2, g.perna / E
                y_cima = y_lim - CHAMADA_INF - 0.45 - (0.3 if g.gancho else 0.0)   # pontas das pernas (e o valor da dobra)
                y_baixo = y_cima - alt                              # fundo do U
                xa, xb = xm - w2, xm + w2
                gc = g.gancho / E                                   # dobra a 90° na ponta de cada perna, para fora
                pts = ([(xa - gc, y_cima)] if gc else []) + [(xa, y_cima), (xa, y_baixo), (xb, y_baixo), (xb, y_cima)] \
                    + ([(xb + gc, y_cima)] if gc else [])
                n = self.arm.marca(g)
                d.ferro(Ferro(pontos=pts, bitola=g.phi, aco=self.arm.aco_de(g), marca=n, quantidade=g.qtd, tipo="reto",
                              comprimento_cm=g.comprimento, esquematico=True))
                perna = _cm(g.perna)
                wp = pd.largura(perna)
                ym = (y_cima + y_baixo) / 2
                for xt in (xa - 0.08, xb + 0.08 + T):           # rotação de 90°: a base do texto fica do lado de xt
                    d.texto(N_TEXTOS_ARMACAO, perna, (xt, ym - wp / 2), T, 90.0)
                fundo = _cm(g.largura)
                d.texto(N_TEXTOS_ARMACAO, fundo, (xm - pd.largura(fundo) / 2, y_baixo + RETO_TEXTO))
                if gc:                                              # valor da dobra acima dela
                    gt = _cm(g.gancho)
                    for xg in (xa - gc / 2, xb + gc / 2):
                        d.texto(N_TEXTOS_ARMACAO, gt, (xg - pd.largura(gt) / 2, y_cima + RETO_TEXTO))
                q = [str(g.qtd), f"N{n}", f"ø {texto_bitola(g.phi)}", f"C={g.comprimento}"]
                w = pd.comprimento_linha(q)
                d.palavras(N_TEXTOS_ARMACAO, q, (xm - w / 2, y_baixo - CHAMADA_INF))
                self.ocupado.append((xm - w / 2 - 0.05, xm + w / 2 + 0.05, y_baixo - CHAMADA_INF - 0.03, y_baixo - 0.08,
                                     "cham"))
                self.ocupado.append((xa - gc - 0.1 - T, xb + gc + 0.1 + T, y_baixo - 0.05, y_cima + RETO_TEXTO + T,
                                     "grampo"))
                self.y_dobradas.append(y_baixo - CHAMADA_INF)
                y_lim = y_baixo - CHAMADA_INF - 0.4

    def _rebatidas_grampos_ancoragem(self) -> None:
        """Grampos horizontais de ancoragem (D-409) entre a elevação e a 1ª fila de positivos, junto do apoio, em perspectiva
        isométrica como no exemplo do escritório (V218/V219, «1 N9 ø 6.3 C=100», 18/11/2026): a perna de perto embaixo,
        a largura a 45° saindo da curva (na ponta da viga) para trás, a perna de trás em cima; o valor da perna em cima,
        o da largura ao longo da linha a 45° e a chamada embaixo."""
        todos = getattr(self.arm, "grampos_ancoragem", [])
        gs = [g for g in todos if g.face != am.SUPERIOR]
        sup = [g for g in todos if g.face == am.SUPERIOR]
        if sup:
            # D-414: os do negativo abaixo da 1ª fila de negativos (e da chamada dela), junto da ponta, com a chamada
            # embaixo, como no exemplo V213 do escritório
            self._grampos_iso(sup, self.H + self.y_sup - 1.0)
        if gs:
            # entre a elevação e a 1ª fila de positivos, abaixo do nome do pilar (pedido do Eng. Rodrigo, 18/11/2026)
            self._grampos_iso(gs, self.y_cima_grampos)

    def _grampos_iso(self, gs: list, y_cima: float) -> float:
        """Grampos em perspectiva isométrica com a perna de trás em `y_cima`; devolve a maior largura a 45°."""
        d = self.d
        dd_max = 0.0
        for g, linha in zip(gs, self._linhas_das_chamadas(gs)):
            with d.no_conjunto(*self.chave(g)):
                dd = g.largura / E / math.sqrt(2.0)                     # a largura a 45°, na escala da elevação
                dd_max = max(dd_max, dd)
                y_baixo = y_cima - dd
                xc = self.X(g.s0 if g.sentido > 0 else g.s1)            # a curva, na ponta da viga
                xp = self.X(g.s1 if g.sentido > 0 else g.s0)            # as pontas das pernas, no vão
                # a perna de trás desloca para o lado da ponta (positivos, V219) ou para o vão (negativo, V213; pedido do
                # Eng. Rodrigo, 18/11/2026: «a inclinação fica para o outro lado»)
                sx = 1                                                  # sempre para a direita e para cima (isométrica
                #                                                         única; pedido do Eng. Rodrigo, 18/11/2026)
                pts = [(xp, y_baixo), (xc, y_baixo), (xc + sx * dd, y_cima), (xp + sx * dd, y_cima)]
                n = self.arm.marca(g)
                d.ferro(Ferro(pontos=pts, bitola=g.phi, aco=self.arm.aco_de(g), marca=n, quantidade=g.qtd, tipo="reto",
                              comprimento_cm=g.comprimento, esquematico=True))
                perna = _cm(g.perna)
                wp = pd.largura(perna)
                xq = (xc + xp) / 2 + sx * dd - wp / 2
                d.texto(N_TEXTOS_ARMACAO, perna, (xq, y_cima + RETO_TEXTO))
                self._textos_na_face.append((xq, xq + wp, y_cima + RETO_TEXTO, y_cima + RETO_TEXTO + T))
                lg = _cm(g.largura)
                ang = math.radians(45.0 if sx > 0 else -45.0)
                ux, uy = math.cos(ang), math.sin(ang)
                vx, vy = -uy, ux                                        # o «para cima» do texto girado
                mx, my = xc + sx * dd / 2, (y_baixo + y_cima) / 2
                lw = pd.largura(lg)
                # o valor do lado de fora do grampo, sem tocar as pernas (pedido do Eng. Rodrigo, 18/11/2026): acima e à
                # esquerda da linha a 45° com a curva à esquerda, abaixo e à direita com a curva à direita
                k = 0.06 if g.sentido > 0 else -(0.06 + T)
                x_lg, y_lg = mx - ux * lw / 2 + vx * k, my - uy * lw / 2 + vy * k
                d.texto(N_TEXTOS_ARMACAO, lg, (x_lg, y_lg), T, math.degrees(ang))
                # a linha da face não cruza o valor a 45° (V801 da OBRA-2 e V902 da OBRA-3, 25/12/2026)
                self._textos_na_face.append((x_lg - T * uy, x_lg + lw * ux, y_lg, y_lg + lw * uy + T * ux))
                # «3x1 N8»: 3 grampos (exemplo V213 do escritório; resposta do Eng. Rodrigo, 18/11/2026)
                q = [f"{g.qtd}x1" if g.qtd > 1 else "1", f"N{n}", f"ø {texto_bitola(g.phi)}"]
                # a chamada logo abaixo da perna de perto, quebrada depois da bitola, com o C= embaixo, centrada no grampo
                # (pedidos do Eng. Rodrigo, 18 e 29/11/2026; V219 do escritório)
                xa, xb = self._faixa_do_grampo(g)
                xm, w = (xa + xb) / 2, xb - xa
                yq = y_baixo - 0.1 - T - linha * DESCE_CHAMADA
                d.palavras(N_TEXTOS_ARMACAO, q, (xm - w / 2, yq))
                tc = f"C={g.comprimento}"
                yc = yq - T - 0.07
                d.texto(N_TEXTOS_ARMACAO, tc, (xm - pd.largura(tc) / 2, yc))
                self.ocupado.append((xm - w / 2 - 0.05, xm + w / 2 + 0.05, yc - 0.03, yq + T + 0.02, "cham"))
                self.ocupado.append((min(xc, xp, xc + sx * dd) - 0.1 - T, max(xc, xp, xc + sx * dd) + 0.1 + T,
                                     y_baixo - 0.1 - T, y_cima + RETO_TEXTO + T, "grampo"))
        return dd_max

    def _cotas_das_pontas(self, b: am.BarraViga, y: float, cima: bool) -> None:
        """Cota da ponta solta (pedido do Eng. Rodrigo, 18/11/2026, negativos e positivos): só nas barras internas, que
        não chegam aos apoios extremos (a que vai até a ponta do balanço é cotada pela ponta de dentro), sempre até a face de PILAR mais próxima, sem atravessar outro
        apoio (a viga V2 no meio do vão), e uma cota só por barra: a da ponta mais perto da face. A cota fica onde não
        toca outra barra, texto ou cota: acima do valor do trecho reto ou abaixo da chamada, afastando-se até achar
        lugar."""
        L = self.ent.comprimento
        pilares = [ap for ap in self.ent.apoios if ap.tipo == "pilar"]
        apoios = sorted(self.ent.apoios, key=lambda ap: ap.s0)
        # a barra que chega a um apoio extremo (o pilar na extremidade da viga, onde ela se ancora) já está posicionada:
        # sem cota (V2, 18/11/2026). O pilar antes do balanço não é extremo: a barra do balanço é cotada
        # a barra amarrada na extremidade da viga dentro do apoio extremo (com a perna) já está posicionada; a que só
        # entra no pilar extremo sem chegar à ponta é cotada até a face de dentro dele (V255: N5 e N6, «41»)
        extremos = [ap for ap in apoios[:1] + apoios[-1:] if ap.s0 <= PONTA_AMARRADA or ap.s1 >= L - PONTA_AMARRADA]
        if any(ap.s0 - 1e-6 <= p <= ap.s1 + 1e-6 and (p < PONTA_AMARRADA or p > L - PONTA_AMARRADA)
               for ap in extremos for p in (b.s0, b.s1)):
            return
        if b.face == am.INFERIOR and am.dobrada_no_degrau_do_fundo(b, self.ent):
            return None                                   # D-2705: a perna na face oposta do apoio já posiciona a barra
        opcoes = []
        for s in (b.s0, b.s1):
            if s < PONTA_AMARRADA or s > L - PONTA_AMARRADA:
                continue                                  # amarrada na extremidade da viga
            if cima and any(abs(s - sd) < PONTA_AMARRADA for sd, _a, _b in self.ent.degraus):
                continue                                  # D-798: começa no degrau, ancorada pela perna (sem cota)
            for ap in pilares:
                for f in (ap.s0, ap.s1):
                    if not -1e-6 <= f <= L + 1e-6:
                        continue
                    lo, hi = sorted((s, f))
                    # não atravessa outro apoio (a ponta pode estar dentro do próprio pilar da face)
                    if any(o is not ap and o.s0 < hi - 1e-6 and o.s1 > lo + 1e-6 for o in self.ent.apoios):
                        continue
                    opcoes.append((abs(f - s), s, f))
        if not opcoes:
            return None
        _dist, s, face = min(opcoes, key=lambda o: (round(o[0], 6), o[1]))   # empate: a ponta da esquerda
        valor = round(abs(face - s) * 100.0)
        return (b, y, cima, valor, s, face) if valor >= 1 else None

    def _colocar_cota(self, b: am.BarraViga, y: float, cima: bool, valor: int, s: float, face: float) -> None:
        if True:
            xa, xb = sorted((self.X(s), self.X(face)))
            # 1º: logo acima da barra, com o valor entre a barra e a linha (exemplo do escritório); depois mais longe
            cand = [y + COTA_SOBRE_BARRA, y + 0.75, y + 1.05, y + 1.4, y + 1.75, y + 2.1, y + 2.45]
            if cima:
                cand += [y - CHAMADA_SUP_2 - 0.2, y - CHAMADA_SUP_2 - 0.55]
                cand = [c for c in cand if c > self.H + 2.7]
            else:
                cand += [y - CHAMADA_INF - 0.2, y - CHAMADA_INF - 0.55, y - CHAMADA_INF - 0.9]
                cand.append(y - COTA_ENTRE_BARRAS)          # ao lado da chamada, antes da barra da fila de fora
                cand = [c for c in cand if c < -1.3]
            def caixas(yc):
                # a geometria real da cota (`_cota` → `pd._Det.cota` → `estilos_cota.em_tracos`): o valor com a
                # largura da Romans (caixa de 4 termos, a de texto), a linha de cota e as duas chamadas verticais
                # (07/12/2026; antes uma caixa larga de xa − 0,25 a xb + 0,25 no lugar do valor e da linha, e as
                # chamadas sem as pontas, que passam 0,18 da linha e cruzavam a chamada da barra vizinha)
                c = ec.em_tracos((xa, y), (xb, y), (0.0, 1.0 if yc > y else -1.0), str(valor), 0.1,
                                 afastamento=abs(yc - y), origem=CHAMADA_PONTA)
                ix, iy = c.insercao
                cx = [(ix - 0.05, ix + c.largura + 0.05, iy - 0.03, iy + c.altura + 0.03)]
                for (p, q) in c.linhas[:3]:                    # a linha de cota e as duas chamadas
                    x0_, x1_ = sorted((p[0], q[0]))
                    y0_, y1_ = sorted((p[1], q[1]))
                    if abs(x1_ - x0_) < 1e-9:
                        cx.append((x0_ - 0.03, x0_ + 0.03, y0_, y1_, ("ext", round(x0_, 3))))
                    else:
                        cx.append((x0_, x1_, y0_ - 0.07, y1_ + 0.07, "linha_cota"))   # 1 mm do texto
                return cx

            def choques(yc):
                # pesos (regra do Eng. Rodrigo de 22/11/2026, texto nunca sobre linha, conferida pelo teste de
                # colisão de textos, 07/12/2026): o valor da cota sobre qualquer coisa ou a chamada vertical cruzando
                # um texto (chamada, valor do trecho reto, valor de outra cota) pesa 10; a chamada vertical cruzando
                # só uma linha (a barra, a perna dela) pesa 1. Antes todo choque valia 1 e, empatado, ganhava a
                # posição mais perto da barra, com o valor sobre a chamada da barra vizinha (V1 do térreo, «190»)
                n = 0
                for k, c in enumerate(caixas(yc)):
                    for o in self.ocupado:
                        if len(o) > 4 and o[4] == id(b):
                            continue                       # a própria barra
                        if len(c) > 4 and len(o) > 4 and c[4] == o[4]:
                            continue                       # chamadas na mesma face do pilar se sobrepõem
                        if c[0] < o[1] and o[0] < c[1] and c[2] < o[3] and o[2] < c[3]:
                            texto = len(o) == 4 or o[4] in ("cham", "reto", "costela", "dobrada")
                            # a linha da cota em cima da linha de outra barra some nela (V5 dos extremos, D-2704)
                            sobre_barra = k == 1 and len(o) > 4 and isinstance(o[4], int)
                            n += 10 if k == 0 or texto or sobre_barra else 1
                return n

            # a primeira posição sem choque; sem nenhuma livre, a de menos choques (a ordem desempata)
            yc = min(cand, key=lambda c: (choques(c), cand.index(c))) if cand else y + COTA_SOBRE_BARRA
            self._cota(xa, xb, yc, str(valor), y)
            self.ocupado += caixas(yc)
            self.cotas_pontas.append((s, face, valor, yc))

    def _cota(self, xa: float, xb: float, y: float, txt: str, y_barra: float) -> None:
        """Cota da ponta solta (exemplo V256 do escritório, 18/11/2026) no estilo de cota dos detalhes (`estilos_cota.
        DETALHE`, o da seção do pilar, Eng. Rodrigo 06/12/2026; antes o valor ficava entre a barra e a linha): linha
        TRACEJADA como antes (ESTILO_TQS_0002, em INDICACAO; Eng. Rodrigo 06/12/2026 23h48 Cuiabá: «na ponta solta da
        viga, mantenha tracejado como estava antes») passando 0,18 além das chamadas; chamadas verticais de 0,1 da
        barra (`CHAMADA_PONTA`) a 0,18 além da linha; tiques de 0,15 a 45°; o valor (0,2) do lado de fora da linha, a
        0,1 dela (`AFASTA_COTA`), no meio ou, sem lugar entre as chamadas, depois da ponta direita."""
        lado = 1.0 if y > y_barra else -1.0
        # como `pd._Det.cota`, mas a chamada vertical que passaria por uma chamada de barra, pelo valor do trecho reto
        # ou pelo valor de outra cota é interrompida nele, como as faces (`_sem_textos`; regra do Eng. Rodrigo de
        # 22/11/2026, texto nunca sobre linha; achado pelo teste de colisão de textos em 07/12/2026: V3 do 1º
        # pavimento, a chamada da ponta do N5 no vão entre «ø 10» e «C=278» do N7, sem lugar livre para a cota)
        c = ec.em_tracos((xa, y_barra), (xb, y_barra), (0.0, lado), txt, 0.1, afastamento=abs(y - y_barra),
                         origem=CHAMADA_PONTA)
        # a cota auxiliar do editor (`cota_auxiliar`) chama isto sem a viga desenhada: as chamadas saem inteiras
        sem_textos = getattr(self, "_sem_textos", None)
        for i, (p, q) in enumerate(c.linhas):
            if sem_textos is not None and i in (1, 2) and abs(p[0] - q[0]) < 1e-9:
                for a, b in sem_textos(p[0], min(p[1], q[1]), max(p[1], q[1])):
                    self.d.linha(N_COTAS, (p[0], a), (p[0], b))
            else:
                self.d.linha(N_COTA_PONTA if i == 0 else N_COTAS, p, q)
        self.d.texto(N_COTAS, txt, c.insercao, c.altura, c.angulo)

    def _meio_da_chamada(self, b: am.BarraViga, y: float, cima: bool, x0: float, x1: float, w: float) -> float:
        """x do meio da chamada embaixo da barra: no meio dela, a menos que uma chamada vertical da cota da ponta solta
        da própria barra (na ponta e na face do pilar) a atravesse (regra do Eng. Rodrigo de 22/11/2026, texto nunca
        sobre linha; achado pelo teste de colisão de textos em 07/12/2026: V3 do 1º pavimento, a chamada «2 N4 ø 10
        C=274» cortada pela linha da face do P10). Então a chamada vai para o meio do pedaço da barra de um lado dessa
        linha onde ela cabe (o maior) ou, sem pedaço que caiba, anda para o lado até sair dela (no máximo 1 cm)."""
        meio = (x0 + x1) / 2
        plano = self._cotas_das_pontas(b, y, cima)
        proprias = {self.X(plano[4]), self.X(plano[5])} if plano else set()
        outras = set(getattr(self, "_linhas_cota_face", [])) - proprias
        if not proprias and not outras:
            return meio
        folga = 0.1

        def custo(m):
            def corta(xl):
                return m - w / 2 - folga < xl < m + w / 2 + folga
            return 10 * sum(map(corta, proprias)) + sum(map(corta, outras))
        # o meio, o meio de cada pedaço da barra entre as linhas e o meio andando para os lados até 1,5 cm; o de
        # menos linhas cortadas (as da própria cota pesam mais) e, empatado, o mais perto do meio da barra
        cortes = sorted({x0, x1} | {xl for xl in proprias | outras if x0 < xl < x1})
        cands = [meio] + [min(max(meio, a + w / 2 + folga), c - w / 2 - folga) for a, c in zip(cortes, cortes[1:])
                          if c - a >= w + 2 * folga]
        cands += [meio + sx * i * 0.05 for i in range(1, 31) for sx in (1, -1)]
        return min(cands, key=lambda m: (custo(m), round(abs(m - meio), 6)))

    def _chamada_em_duas(self, b: am.BarraViga) -> bool:
        """Positivo mais curto que a chamada numa linha: a chamada embaixo dele em duas linhas («2 N6 ø 12.5» e «C=95»)."""
        if b.face != am.INFERIOR:
            return False
        q = [str(b.qtd), f"N{self.arm.marca(b)}", f"ø {texto_bitola(b.phi)}", f"C={b.comprimento}"]
        return pd.comprimento_linha(q) > self.X(b.s1) - self.X(b.s0)

    def _faixa_chamada(self, b: am.BarraViga) -> tuple[float, float, float]:
        """x (papel) do começo e do fim da chamada da barra rebatida, centrada embaixo dela, e a profundidade dela."""
        q = [str(b.qtd), f"N{self.arm.marca(b)}", f"ø {texto_bitola(b.phi)}"]
        c = f"C={b.comprimento}"
        meio = (self.X(b.s0) + self.X(b.s1)) / 2
        if self._chamada_em_duas(b):
            w, fundo = max(pd.comprimento_linha(q), pd.largura(c)), CHAMADA_SUP_2
        else:
            w, fundo = pd.comprimento_linha(q + [c]), CHAMADA_INF
        return meio - w / 2, meio + w / 2, fundo

    def _caixa_da_chamada(self, b: am.BarraViga, y: float) -> tuple:
        """Caixa da chamada em duas linhas do positivo curto da fila de dentro, desenhado depois do da fila de fora: o valor do
        trecho reto da fila de fora desvia dela (V305 da OBRA-3, «C=98» sobre «216», 24/12/2026)."""
        x0, x1, fundo = self._faixa_chamada(b)
        w = x1 - x0
        meio = self._meio_da_chamada(b, y, False, self.X(b.s0), self.X(b.s1), w)
        return meio - w / 2 - 0.05, meio + w / 2 + 0.05, y - fundo - 0.03, y - 0.08, "cham"

    def _chamada_acima(self, b: am.BarraViga) -> bool:
        """CAL.21 (V117, V129 e V137 da OBRA-2, vigas de menos de 1 m): a barra de cima com gancho nas duas pontas e mais curta
        que a chamada. Embaixo dela a chamada cai sobre as pernas e a medida dos ganchos: vai para cima do valor do trecho
        reto, em duas linhas, como nas pranchas de referência das mesmas vigas."""
        if b.face != am.SUPERIOR or not b.gancho_e or not b.gancho_d:
            return False
        q = [str(b.qtd), f"N{self.arm.marca(b)}", f"ø {texto_bitola(b.phi)}"]
        return max(pd.comprimento_linha(q), pd.largura(f"C={b.comprimento}")) + 0.2 > self.X(b.s1) - self.X(b.s0)

    def _faixa_da_chamada_de_cima(self, b: am.BarraViga, y: float) -> tuple[float, float]:
        """x (papel) do começo e do fim da chamada em duas linhas da barra de cima com gancho."""
        q = [str(b.qtd), f"N{self.arm.marca(b)}", f"ø {texto_bitola(b.phi)}"]
        w = max(pd.comprimento_linha(q), pd.largura(f"C={b.comprimento}"))
        x0, x1 = self.X(b.s0), self.X(b.s1)
        meio = (x0 + x1) / 2 if self._chamada_acima(b) else self._meio_da_chamada(b, y, True, x0, x1, w)
        if bool(b.gancho_e) != bool(b.gancho_d):
            # D-2745: na barra curta com um gancho só, a chamada mais larga que a barra não cai sobre a perna: encosta
            # do lado de dentro dela e passa da ponta reta (V8 do edifício-modelo)
            meia = w / 2 + 0.1
            meio = max(meio, x0 + meia) if b.gancho_e else min(meio, x1 - meia)
        return meio - w / 2, meio + w / 2

    def _meio_do_valor(self, b: am.BarraViga, y: float, cima: bool) -> float:
        """x do meio do valor do trecho reto: o da barra ou, com a cota da ponta solta, o do pedaço fora dela."""
        plano = self._cotas_das_pontas(b, y, cima)
        if plano:                                # o valor do trecho reto sai de baixo da cota da ponta (V1 N5, 18/11)
            lo, hi = sorted((plano[4], plano[5]))
            resto = max(((self.X(b.s0), self.X(max(b.s0, min(lo, b.s1)))),
                         (self.X(min(b.s1, max(hi, b.s0))), self.X(b.s1))), key=lambda r: r[1] - r[0])
            if resto[1] - resto[0] >= pd.largura(_cm(b.reto)) + 0.2:
                return (resto[0] + resto[1]) / 2
        return (self.X(b.s0) + self.X(b.s1)) / 2

    def _lugares_do_valor(self, b: am.BarraViga, xm: float) -> list[float]:
        """Outros meios do valor do trecho reto ao longo da barra, do mais perto de `xm` ao mais longe."""
        lw = pd.largura(_cm(b.reto))
        return [xc for i in range(1, 80) for xc in (xm + i * 0.1, xm - i * 0.1)
                if self.X(b.s0) + lw / 2 + 0.05 <= xc <= self.X(b.s1) - lw / 2 - 0.05]

    def _sem_lugar_para_o_valor(self, b: am.BarraViga, y: float, chamadas: list) -> bool:
        """CAL.19: o valor do trecho reto da barra de cima não tem lugar fora das `chamadas` (x0, x1) da fila de fora."""
        if not b.gancho_e and not b.gancho_d:    # sem o valor do trecho reto
            return False
        meia = pd.largura(_cm(b.reto)) / 2 + 0.1            # as folgas de 0,05 de `ocupado` e do valor
        xm = self._meio_do_valor(b, y, True)
        return all(any(xc - meia < c1 and c0 < xc + meia for c0, c1 in chamadas)
                   for xc in [xm, *self._lugares_do_valor(b, xm)])

    def _rebatida(self, b: am.BarraViga, y: float, cima: bool) -> None:
        d, n = self.d, self.arm.marca(b)
        x0, x1 = self.X(b.s0), self.X(b.s1)
        perna = -1.0 if cima else 1.0
        pts = _com_pontas(b, [(x0, y + perna * b.gancho_e / E)] if b.gancho_e else [], [(x0, y), (x1, y)],
                          [(x1, y + perna * b.gancho_d / E)] if b.gancho_d else [])
        d.ferro(Ferro(pontos=pts, bitola=b.phi, aco=self.arm.aco_de(b), marca=n, quantidade=b.qtd, tipo="reto",
                      comprimento_cm=b.comprimento, esquematico=True))
        # barra reta sem pernas: sem o valor do trecho reto (é o próprio C) e a chamada numa linha só (V255, 18/11/2026)
        reta = not b.gancho_e and not b.gancho_d
        if b.face == am.PELE:                    # «(costela)» sobre a barra e a costela tracejada acima (V256)
            t = "(costela)"
            xm, meia = (x0 + x1) / 2, pd.largura(t) / 2
            d.texto(N_TEXTOS_ARMACAO, t, (xm - meia, y + 0.05))
            # a linha da face do apoio não cruza este texto (V117 da OBRA-2, 25/12/2026): vem de cima até 0,8 mm do
            # parêntese (`_sem_textos`) e volta a partir da barra
            self._textos_na_face.append((xm - meia - 0.05, xm + meia + 0.05, y + 0.08, y + 0.05 + T + 0.03))
            if id(b) in getattr(self, "_sem_tracejada", ()):
                self.ocupado.append((x0, x1, y + 0.05, y + 0.05 + T, "costela"))
            else:
                d.linha(N_COSTELA, (x0, y + Y_TRACEJADA), (x1, y + Y_TRACEJADA))
                self.ocupado.append((x0, x1, y + 0.05, y + 0.7, "costela"))
        elif not reta:
            reto = _cm(b.reto)
            xm = self._meio_do_valor(b, y, cima)
            # o valor não cai sobre a chamada da barra da fila de fora (2 linhas, «C=» a 0,65 da barra dela): anda ao
            # longo da barra até achar lugar (VR3/N6-N7, 18/11/2026)
            lw = pd.largura(reto)

            def bate(xc):
                return any(o[4] == "cham" and xc - lw / 2 - 0.05 < o[1] and o[0] < xc + lw / 2 + 0.05
                           and y + RETO_TEXTO - 0.02 < o[3] and o[2] < y + RETO_TEXTO + T + 0.02
                           for o in self.ocupado + getattr(self, "_chamadas_de_dentro", []) if len(o) > 4)
            if bate(xm):
                xm = next((xc for xc in self._lugares_do_valor(b, xm) if not bate(xc)), xm)
            d.texto(N_TEXTOS_ARMACAO, reto, (xm - pd.largura(reto) / 2, y + RETO_TEXTO))
            self.ocupado.append((xm - pd.largura(reto) / 2 - 0.05, xm + pd.largura(reto) / 2
                                 + 0.05, y + 0.05, y + RETO_TEXTO + T + 0.03, "reto"))
        for g, x, dx in ((b.gancho_e, x0, -PERNA_ESQ), (b.gancho_d, x1, PERNA_DIR)):
            if g:
                txt = _cm(g)
                meio = y + perna * g / E / 2
                d.texto(N_TEXTOS_ARMACAO, txt, (x + dx, meio - pd.largura(txt) / 2), T, 90.0)
        for g, p, x in ((b.gancho_e, b.ponta_e, x0), (b.gancho_d, b.ponta_d, x1)):    # T.5N2d: a 2ª dobra e o valor
            if g and p:
                txt = _cm(abs(p))
                yp = y + perna * g / E
                xm = x + p / E / 2 - pd.largura(txt) / 2
                d.texto(N_TEXTOS_ARMACAO, txt, (xm, yp + AFASTA_COTA if perna > 0 else yp - AFASTA_COTA - T))
        # pele: «2x4 N6 ø 8» (faces × barras por face), como na 028
        q = [f"2x{b.qtd // 2}" if b.face == am.PELE else str(b.qtd), f"N{n}", f"ø {texto_bitola(b.phi)}"]
        c = f"C={b.comprimento}"
        duas = (cima and not reta) or self._chamada_em_duas(b)
        if cima and duas:
            x_cham = self._faixa_da_chamada_de_cima(b, y)
            meio = (x_cham[0] + x_cham[1]) / 2
        else:
            meio = self._meio_da_chamada(b, y, cima, x0, x1, max(pd.comprimento_linha(q), pd.largura(c)) if duas
                                         else pd.comprimento_linha(q + [c]))
        if duas:
            # embaixo da barra curta, também em duas linhas (U de suspensão N6 da V204; pedido do Eng. Rodrigo,
            # 29/11/2026: «quebre em duas linhas»)
            w = pd.comprimento_linha(q)
            acima = cima and self._chamada_acima(b)
            y1, y2 = (y + CHAMADA_ACIMA_1, y + CHAMADA_ACIMA_2) if acima else (y - CHAMADA_SUP_1, y - CHAMADA_SUP_2)
            d.palavras(N_TEXTOS_ARMACAO, q, (meio - w / 2, y1))
            d.texto(N_TEXTOS_ARMACAO, c, (meio - pd.largura(c) / 2, y2))
            w = max(w, pd.largura(c))
            self.ocupado.append((meio - w / 2 - 0.05, meio + w / 2 + 0.05, y2 - 0.03, y1 + T + 0.03 if acima else y - 0.08,
                                 "cham"))
        else:
            w = pd.comprimento_linha(q + [c])
            d.palavras(N_TEXTOS_ARMACAO, q + [c], (meio - w / 2, y - CHAMADA_INF))
            self.ocupado.append((meio - w / 2 - 0.05, meio + w / 2 + 0.05, y - CHAMADA_INF - 0.03, y - 0.08, "cham"))
        for g, x in ((b.gancho_e, x0), (b.gancho_d, x1)):   # as pernas e o valor delas
            if g:
                ya, yb = sorted((y, y + perna * g / E))
                self.ocupado.append((x - 0.35, x + 0.35, ya, yb, "perna"))

    # ----------------------------------------------------------------------------------------- corte
    def simbolos_corte(self, corte: am.CorteSecao, letra: str) -> None:
        x = self.X(corte.s) + 0.3
        self.x_simbolos = getattr(self, "x_simbolos", []) + [x]
        y_baixo = self._y_simbolo_baixo(x, letra)
        for y, cima in ((self.H + self.y_simbolo, True), (y_baixo, False)):
            self._simbolo(x, y, letra, cima)
        if y_baixo < -Y_SIMBOLO_BAIXO:             # a seta que desceu entra na altura das linhas das faces, que param nela
            self._textos_na_face.append((x - 0.3 - SETA, x, y_baixo - ALTURA_SIMBOLO, y_baixo))

    def _y_simbolo_baixo(self, x: float, letra: str) -> float:
        """Base do símbolo de baixo com o rabo em `x`: Y_SIMBOLO_BAIXO, ou mais abaixo quando a letra cairia sobre o nome do
        pilar («A» sobre «P29» na V801 da OBRA-2, 25/12/2026) ou sobre o pilar (V310 da OBRA-3)."""
        w, tg = pd.largura(letra, T_LETRA_CORTE), math.tan(getattr(self.ent, "inclinacao", 0.0))
        xa, xl, y = x - X_LETRA - T_LETRA_CORTE - AFASTA_LETRA, x - X_LETRA, -Y_SIMBOLO_BAIXO
        for ap in self.ent.apoios:
            if ap.tipo != "pilar":
                continue
            a, b = self.X(ap.s0), self.X(ap.s1)
            xn = b + 0.1
            topos = []                              # na rampa a letra sobe com a abscissa dela, e o obstáculo com a dele
            if xa < xn + pd.largura(self.ent.rotulo(ap.nome), T_APOIO) and xn < x + AFASTA_LETRA:
                topos.append(-PILAR_ABAIXO - max(0.0, (xl - xn) * tg))
            if xa < b and a < x + AFASTA_LETRA:
                topos.append(-PILAR_ABAIXO - QUEBRA - max(0.0, (xl - a) * tg, (xl - b) * tg))
            y = min([y] + [t - AFASTA_LETRA - w + Y_LETRA_BAIXO for t in topos])
        return y

    def secoes_dos_trechos(self) -> None:
        """Viga de seção variável (exemplo V40 do escritório, 18/11/2026): a seção «b/h» sobre cada trecho (cada vão,
        e cada parte do vão onde a seção muda no meio dele), centrada, entre a linha dos estribos e os negativos."""
        for v in self.ent.vaos:
            for a, b, bs, hs in self.ent.subtrechos(v):
                t = f"{_cm(bs * 100)}/{_cm(hs * 100)}"
                w = pd.largura(t, T_SECAO)
                xi = 0.5 * (self.X(a) + self.X(b)) - w / 2
                # o símbolo do corte acima da viga (seta de x − 0,65 a x, na mesma altura) não fica sob o texto: o texto
                # passa para a direita dele
                for xs in getattr(self, "x_simbolos", []):
                    if xi < xs + 0.1 and xs - 0.75 < xi + w:
                        xi = xs + 0.2
                # nem sobre a cota da ponta solta da fila de cima (V209, D-798: o N1 do balanço acaba no trecho alto):
                # o texto passa para a direita da cota
                y0 = self.H + Y_SECAO_TRECHO
                for o in sorted(self.ocupado, key=lambda o: o[0]):
                    if o[2] < y0 + T_SECAO and o[3] > y0 and xi < o[1] and o[0] < xi + w:
                        xi = o[1] + 0.1
                self.d.texto(N_TEXTOS, t, (xi, y0), T_SECAO)
                # na rampa o texto sobe com o começo dele e a linha da face com a própria abscissa: até w·|tan α| de diferença
                desvio = w * abs(math.tan(getattr(self.ent, "inclinacao", 0.0)))
                self._textos_na_face.append((xi, xi + w, y0 - desvio, y0 + T_SECAO + desvio))

    def _simbolo(self, x: float, y: float, letra: str, cima: bool) -> None:
        """Seta do corte (028): rabo vertical de 0,3, braço de 0,3 e a ponta aberta de 0,35 × 0,24; a letra ao lado."""
        d, s = self.d, (1.0 if cima else -1.0)
        topo = y + s * 0.3
        d.poli(N_TEXTOS, [(x, y), (x, topo), (x - 0.3, topo), (x - 0.3, topo - 0.12), (x - 0.3 - SETA, topo),
                          (x - 0.3, topo + 0.12), (x - 0.3, topo)])
        yl = y - 0.054 if cima else y - Y_LETRA_BAIXO
        d.texto(N_TEXTOS, letra, (x - X_LETRA, yl), T_LETRA_CORTE, 90.0)
        self._textos_na_face.append((x - X_LETRA - T_LETRA_CORTE, x - X_LETRA, yl, yl + pd.largura(letra, T_LETRA_CORTE)))

    def corte(self, corte: am.CorteSecao, letra: str, x0: float, y_topo: float,
              x_chamadas: float | None = None) -> tuple[float, float, float]:
        """Seção na escala do corte com o canto de cima à esquerda em (x0, y_topo); devolve (x direita, y baixo,
        x do estribo). `x_chamadas`: onde começam os textos das chamadas (None = ROT_CORTE_DX depois da face; a seção T
        da calculadora os põe depois da mesa)."""
        d = self.d
        bw, h = self.sec(corte.bw), self.sec(corte.h)
        yb = y_topo - h
        abas = self.abas_do_corte(corte)
        a_esq = self.sec(ABA_CORTE) if abas["esq"] else 0.0
        x0 += a_esq                            # a aba da esquerda fica dentro do espaço do corte
        d.texto(N_TEXTOS, f"Corte {letra}", (x0 - 0.91, y_topo + 0.5), T_CORTE)     # como na 028: pela alma
        contorno, abertas = self.contorno_do_corte(x0, y_topo, bw, h, abas)
        for trecho in _trechos_abertos(contorno, abertas):
            d.poli(N_TEXTOS, trecho, fechada=not abertas)
        # a seção do corte com a hachura do concreto (cinza claro, como na 028 e no exemplo V256), as abas das lajes
        # junto (VT.1b)
        d._add(N_HACHURA_SECAO, anotacao=DesenhoPlanta(
            tipo="Hachura", pontos=[d.pt(q) for q in contorno], padrao_hachura="Sólida"))
        c = self.par.cobrimento * 100
        ce = c + self.par.phi_estribo / 20
        e0, e1 = x0 + self.sec(ce), x0 + bw - self.sec(ce)
        # estribo na seção com os cantos no raio de dobra real (pedido do Eng. Rodrigo, 17/11/2026): pino da NBR 6118:2023,
        # 9.4.6.1 / Tabela 9.2 (D = 3·Øt para Øt ≤ 10 mm; 5·Øt de 10 a 20 mm em CA-50); raio no eixo = D/2 + Øt/2
        pe = self.par.phi_estribo
        rc = self.sec((3.0 if pe <= 10.0 + 1e-9 else 5.0) * pe / 20.0 + pe / 20.0)
        est = next((e for e in self.arm.estribos if not e.suspensao and e.s0 - 1e-6 <= corte.s <= e.s1 + 1e-6), None)
        k = (1 if est.em_c else est.por_posicao) if est is not None else 1        # D-413: as 2 peças em C fazem 1
        if est is not None:                    # o estribo na seção é do conjunto do estribo (23/11/2026)
            d.conjunto = chave_conjunto(*self.chave(est, self.interno_de(est)))
        if est is not None and est.papel == "externo":   # 6 ramos: externo (1–6) + internos (2–4, 3–5) (D-406);
            k = est.ramos // 2                           # 4 ramos: externo (1–4) + interno (2–3) (D-1768)
            passo = (e1 - e0) / (est.ramos - 1)
            casas = am.passo_interno(est.ramos)
            if est.aberto:
                d.poli(N_NA_SECAO, _u_arredondado(e0, yb + self.sec(ce), e1, y_topo - self.sec(ce), rc, GANCHO_U))
            else:
                d.poli(N_NA_SECAO, _retangulo_arredondado(e0, yb + self.sec(ce), e1, y_topo - self.sec(ce), rc))
            for i in range(1, k):
                d.poli(N_NA_SECAO, _retangulo_arredondado(e0 + i * passo, yb + self.sec(ce), e0 + (i + casas) * passo,
                                                         y_topo - self.sec(ce), rc))
        elif est is not None and est.aberto:       # U aberto em cima com os ganchos para dentro (D-407)
            d.poli(N_NA_SECAO, _u_arredondado(e0, yb + self.sec(ce), e1, y_topo - self.sec(ce), rc, GANCHO_U))
        elif k == 1:
            d.poli(N_NA_SECAO, _retangulo_arredondado(e0, yb + self.sec(ce), e1, y_topo - self.sec(ce), rc))
        else:                                    # k estribos entrelaçados, ramos igualmente espaçados (D-406, V131)
            n = 2 * k
            passo = (e1 - e0) / (n - 1)
            for i in range(k):
                d.poli(N_NA_SECAO, _retangulo_arredondado(e0 + i * passo, yb + self.sec(ce), e0 + (i + k) * passo,
                                                         y_topo - self.sec(ce), rc))
        d.conjunto = ""
        grupos: dict[float, list] = {}
        # pedido do Eng. Rodrigo (17/11/2026): as barras da quina tangenciam por dentro a linha do estribo (0,35 mm de
        # pena): o centro fica a meia pena + o raio do eixo do estribo; as barras do meio da camada ficam onde estão
        r = 0.035 / 2 + R_PONTO
        ys = [p.y for p in corte.barras] or [0.0]
        y_min, y_max = min(ys), max(ys)
        linhas_x: dict[float, list[float]] = {}
        for p in corte.barras:                                   # as pontas de cada camada (mesma altura)
            linhas_x.setdefault(round(p.y, 6), []).append(p.x)
        y_e0, y_e1 = yb + self.sec(ce), y_topo - self.sec(ce)
        for p in corte.barras:
            px, py = x0 + self.sec(p.x), yb + self.sec(p.y)
            xs = linhas_x[round(p.y, 6)]
            na_quina = abs(p.x - min(xs)) < 1e-9 or abs(p.x - max(xs)) < 1e-9
            px = e0 + r if abs(p.x - min(xs)) < 1e-9 else e1 - r if abs(p.x - max(xs)) < 1e-9 else px
            # estribos entrelaçados (D-412): a barra de um ramo interno encosta por dentro do canto do estribo daquele
            # ramo, como nas quinas, e não sobre a linha do ramo (pedido do Eng. Rodrigo, 18/11/2026)
            if k > 1 and not na_quina and (abs(p.y - y_min) < 1e-9 or abs(p.y - y_max) < 1e-9):
                passo_r = (e1 - e0) / (2 * k - 1)
                i = round((px - e0) / passo_r)
                if 0 < i < 2 * k - 1 and abs(px - (e0 + i * passo_r)) < passo_r / 4:
                    px = e0 + i * passo_r + (r if i < k else -r)     # ramo da esquerda do estribo i ou da direita
            py = y_e0 + r if abs(p.y - y_min) < 1e-9 else y_e1 - r if abs(p.y - y_max) < 1e-9 else py
            ang = [math.radians(a) for a in range(0, 360, 45)]
            with d.no_conjunto(f"N{p.marca}"):            # a barra no corte é do conjunto dela (23/11/2026)
                d.circulo(N_PONTOS, (px, py), R_PONTO)
                d._add(N_PONTOS, anotacao=DesenhoPlanta(
                    tipo="Hachura", pontos=[d.pt((px + R_PONTO * math.cos(t), py + R_PONTO * math.sin(t)))
                                            for t in ang], padrao_hachura="Sólida"))
            # a mesma camada com bitolas diferentes tem centros em alturas um pouco diferentes: agrupa por camada
            # (D-408: os φ10 de torção junto dos φ12,5 davam duas chamadas sobrepostas)
            chave = next((k for k in grupos if abs(k - py) < 0.04), py)       # na altura desenhada (1 cm real)
            grupos.setdefault(chave, []).append((px, py, p.phi, p.marca))
        a_dir = self.sec(ABA_CORTE) if abas["dir"] else 0.0
        xr = x0 + bw + a_dir + ROT_CORTE_DX if x_chamadas is None else x_chamadas
        peles = [b for b in self.arm.barras if b.face == am.PELE and b.s0 <= corte.s <= b.s1]
        if not any(b.alturas for b in peles):
            peles = peles[:1]                    # no traspasse sobre o apoio passam duas iguais: uma só no corte
        pele = peles[0] if peles else None
        if pele is not None:                     # pele nas duas faces, igualmente espaçada entre as camadas extremas
            d.conjunto = chave_conjunto(*self.chave(*peles))
            n = sum(b.qtd // 2 for b in peles)
            ya, yb_ = y_e0 + r, y_e1 - r
            if any(b.alturas for b in peles):              # separada em níveis por um furo (D-2701)
                hc = self.ent.secao(corte.s)[1] * 100
                cc = self.par.cobrimento * 100 + self.par.phi_estribo / 10
                alturas_pele = sorted({round(yb + self.sec(a), 6) for b in peles
                                       for a in am.alturas_no_corte(b, self.ent, corte.s, cc) if cc < a < hc - cc})
                n = len(alturas_pele)
            elif pele.s_acima > 0 and pele.s_abaixo > 0:   # armadura lateral do editor: a partir do CG (D-515)
                from estructo.vigas.juncao import posicoes_lateral
                hc = self.ent.secao(corte.s)[1] * 100
                cc = self.par.cobrimento * 100 + self.par.phi_estribo / 10
                k_ = (yb_ - ya) / max(hc - 2 * cc, 1e-9)             # cm reais → desenho, entre as camadas extremas
                alturas_pele = [ya + (a - cc) * k_ for a in posicoes_lateral(hc, cc, pele.s_acima, pele.s_abaixo)]
            else:
                alturas_pele = [ya + (yb_ - ya) * (i + 1) / (n + 1) for i in range(n)]
            for py in alturas_pele:
                for px in (e0 + r, e1 - r):
                    d.circulo(N_PONTOS, (px, py), R_PONTO)
                    ang = [math.radians(a) for a in range(0, 360, 45)]
                    d._add(N_PONTOS, anotacao=DesenhoPlanta(
                        tipo="Hachura", pontos=[d.pt((px + R_PONTO * math.cos(t), py + R_PONTO * math.sin(t)))
                                                for t in ang], padrao_hachura="Sólida"))
            ym = (ya + yb_) / 2
            # D-2705: a camada no meio da altura (barra de baixo da viga mais rasa) tem a chamada dela ali: a da pele vai para
            # o lugar livre mais perto
            folga = T_ROT_CORTE + 0.06
            ym = min([ym] + [y + s * folga for y in grupos for s in (1, -1)],
                     key=lambda y: (any(abs(y - g) < folga - 1e-9 for g in grupos), abs(y - ym)))
            for py in alturas_pele:              # as chamadas da pele convergem num ponto antes do texto (V256)
                d.linha(N_COTA_PONTA, (e1 - r, py), (xr - 0.11, ym))
            d.palavras(N_TEXTOS_ARMACAO, [f"{n}x2", f"ø {texto_bitola(pele.phi)}"], (xr, ym - ROT_CORTE_BASE),
                       T_ROT_CORTE)
            d.conjunto = ""
        y_ant = -math.inf
        for _y, pts in sorted(grupos.items()):
            px, py0, phi, _marca = max(pts)
            # a chamada da camada é das posições dela: sai quando todas saem (N1 e N4 na mesma camada, 23/11/2026)
            d.conjunto = chave_conjunto(*sorted({f"N{q[3]}" for q in pts}))
            # camadas muito juntas (2ª camada a ~1 mm de papel): a chamada de cima sobe o bastante para não encostar
            py = max(py0, y_ant + T_ROT_CORTE + 0.06)
            y_ant = py
            # linha de chamada tracejada (ESTILO_TQS_0002, INDICACAO) do centro da barra até 0,09 antes do texto, como
            # no exemplo V256 do escritório (18/11/2026)
            d.linha(N_COTA_PONTA, (px, py0), (xr - 0.09, py - ROT_CORTE_BASE + 0.09))
            palavras = []
            for f in sorted({q[2] for q in pts}, reverse=True):     # «4 ø 12.5 + 2 ø 10»
                palavras += (["+"] if palavras else []) + [str(sum(q[2] == f for q in pts)), f"ø {texto_bitola(f)}"]
            d.palavras(N_TEXTOS_ARMACAO, palavras, (xr, py - ROT_CORTE_BASE), T_ROT_CORTE)
            d.conjunto = ""
        return x0 + bw + a_dir, yb, e0

    def abas_do_corte(self, corte: am.CorteSecao) -> dict:
        """VT.1b (D-1633): as lajes encostadas, pelo lado do DESENHO do corte: {"esq": [(topo, esp), ...], "dir": ...}
        em cm reais, topo abaixo do topo da viga, recortadas na altura da viga. O corte é visto no sentido da seta do
        símbolo (para o início da viga): a laje da direita do eixo fica à esquerda do desenho e a da esquerda à
        direita (entregas da OBRA-2: V201, V206 e V209 do Ático)."""
        saida: dict = {"esq": [], "dir": []}
        for lado, topo, esp in getattr(corte, "lajes", ()) or ():
            t0, t1 = max(0.0, topo), min(corte.h, topo + esp)
            if t1 - t0 > 0.5:                   # menos de 5 mm reais de laje encostada: não desenha
                saida["esq" if lado == "dir" else "dir"].append((t0, t1 - t0))
        return saida

    def contorno_do_corte(self, x0: float, y_topo: float, bw: float, h: float, abas: dict) -> tuple[list, set]:
        """O contorno da seção com as abas das lajes (comprimento fixo `ABA_CORTE`, como o TQS: 0,50 na 028 a 1:25)
        e os índices das arestas abertas (a ponta de cada aba fica sem linha, a laje continua). Sem laje, o
        retângulo."""
        a = self.sec(ABA_CORTE)
        yb, x1 = y_topo - h, x0 + bw
        pts = [(x0, yb), (x1, yb)]
        abertas: set = set()
        for t, e in sorted(abas["dir"], key=lambda q: -q[0]):          # direita, de baixo para cima
            ya, yt = y_topo - self.sec(t + e), y_topo - self.sec(t)
            pts += [(x1, ya), (x1 + a, ya), (x1 + a, yt), (x1, yt)]
            abertas.add(len(pts) - 3)                                    # a aresta da ponta da aba
        pts += [(x1, y_topo), (x0, y_topo)]
        for t, e in sorted(abas["esq"], key=lambda q: q[0]):            # esquerda, de cima para baixo
            yt, ya = y_topo - self.sec(t), y_topo - self.sec(t + e)
            pts += [(x0, yt), (x0 - a, yt), (x0 - a, ya), (x0, ya)]
            abertas.add(len(pts) - 3)
        limpos = [pts[0]]                       # sem pontos repetidos (aba rente ao topo)
        mapa = {0: 0}
        for i, q in enumerate(pts[1:], start=1):
            if math.dist(q, limpos[-1]) > 1e-9:
                limpos.append(q)
            mapa[i] = len(limpos) - 1
        return limpos, {mapa[i] for i in abertas}

    def _pontos_forma(self, e: am.EstriboViga, x0: float, y0: float, w: float, h: float) -> list:
        """Contorno esquemático do estribo com o canto de baixo à esquerda em (x0, y0): normal (gancho em cima à
        esquerda, lado de cima inclinado), fechado (lado de cima sobreposto, as pontas junto do canto de cima à
        direita) ou aberto (U, D-407)."""
        y1, x1 = y0 + h, x0 + w
        wg = min(w, 0.4)                     # o gancho e a inclinação de cima com o tamanho do estribo estreito (4R, 6R)
        g = min(0.35 * wg, 0.14)
        if e.em_c:                           # C aberto à direita (D-413, exemplo «2x9 N10»): as abas em 0,8 da largura,
            #                                  a peça oposta (tracejada, à parte) fecha o lado direito
            return [(x0 + 0.8 * w, y1), (x0, y1), (x0, y0), (x0 + 0.8 * w, y0)]
        if e.aberto:                         # U aberto em cima, cada ponta dobrada para dentro e para baixo (exemplo
            #                                  do escritório «14 N10 ø 6.3 C=125», 18/11/2026; D-407)
            # dobra mais larga (pedido do Eng. Rodrigo, 18/11/2026): um quarto da largura, no mínimo 0,12
            gu = min(max(0.12, 0.25 * w), 0.4 * w)
            return [(x0 + gu, y1 - GANCHO_U), (x0 + gu, y1), (x0, y1), (x0, y0), (x1, y0), (x1, y1),
                    (x1 - gu, y1), (x1 - gu, y1 - GANCHO_U)]
        if e.fechado:                        # exemplo «9 N10 ø 8 C=155» do escritório (18/11/2026)
            # a perna sobreposta atravessa toda a largura, inclinada como a do estribo normal (pedido do Eng.
            # Rodrigo, 18/11/2026: «o comprimento da perna deve ser maior»)
            return [(x1 - g, y1 - 0.03), (x1 - g, y1), (x0, y1), (x0, y0), (x1, y0), (x1, y1),
                    (x0 + 0.065 * wg, y1 + 0.35 * wg), (x0 - 0.06 * wg, y1 + 0.02)]
        return forma_estribo_normal(x0, y0, w, h)

    def forma_estribo(self, e: am.EstriboViga, x0: float, y_corte: float | None = None) -> tuple[float, float]:
        """`_forma_estribo` no conjunto do estribo (e do interno, nos 6 ramos): o croqui, as medidas e a chamada saem
        junto com a faixa e o estribo do corte (pedido do Eng. Rodrigo, 23/11/2026)."""
        with self.d.no_conjunto(*self.chave(e, self.interno_de(e))):
            return self._forma_estribo(e, x0, y_corte)

    def _forma_estribo(self, e: am.EstriboViga, x0: float, y_corte: float | None = None) -> tuple[float, float]:
        """Forma do estribo na escala do corte, base a 0,13 da face de baixo da viga (028), gancho em cima à esquerda.
        Em viga alta o estribo desce até ficar FOLGA_CORTE abaixo do corte `y_corte` (pedido do Eng. Rodrigo,
        18/11/2026: o detalhe do estribo caía sobre o corte). Devolve (y de baixo da chamada, y de cima do gancho).

        Vários ramos (pedido do Eng. Rodrigo, 18/11/2026, exemplos do escritório): 4 ramos, as 2 formas iguais
        («2x69 N5»), a segunda meia largura à direita; 6 ramos, o externo em cima com as medidas e os 2 internos
        («2x69 N6») descendo uma casa de ramo para a direita cada um, a largura do interno embaixo do último; cada
        forma pouco mais de meia altura abaixo da anterior; a chamada (uma linha por peça) embaixo do conjunto."""
        d = self.d
        w, h = self.sec(e.b), self.sec(e.h)
        interno = self.interno_de(e)
        if interno is not None:
            formas = [(e, w, 0.0)] + [(interno, self.sec(interno.b), (i + 1) * w / (e.ramos - 1))
                                      for i in range(interno.por_posicao)]
        else:
            k = 1 if e.aberto or e.em_c else max(1, e.por_posicao)
            formas = [(e, w, i * 0.5 * w) for i in range(k)]
        dy = 0.55 * h
        nf = len(formas)
        y_base = ESTRIBO_Y0
        if y_corte is not None:
            y_base = min(y_base, y_corte - FOLGA_CORTE - 0.35 * min(w, 0.4) - h - (nf - 1) * dy)
        y0 = y_base + (nf - 1) * dy                            # a primeira forma (a de cima, com as medidas)
        y1, x1 = y0 + h, x0 + w
        wg = min(w, 0.4)
        a, b = self.X(e.s0), self.X(e.s1)
        y_f = self.H + Y_ESTRIBOS
        desenhadas = set()
        for i, (peca, wi, dx) in enumerate(formas):
            pts = self._pontos_forma(peca, x0 + dx, y0 - i * dy, wi, h)
            if id(peca) in desenhadas:                         # a mesma peça outra vez: só o contorno
                d.poli(N_FERRO, pts)
                continue
            desenhadas.add(id(peca))
            d.ferro(Ferro(pontos=pts, bitola=peca.phi, aco=self.arm.aco_de(peca), marca=self.arm.marca(peca),
                          tipo="estribo", uso="estribo", faixa=_faixa_do_ferro(a, b, y_f, peca, self.d.m),
                          comprimento_cm=peca.comprimento, esquematico=True, ampliacao=E / S))
        if e.em_c:                                             # a outra peça, oposta, tracejada (D-413)
            # a peça oposta como no exemplo do escritório: espelhada, abas a partir do lado direito, um pouco acima
            g = 0.04
            d.poli(N_ESTRIBO_C, [(x0 + 0.2 * w, y1 + g), (x1, y1 + g), (x1, y0 + g), (x0 + 0.2 * w, y0 + g)])
            lw_c = pd.largura(_cm(e.b))
            d.texto(N_TEXTOS_ARMACAO, _cm(e.b), ((x0 + x1) / 2 - lw_c / 2, y1 + g + 0.06))   # a largura em cima também
        self.formas_desenhadas = [p for p, _w, _dx in formas]
        hh, ww = _cm(e.h), _cm(e.b)
        d.texto(N_TEXTOS_ARMACAO, hh, (x0 - 0.1, (y0 + y1) / 2 - pd.largura(hh) / 2), T, 90.0)
        lw = pd.largura(ww)
        if e.aberto or e.fechado or e.em_c:                    # a largura embaixo (o lado de cima tem as pontas)
            yt = y0 - 0.06 - T
            xt = (x0 + x1) / 2 - lw / 2
            if interno is None and nf > 1:
                # 4 ramos fechados (torção): embaixo da última forma, como a do interno nos 6 ramos; embaixo da
                # primeira a perna da segunda forma cortava o valor (teste de colisão de textos, 07/12/2026: seção
                # 25/70 de 4 ramos da calculadora de viga, «13»)
                _p, _wi, dx = formas[-1]
                yt, xt = y_base - 0.06 - T, xt + dx
            elif interno is not None and e.ramos == 4:
                # D-1768: o interno desce no meio do externo e a largura caía entre as pernas dele, como se fosse a do
                # interno; vai à esquerda da primeira perna, como no TQS
                xt = min(xt, x0 + formas[1][2] - 0.06 - lw)
            d.texto(N_TEXTOS_ARMACAO, ww, (xt, yt))
        else:
            # largura paralela ao gancho inclinado, por cima dele (pedido do Eng. Rodrigo, 17/11/2026)
            xa, ya, xb, yb = x1, y1, x0 + 0.065 * wg, y1 + 0.35 * wg
            ang = math.atan2(ya - yb, xa - xb)
            ux, uy = math.cos(ang), math.sin(ang)
            nx, ny = -uy, ux
            mx, my = (xa + xb) / 2 + 0.06 * nx, (ya + yb) / 2 + 0.06 * ny
            d.texto(N_TEXTOS_ARMACAO, ww, (mx - ux * lw / 2, my - uy * lw / 2), T, math.degrees(ang))
        if interno is not None:                                # a largura do interno embaixo do último
            _p, wi, dx = formas[-1]
            ti = _cm(interno.b)
            d.texto(N_TEXTOS_ARMACAO, ti, (x0 + dx + wi / 2 - pd.largura(ti) / 2, y_base - 0.06 - T))
        linhas = [self.chamada_estribo_linha(peca) for peca in [e] + ([interno] if interno is not None else [])]
        wl = max(pd.comprimento_linha(c) for c in linhas)
        direita = max(x0 + dx + wi for _p, wi, dx in formas)
        xc = (x0 + direita) / 2
        y_cham = y_base - ESTRIBO_Y0 - ESTRIBO_CHAMADA - (0.2 if (interno is not None or e.fechado) else 0.0)
        for j, cham in enumerate(linhas):
            d.palavras(N_TEXTOS_ARMACAO, cham, (xc - wl / 2, y_cham - j * 0.3))
        y_cham -= (len(linhas) - 1) * 0.3
        self.chamada_estribo = (xc, wl)
        self.forma_direita = direita
        return y_cham, y1 + 0.35 * wg

    def chamada_estribo_linha(self, peca: am.EstriboViga) -> list[str]:
        """As palavras da chamada da forma do estribo, «2x4 N5 ø 5 C=127»."""
        # a mesma posição em várias faixas (faixa de estribos do editor, 23/11/2026): a quantidade de todas
        mesmas = [x for x in self.arm.estribos if self.arm.marca(x) == self.arm.marca(peca)] or [peca]
        total = sum(x.qtd for x in mesmas)
        qtd = (f"{peca.por_posicao}x{total // peca.por_posicao}" if peca.por_posicao > 1
               else str(total))                                                              # «2x4 N5»
        return [qtd, f"N{self.arm.marca(peca)}", f"ø {texto_bitola(peca.phi)}", f"C={peca.comprimento}"]

    # --------------------------------------------------------------------------- furos (V.6c4b2, exemplo V5)
    def _furo_x(self, x0: float, y0: float, x1: float, y1: float, circular: bool, nivel: int = None) -> None:
        """Contorno do furo com o X (exemplo V5 do escritório): retângulo com as diagonais ou círculo com um X
        dentro."""
        d, nv = self.d, (N_TEXTOS if nivel is None else nivel)
        if circular:
            xc, yc, r = (x0 + x1) / 2, (y0 + y1) / 2, min(x1 - x0, y1 - y0) / 2
            d.circulo(nv, (xc, yc), r)
            k = 0.7 * r
            d.linha(nv, (xc - k, yc + k), (xc + k, yc - k))
            d.linha(nv, (xc - k, yc - k), (xc + k, yc + k))
            return
        d.poli(nv, [(x0, y0), (x1, y0), (x1, y1), (x0, y1)], fechada=True)
        d.linha(nv, (x0, y1), (x1, y0))
        d.linha(nv, (x0, y0), (x1, y1))

    def _armado(self, nome: str):
        return next((f for f in getattr(self.arm, "furos", []) if f.nome == nome), None)

    @staticmethod
    def _xs_suspensao(n_lado: int, faixa: float) -> list[float]:
        """Distâncias (cm) dos estribos de suspensão à borda do furo: o primeiro a 2 cm (V5: 18,95 e 19,63 com o
        furo de 18,99 a 19,59) e os outros a cada 5 cm, sem passar da faixa."""
        passo = min(5.0, max(0.0, faixa - 2.0) / max(1, n_lado - 1)) if n_lado > 1 else 0.0
        return [2.0 + i * passo for i in range(n_lado)]

    def furos_na_elevacao(self) -> None:
        """Cada furo na elevação (exemplo V5 do escritório, 18/11/2026): contorno com o X; no furo armado, as barras
        acima e abaixo, os estribos dos banzos e os de suspensão, e o retângulo tracejado «Ver Det. Fk» em volta."""
        d, c = self.d, self.par.cobrimento * 100
        for f in self.ent.furos:
            H = self.yt(f.s)                                    # D-798: o topo do trecho do furo
            a, hf = f.largura * 100, f.altura * 100
            xc = self.X(f.s)
            x0, x1 = xc - a / 2 / E, xc + a / 2 / E
            y1 = H - f.topo * 100 / E
            y0 = y1 - hf / E
            self._furo_x(x0, y0, x1, y1, f.circular)
            fa = self._armado(f.nome)
            if fa is None:
                continue
            yb = self.yb(f.s)
            yi, ys = y0 - 2.5 / E, y1 + 2.5 / E                 # barras a 2,5 cm do furo (V5: 50,53 e 50,93)
            for papel, y in (("inf", yi), ("sup", ys)):
                p = fa.peca(papel, "barra")
                if p is not None:                                # o furo do TQS sem barras (T.10e2: OBRA-1 F3)
                    d.linha(N_ELEVACAO, (xc - p.reto / 2 / E, y), (xc + p.reto / 2 / E, y))
                e = fa.peca(papel, "estribo")
                if e is not None:                                # estribos dos banzos: a/n, o 1º a meio passo
                    ya, yb_ = (yb + c / E, yi) if papel == "inf" else (ys, H - c / E)
                    for i in range(e.qtd):
                        x = x0 + (i + 0.5) * (x1 - x0) / e.qtd
                        d.linha(N_ELEVACAO, (x, ya), (x, yb_))
            s = fa.peca("suspensao", "estribo")
            for dx in (self._xs_suspensao(s.qtd // 2 // s.por_posicao, fa.faixa) if s is not None else ()):
                for x in (x0 - dx / E, x1 + dx / E):
                    d.linha(N_ELEVACAO, (x, yb + c / E), (x, H - c / E))
            # «Ver Det. F8»: retângulo tracejado 1,2 para cada lado do centro e 1,4 além das faces (V5)
            hw = max(1.2, a / 2 / E + 0.6)
            ry0, ry1 = yb - 1.4, H + 1.4
            d.poli(N_VER_DET, [(xc - hw, ry0), (xc + hw, ry0), (xc + hw, ry1), (xc - hw, ry1)], fechada=True)
            d.texto(N_TEXTOS_ARMACAO, f"Ver Det. {f.nome}", (xc - hw + 0.21, ry1 + 0.09), T_ROT_CORTE)

    def _cota_furo(self, xa: float, xb: float, y: float, txt: str, acima: bool = True) -> None:
        """Cota do detalhe do furo («faixa | furo | faixa»), no estilo dos detalhes: a linha TRACEJADA como antes (nível
        236; Eng. Rodrigo 06/12/2026 23h53 Cuiabá, «sim», como na ponta solta) sobre os pontos medidos (sem chamadas), tique a 45° nas pontas e o valor no meio, acima (ou abaixo) da linha."""
        self.d.cota((xa, y), (xb, y), (0.0, 1.0 if acima else -1.0), txt, nivel=N_COTAS, afastamento=0.0, origem=0.0,
                    nivel_linha=N_COTA_PONTA)

    def detalhe_furo(self, fa, x0: float, y_topo: float) -> tuple[float, float]:
        """«Det. Fk» em 1:25 (exemplo V5 do escritório): pedaço da viga entre quebras, o furo com o X, as barras acima e
        abaixo com a chamada e o trecho além do furo, os estribos dos banzos e de suspensão, a cota «faixa | furo |
        faixa», a quantidade de suspensão de cada lado, o símbolo do corte e a distância ao eixo do pilar. `x0` é a
        ponta esquerda do pedaço; devolve (x direita, y de baixo do pedaço)."""
        d, sec, c = self.d, self.sec, self.par.cobrimento * 100
        h = self.ent.secao(fa.s)[1] * 100
        inf, sup = fa.peca("inf", "barra"), fa.peca("sup", "barra")
        lmax = max((p.ancoragem for p in (inf, sup) if p is not None), default=0.0)
        meia = fa.largura / 2 + max(lmax + 23.0, fa.faixa + 15.0)     # V5: 15 + 22 + 23 = 60
        xc = x0 + sec(meia)
        x1 = xc + sec(meia)
        yb = y_topo - sec(h)
        ym = (y_topo + yb) / 2
        d.texto(N_TEXTOS, f"Det. {fa.nome}", (xc - 1.19, y_topo + 0.4), T_CORTE)
        d.linha(N_TEXTOS, (x0, y_topo), (x1, y_topo))
        d.linha(N_TEXTOS, (x0, yb), (x1, yb))
        for x in (x0, x1):                                   # quebras (V5: 0,2 além das faces, zigue de 0,2)
            d.poli(N_TEXTOS, [(x, y_topo + 0.2), (x, ym + 0.2), (x - 0.2, ym + 0.1), (x + 0.2, ym - 0.1),
                              (x, ym - 0.2), (x, yb - 0.2)])
        a = fa.largura
        hx0, hx1 = xc - sec(a / 2), xc + sec(a / 2)
        hy1 = y_topo - sec(fa.topo)
        hy0 = hy1 - sec(fa.altura)
        self._furo_x(hx0, hy0, hx1, hy1, fa.circular)
        # barras a 2,75 cm do furo (V5: 54,80 e 53,98 com o furo de 54,09 a 54,69)
        ys, yi = hy1 + sec(2.75), hy0 - sec(2.75)
        textos = []                       # caixas (x0, x1, y0, y1) das chamadas, que as linhas verticais contornam
        for p, y, dy in ((sup, ys, 0.05), (inf, yi, -0.25)):
            if p is None:                                    # o furo do TQS sem barras (T.10e2)
                continue
            bx0, bx1 = xc - sec(p.reto / 2), xc + sec(p.reto / 2)
            q = [str(p.qtd), f"N{self.arm.marca(p)}", f"ø {texto_bitola(p.phi)}", f"C={p.comprimento}"]
            with d.no_conjunto(f"N{self.arm.marca(p)}"):     # a barra do furo e a chamada dela (varredura 24/11)
                d.ferro(Ferro(pontos=[(bx0, y), (bx1, y)], bitola=p.phi, aco=self.arm.aco_de(p), marca=self.arm.marca(p),
                              quantidade=p.qtd, tipo="reto", comprimento_cm=p.comprimento, esquematico=True,
                              ampliacao=E / S))
                d.palavras(N_TEXTOS_ARMACAO, q, (bx0 + 0.18, y + dy))
            textos.append((bx0 + 0.18, bx0 + 0.18 + pd.comprimento_linha(q), y + dy, y + dy + T))

        def vertical(nivel, x, y0_, y1_):
            # regra do Eng. Rodrigo de 22/11/2026 (texto nunca sobre linha), achada pelo teste de colisão de textos em
            # 07/12/2026 (Det. F1 da V1 do 1º pavimento): o estribo e a linha de chamada param 0,08 antes das chamadas
            # das barras do furo e seguem depois delas, como as faces da elevação (`_sem_textos`)
            lo, hi = sorted((y0_, y1_))
            cortes = sorted((max(lo, t[2] - 0.08), min(hi, t[3] + 0.08)) for t in textos
                            if t[0] - 0.05 < x < t[1] + 0.05 and t[2] - 0.08 < hi and t[3] + 0.08 > lo)
            yy = lo
            for a_, b_ in cortes:
                if a_ > yy + 1e-9:
                    d.linha(nivel, (x, yy), (x, a_))
                yy = max(yy, b_)
            if hi > yy + 1e-9:
                d.linha(nivel, (x, yy), (x, hi))
        # o trecho além do furo, à altura do meio do furo, com as linhas de chamada até a barra de cima (V5: «22»)
        yc_f = (hy0 + hy1) / 2
        for xa, xb, xe in (((xc - sec(sup.reto / 2), hx0, xc - sec(sup.reto / 2)),
                            (hx1, xc + sec(sup.reto / 2), xc + sec(sup.reto / 2))) if sup is not None else ()):
            vertical(N_FACES, xe, yc_f, ys)
            self._cota_furo(xa, xb, yc_f, _cm(sup.ancoragem))
        # estribos dos banzos (a/n, o 1º a meio passo) e de suspensão (V5: 1ø6.3 de cada lado)
        for papel, ya, yb_ in (("sup", ys, y_topo - sec(c)), ("inf", yb + sec(c), yi)):
            e = fa.peca(papel, "estribo")
            if e is not None:
                for i in range(e.qtd):
                    x = hx0 + (i + 0.5) * (hx1 - hx0) / e.qtd
                    vertical(N_FERRO, x, ya, yb_)
        s = fa.peca("suspensao", "estribo")
        n_lado = s.qtd // 2 // s.por_posicao if s is not None else 0       # posições de cada lado (FR.6b: 4 ramos)
        dxs = self._xs_suspensao(n_lado, fa.faixa) if n_lado else []
        for dx in dxs:
            for x in (hx0 - sec(dx), hx1 + sec(dx)):
                vertical(N_FERRO, x, yb + sec(c), y_topo - sec(c))
        txt_s = (f"{n_lado}ø{texto_bitola(s.phi)}" + (f" ({s.ramos}R)" if s.ramos > 2 else "")) if dxs else ""
        for x, sx in (((hx0 - sec(dxs[0]), -1.0), (hx1 + sec(dxs[0]), 1.0)) if dxs else ()):
            xp = x + sx * 0.92
            d.linha(N_COTA_PONTA, (x, yb + sec(c)), (xp, yb - 0.8))
            d.texto(N_TEXTOS_ARMACAO, txt_s, (xp - (pd.largura(txt_s, T_ROT_CORTE) + 0.05 if sx < 0 else -0.05),
                                              yb - 1.02), T_ROT_CORTE)
        # cota «faixa | furo | faixa» 0,6 abaixo da face de baixo (V5: «15 30 15»)
        yq = yb - 0.6
        fx = sec(fa.faixa)
        for xa, xb, v in ((hx0 - fx, hx0, fa.faixa), (hx0, hx1, a), (hx1, hx1 + fx, fa.faixa)):
            self._cota_furo(xa, xb, yq, _cm(v))
        # símbolo do corte: do meio do furo para baixo, seta para a esquerda (V5: «F8»)
        # a linha do símbolo passa pelo meio da cota do furo: para antes do valor dela e segue embaixo da linha da cota
        cf = ec.em_tracos((hx0, yq), (hx1, yq), (0.0, 1.0), _cm(a), 0.1, afastamento=0.0, origem=0.0)
        textos.append((cf.insercao[0], cf.insercao[0] + cf.largura, cf.insercao[1], cf.insercao[1] + cf.altura))
        vertical(N_COTA_PONTA, xc, hy0, yb - 0.8)
        ya_ = yb - 1.2
        d.poli(N_TEXTOS, [(xc, yb - 0.8), (xc, ya_), (xc - 0.4, ya_), (xc - 0.4, ya_ + 0.1), (xc - 0.6, ya_),
                          (xc - 0.4, ya_ - 0.1), (xc - 0.4, ya_)])
        d.texto(N_TEXTOS_ARMACAO, fa.nome, (xc - 0.91, ya_ + 0.1), T_ROT_CORTE)
        # distância da face do pilar à esquerda até a borda esquerda do furo (V5: «P27 286.6», da face direita do P27
        # à borda do F8; F10 473.2 e F11 108.4 conferem), 2,0 abaixo da face de baixo
        pilares = [ap for ap in self.ent.apoios if ap.tipo == "pilar"]
        if pilares:
            borda = fa.s - fa.largura / 200.0
            ap = min(pilares, key=lambda q: (q.s1 > borda + 1e-9, abs(borda - q.s1)))
            yp = yb - 2.0
            vertical(N_FACES, hx0, hy0, yp)
            dist = f"{abs(borda - ap.s1) * 100:.1f}"
            d.cota((x0, yp), (hx0, yp), (0.0, 1.0), dist, nivel=N_COTAS, afastamento=0.0, origem=0.0,
                    nivel_linha=N_COTA_PONTA)
            d.texto(N_TEXTOS_ARMACAO, self.ent.rotulo(ap.nome), (x0 - 0.15 - pd.largura(self.ent.rotulo(ap.nome)), yp - 0.1))
        return x1, yb

    def _forma_furo(self, p, x0: float, y0: float) -> float:
        """Forma de um estribo do furo (normal: gancho em cima à esquerda) com o canto de baixo à esquerda em (x0, y0),
        a altura à esquerda, a largura sobre o gancho e a chamada à direita; devolve a x direita da chamada."""
        with self.d.no_conjunto(f"N{self.arm.marca(p)}"):      # o croqui, as medidas e a chamada (varredura 24/11)
            return self._forma_furo_so(p, x0, y0)

    def _forma_furo_so(self, p, x0: float, y0: float) -> float:
        d = self.d
        w, h = self.sec(p.b), self.sec(p.h)
        tipo = type("Normal", (), {"em_c": False, "aberto": False, "fechado": False})
        pts = self._pontos_forma(tipo, x0, y0, w, h)
        d.ferro(Ferro(pontos=pts, bitola=p.phi, aco=aco_da_bitola(p.phi, "60A"),
                      marca=self.arm.marca(p), quantidade=p.qtd, tipo="estribo", uso="estribo",
                      comprimento_cm=p.comprimento,
                      esquematico=True, ampliacao=E / S))
        x1, y1 = x0 + w, y0 + h
        hh, ww = _cm(p.h), _cm(p.b)
        d.texto(N_TEXTOS_ARMACAO, hh, (x0 - 0.1, (y0 + y1) / 2 - pd.largura(hh) / 2), T, 90.0)
        wg = min(w, 0.4)
        xa, ya, xb, yb = x1, y1, x0 + 0.065 * wg, y1 + 0.35 * wg
        ang = math.atan2(ya - yb, xa - xb)
        ux, uy = math.cos(ang), math.sin(ang)
        lw = pd.largura(ww)
        mx, my = (xa + xb) / 2 - 0.06 * uy, (ya + yb) / 2 + 0.06 * ux
        d.texto(N_TEXTOS_ARMACAO, ww, (mx - ux * lw / 2, my - uy * lw / 2), T, math.degrees(ang))
        # a chamada em duas linhas à direita (V5: «3 N9 ø 5» no meio da altura e «C=79» embaixo)
        # FR.6b: suspensão de 4 ramos com 2 estribos por posição, «2x2 N10 ø 5» como o «2x4 N5» do V131 (D-406)
        q = f"2x{p.qtd // 2}" if getattr(p, "ramos", 2) > 2 else str(p.qtd)
        cham = [q, f"N{self.arm.marca(p)}", f"ø {texto_bitola(p.phi)}"]
        ym = (y0 + y1) / 2
        d.palavras(N_TEXTOS_ARMACAO, cham, (x1 + 0.18, ym))
        d.texto(N_TEXTOS_ARMACAO, f"C={p.comprimento}", (x1 + 0.18, ym - 0.3))
        return x1 + 0.18 + max(pd.comprimento_linha(cham), pd.largura(f"C={p.comprimento}"))

    def corte_furo(self, fa, x0: float, y_topo: float) -> float:
        """«Corte Fk» em 1:25 (exemplo V5 do escritório): a seção com o furo atravessado (X), os estribos dos banzos e
        as barras nos cantos deles, a chamada das barras à esquerda, as cotas verticais (acima do furo, furo, abaixo)
        e, à direita, as formas dos estribos dos banzos na altura deles e a de suspensão embaixo. Devolve a x
        direita."""
        d, sec, c = self.d, self.sec, self.par.cobrimento * 100
        bw, h = (x * 100 for x in self.ent.secao(fa.s))
        w, hh = sec(bw), sec(h)
        yb = y_topo - hh
        x1 = x0 + w
        d.texto(N_TEXTOS, f"Corte {fa.nome}", (x0 - 0.96, y_topo + 0.51), T_CORTE)
        d.poli(N_TEXTOS, [(x0, yb), (x1, yb), (x1, y_topo), (x0, y_topo)], fechada=True)
        hy1 = y_topo - sec(fa.topo)
        hy0 = hy1 - sec(fa.altura)
        for ya, yb_ in ((hy1, y_topo), (yb, hy0)):           # a hachura do concreto nos dois banzos (como no corte)
            d._add(N_HACHURA_SECAO, anotacao=DesenhoPlanta(
                tipo="Hachura", pontos=[d.pt(q) for q in ((x0, ya), (x1, ya), (x1, yb_), (x0, yb_))],
                padrao_hachura="Sólida"))
        self._furo_x(x0, hy0, x1, hy1, False)
        s = fa.peca("suspensao", "estribo")
        pe = s.phi if s is not None else self.par.phi_estribo
        ce = c + pe / 10.0
        r = 0.035 / 2 + R_PONTO
        direita = x1 + 1.48
        x_formas = x1 + 1.48
        for papel in ("sup", "inf"):
            p = fa.peca(papel, "barra")
            e = fa.peca(papel, "estribo")
            # o estribo do banzo vai do cobrimento até 2 cm do furo (V5: 48,77 a 49,41 com o furo em 48,69)
            ey0, ey1 = (hy1 + sec(2.0), y_topo - sec(c)) if papel == "sup" else (yb + sec(c), hy0 - sec(2.0))
            if e is not None:
                rc = self.sec((3.0 * e.phi / 20.0) + e.phi / 20.0)
                with d.no_conjunto(f"N{self.arm.marca(e)}"):            # o estribo na seção (varredura 24/11)
                    d.poli(N_NA_SECAO, _retangulo_arredondado(x0 + sec(c), ey0, x1 - sec(c), ey1, rc))
                direita = max(direita, self._forma_furo(e, x_formas, ey0))
            if e is not None:                                           # no canto do estribo do banzo
                yp = ey0 + r if papel == "sup" else ey1 - r
            else:                                                       # banzo sem estribo (TQS): junto ao furo,
                yp = hy1 + r if papel == "sup" else hy0 - r             # como no Det. (o reforço contorna o furo)
            if p is None:                                               # o furo do TQS sem barras (T.10e2)
                continue
            with d.no_conjunto(f"N{self.arm.marca(p)}"):                # as barras cortadas e a chamada delas
                xe, xd = x0 + sec(ce) + r, x1 - sec(ce) - r
                for i in range(p.qtd):                                  # todas as barras, iguais entre os cantos
                    px = xe + i * (xd - xe) / (p.qtd - 1) if p.qtd > 1 else (xe + xd) / 2
                    d.circulo(N_PONTOS, (px, yp), R_PONTO)
                    ang = [math.radians(t) for t in range(0, 360, 45)]
                    d._add(N_PONTOS, anotacao=DesenhoPlanta(
                        tipo="Hachura", pontos=[d.pt((px + R_PONTO * math.cos(t), yp + R_PONTO * math.sin(t)))
                                                for t in ang], padrao_hachura="Sólida"))
                px = xe if p.qtd > 1 else (xe + xd) / 2
                d.linha(N_COTA_PONTA, (px, yp), (x0 - 0.2, yp))
                txt = [str(p.qtd), f"ø {texto_bitola(p.phi)}"]
                d.palavras(N_TEXTOS_ARMACAO, txt, (x0 - 0.25 - pd.comprimento_linha(txt, T_ROT_CORTE),
                                                   yp - ROT_CORTE_BASE), T_ROT_CORTE)
        # cotas verticais à direita da seção (V5: 20 / 15 / 15)
        xq = x1 + 0.6
        ys = [yb, hy0, hy1, y_topo]
        for ya, yb_ in zip(ys, ys[1:]):           # no estilo de cota dos detalhes, sobre a linha em xq
            v = _cm(round((yb_ - ya) * S, 1))
            d.cota((xq, ya), (xq, yb_), (1.0, 0.0), v, nivel=N_COTAS, afastamento=0.0, origem=0.0,
                    nivel_linha=N_COTA_PONTA)
        # estribo de suspensão (com a forma do da viga) abaixo da seção
        if s is None:
            self.fundo_corte_furo = yb
            return direita
        direita = max(direita, self._forma_furo(s, x_formas, yb - 1.08 - sec(s.h)))
        self.fundo_corte_furo = yb - 1.08 - sec(s.h)
        return direita


def _trechos_abertos(pts: list, abertas: set) -> list:
    """O contorno fechado `pts` em polilinhas, sem as arestas `abertas` (aresta i = de pts[i] a pts[i + 1])."""
    if not abertas:
        return [list(pts)]
    n = len(pts)
    inicio = (max(abertas) + 1) % n
    trechos, atual = [], [pts[inicio]]
    for k in range(n):
        i = (inicio + k) % n
        if i in abertas:
            if len(atual) > 1:
                trechos.append(atual)
            atual = [pts[(i + 1) % n]]
        else:
            atual.append(pts[(i + 1) % n])
    if len(atual) > 1:
        trechos.append(atual)
    return trechos


def _u_arredondado(xa: float, ya: float, xb: float, yb: float, r: float, gancho: float, n: int = 8) -> list:
    """U aberto em cima (D-407): pernas em xa e xb de yb até ya, fundo em ya com os dois cantos em arco de raio r e um
    gancho a 135° para dentro na ponta de cada perna."""
    r = max(0.0, min(r, (xb - xa) / 2, (yb - ya) / 2))
    pts = [(xa + gancho, yb - gancho), (xa, yb)]
    for cx, cy, a0 in ((xa + r, ya + r, 180.0), (xb - r, ya + r, 270.0)):
        for i in range(n + 1):
            a = math.radians(a0 + 90.0 * i / n)
            pts.append((cx + r * math.cos(a), cy + r * math.sin(a)))
    return pts + [(xb, yb), (xb - gancho, yb - gancho)]


def _retangulo_arredondado(xa: float, ya: float, xb: float, yb: float, r: float, n: int = 8) -> list:
    """Contorno fechado do retângulo (xa, ya)–(xb, yb) com os quatro cantos em arco de raio r (n trechos por canto)."""
    r = max(0.0, min(r, (xb - xa) / 2, (yb - ya) / 2))
    pts = []
    for cx, cy, a0 in ((xb - r, ya + r, -90.0), (xb - r, yb - r, 0.0), (xa + r, yb - r, 90.0), (xa + r, ya + r, 180.0)):
        for i in range(n + 1):
            a = math.radians(a0 + 90.0 * i / n)
            pts.append((cx + r * math.cos(a), cy + r * math.sin(a)))
    return pts + [pts[0]]


def _inclinar(d, alfa: float, verticais: set, x_lim: float) -> None:
    """Viga inclinada (rampa) no formato da VR3 do escritório (18/11/2026): a elevação desenhada em verdadeira grandeza
    na horizontal é levada à inclinação α. Na VR3 as abscissas são as da projeção (x·cos α) e a altura da viga fica na
    vertical (as faces dos pilares e as linhas auxiliares verticais, a mesma altura em toda a viga): o
    cisalhamento S(x, y) = (x·cos α, y + x·sen α). Os pilares, as linhas das faces, os símbolos dos cortes e o título
    (índices em `verticais`) vão por S com os textos na horizontal. O resto (barras rebatidas com as pernas
    perpendiculares, estribos, textos, cotas) gira rígido de α em volta do ponto que S leva: as barras ficam sobre a
    mesma projeção e os textos a 360° + α (VR3: 353,71° com α = −6,29°). Os cortes, as formas dos estribos e os
    detalhes dos furos (x ≥ `x_lim`, cm de papel) não giram: só acompanham na horizontal o fim da viga."""
    c, sn, m = math.cos(alfa), math.sin(alfa), d.m

    def S(p):
        return (p[0] * c, p[1] + p[0] * sn)

    def rigido(p, a):
        (sx, sy), ux, uy = S(a), p[0] - a[0], p[1] - a[1]
        return (sx + ux * c - uy * sn, sy + ux * sn + uy * c)

    dx = x_lim * m * (c - 1.0)

    def ancora(pts):
        """Início do trecho mais longo (na barra rebatida, o trecho reto, não a perna)."""
        if len(pts) < 2:
            return pts[0]
        k = max(range(len(pts) - 1), key=lambda i: math.dist(pts[i], pts[i + 1]))
        return pts[k]

    for i, o in enumerate(d.objetos):
        alvo = o.primitiva or o.anotacao or o.ferro
        pts = [tuple(q) for q in getattr(alvo, "pontos", None) or []]
        if o.ferro is not None and o.ferro.faixa:          # a faixa do estribo fica sempre na elevação
            f0, f1 = tuple(o.ferro.faixa[0]), tuple(o.ferro.faixa[1])
            o.ferro.faixa = [rigido(f0, f0), rigido(f1, f0)] + list(o.ferro.faixa[2:])
        if not pts:
            continue
        if min(x for x, _y in pts) >= x_lim * m - 1e-9:      # corte, forma, detalhe do furo: só desloca
            alvo.pontos = [(x + dx, y) for x, y in pts]
            if o.ferro is not None and o.ferro.chamada:
                o.ferro.chamada = [o.ferro.chamada[0] + dx, o.ferro.chamada[1]]
            continue
        if i in verticais:
            alvo.pontos = [S(q) for q in pts]
            continue
        a = ancora(pts)
        alvo.pontos = [rigido(q, a) for q in pts]
        if o.primitiva is not None and o.primitiva.tipo == "Arco":
            o.primitiva.inicio += alfa
        if o.anotacao is not None and o.anotacao.tipo == "Texto":
            o.anotacao.angulo += alfa
        if o.ferro is not None and o.ferro.chamada:
            o.ferro.chamada = list(rigido(tuple(o.ferro.chamada), a))


def _referencia_estribo(res, e) -> dict:
    """A exigência do dimensionamento para a faixa (os estribos do vão, `torcao.Estribos`): cm²/cm por ramo, s máximo
    (cm) e bitola máxima (mm); vazio se o vão não tem o trecho de cortante."""
    tr = next((t for t in getattr(res, "cortante", ()) if t.vao == e.vao), None)
    if tr is None:
        return {}
    est = tr.estribos
    meio = (e.s0 + e.s1) / 2.0
    for a, b, _vsd, es in getattr(tr, "faixas", ()):        # CAL.4 (D-1821): a faixa de cortante do trecho
        if a - 1e-6 <= meio <= b + 1e-6:
            est = es
            break
    for a, b, _bw, _h, es in getattr(tr, "subtrechos", ()):        # seção que muda no meio do vão: os estribos do trecho
        if a - 1e-6 <= meio <= b + 1e-6:
            est = es
            break
    return {"por_ramo": float(est.por_ramo), "s_max": float(est.s_max), "phi_max": float(est.phi_max)}


def documento(res, arm: am.ArmacaoViga, nome: str | None = None,
              estribos_no_gabarito: bool = False, sem_calculo: bool = False) -> dd.DocumentoDesenho:
    """Documento "armadura_viga" da viga `res` (`dimensionamento.ResultadoViga`) com a armação `arm` (V.6).
    `estribos_no_gabarito`: as linhas dos estribos também dentro da viga (critério de 18/11/2026). `sem_calculo`
    (D-1013): a viga importada do TQS que o Estructo não dimensionou; `res` serve só à geometria e o editor não recebe
    as exigências do cálculo (estribos e As das seções)."""
    v = _Viga(res, arm)
    d, ent = v.d, v.ent
    nome = nome or ent.nome or ent.viga_id
    v.elevacao()
    # rampa (exemplo VR3 do escritório): a elevação, os pilares, as linhas das faces, os símbolos dos cortes e o título
    # ficam na vertical (`_inclinar`)
    verticais = set(range(len(d.objetos)))
    if estribos_no_gabarito:
        v.estribos_no_gabarito()
    v.barras_na_elevacao()
    v.rebatidas()
    v.estribos()
    v.furos_na_elevacao()
    y_baixo = min(getattr(v, "y_inf_fora", v.y_inf),
                  v.y_inf - PASSO * (max(1, len({id(b) for b in arm.barras if b.face == am.INFERIOR})) - 1
                                     + (1 if any(b.face == am.PELE for b in arm.barras) else 0)))
    apoios = sorted(ent.apoios, key=lambda a: a.s0)
    x_esq = v.X(apoios[0].s0) if apoios else 0.0
    # o corte começa depois da ponta da viga, inclusive do balanço (pedido do Eng. Rodrigo, 18/11/2026: o corte e o
    # estribo caíam sobre o balanço)
    x_dir = max(v.X(apoios[-1].s1) if apoios else 0.0, v.X(ent.s_fim))
    # corte no meio do vão com mais barras (a seção do maior momento positivo do V.5); a letra «A»
    vaos = v.cortes_desenhados()
    x_c = x_dir + DX_CORTE
    desenhados: list = []
    chamadas: list = []                        # [estribo do croqui, centro da chamada, base da última linha]
    _yb = None
    if vaos:
        for corte, letra in vaos:
            n0 = len(d.objetos)
            v.simbolos_corte(corte, letra)
            verticais.update(range(n0, len(d.objetos)))
            xr, _yb, xe = v.corte(corte, letra, x_c, v.H + Y_SUP + 0.1)
            est = next((e for e in arm.estribos if arm.marca(e) == corte.estribo), None)
            proximo = xr + DX_CORTE
            if est is not None:
                y_ch, _y = v.forma_estribo(est, xe, _yb)
                centro, wl = v.chamada_estribo        # a chamada do estribo seguinte (mesma largura) não encosta nesta
                chamadas.append([est, centro, y_ch])
                proximo = max(proximo, centro + wl + 0.8 - (centro - x_c), v.forma_direita + DX_CORTE)
            desenhados += getattr(v, "formas_desenhadas", [est]) if est is not None else [est]
            x_c = proximo
    # posição de estribo sem corte que a mostre (faixa editada no editor, 23/11/2026): a forma ao lado dos cortes.
    # T.10b: viga sem corte (armadura do TQS sem esforços, grelha não resolvida): todas as formas ao lado da elevação
    marcas = {arm.marca(e) for e in desenhados if e is not None}
    for e in arm.estribos:
        # o interno (D-406, D-1768) sai com o externo dele
        if e.suspensao or e.papel == "interno" or arm.marca(e) in marcas or (vaos and not desenhados):
            continue
        interno = v.interno_de(e)
        marcas.update(arm.marca(x) for x in (e, interno) if x is not None)
        # mesma forma de um croqui já desenhado (Eng. Rodrigo, 22/11/2026: «como o estribo mantém a mesma
        # dimensão, apenas adicione o texto da nova faixa abaixo do existente»): só a chamada, embaixo da dele
        igual = next((c for c in chamadas if _mesma_forma(c[0], e)), None)
        if igual is not None:
            for x in (p for p in (e, interno) if p is not None):
                total = sum(q.qtd for q in arm.estribos if arm.marca(q) == arm.marca(x))
                linha = [str(total), f"N{arm.marca(x)}", f"ø {texto_bitola(x.phi)}", f"C={x.comprimento}"]
                igual[2] -= 0.3
                with d.no_conjunto(f"N{arm.marca(x)}"):
                    d.palavras(N_TEXTOS_ARMACAO, linha, (igual[1] - pd.comprimento_linha(linha) / 2, igual[2]))
            continue
        y_ch, _y = v.forma_estribo(e, x_c, _yb)
        centro, wl = v.chamada_estribo
        if interno is not None:                    # outra bitola do mesmo conjunto: só as chamadas, embaixo destas
            chamadas.append([e, centro, y_ch])
        desenhados += getattr(v, "formas_desenhadas", [e])
        # a chamada fica centrada embaixo da forma: a seguinte começa depois dela inteira (V109 do aceite, T.10b)
        x_c = max(x_c + DX_CORTE, centro + wl + 0.8, v.forma_direita + DX_CORTE)
    if vaos or desenhados:
        v.faixas_sem_forma(desenhados)
    # V.6c4b2: «Det. Fk» e, embaixo, «Corte Fk» de cada furo armado, em colunas depois dos cortes da viga (V5)
    for fa in sorted(getattr(arm, "furos", []), key=lambda f: f.s):
        y_det = v.H + Y_SUP + 0.1 + 0.08
        xr_det, yb_det = v.detalhe_furo(fa, x_c, y_det)
        xr_cor = v.corte_furo(fa, x_c + 1.0, yb_det - 4.0)
        x_c = max(xr_det, xr_cor) + 1.5
    # depois dos cortes: as linhas das faces param também nas letras deles e na seção de cada trecho
    if ent.variavel:                       # V40 do escritório: só o nome no título, a seção sobre cada trecho
        n0 = len(d.objetos)
        v.secoes_dos_trechos()
        verticais.update(range(n0, len(d.objetos)))
    v.faces(y_baixo, v.H + FACES_ACIMA + v.y_sup - Y_SUP)
    # o título sobe acima das cotas das pontas soltas da linha de cima (18/11/2026)
    y_tit = max([v.topo_faces + TITULO_ACIMA] + [c[3] + 0.35 for c in v.cotas_pontas])
    n0 = len(d.objetos)
    d.texto(N_TITULO, nome, (x_esq, y_tit), T_TITULO)
    if not ent.variavel:
        secao = f"{_cm(ent.b * 100)}/{_cm(ent.h * 100)}"
        d.texto(N_TEXTOS, secao, (x_esq + pd.largura(nome, T_TITULO) + 0.8, y_tit), T_SECAO)
    verticais.update(range(n0, len(d.objetos)))
    if getattr(arm, "pilares_nascendo", None):
        # D-410 (resposta do Eng. Rodrigo, 18/11/2026): sem estribos extras; a nota abaixo do detalhe
        d.texto(N_NOTAS, "Nota: prever arranques de pilares que nascem nesta viga.",
                (x_esq, v.fundo_faces - 0.6), T_APOIO)
    if abs(getattr(ent, "inclinacao", 0.0)) > 1e-9:
        verticais.update(i for i, o in enumerate(d.objetos) if o.nivel == N_FACES)
        _inclinar(d, ent.inclinacao, verticais, x_dir + 1.2)
    doc = dd.DocumentoDesenho(tipo="armadura_viga", nome=nome, escala=E,
                              niveis=[dd.NivelDesenho(n, t) for n, t in NIVEIS], objetos=d.objetos)
    capa = getattr(ent, "peca", None).acima if getattr(ent, "peca", None) is not None else 0.0
    doc.aplicacao = {"tipo": "viga", "formato": FORMATO_TQS, "escala": E, "escala_corte": S,
                     **({"capa_acima": capa} if capa > 0.0 else {}),        # PRE.6d: o furo se mede do topo da peça
                     "viga_id": ent.viga_id, "posicoes": [asdict(p) for p in arm.posicoes()],
                     "objetos": [o.id for o in doc.objetos],
                     # inserir ferro pela face (pedido do Eng. Rodrigo, 22/11/2026): o contorno, o cobrimento e o estribo
                     # da viga; o ferro desenhado vai para as barras na elevação e a cópia cotada para as armaduras
                     # furo inserido no editor (22/11/2026): y do topo da viga na elevação (m do documento)
                     "elevacao_topo": v.H * d.m,
                     # cota auxiliar ao mover a ponta de um ferro (pedido do Eng. Rodrigo, 24/11/2026 22h41): as faces
                     # dos apoios e o comprimento da viga na elevação (m do documento, x = s)
                     "apoios_elevacao": [{"s0": a.s0, "s1": a.s1, "pilar": a.tipo == "pilar"} for a in ent.apoios],
                     "comprimento_elevacao": ent.comprimento,
                     # V.8a: na viga inclinada o x do desenho é s·cos α (`_inclinar`)
                     **({"inclinacao": ent.inclinacao} if abs(getattr(ent, "inclinacao", 0.0)) > 1e-9 else {}),
                     "insercao": {"cobrimento": v.par.cobrimento, "estribo": v.par.phi_estribo / 1000.0,
                                  "niveis_faces": [N_TEXTOS], "nivel_ferro": N_ELEVACAO, "nivel_copia": N_FERRO},
                     # o furo não corta a armadura longitudinal (pedido de 23/11/2026): a maior bitola de cada face (mm)
                     "phi_faces": {f: max([b.phi for b in arm.barras if b.face == f] or [v.par.phi_long])
                                   for f in (am.SUPERIOR, am.INFERIOR)},
                     # faixas de estribos no editor (pedido de 23/11/2026): trecho (m, x da elevação), bitola e espaçamento
                     # janela da faixa como a do TQS V26 (28/11/2026): ramos, tipo e a referência do cálculo
                     ESTRIBOS_DA_APLICACAO: [{"s0": e.s0, "s1": e.s1, "phi": e.phi, "s": e.s, "aco": arm.aco_de(e),
                                              "ramos": e.ramos, "tipo": "Em C" if e.em_c else "Fechado" if e.fechado
                                              else "Normal", **({} if sem_calculo else _referencia_estribo(res, e))}
                                             for e in arm.estribos if not e.suspensao and e.papel != "interno"],
                     # «Impor bitola» (TQS V26, 28/11/2026): as seções da flexão, a As delas (cm²) e a bitola do cálculo
                     SECOES_DA_APLICACAO: [{"rotulo": sf.rotulo, "as": sf.resultado.as_adotada,
                                            "positivo": not sf.rotulo.startswith("Apoio") and "negativo" not in sf.rotulo,
                                            "phi_calculo": v.par.phi_long} for sf in (() if sem_calculo else res.flexao)
                                           # a viga de coroamento da cortina vem sem cálculo de flexão (29/11/2026)
                                           if getattr(sf, "resultado", None) is not None],
                     # armadura lateral no editor (pedido de 23/11/2026): a pele por marca, para o duplo clique
                     PELE_DA_APLICACAO: [{"marca": arm.marca(b), "s0": b.s0, "s1": b.s1, "phi": b.phi,
                                          "s_acima": b.s_acima, "s_abaixo": b.s_abaixo, "dobra_e": bool(b.gancho_e),
                                          "dobra_d": bool(b.gancho_d), "n_face": b.qtd // 2}
                                         for b in arm.barras if b.face == am.PELE]}
    # P.4e3d2 (23/11/2026): a armação no lugar real para a janela «Ferros em 3D»
    from estructo.colisao import viga_3d
    try:
        doc.aplicacao[MODELO_3D] = viga_3d.modelo(res, arm)
    except Exception as erro:                # o 3D não pode impedir o detalhe: fica o aviso no lugar do modelo
        doc.aplicacao[MODELO_3D] = {"erro": str(erro)[:200]}
    return doc


MODELO_3D = "modelo_3d"


ESTRIBOS_DA_APLICACAO = "estribos"
SECOES_DA_APLICACAO = "secoes_flexao"


def _faixa_do_ferro(a: float, b: float, y: float, e: am.EstriboViga, m: float) -> list:
    """A faixa do ferro do estribo (pontas, espaçamento em m, quantidade). Faixa curta com um estribo só (⌈trecho/s⌉ = 1,
    ao mover a fronteira ou ao criar uma faixa menor que s, 28/11/2026): o estribo no meio dela, numa faixa de
    comprimento nulo, como a `distribuicao.Faixa` exige para uma barra."""
    if e.qtd < 2:
        a = b = (a + b) / 2
    return [(a * m, y * m), (b * m, y * m), e.s / 100.0, e.qtd]
PELE_DA_APLICACAO = "pele"


def _mesma_forma(a: am.EstriboViga, b: am.EstriboViga) -> bool:
    """O croqui de `a` serve para `b`: as mesmas medidas, ramos e tipo (a bitola e o espaçamento podem mudar)."""
    return (abs(a.b - b.b) < 1e-6 and abs(a.h - b.h) < 1e-6 and a.ramos == b.ramos and a.aberto == b.aberto
            and a.fechado == b.fechado and a.em_c == b.em_c and a.papel == b.papel)


def _topo_e_altura(viga, topo: float, s: float) -> tuple[float, float]:
    """(y do topo na elevação, altura) da viga em s (m): D-411 e D-798, a do trecho; `topo` é o do topo mais alto."""
    from estructo.modelo.elementos import trecho_em, trechos_ao_longo
    trechos = trechos_ao_longo(viga)
    _b, h, dfs = trecho_em(trechos, s)
    return topo - (dfs - min(t[3] for t in trechos)), h


def furo_do_retangulo(doc, viga, furos_existentes, a, b, circular: bool = False):
    """Furo da viga (`elementos.FuroViga`) a partir do retângulo desenhado na elevação do detalhe (pedido do Eng.
    Rodrigo, 22/11/2026: inserir furo no editor de armaduras). Na elevação x é a posição ao longo do eixo (m, a partir
    do primeiro ponto) e y = 0 é a face de baixo da seção mais alta; o topo está em `aplicacao["elevacao_topo"]`.
    O furo fica pelo Topo: distância do topo da viga ao topo do furo; o circular usa a largura como diâmetro."""
    from estructo.modelo.elementos import FuroViga
    ap = doc.aplicacao if isinstance(doc.aplicacao, dict) else {}
    topo = ap.get("elevacao_topo")
    if topo is None:
        raise ValueError("o detalhe não é a elevação de uma viga do modelo")
    topo -= ap.get("capa_acima", 0.0)
    x0, x1 = sorted((a[0], b[0]))
    y0, y1 = sorted((a[1], b[1]))
    larg, alt = x1 - x0, y1 - y0
    if larg <= 1e-6 or alt <= 1e-6:
        raise ValueError("o furo precisa de largura e altura")
    if circular:
        d = min(larg, alt)
        yc = (y0 + y1) / 2
        larg, alt, y1 = d, d, yc + d / 2
    topo, h = _topo_e_altura(viga, topo, (x0 + x1) / 2)
    if y1 > topo + 1e-9 or y1 - alt < topo - h - 1e-9:
        raise ValueError("o furo sai da altura da viga")
    # o furo não pode interromper a armadura longitudinal (pedido do Eng. Rodrigo, 23/11/2026; 13.2.5.1 d): a 1ª
    # camada ocupa c + φt + φ a partir de cada face
    ins, phis = ap.get("insercao") or {}, ap.get("phi_faces") or {}
    if ins:
        base = float(ins.get("cobrimento", 0.0)) + float(ins.get("estribo", 0.0))
        for face, folga in (("superior", topo - y1), ("inferior", y1 - alt - (topo - h))):
            lim = base + float(phis.get(face, 0.0)) / 1000.0
            if folga < lim - 1e-9:
                raise ValueError(f"o furo corta a armadura longitudinal {face} (fica a {folga * 100:.1f} cm da face; "
                                 f"a armadura ocupa {lim * 100:.1f} cm)".replace(".", ","))
    usados = {f.nome for f in furos_existentes}
    k = 1
    while f"F{k}" in usados:
        k += 1
    return FuroViga(nome=f"F{k}", viga_id=viga.id, posicao=round((x0 + x1) / 2, 4),
                    formato="Circular" if circular else "Retangular", largura=round(larg, 4), altura=round(alt, 4),
                    referencia="Topo", distancia=round(topo - y1, 4))


def retangulo_do_furo(doc, viga, furo) -> tuple[float, float, float, float]:
    """(x0, y0, x1, y1) do furo na elevação do detalhe (m do documento), como o `furo_do_retangulo` o leu."""
    ap = doc.aplicacao or {}
    topo, h = _topo_e_altura(viga, ap.get("elevacao_topo", viga.h) - ap.get("capa_acima", 0.0), furo.posicao)
    a = furo.altura_efetiva()
    y1 = topo - furo.profundidade_topo(h)
    return furo.posicao - furo.largura / 2, y1 - a, furo.posicao + furo.largura / 2, y1


def forma_estribo_normal(x0: float, y0: float, w: float, h: float) -> list:
    """O croqui do estribo normal do escritório (gancho em cima à esquerda, a perna de cima inclinada), canto de baixo
    à esquerda em (x0, y0); também o do «Estribo» desenhado no editor (pedido do Eng. Rodrigo, 24/11/2026)."""
    y1, x1 = y0 + h, x0 + w
    wg = min(w, 0.4)
    g = min(0.35 * wg, 0.14)
    return [(x0 + g, y1), (x0, y1), (x0, y0), (x1, y0), (x1, y1),
            (x0 + 0.065 * wg, y1 + 0.35 * wg), (x0 - 0.06 * wg, y1 + 0.02)]


def furo_no_ponto(doc, viga, furos, ponto, margem: float = 0.05):
    """O furo da viga cujo retângulo na elevação contém o ponto (com `margem`, m); o mais perto do centro."""
    achados = []
    for f in furos:
        if f.viga_id != viga.id:
            continue
        x0, y0, x1, y1 = retangulo_do_furo(doc, viga, f)
        if x0 - margem <= ponto[0] <= x1 + margem and y0 - margem <= ponto[1] <= y1 + margem:
            achados.append((abs(ponto[0] - (x0 + x1) / 2) + abs(ponto[1] - (y0 + y1) / 2), f))
    return min(achados, key=lambda t: t[0])[1] if achados else None
