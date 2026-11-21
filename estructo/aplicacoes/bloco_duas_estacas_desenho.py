"""D-429 (Eng. Rodrigo, 21/11/2026: «Prancha 007 (BE25)»; «faça a comparação lado a lado com o BE25 para que o
detalhamento fique idêntico»): documento de desenho da armação do bloco de 2 estacas no arranjo do BE25 da prancha 007
do escritório (DXF só na pasta privada do projeto, nunca no repositório). Sem Qt.

Arranjo medido no DXF do BE25 (cm de papel em 1:25):
- título, «(ESCALA 1:25)» e «PLANTA» como os outros blocos;
- planta: forma, pilar, estacas, o anel da pele (N1) desenhado por dentro da forma, a faixa dos estribos «9 N4 C/20»
  em cima, as faixas «4 N2» (tirante, sem espaçamento) e «4 N3 C/20» (superior) à esquerda, a do tirante mais perto da
  forma; cotas totais; marcas: A-A na linha das estacas, B-B pelo eixo do pilar;
- à direita da planta, o croqui do anel da pele (N1) com o lado do fecho inclinado e a chamada embaixo;
- CORTE A-A: tirante em U com os cantos arredondados, superior com as pernas curtas, estribos cortados (círculos em
  cima e embaixo, um por estribo), pele cortada nas faces, faixa da pele «5 N1 C/15» à esquerda, cotas da altura e do
  lastro à direita, entre as estacas embaixo e do pilar em cima;
- CORTE B-B: o estribo e as barras como na seção do detalhe de vigas (pedido do Eng. Rodrigo, 21/11/2026: «a
  representação deve ser idêntica à que é feita em vigas, incluindo o estilo das linhas de chamada»): estribo com os
  cantos no raio de dobra real, barras em círculo cheio de 1 mm tangentes por dentro dele, a pele por fora, chamadas
  «4 ø 16» com linha tracejada e «5x2 ø 6.3» com as linhas convergindo; faixa da pele à esquerda e as cotas à direita;
- croquis: o superior (N3) e o tirante (N2) embaixo do A-A, o estribo (N4) embaixo do B-B, todos com a chamada
  embaixo, numa linha (como o BE25), a medida do trecho reto em cima e as pernas ao lado.

Regras das outras frentes que valem aqui (e prevalecem sobre a prancha): sem linha do topo do bloco no trecho do pilar
cortado, pilar além do plano em vista, arranques tracejados com «PREVER ARRANQUES», círculos das barras cortadas no
A-A vazados de ~0,9 mm com linha de 0,20 mm e tangentes às linhas dos ferros, faixas com o tique inclinado do formato
do escritório, contorno e ferros 0,35 mm, textos em Romans, tabela só na folha. Coordenadas em m, origem no centro do
bloco em planta.
"""
from __future__ import annotations

import math
from dataclasses import asdict

from estructo.aplicacoes import bloco_desenho as bd
from estructo.desenho import documento as dd
from estructo.desenho.ferro_desenho import AFASTAMENTO_TEXTO_MM, FORMATO_ESCRITORIO, Ferro, tique
from estructo.desenho.ferros import texto_bitola
from estructo.fundacoes.blocos import armacao as ar
from estructo.fundacoes.blocos.contrato import Bloco, bloco_para_dict
from estructo.modelo.elementos import DesenhoPlanta

# seção transversal como a do detalhe de vigas (viga_desenho.corte): nomes dos níveis iguais aos de lá (a camada, a
# cor e o tipo de linha vêm do nome, `saida_folha`), números livres na faixa dos blocos
N_EST_SECAO, N_PONTOS, N_CHAMADA_SECAO, N_TEXTOS_ARMACAO = 230, 239, 241, 229   # 240: «2X» (indicacoes)
NIVEIS = bd.NIVEIS + ((N_EST_SECAO, "Estribo na seção"), (N_PONTOS, "Barras cortadas no corte"),
                      (N_CHAMADA_SECAO, "Indicação da cota da ponta (tracejada TQS)"),
                      (N_TEXTOS_ARMACAO, "Textos de armação"))
R_PONTO_MM, PENA_MM = 0.5, 0.35          # viga_desenho R_PONTO e a pena do estribo: barra cheia de 1 mm, tangente
ROT_DX_MM, ROT_BASE_MM, T_ROT_MM = 3.6, 0.9, 1.8    # viga_desenho ROT_CORTE_DX, ROT_CORTE_BASE e T_ROT_CORTE (mm)
FAIXA_PERTO_T, FAIXA_LONGE_T = 1.1, 3.3  # BE25: faixas a 2,2 e 6,6 mm de papel da forma
FAIXA_CORTE_T = 1.65                     # BE25: faixa da pele a 3,3 mm à esquerda do corte


def _pino_cm(phi: float) -> float:
    return ar._pino(phi, "50A")


class _Duas(bd._Desenho):
    """Bloco de 2 estacas (D-429): as peças «anel pele», «faixa x» (tirante), «superior x» e «estribo
    transversal»."""

    def __init__(self, bloco: Bloco, arm: ar.ArmacaoBloco, escala: int):
        super().__init__(bloco, arm, escala, 4)
        p = self.pecas
        self.pele, self.tir, self.sup, self.est = (p["anel pele"], p["faixa x"], p["superior x"],
                                                    p["estribo transversal"])
        b = bloco
        x0, y0, x1, y1 = bd._caixa_bloco(b)
        self.caixa = (x0, y0, x1, y1)
        c, emb = b.cobrimento, b.embutimento
        fp, ft, fs, fe = (q.bitola / 1000.0 for q in (self.pele, self.tir, self.sup, self.est))
        self.fp, self.ft, self.fs, self.fe = fp, ft, fs, fe
        self.b_e, self.h_e = self.est.trechos[0] / 100.0, self.est.trechos[1] / 100.0
        self.cx, self.cy = (x0 + x1) / 2.0, (y0 + y1) / 2.0
        # geometria real (m) das peças, a mesma da colocação 3D (`colisao.colocacao.barras_bloco`)
        self.x_perna_t = (x1 - x0) / 2.0 - c - fp - ft / 2.0            # eixo das pernas do tirante, do centro
        self.x_perna_s = self.x_perna_t - (ft + fs) / 2.0                # pernas do superior por dentro das do tirante
        self.z_t = emb + fe + ft / 2.0                                   # eixo do tirante sobre o ramo de baixo
        self.z_s = emb + self.h_e - fe - fs / 2.0                        # eixo do superior sob o ramo de cima
        self.z_pele = [b.altura - c - fp / 2.0 - k * (self.pele.espacamento_cm or 15) / 100.0
                       for k in range(self.pele.quantidade)]

    def xs_estribos(self) -> list:
        """Eixos dos estribos ao longo de x: por igual entre as pernas do tirante (por dentro delas), espaçamento ≤ s."""
        n = self.est.quantidade
        a = self.x_perna_t - self.ft / 2.0 - self.fe / 2.0
        return [self.cx - a + (2 * a * i / (n - 1) if n > 1 else a) for i in range(n)]

    # ------------------------------------------------------------------ planta
    def planta2(self) -> None:
        f, t, b = self.f, self.t, self.b
        x0, y0, x1, y1 = self.caixa
        c = b.cobrimento
        f.prim(bd.N_FORMA, "Polilinha", list(b.contorno), fechada=True)
        bd.pilares_planta(f, b)
        for e in b.estacas:
            r = e.diametro / 2
            f.prim(bd.N_ESTACA, "Círculo", [(e.x, e.y)], raio=r)
            f.prim(bd.N_EIXO, "Linha", [(e.x - 1.3 * r, e.y), (e.x + 1.3 * r, e.y)])
            f.prim(bd.N_EIXO, "Linha", [(e.x, e.y + 1.3 * r), (e.x, e.y - 1.3 * r)])
        # o anel da pele em planta, por dentro da forma (BE25: FERRO a 3 cm da face)
        o = c + self.fp / 2.0
        f.prim(bd.N_BARRA_PLANTA, "Polilinha", [(x0 + o, y0 + o), (x1 - o, y0 + o), (x1 - o, y1 - o),
                                                (x0 + o, y1 - o)], fechada=True)
        f.cota((x0, y0), (x1, y0), (0.0, -1.0), 1.6 * t, x1 - x0)
        f.cota((x1, y0), (x1, y1), (1.0, 0.0), 1.6 * t, y1 - y0)
        # faixas: estribos em cima (com o croqui do N4); à esquerda o tirante (perto) e o superior (longe)
        s_e = (self.est.espacamento_cm or 20) / 100.0
        self.faixa_est = [(x0 + c, y1 + FAIXA_PERTO_T * t), (x1 - c, y1 + FAIXA_PERTO_T * t), s_e,
                          self.est.quantidade]
        s_s = (self.sup.espacamento_cm or 20) / 100.0
        self.faixa_sup = [(x0 - FAIXA_LONGE_T * t, y0 + c), (x0 - FAIXA_LONGE_T * t, y1 - c), s_s,
                          self.sup.quantidade]
        self._faixa_texto((x0 - FAIXA_PERTO_T * t, y0 + c), (x0 - FAIXA_PERTO_T * t, y1 - c),
                          f"{self.tir.quantidade} N{self.tir.marca}")
        self._marcas2(x0, y0, x1, y1)

    def _faixa_texto(self, a, b, texto: str) -> None:
        """Faixa desenhada à parte (sem o ferro): linha, tiques do formato do escritório e o texto do lado de fora
        (à esquerda da linha vertical, em cima da horizontal), como `ferro_desenho.representacao`."""
        f = self.f
        f.prim(bd.N_COTA, "Linha", [a, b])
        u = ((b[0] - a[0]), (b[1] - a[1]))
        n = math.hypot(*u)
        u = (u[0] / n, u[1] / n)
        for p in (a, b):
            f.prim(bd.N_COTA, "Linha", list(tique(p, u, f.mm)))
        vertical = abs(u[0]) < 1e-9
        d = (AFASTAMENTO_TEXTO_MM + bd.TEXTO_MM / 2) * f.mm
        meio = ((a[0] + b[0]) / 2 - (d if vertical else 0.0), (a[1] + b[1]) / 2 + (0.0 if vertical else d))
        f.texto(bd.N_COTA, texto, meio, angulo=math.pi / 2 if vertical else 0.0)

    def _marcas2(self, x0, y0, x1, y1) -> None:
        """A-A na linha das estacas (vista de baixo), B-B pelo eixo do pilar (vista da direita), como o BE25; o traço e
        a letra no estilo dos outros blocos (`bloco_desenho._marcas`)."""
        f, t = self.f, self.t
        yc, xc = self.b.estacas[0].y, self.b.pilares[0].x
        self.v_a, self.v_b = yc, xc
        for xa, xb in ((x0 - 7.0 * t, x0 - 5.4 * t), (x1 + 4.0 * t, x1 + 5.6 * t)):
            f.prim(bd.N_CORTE, "Linha", [(xa, yc), (xb, yc)])
            f.prim(bd.N_CORTE, "Linha", [(xa, yc), (xa, yc - 0.8 * t)])
            f.texto(bd.N_CORTE, "A", ((xa + xb) / 2, yc + 0.9 * t), altura_mm=bd.TITULO_MM)
        for ya, yb in ((y0 - 5.6 * t, y0 - 4.0 * t), (y1 + 5.4 * t, y1 + 7.0 * t)):
            f.prim(bd.N_CORTE, "Linha", [(xc, ya), (xc, yb)])
            f.prim(bd.N_CORTE, "Linha", [(xc, ya), (xc + 0.8 * t, ya)])
            f.texto(bd.N_CORTE, "B", (xc - 0.9 * t, (ya + yb) / 2), altura_mm=bd.TITULO_MM, angulo=math.pi / 2)

    # ------------------------------------------------------------------ cortes
    def corte_a(self) -> list:
        """CORTE A-A, ao longo de x pela linha das estacas (u = x, z da base do bloco)."""
        f, t, b = self.f, self.t, self.b
        n0 = len(f.objetos)
        x0, _y0, x1, _y1 = self.caixa
        h = b.altura
        trechos, topo = self._forma_e_pilar("x", self.v_a, x0, x1)
        self._estacas_no_corte("x", self.v_a, x0, x1)
        cx = self.cx
        # tirante (N2): U com os cantos no raio de dobra (eixo: D/2 + ø/2, Tabela 9.1), pernas até a medida da peça
        perna_t = self.tir.trechos[0] / 100.0
        r_t = (_pino_cm(self.tir.bitola) / 2.0 + self.tir.bitola / 20.0) / 100.0
        topo_t = self.z_t - self.ft / 2.0 + perna_t
        f.prim(bd.N_FERRO, "Polilinha", _u_arredondado(cx - self.x_perna_t, self.z_t, cx + self.x_perna_t, topo_t,
                                                        r_t))
        # superior (N3): pernas curtas para baixo, cantos vivos (BE25)
        perna_s = self.sup.trechos[0] / 100.0
        ponta_s = self.z_s + self.fs / 2.0 - perna_s
        f.prim(bd.N_FERRO, "Polilinha", [(cx - self.x_perna_s, ponta_s), (cx - self.x_perna_s, self.z_s),
                                         (cx + self.x_perna_s, self.z_s), (cx + self.x_perna_s, ponta_s)])
        # estribos cortados: um círculo por estribo embaixo do tirante e em cima do superior, tangentes às linhas e
        # por dentro das pernas do tirante (sem sobrepor linha, regra das sapatas de 20/11/2026)
        r_e = self._r(self.est.bitola)
        xs = self.xs_estribos()
        lim = self.x_perna_t - self.ft / 2.0 - r_e
        xs = [cx + max(-lim, min(lim, x - cx)) for x in xs]
        if len(xs) > 1:
            xs = [xs[0] + (xs[-1] - xs[0]) * i / (len(xs) - 1) for i in range(len(xs))]
        for x in xs:
            self._ponto(x, self.z_t - self.ft / 2.0 - r_e, self.est.bitola)
            self._ponto(x, self.z_s + self.fs / 2.0 + r_e, self.est.bitola)
        # pele cortada nas faces, por fora das pernas do tirante e tangente a elas
        r_p = self._r(self.pele.bitola)
        for z in self.z_pele:
            for s in (-1.0, 1.0):
                self._ponto(cx + s * (self.x_perna_t + self.ft / 2.0 + r_p), z, self.pele.bitola)
        self.faixa_pele = [(x0 - FAIXA_CORTE_T * t, 0.0), (x0 - FAIXA_CORTE_T * t, h),
                           (self.pele.espacamento_cm or 15) / 100.0, self.pele.quantidade]
        if "arranque" not in self.pecas:
            self._arranques(trechos, topo, self.z_t + self.ft / 2.0)
        # cotas à direita: a altura e o lastro (BE25: «70» e «5»)
        f.cota((x1, -bd.LASTRO), (x1, 0.0), (1.0, 0.0), 1.6 * t, bd.LASTRO)
        f.cota((x1, 0.0), (x1, h), (1.0, 0.0), 1.6 * t, h)
        return f.objetos[n0:]

    def corte_b(self) -> list:
        """CORTE B-B, ao longo de y pelo eixo do pilar (u = y): estribo e barras como a seção de vigas."""
        f, t, b = self.f, self.t, self.b
        n0 = len(f.objetos)
        _x0, y0, _x1, y1 = self.caixa
        h, emb = b.altura, b.embutimento
        trechos, topo = self._forma_e_pilar("y", self.v_b, y0, y1)
        self._estacas_no_corte("y", self.v_b, y0, y1, vista=True)
        mm = f.mm
        cy = self.cy
        # estribo: cantos no raio de dobra real (pino da NBR 6118:2023 Tabela 9.2: D = 3·Øt até 10 mm, 5·Øt acima;
        # raio no eixo = D/2 + Øt/2), como viga_desenho.corte
        from estructo.aplicacoes.viga_desenho import _retangulo_arredondado
        phi = self.est.bitola
        rc = ((3.0 if phi <= 10.0 + 1e-9 else 5.0) * phi / 2.0 + phi / 2.0) / 1000.0
        e0, e1 = cy - self.b_e / 2.0 + self.fe / 2.0, cy + self.b_e / 2.0 - self.fe / 2.0
        ze0, ze1 = emb + self.fe / 2.0, emb + self.h_e - self.fe / 2.0
        f.prim(N_EST_SECAO, "Polilinha", _retangulo_arredondado(e0, ze0, e1, ze1, rc), fechada=True)
        rr = (PENA_MM / 2.0 + R_PONTO_MM) * mm         # centro da barra da quina: meia pena + o raio do ponto
        pontos = {"tirante": [], "superior": [], "pele": []}
        for chave, peca, z in (("tirante", self.tir, ze0 + rr), ("superior", self.sup, ze1 - rr)):
            n = peca.quantidade
            for i in range(n):
                u = e0 + rr + ((e1 - e0 - 2 * rr) * i / (n - 1) if n > 1 else (e1 - e0) / 2 - rr)
                self._ponto_cheio((u, z))
                pontos[chave].append((u, z))
        for z in self.z_pele:                           # a pele por fora do estribo, tangente a ele
            for u in (e0 - rr, e1 + rr):
                self._ponto_cheio((u, z))
                pontos["pele"].append((u, z))
        if "arranque" not in self.pecas:
            self._arranques(trechos, topo, ze0 + rr + R_PONTO_MM * mm)
        self._chamadas_secao(pontos, y1)
        # faixa da pele à esquerda (BE25: «5 N1 C/15» também no B-B) e as cotas à direita, depois das chamadas
        self._faixa_texto((y0 - FAIXA_CORTE_T * t, 0.0), (y0 - FAIXA_CORTE_T * t, h),
                          f"{self.pele.quantidade} N{self.pele.marca} C/{self.pele.espacamento_cm}")
        xc = self.f.caixa(f.objetos[n0:])[2] + 1.0 * t      # a Romans é mais larga que a estimativa da caixa
        f.cota((xc, -bd.LASTRO), (xc, 0.0), (1.0, 0.0), 1.6 * t, bd.LASTRO)
        f.cota((xc, 0.0), (xc, h), (1.0, 0.0), 1.6 * t, h)
        return f.objetos[n0:]

    def _ponto_cheio(self, centro) -> None:
        """Barra cortada como na seção da viga: círculo cheio de 1 mm de papel (viga_desenho, R_PONTO)."""
        f = self.f
        r = R_PONTO_MM * f.mm
        f.prim(N_PONTOS, "Círculo", [centro], raio=r)
        f.objetos.append(dd.ObjetoDesenho(nivel=N_PONTOS, anotacao=DesenhoPlanta(
            tipo="Hachura", pontos=[(centro[0] + r * math.cos(math.radians(a)),
                                     centro[1] + r * math.sin(math.radians(a))) for a in range(0, 360, 45)],
            padrao_hachura="Sólida")))

    def _chamadas_secao(self, pontos: dict, x_face: float) -> None:
        """Chamadas como no corte de vigas (viga_desenho.corte): «4 ø 16» à direita da seção, base 0,9 mm abaixo do
        centro da barra, linha tracejada (ESTILO_TQS_0002, INDICACAO) do centro da barra da direita até 0,9 mm antes do
        texto; a pele «5x2 ø 6.3» com as linhas das barras da face direita convergindo num ponto antes do texto."""
        f = self.f
        mm = f.mm
        xr = x_face + ROT_DX_MM * mm

        def texto(palavras: list, base: float) -> None:
            x = xr                                 # uma palavra por TEXT, como no corte de vigas
            for w in palavras:
                f.objetos.append(dd.ObjetoDesenho(nivel=N_TEXTOS_ARMACAO, anotacao=DesenhoPlanta(
                    tipo="Texto", pontos=[(x, base)], texto=w, altura_texto=T_ROT_MM, angulo=0.0, fonte="Romans")))
                x += T_ROT_MM * mm * (len(w) + 1)
        dir_ = sorted((p for p in pontos["pele"] if p[0] > self.cy), key=lambda p: p[1])
        if dir_:
            ym = (dir_[0][1] + dir_[-1][1]) / 2.0
            for u, z in dir_:
                f.prim(N_CHAMADA_SECAO, "Linha", [(u, z), (xr - 1.1 * mm, ym)])
            texto([f"{len(dir_)}x2", f"ø {texto_bitola(self.pele.bitola)}"], ym - ROT_BASE_MM * mm)
        for chave, peca in (("tirante", self.tir), ("superior", self.sup)):
            if pontos[chave]:
                u, z = max(pontos[chave])
                f.prim(N_CHAMADA_SECAO, "Linha", [(u, z), (xr - ROT_BASE_MM * mm, z)])
                texto([str(len(pontos[chave])), f"ø {texto_bitola(peca.bitola)}"], z - ROT_BASE_MM * mm)

    # ------------------------------------------------------------------ croquis
    def croqui_u(self, peca: ar.Peca, para_cima: bool, faixa=None, arredondado: bool = False) -> list:
        """Dobra do U como o BE25: medida do reto em cima da linha, pernas ao lado, chamada numa linha embaixo."""
        f, t = self.f, self.t
        n0 = len(f.objetos)
        perna, reto = peca.trechos[0] / 100.0, peca.trechos[1] / 100.0
        pts = bd._u(reto, perna, para_cima)
        base = 0.0 if para_cima else -perna            # a linha mais baixa do croqui
        f.objetos.append(dd.ObjetoDesenho(nivel=bd.N_FERRO, ferro=Ferro(
            pontos=pts, bitola=peca.bitola, aco="50A", marca=peca.marca, faixa=faixa,
            quantidade=1 if faixa else peca.quantidade, comprimento_cm=peca.comprimento_cm,
            arcos=None if arredondado else [], chamada=[reto / 2.0, base - 0.4 * t], chamada_uma_linha=True)))
        f.texto(bd.N_COTA, str(peca.trechos[1]), (reto / 2.0, 0.6 * t))
        for u in (-0.6 * t, reto + 0.6 * t):
            f.texto(bd.N_COTA, str(peca.trechos[0]), (u, (1 if para_cima else -1) * perna / 2.0), angulo=math.pi / 2)
        return f.objetos[n0:]

    def croqui_fechado(self, peca: ar.Peca, faixa) -> list:
        """Estribo e anel da pele como o BE25: retângulo de medidas a × b com o lado esquerdo do fecho inclinado
        (`bloco_desenho._Desenho.estribo`, «esquerda»), chamada numa linha embaixo."""
        novos = self.estribo(peca, peca.trechos[0], peca.trechos[1], faixa=faixa, inclinar="esquerda")
        fe = next(o.ferro for o in novos if o.ferro is not None)
        fe.chamada = [peca.trechos[0] / 200.0, -0.4 * self.t]
        fe.chamada_uma_linha = True
        # o croqui do BE25 não desenha os ganchos a 135°, mas o C da peça os soma: a conferência não mede pelo eixo
        fe.esquematico = True
        return novos


def _u_arredondado(xa: float, za: float, xb: float, zb: float, r: float, n: int = 8) -> list:
    """U de pernas em xa e xb, de zb até o fundo em za, com os dois cantos em arco de raio r (eixo)."""
    r = max(0.0, min(r, (xb - xa) / 2, (zb - za) / 2))
    pts = [(xa, zb)]
    for cx, cz, a0 in ((xa + r, za + r, 180.0), (xb - r, za + r, 270.0)):
        for i in range(n + 1):
            a = math.radians(a0 + 90.0 * i / n)
            pts.append((cx + r * math.cos(a), cz + r * math.sin(a)))
    return pts + [(xb, zb)]


def _mover(objetos: list, dx: float, dy: float) -> None:
    """Translada o croqui com a posição da chamada dele (a faixa fica onde está, na planta ou no corte)."""
    for o in objetos:
        if o.ferro is not None and o.ferro.chamada is not None:
            o.ferro.chamada = [o.ferro.chamada[0] + dx, o.ferro.chamada[1] + dy]
    bd._mover(objetos, dx, dy)


CHAMADA_T = 1.6              # altura da chamada embaixo do croqui (fora da caixa do ferro), em t


def documento(bloco: Bloco, arm: ar.ArmacaoBloco, escala: int = bd.ESCALA) -> dd.DocumentoDesenho:
    """Documento "armadura_fundacao" do bloco de 2 estacas no arranjo do BE25 da prancha 007 (D-429)."""
    d = _Duas(bloco, arm, escala)
    f, t = d.f, d.t
    vao = bd.VAO * t
    d.planta2()
    planta = f.caixa()

    n_aa = len(f.objetos)
    aa = d.corte_a()
    cx = f.caixa(aa)
    dy = planta[1] - 2.5 * vao - cx[3]
    dx_aa = planta[0] - cx[0] + 2.0 * t
    bd._mover_corte(aa, dx_aa, dy)
    faixa_pele = [(d.faixa_pele[0][0] + dx_aa, d.faixa_pele[0][1] + dy),
                  (d.faixa_pele[1][0] + dx_aa, d.faixa_pele[1][1] + dy)] + d.faixa_pele[2:]
    caixa_aa = f.caixa(f.objetos[n_aa:])
    f.texto(bd.N_VISTAS, "CORTE  A - A", (caixa_aa[0], caixa_aa[3] + 2.5 * t), altura_mm=bd.TITULO_MM,
            alinhar="esquerda")

    n_bb = len(f.objetos)
    bb = d.corte_b()
    cx = f.caixa(bb)
    bd._mover_corte(bb, caixa_aa[2] + vao - cx[0], dy)
    caixa_bb = f.caixa(f.objetos[n_bb:])
    f.texto(bd.N_VISTAS, "CORTE  B - B", (caixa_bb[0], caixa_bb[3] + 2.5 * t), altura_mm=bd.TITULO_MM,
            alinhar="esquerda")

    # croqui do anel da pele à direita da planta (a faixa dele é a do CORTE A-A)
    novos = d.croqui_fechado(d.pele, faixa_pele)
    c = f.caixa(novos)
    _mover(novos, max(caixa_bb[0], planta[2] + vao) - c[0], planta[3] - c[3])

    # embaixo do A-A: o superior (com a faixa da planta) e o tirante; embaixo do B-B: o estribo (faixa da planta)
    baixo = caixa_aa[1] - vao
    for peca, cima, faixa, arred in ((d.sup, False, d.faixa_sup, False), (d.tir, True, None, True)):
        novos = d.croqui_u(peca, cima, faixa=faixa, arredondado=arred)
        c = f.caixa(novos)
        _mover(novos, (caixa_aa[0] + caixa_aa[2]) / 2 - (c[0] + c[2]) / 2, baixo - c[3])
        baixo = f.caixa(novos)[1] - CHAMADA_T * t - vao
    novos = d.croqui_fechado(d.est, d.faixa_est)
    c = f.caixa(novos)
    _mover(novos, caixa_bb[0] - c[0] + 2.0 * t, caixa_bb[1] - vao - c[3])

    y1 = f.caixa()[3]
    f.texto(bd.N_VISTAS, "PLANTA", (planta[0], y1 + 1.5 * t), altura_mm=bd.TITULO_MM, alinhar="esquerda")
    f.texto(bd.N_VISTAS, f"(ESCALA 1:{escala})", (planta[0], y1 + 4.5 * t), altura_mm=bd.TITULO_MM,
            alinhar="esquerda")
    f.texto(bd.N_TITULO, bloco.id, (planta[0], y1 + 7.0 * t), altura_mm=bd.NOME_MM, alinhar="esquerda")
    doc = dd.DocumentoDesenho(tipo="armadura_fundacao", nome=bloco.id, escala=escala,
                              niveis=[dd.NivelDesenho(n, nome) for n, nome in NIVEIS], objetos=f.objetos)
    doc.aplicacao = {"tipo": "bloco", "formato": FORMATO_ESCRITORIO, "escala": escala, "arranjo": "duas estacas",
                     "dados": bloco_para_dict(bloco), "pecas": [asdict(p) for p in arm.pecas],
                     "folgas_3d": arm.folgas_3d, "objetos": [o.id for o in doc.objetos]}
    return doc

