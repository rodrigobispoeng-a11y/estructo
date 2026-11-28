"""Q.9b: documento de desenho da armação do bloco sobre estacas, no modelo do escritório. Sem Qt.

O arranjo é o do modelo de armação de blocos enviado pelo Eng. Rodrigo em 14/11/2026 (DXF guardado só na pasta privada
do projeto, nunca no repositório):
- título com o nome do bloco e "(ESCALA 1:25)"; "PLANTA" em cima;
- planta: forma, pilar, estacas com o eixo em cruz, as faixas de distribuição das malhas fora da forma (paralelas a y
  em cima, paralelas a x à esquerda; a superior mais perto da forma, a inferior por fora), as cotas totais e as
  marcas dos cortes A e B; à direita da planta, a dobra da pele;
- CORTE A-A (ao longo de x) e CORTE B-B (ao longo de y) lado a lado, embaixo da planta: forma, toco do pilar, cabeças
  das estacas, malhas em vista (U) e cortadas (pontos), pele cortada nas faces, faixa da pele (2x3 N1 C/20) à esquerda,
  cotas da altura e do embutimento à direita, do pilar em cima e das estacas embaixo;
- dobras: embaixo do A-A, a malha superior paralela a x e a inferior; embaixo do B-B, a superior paralela a y e a
  inferior; à direita, o arranque (reto, em pé) e o estribo do arranque;
- sem tabela de ferros e sem notas no detalhe: a tabela é a geral da folha (decisão do Eng. Rodrigo, 14/11/2026).

Cada posição é um `Ferro` (as tabelas, o resumo e a conferência saem dos ferros, como em todo documento da Fase P), com
o comprimento declarado pela solução de barras (`blocos.armacao`, regras do modelo, D-249) e a faixa de distribuição
na planta (ou no corte, para a pele). Textos no formato do escritório (`ferro_desenho.FORMATO_ESCRITORIO`): ponto
decimal e chamada completa. Coordenadas em m, origem no centro do bloco em planta.

Níveis pelas camadas do modelo (os nomes COTAS e VIGAS vêm da tabela de conversão do escritório na exportação):
216 forma, 220 barras em vista e ferros, 221 cotas e faixas, 222 título, 224 barras cortadas, 225 marcas de corte,
226 círculos das barras cortadas, 231 estacas.
"""
from __future__ import annotations

from estructo.desenho.titulos import TITULO_DETALHE_MM
import math
from functools import wraps
from dataclasses import asdict

from estructo.aplicacoes import sapata_desenho as sd
from estructo.desenho import documento as dd
from estructo.desenho import tipos_ferro as tf
from estructo.desenho.ferro_desenho import AFASTAMENTO_TEXTO_MM, FORMATO_ESCRITORIO, Ferro
from estructo.fundacoes.blocos import armacao as ar
from estructo.fundacoes.blocos.contrato import Bloco, bloco_para_dict

N_FORMA, N_FERRO, N_COTA, N_TITULO = 216, 220, 221, 222
N_BARRA_CORTE, N_CORTE, N_CIRCULO, N_ESTACA = 224, 225, 226, 231
N_PILAR, N_EIXO, N_VISTAS = 233, 234, 235
N_LASTRO = 232
N_EIXO_CORTE, N_CABECA, N_ESTACA_CORTE = 236, 237, 238
N_BARRA_PLANTA, N_ANEL_PELE = 223, 227
N_EIXO_PILAR = 228
N_LEQUE = 243                     # leques das marcas das camadas do tirante (ponto TQS, ESTILO_TQS_0002, 21/11/2026)
N_ARRANQUE = 212                  # o mesmo nível dos arranques da sapata (pedido do Eng. Rodrigo de 21/11/2026)
COTA_PILAR_MM = 4.4               # BE25: a cota do pilar 4,4 mm acima da quebra (21/11/2026, todos os blocos)
ESTACA_ABAIXO_MM = 5.0            # BE25: estaca 5 mm de papel abaixo do lastro nos cortes (todos os blocos)
LASTRO = 0.05                     # m, lastro de concreto magro sob o bloco (cota "5" do modelo e da prancha 005)
# Q.9e1: os nomes dão a categoria das camadas do escritório na folha (`saida_folha.categoria_do_nivel`, referência
# 005): Armaduras → FERRO, Barras cortadas e Círculos → LINHACOTA, Eixos e Lastro → INDICACAO, Pilar → contorno em
# TEXTARM e hachura em HACHURA (por baixo do contorno), Título (o nome do bloco) → TITULOS, o resto (inclusive PLANTA,
# CORTE e a escala, em TEXTARM no modelo) → TEXTARM
NIVEIS = ((N_FORMA, "Forma"), (N_FERRO, "Armaduras"), (N_COTA, "Cotas"), (N_TITULO, "Título"),
          (N_BARRA_CORTE, "Barras cortadas"), (N_CORTE, "Marcas de corte"),
          (N_CIRCULO, "Círculos das barras cortadas do bloco"),
          (N_ESTACA, "Estacas (tracejada)"), (N_PILAR, "Pilar"), (N_EIXO, "Eixos das estacas (traço-ponto)"),
          (N_VISTAS, "Títulos das vistas"), (N_LASTRO, "Lastro"),
          (N_EIXO_CORTE, "Eixos das estacas no corte (traço-ponto)"),
          (N_CABECA, "Cabeça embutida das estacas (tracejada)"), (N_ESTACA_CORTE, "Estacas no corte"),
          (N_BARRA_PLANTA, "Barras em planta"), (N_ANEL_PELE, "Armaduras: 2º U da pele"),
          (N_EIXO_PILAR, "Eixo do pilar no corte (tracejada)"),
          # Eng. Rodrigo (21/11/2026): o pilar sobre o bloco com as definições das sapatas (PR #544): arranques
          # tracejados (traço longo da prancha 006, ESTILO_TQS_0001, camada FERROLONG pela palavra «arranque»)
          (N_ARRANQUE, "Arranques dos pilares (tracejada longa TQS)"),
          (N_LEQUE, "Leques das marcas das camadas (tracejada TQS)"))
# Tipos de linha da prancha 005 pelo nome do nível (saida_folha.tipo_de_linha_do_nivel, P.7q): estaca em planta e
# cabeça embutida tracejadas, eixos (cruz em planta e eixo no corte) em traço-ponto, estaca abaixo do bloco contínua.
ESCALA = 25
NOME_MM, TITULO_MM, TEXTO_MM = TITULO_DETALHE_MM, 3.0, 2.0      # modelo: 10, 7,5 e 5 cm de texto em 1:25
AFASTA_BB_T = 3.5                                  # a mais entre o corte A-A e o B-B, em t (BE25, 21/11/2026)
VAO = 4.0                                         # t entre as vistas
# toco do pilar no corte, mm de papel, medido nas pranchas 005, 006 e 007 (todos os cortes): lados de 6,0, interrupção
# em zigue-zague de 4,2 a 7,8 (de 35 % a 65 % da largura) e o eixo do pilar até 7,2
TOCO_MM, QUEBRA_MM, EIXO_PILAR_MM = 6.0, 1.8, 7.2



def aco_da_bitola(phi: float) -> str:
    """50A, ou 60A na bitola que só existe em CA-60 (o ø5 das malhas do TQS nos blocos B6 e B9 do Mod-Padrão, NBR 7480),
    como a tabela de ferros do bloco (`ArmacaoBloco.posicoes`)."""
    from estructo.desenho.ferros import BITOLAS
    return "50A" if any(abs(phi - b) < 1e-6 for b in BITOLAS["50A"]) else "60A"

def _u(reto: float, perna: float, para_cima: bool) -> list:
    """Eixo do U (m) com a base em y = 0 e a ponta esquerda em x = 0."""
    s = 1.0 if para_cima else -1.0
    return [(0.0, s * perna), (0.0, 0.0), (reto, 0.0), (reto, s * perna)]


def pilares_planta(f, b: Bloco) -> None:
    """Pilares em planta: contorno e hachura sólida no nível do pilar (Q.9e1; na folha, a hachura vai para HACHURA,
    cor 9, por baixo do contorno, como o Emitir faz na sapata, P.7m2)."""
    from estructo.aplicacoes.sapata_desenho import COR_PILAR
    from estructo.modelo.elementos import DesenhoPlanta
    for p in b.pilares:
        f.objetos.append(dd.ObjetoDesenho(nivel=N_PILAR, anotacao=DesenhoPlanta(
            tipo="Hachura", pontos=list(p.contorno()), padrao_hachura="Sólida", cor=COR_PILAR, opacidade=1.0)))
        f.prim(N_PILAR, "Polilinha", p.contorno(), fechada=True)


def _caixa_bloco(bloco: Bloco) -> tuple:
    xs = [p[0] for p in bloco.contorno]
    ys = [p[1] for p in bloco.contorno]
    return min(xs), min(ys), max(xs), max(ys)


def _da_peca(fn):
    """O que o método desenha é do conjunto da peça (1º argumento depois de self, «N<marca>»): o ferro como conjunto
    (pedido do Eng. Rodrigo de 23/11/2026)."""
    @wraps(fn)
    def g(self, peca, *a, **k):
        with self.f.no_conjunto(f"N{peca.marca}" if getattr(peca, "marca", None) is not None else None):
            return fn(self, peca, *a, **k)
    return g


class _Desenho:
    # afastamento das cotas dos cortes à face (m no papel × escala); None = o do BE25 (1,4 t embaixo, 1,6 t ao lado)
    afast_cota_corte: float | None = None
    def __init__(self, bloco: Bloco, arm: ar.ArmacaoBloco, escala: int, estacas_bloco_maior: int = 4):
        self.b, self.arm = bloco, arm
        self.maior = len(bloco.estacas) > estacas_bloco_maior        # D-253: arranjo das pranchas 006/007
        self.f = sd._Folha(escala)
        self.t = self.f.t
        self.pecas = {p.familia: p for p in arm.pecas}
        self.ferros: dict[str, Ferro] = {}

    # ------------------------------------------------------------------ planta
    def planta(self) -> None:
        f, t, b = self.f, self.t, self.b
        x0, y0, x1, y1 = _caixa_bloco(b)
        f.prim(N_FORMA, "Polilinha", list(b.contorno), fechada=True)
        pilares_planta(f, b)
        for e in b.estacas:
            r = e.diametro / 2
            if e.secao is None:
                f.prim(N_ESTACA, "Círculo", [(e.x, e.y)], raio=r)
            else:
                f.prim(N_ESTACA, "Polilinha", e.contorno_secao(), fechada=True)
            f.prim(N_EIXO, "Linha", [(e.x - 0.3 * r, e.y), (e.x + 1.3 * r, e.y)])
            f.prim(N_EIXO, "Linha", [(e.x, e.y + 0.3 * r), (e.x, e.y - 1.3 * r)])
        f.cota((x0, y0), (x1, y0), (0.0, -1.0), 1.6 * t, x1 - x0)
        f.cota((x1, y0), (x1, y1), (1.0, 0.0), 1.6 * t, y1 - y0)
        self._faixas_planta(x0, y0, x1, y1)
        self._marcas(x0, y0, x1, y1)
        if self.maior:
            self._barras_planta()

    def _barras_planta(self) -> None:
        """Bloco maior (pranchas 006/007, Q.9f1): as barras inferiores desenhadas em planta, uma linha por barra no
        trecho reto (malha e faixas sobre as estacas), nas posições da colocação 3D (`colisao.colocacao.barras_bloco`),
        para a planta e o 3D mostrarem as mesmas barras."""
        from estructo.colisao.colocacao import barras_bloco
        barras, _h, _c = barras_bloco(self.b, list(self.arm.pecas), self.arm.folgas_3d)
        # com tirantes concentrados sobre as estacas, só eles em planta: a malha não se desenha (Eng. Rodrigo,
        # 21/11/2026); sem tirantes, a malha inferior
        tirantes = {p.marca for p in self.arm.pecas if p.familia.startswith("faixa")}
        inferiores = tirantes or {p.marca for p in self.arm.pecas if p.familia.startswith("inferior")}
        for barra in barras:
            if barra.marca in inferiores:
                a, b = barra.pontos[1], barra.pontos[2]
                with self.f.no_conjunto(f"N{barra.marca}"):
                    self.f.prim(N_BARRA_PLANTA, "Linha", [(a[0], a[1]), (b[0], b[1])])

    def _faixa(self, peca: ar.Peca, eixo: str, fora: float, x0, y0, x1, y1) -> list:
        """[início, fim, s, n] da faixa na planta: barras paralelas a y distribuídas em x (acima da forma); paralelas
        a x distribuídas em y (à esquerda)."""
        c = self.b.cobrimento
        if eixo == "y":
            a, bb = (x0 + c, y1 + fora), (x1 - c, y1 + fora)
        else:
            a, bb = (x0 - fora, y0 + c), (x0 - fora, y1 - c)
        return [a, bb, (peca.espacamento_cm or 1) / 100.0, peca.quantidade]

    def _faixas_planta(self, x0, y0, x1, y1) -> None:
        t = self.t
        self.faixa = {}
        for familia, eixo, k in (("superior y", "y", 0), ("inferior y", "y", 1),
                                 ("superior x", "x", 0), ("inferior x", "x", 1)):
            self.faixa[familia] = self._faixa(self.pecas[familia], eixo, (1.2 + 2.6 * k) * t, x0, y0, x1, y1)

    def _marcas(self, x0, y0, x1, y1, acima_t: float = 5.4) -> None:
        """Marcas dos cortes fora das cotas e das faixas, com o símbolo de corte do BE25 (`simbolo_corte`, pedido de
        21/11/2026): A-A na linha de estacas em y (olha para +y), B-B na linha em x (olha para −x)."""
        t = self.t
        yc, xc = self._corte_em("x"), self._corte_em("y")
        for p, u in (((x0 - 5.4 * t, yc), (-1.0, 0.0)), ((x1 + 4.0 * t, yc), (1.0, 0.0))):
            simbolo_corte(self.f, p, u, (0.0, 1.0), "A")
        for p, u in (((xc, y0 - 4.0 * t), (0.0, -1.0)), ((xc, y1 + acima_t * t), (0.0, 1.0))):
            simbolo_corte(self.f, p, u, (-1.0, 0.0), "B")

    def _forma_e_pilar(self, eixo: str, v: float, u0: float, u1: float) -> tuple:
        """Forma do bloco no corte pelo plano v e o pilar (cortado em toco, ou em vista além do plano); devolve
        (trechos do pilar cortado, cota do topo do toco)."""
        f, t, b = self.f, self.t, self.b
        h = b.altura
        # pilar: toco com a linha de interrupção
        pil = b.pilares[0].contorno()
        k = 0 if eixo == "x" else 1
        a, bb = min(q[k] for q in pil), max(q[k] for q in pil)
        # trechos do pilar cortados pelo plano do corte
        trechos = sorted(tr for tr in (sd.intervalo_corte(p.contorno(), eixo, v) for p in b.pilares) if tr)
        # Eng. Rodrigo, 22/11/2026: nos blocos o corte leva a linha entre o pilar e o bloco (muda a regra de 21/11)
        f.prim(N_FORMA, "Polilinha", [(u0, h), (u0, 0.0), (u1, 0.0), (u1, h), (u0, h)])
        topo = h + TOCO_MM * f.mm
        q = QUEBRA_MM * f.mm
        # pilar cortado pelo plano: toco com a interrupção como nas pranchas (termina nos lados, desce ao meio, sobe na
        # vertical e volta, 35 % a 65 %)
        for ta, tb in trechos:
            m = tb - ta
            f.prim(N_FORMA, "Linha", [(ta, h), (ta, topo)])
            f.prim(N_FORMA, "Linha", [(tb, h), (tb, topo)])
            f.prim(N_FORMA, "Polilinha", [(ta, topo), (ta + 0.35 * m, topo), (ta + 0.5 * m, topo - q),
                                          (ta + 0.5 * m, topo + q), (ta + 0.65 * m, topo), (tb, topo)])
        # pedido do Eng. Rodrigo (21/11/2026, sapatas; vale nos blocos): conforme a direção do corte (marcas de
        # `_marcas`: A-A visto de baixo, B-B visto da direita), a parte do pilar além do plano aparece em vista, com as
        # arestas do topo do bloco ao toco e o topo do toco; a parte aquém do plano não aparece
        vistos = []
        for p in b.pilares:
            vs, arestas = vista_alem(p.contorno(), eixo, v)
            for wa, wb in _menos(vs, trechos):
                vistos.append((wa, wb))
                m = wb - wa
                if trechos:                     # continua a interrupção do trecho cortado
                    f.prim(N_FORMA, "Linha", [(wa, topo), (wb, topo)])
                else:                           # pilar todo em vista: a interrupção nele (pranchas 005 a 007)
                    f.prim(N_FORMA, "Polilinha", [(wa, topo), (wa + 0.35 * m, topo), (wa + 0.5 * m, topo - q),
                                                  (wa + 0.5 * m, topo + q), (wa + 0.65 * m, topo), (wb, topo)])
                for w in arestas:
                    if wa - 1e-9 <= w <= wb + 1e-9 and not any(abs(w - x) < 1e-9 for tr in trechos for x in tr):
                        f.prim(N_FORMA, "Linha", [(w, h), (w, topo)])
        cotado = trechos or vistos
        if cotado:
            ca, cb = min(x for x, _ in cotado), max(x for _, x in cotado)
            f.cota((ca, topo), (cb, topo), (0.0, 1.0), COTA_PILAR_MM * f.mm, cb - ca)   # a do BE25 (21/11/2026)
        if cotado:
            f.prim(N_EIXO_PILAR, "Linha", [((a + bb) / 2, h), ((a + bb) / 2, h + EIXO_PILAR_MM * f.mm)])   # eixo do pilar
        return trechos, topo

    def _estacas_no_corte(self, eixo: str, v: float, u0: float, u1: float, vista: bool = False,
                          abaixo_mm: float | None = None, cota_livre: bool = False, alem: bool = False) -> None:
        """Estacas da linha do corte (cabeça embutida e interrupção), o lastro e a cota entre elas. `vista`: sem
        estaca no plano, as de além dele aparecem em vista (B-B do bloco de 2 estacas, como o BE25 da prancha 007).
        `abaixo_mm`: o trecho da estaca abaixo do lastro até o meio da interrupção, em mm de papel (BE25: 5 mm); None =
        o do BE25 em todos os blocos (`ESTACA_ABAIXO_MM`, 21/11/2026). `cota_livre`: em vez de eixo a eixo, a cota em
        cadeia do vão livre entre as faces das estacas e o diâmetro da última (o B-B do B10 da prancha 006: «90» e «60»,
        Eng. Rodrigo, 21/11/2026). `alem`: as estacas além do plano do corte também, em vista, só abaixo do lastro
        (o resto fica atrás dele), como o A-A do B1 de 5 estacas das referências de 22/11/2026."""
        abaixo_mm = ESTACA_ABAIXO_MM if abaixo_mm is None else abaixo_mm
        f, t, b = self.f, self.t, self.b
        emb = b.embutimento
        if vista and not any(abs((e.y if eixo == "x" else e.x) - v) <= 1e-6 for e in b.estacas):
            alem = [e for e in b.estacas if ((e.y - v) if eixo == "x" else (v - e.x)) > 1e-6]
            if alem:
                v = alem[0].y if eixo == "x" else alem[0].x
        # estacas da linha do corte: cabeça embutida e interrupção
        us = []
        for e in b.estacas:
            if abs((e.y if eixo == "x" else e.x) - v) > 1e-6:
                continue
            u, r = (e.x if eixo == "x" else e.y), e.diametro / 2
            us.append(u)
            fundo = -1.2 * t if abaixo_mm is None else -(LASTRO + abaixo_mm * f.mm)
            f.prim(N_CABECA, "Polilinha", [(u - r, 0.0), (u - r, emb), (u + r, emb), (u + r, 0.0)])
            f.prim(N_ESTACA_CORTE, "Polilinha", [(u - r, 0.0), (u - r, fundo), (u - 0.2 * r, fundo),
                                           (u, fundo + 0.5 * t), (u + 0.2 * r, fundo - 0.5 * t), (u + r, fundo),
                                           (u + r, 0.0)])
            f.prim(N_EIXO_CORTE, "Linha", [(u, fundo), (u, emb)])
        if alem:        # A-A olha para +y, B-B para −x (`_marcas`)
            fundo = -1.2 * t if abaixo_mm is None else -(LASTRO + abaixo_mm * f.mm)
            na_linha = {round(u_, 6) for u_ in us}
            for e in b.estacas:
                atras = (e.y - v) if eixo == "x" else (v - e.x)
                u, r = (e.x if eixo == "x" else e.y), e.diametro / 2
                if atras <= 1e-6 or round(u, 6) in na_linha:
                    continue
                f.prim(N_ESTACA_CORTE, "Polilinha", [(u - r, -LASTRO), (u - r, fundo), (u - 0.2 * r, fundo),
                                                    (u, fundo + 0.5 * t), (u + 0.2 * r, fundo - 0.5 * t),
                                                    (u + r, fundo), (u + r, -LASTRO)])
        us.sort()
        # lastro sob o bloco, da face do bloco à da estaca e entre as estacas (modelo do escritório; hachura da 005)
        rs = sorted((e.x if eixo == "x" else e.y, e.diametro / 2) for e in b.estacas
                    if abs((e.y if eixo == "x" else e.x) - v) <= 1e-6)
        bordas = [u0] + [q for u, r in rs for q in (u - r, u + r)] + [u1]
        for la, lb in zip(bordas[::2], bordas[1::2]):
            lastro(f, la, lb)
        fundo = -1.2 * t if abaixo_mm is None else -(LASTRO + abaixo_mm * f.mm)
        afast = self.afast_cota_corte or 1.4 * t
        if cota_livre and len(rs) > 1:
            pts = [q for (ua, ra), (ub, rb) in zip(rs, rs[1:]) for q in (ua + ra, ub - rb)] + [rs[-1][0] + rs[-1][1]]
            pts = sorted(set(round(q, 9) for q in pts))
            for qa, qb in zip(pts, pts[1:]):
                f.cota((qa, fundo), (qb, fundo), (0.0, -1.0), afast, qb - qa)
            return
        for ua, ub in zip(us, us[1:]):
            f.cota((ua, fundo), (ub, fundo), (0.0, -1.0), afast, ub - ua)

    def _corte_em(self, eixo: str) -> float:
        """Coordenada do corte: a linha com mais estacas e, entre elas, a mais perto do pilar (o corte mostra as
        estacas, como o modelo; o B1 de 5 estacas em 2-1-2 das referências de 22/11/2026 corta pela linha de baixo e
        pela coluna da direita, com 2 estacas cada, e não pelo meio, com 1). Com vários pilares, a referência é o
        centro deles (Q.7b, 27/11/2026: o B-B do bloco de dois pilares ia para a linha da ponta, sob o título PLANTA)."""
        ps = self.b.pilares
        ref = sum((p.y if eixo == "x" else p.x) for p in ps) / len(ps)
        conta: dict = {}
        for e in self.b.estacas:
            k = round(e.y if eixo == "x" else e.x, 6)
            conta[k] = conta.get(k, 0) + 1
        linhas = sorted(conta, key=lambda v: (-conta[v], abs(v - ref), v if eixo == "x" else -v))
        return linhas[0]                       # empate como no modelo: o A na linha de baixo, o B na coluna da direita

    # ------------------------------------------------------------------ cortes
    def corte(self, eixo: str) -> list:
        """Corte em coordenadas locais (u ao longo do corte, z para cima, base do bloco em z = 0)."""
        f, t, b = self.f, self.t, self.b
        n0 = len(f.objetos)
        x0, y0, x1, y1 = _caixa_bloco(b)
        u0, u1 = (x0, x1) if eixo == "x" else (y0, y1)
        h, c, emb = b.altura, b.cobrimento, b.embutimento
        v = self._corte_em(eixo)
        trechos, topo = self._forma_e_pilar(eixo, v, u0, u1)
        self._estacas_no_corte(eixo, v, u0, u1)
        # malhas: as paralelas ao corte em vista (U), as outras cortadas
        para = "x" if eixo == "x" else "y"
        outra = "y" if eixo == "x" else "x"
        inf, sup = self.pecas[f"inferior {para}"], self.pecas[f"superior {para}"]
        zi = emb + inf.bitola / 2000
        zs = h - c - sup.bitola / 2000
        ri, rs = inf.trechos[0] / 100, sup.trechos[0] / 100
        with f.no_conjunto(f"N{inf.marca}"):            # cada barra no corte é do conjunto dela (23/11/2026)
            f.prim(N_FERRO, "Polilinha", [(u0 + c, zi + ri), (u0 + c, zi), (u1 - c, zi), (u1 - c, zi + ri)])
        with f.no_conjunto(f"N{sup.marca}"):
            f.prim(N_FERRO, "Polilinha", [(u0 + c, zs - rs), (u0 + c, zs), (u1 - c, zs), (u1 - c, zs - rs)])
        # barras da outra direção cortadas tangentes ao U em vista, sem o círculo sobrepor a linha do ferro (regra das
        # sapatas, 20/11/2026; pranchas 006/007): por cima da inferior e por baixo da superior
        pi_, ps_ = self.pecas[f"inferior {outra}"], self.pecas[f"superior {outra}"]
        for peca, z in ((pi_, zi + inf.bitola / 2000 + self._r(pi_.bitola)),
                        (ps_, zs - sup.bitola / 2000 - self._r(ps_.bitola))):
            n = peca.quantidade
            # as das pontas por dentro das pernas do U, tangentes a elas (sem sobrepor a linha do ferro)
            dentro = max(inf.bitola, sup.bitola) / 2000 + self._r(peca.bitola)
            passo = (u1 - u0 - 2 * (c + dentro)) / (n - 1) if n > 1 else 0.0
            with f.no_conjunto(f"N{peca.marca}"):
                for i in range(n):
                    self._ponto(u0 + c + dentro + i * passo, z, peca.bitola)
        if self.maior:
            self._faixas_cortadas(outra)
        if "arranque" not in self.pecas:
            self._arranques(trechos, topo, zi + inf.bitola / 2000 + 2 * self._r(pi_.bitola))
        # pele cortada nas faces e a faixa dela à esquerda
        pele = self.pecas["pele"]
        n = pele.quantidade
        za, zb = emb + 2 * inf.bitola / 1000 + 0.02, zs - 2 * sup.bitola / 1000 - 0.02
        # a pele não encosta nos círculos das malhas nos cantos: um círculo de folga acima e abaixo deles
        za = max(za, zi + inf.bitola / 2000 + 4 * self._r(pi_.bitola))
        zb = min(zb, zs - sup.bitola / 2000 - 4 * self._r(ps_.bitola))
        passo = (zb - za) / (n - 1) if n > 1 else 0.0
        # pele cortada por fora das pernas das malhas, tangente a elas (como as pranchas 006/007, BE21 e BE25)
        du = max(inf.bitola, sup.bitola) / 2000 + self._r(pele.bitola)
        with f.no_conjunto(f"N{pele.marca}"):
            for i in range(n):
                for u in (u0 + c - du, u1 - c + du):
                    self._ponto(u, za + i * passo, pele.bitola)
        self.faixa_pele = [(u0 - 1.4 * t, za), (u0 - 1.4 * t, zb), (pele.espacamento_cm or 1) / 100.0, n]
        self._fendilhamento_no_corte(eixo, v, h)          # Q.6g4 (D-666): as camadas em volta do pilar cortado
        # cotas: altura e embutimento à direita
        f.cota((u1, 0.0), (u1, emb), (1.0, 0.0), 1.6 * t, emb)
        f.cota((u1, emb), (u1, h), (1.0, 0.0), 1.6 * t, h - emb)
        return f.objetos[n0:]

    def _faixas_cortadas(self, outra: str) -> None:
        """Bloco maior (pranchas 006/007, Q.9f3): as barras das faixas perpendiculares ao corte aparecem cortadas,
        agrupadas sobre as estacas, nas posições da colocação 3D. Só a faixa em duas camadas (B8 da 006) leva a marca
        "Nk" acima do grupo, ligada a cada barra por uma linha de chamada (texto e linhas no nível das cotas); a de uma
        camada sai sem marca, como o B10 da 006 (21/11/2026)."""
        from estructo.colisao.colocacao import barras_bloco
        f, t = self.f, self.t
        faixas = [p for p in self.arm.pecas if p.familia == f"faixa {outra}"]
        if not faixas:
            return
        origem: dict = {}
        barras, _h, _c = barras_bloco(self.b, list(self.arm.pecas), self.arm.folgas_3d, origem)
        k = 0 if outra == "y" else 1                   # coordenada ao longo do corte: x no A-A, y no B-B
        grupos: dict[int, list] = {i: [] for i in range(len(faixas))}
        for barra in barras:
            peca = origem.get(barra.id)
            i = next((j for j, q in enumerate(faixas) if q is peca), None)
            if i is not None:
                grupos[i].append((barra.pontos[1][k], barra.pontos[1][2]))
        for i, pts in grupos.items():
            if not pts:
                continue
            peca = faixas[i]
            f.conjunto = f"N{peca.marca}"             # as barras do grupo, o leque e a marca (23/11/2026)
            # faixa em duas camadas (uma marca por camada, Q.9f5): as duas marcas na mesma altura, contada do topo
            # do tirante inteiro, a da camada de baixo à esquerda e a da de cima à direita (cada leque legível)
            ztopo = max(z for j, q in enumerate(faixas) if q.posicao == peca.posicao for _u, z in grupos[j])
            for u, z in pts:
                self._ponto(u, z, peca.bitola)
            if peca.camadas != 2:      # faixa numa camada só, sem marca nem leque (B10 da 006; pedido de 21/11/2026)
                continue
            zr = ztopo + RAIO_GRUPO_T * t
            ur = peca.posicao + ((peca.camada - 1.5) * 2.4 * t if peca.camadas == 2 else 0.0)
            for u, z in pts:
                f.prim(N_COTA, "Linha", [(ur, zr), (u, z + max(peca.bitola / 2000, 0.2 * t))])
            f.texto(N_COTA, f"N{peca.marca}", (ur, zr + 0.4 * t))
        f.conjunto = ""
        duas = [(i, faixas[i]) for i, pts in grupos.items() if pts and faixas[i].camada == 2]
        if duas:
            self._nota_espacamento(*duas[0], grupos)

    def _nota_espacamento(self, i: int, peca: ar.Peca, grupos: dict) -> None:
        """Q.9f5 (pranchas 006/007): faixa em duas camadas leva a nota "GARANTIR ESPAÇAMENTO (HORIZONTAL E VERTICAL) DE
        NO MÍNIMO a cm ENTRE AS BARRAS", com seta para o grupo; a = máx(ah, av) da NBR 6118:2023 18.3.2.2, ah = máx(2 cm;
        ø; 1,2·dmáx), av = máx(2 cm; ø; 0,5·dmáx), arredondado para cima a 0,5 cm (ø25: 2,5 cm, como as pranchas)."""
        f, t = self.f, self.t
        phi = peca.bitola / 10.0
        a = math.ceil(max(2.0, phi, 1.2 * ar.DMAX_AGREGADO) * 2.0 - 1e-9) / 2.0
        ztopo = max(z for _u, z in grupos[i])
        alvo = (peca.posicao, ztopo + RAIO_GRUPO_T * t + 1.4 * t)
        x0, y0 = peca.posicao + 1.5 * t, ztopo + RAIO_GRUPO_T * t + 6.0 * t
        linhas = ("GARANTIR ESPAÇAMENTO", "(HORIZONTAL E VERTICAL)", f"DE NO MÍNIMO {a:.1f}cm", "ENTRE AS BARRAS")
        for k, texto in enumerate(linhas):
            f.texto(N_COTA, texto, (x0, y0 - k * 1.5 * t), alinhar="esquerda")
        f.prim(N_COTA, "Linha", [(x0 - 0.3 * t, y0 + 1.2 * t), (alvo[0], y0 + 1.2 * t)])
        f.prim(N_COTA, "Linha", [(alvo[0], y0 + 1.2 * t), alvo])
        f.prim(N_COTA, "Linha", [alvo, (alvo[0] - 0.25 * t, alvo[1] + 0.6 * t)])
        f.prim(N_COTA, "Linha", [alvo, (alvo[0] + 0.25 * t, alvo[1] + 0.6 * t)])

    def _arranques(self, trechos: list, topo: float, z_circulos: float, indicacao: bool = False) -> None:
        """Arranques dos pilares no corte, como na sapata (Eng. Rodrigo, 20/11/2026; nos blocos, 21/11/2026): só no
        pilar cortado pelo plano, tracejados (nível 212), do toco até sobre a malha inferior, com o gancho para fora e
        um vão visível acima dos círculos das barras cortadas; «PREVER ARRANQUES» com a seta no arranque da direita
        do último pilar. A barra é a do pilar (prancha de pilares): aqui só a indicação. `indicacao` False: sem o
        texto (bloco de 2 estacas, pedido de 21/11/2026: «elimine a indicação "prever arranques"»)."""
        f, t = self.f, self.t
        zb = z_circulos + 0.3 * t            # ~0,6 mm de vão no papel acima dos círculos (como a sapata)
        for k, (u0, u1) in enumerate(trechos):
            m = u1 - u0
            o = min(0.04, 0.25 * m)
            gancho = min(0.4 * m, 0.30)
            for ub, sg in ((u0 + o, -1.0), (u1 - o, 1.0)):
                f.prim(N_ARRANQUE, "Polilinha", [(ub, topo - QUEBRA_MM * f.mm - 0.3 * t), (ub, zb),
                                                 (ub + sg * gancho, zb)])
            if indicacao and k == len(trechos) - 1:
                zt, xt = topo - 1.6 * t, u1 + 1.2 * t
                texto = "PREVER ARRANQUES"
                f.texto(N_COTA, texto, (xt, zt + TEXTO_MM * f.mm / 2), alinhar="esquerda")
                zl = zt - 0.4 * t
                fim = xt + len(texto) * sd.LARGURA_LETRA * TEXTO_MM * f.mm
                f.prim(N_COTA, "Linha", [(u1 - o, zl), (fim, zl)])
                for ang in (155.0, -155.0):
                    a = math.radians(ang)
                    f.prim(N_COTA, "Linha", [(u1 - o, zl), (u1 - o - 0.6 * t * math.cos(a), zl - 0.6 * t * math.sin(a))])

    def _r(self, bitola: float) -> float:
        # o círculo cresce com a bitola acima de ø10, como nas pranchas 006/007 (o de ø25 com o dobro do de ø12,5;
        # Eng. Rodrigo, 21/11/2026: ø20 e ø10 não podem sair do mesmo tamanho); nunca menor que a barra
        return max(bitola / 2000, R_CIRCULO_T * self.t * max(1.0, bitola / 10.0))

    def _ponto(self, u: float, z: float, bitola: float) -> None:
        """Barra cortada: círculo vazado de ~0,9 mm de diâmetro no papel com linha de 0,20 mm, como a sapata
        (Eng. Rodrigo, 20/11/2026; nos blocos, 21/11/2026), e as pranchas 006/007 (BE21, BE25)."""
        r = self._r(bitola)
        self.f.prim(N_CIRCULO, "Círculo", [(u, z)], raio=r)

    # ------------------------------------------------------------------ dobras
    @_da_peca
    def ferro_u(self, peca: ar.Peca, faixa, para_cima: bool, quantidade: int = 1, grupos: int = 1) -> list:
        f, t = self.f, self.t
        n0 = len(f.objetos)
        perna, reto = peca.trechos[0] / 100, peca.trechos[1] / 100
        pts = _u(reto, perna, para_cima)
        f.objetos.append(dd.ObjetoDesenho(nivel=N_FERRO, ferro=Ferro(ponta_faixa="seta", 
            pontos=pts, bitola=peca.bitola, aco=aco_da_bitola(peca.bitola), marca=peca.marca, faixa=faixa, quantidade=quantidade,
            grupos=grupos, comprimento_cm=peca.comprimento_cm)))
        s = 1.0 if para_cima else -1.0
        # a medida do trecho reto vai por dentro do U; a chamada do ferro sai do lado de fora (`representacao`)
        f.texto(N_COTA, str(peca.trechos[1]), (reto / 2, s * 0.9 * t))
        for u in (-0.9 * t, reto + 0.9 * t):
            f.texto(N_COTA, str(peca.trechos[0]), (u, s * perna / 2), angulo=math.pi / 2)
        return f.objetos[n0:]

    @_da_peca
    def segundo_u_da_pele(self, pele: ar.Peca) -> list:
        """Bloco maior (pranchas 006/007, Q.9f2): o croqui da pele mostra o anel inteiro, com o 2º U da camada (o da
        face oposta, pernas para baixo) por cima do U da peça, deslocado 1,2 mm de papel para a esquerda para as duas
        emendas aparecerem lado a lado, como as 006/007. É só desenho, sem ferro: a quantidade e o comprimento ficam
        no U da peça (`grupos` = 2). Altura do anel = ly − 2·folga, com a folga da face à pele (lx − reto)/2, na mesma
        convenção nominal da largura (o reto), como a 006/007."""
        f = self.f
        n0 = len(f.objetos)
        x0, y0, x1, y1 = _caixa_bloco(self.b)
        reto, perna = pele.trechos[1] / 100.0, pele.trechos[0] / 100.0
        folga = (x1 - x0 - reto) / 2.0
        altura = (y1 - y0) - 2.0 * folga         # medida nominal, como a largura (006: B de 240, folga 3 → 234)
        dx = -DESLOCA_ANEL_MM * f.mm
        f.prim(N_ANEL_PELE, "Polilinha", [(dx, altura - perna), (dx, altura), (reto + dx, altura),
                                      (reto + dx, altura - perna)])
        return f.objetos[n0:]

    @_da_peca
    def ferro_reto(self, peca: ar.Peca) -> list:
        f = self.f
        n0 = len(f.objetos)
        L = peca.comprimento_cm / 100
        f.objetos.append(dd.ObjetoDesenho(nivel=N_FERRO, ferro=Ferro(ponta_faixa="seta", 
            pontos=[(0.0, 0.0), (0.0, L)], bitola=peca.bitola, aco=aco_da_bitola(peca.bitola), marca=peca.marca,
            quantidade=peca.quantidade, tipo="reto", comprimento_cm=peca.comprimento_cm)))
        return f.objetos[n0:]

    @_da_peca
    def estribo(self, peca: ar.Peca, b_cm: float, h_cm: float, faixa=None, inclinar: str = "topo") -> list:
        """Dobra do estribo no modelo das pranchas 005 e 006 do escritório: retângulo de medidas externas b × h com o
        lado do fecho inclinado (`inclinar` "topo": o lado de cima sobe 2,8 mm de papel no canto esquerdo, como o N1;
        "esquerda": o lado esquerdo abre 2,8 mm para fora no topo, como o N2 e o N3) e os dois ganchos no canto do
        fecho, em verdadeira grandeza (a curva no pino e a ponta reta mínima). Os ganchos saem a 135° (Rodrigo,
        15/11/2026: "quero dobras a 135º"; NBR 6118:2023 item 9.4.6.1, gancho de estribo a 45° interno), voltados para
        dentro; as pranchas do escritório desenham a 90°. A figura é representativa: o comprimento C vem da peça."""
        f, t = self.f, self.t
        n0 = len(f.objetos)
        aco = "50A" if peca.bitola >= 6.3 else "60A"
        pino = tf.estribo_retangular(b_cm / 100, h_cm / 100, peca.bitola, aco, 135).pino
        # perna do gancho como em `tipos_ferro._gancho`: a curva de raio r ocupa r·tan(67,5°) e a ponta reta é a mínima
        # do gancho de 135° do estribo (NBR 6118:2023 item 9.4.6.1: 5ø ≥ 5 cm; pino da Tabela 9.2)
        perna = (tf._raio(peca.bitola, aco, "estribo", None) * math.tan(math.radians(67.5))
                 + tf.ponta_minima(peca.bitola, 135, "estribo"))
        pts = _estribo_escritorio(b_cm / 100, h_cm / 100, f.mm, inclinar, perna)
        f.objetos.append(dd.ObjetoDesenho(nivel=N_FERRO, ferro=Ferro(ponta_faixa="seta", 
            pontos=pts, bitola=peca.bitola, aco=aco, uso="estribo", fechada=False,
            pino=pino, marca=peca.marca, quantidade=1 if faixa else peca.quantidade, tipo="estribo",
            ganchos_no_eixo=True, pontas_gancho=[1, 1], comprimento_cm=peca.comprimento_cm, faixa=faixa)))
        a = ABERTURA_MM * f.mm                               # as medidas saem por fora do lado inclinado
        f.texto(N_COTA, f"{b_cm:g}", (b_cm / 200, h_cm / 100 + 0.9 * t + (a / 2 if inclinar == "topo" else 0.0)))
        f.texto(N_COTA, f"{h_cm:g}", (-0.9 * t - (a / 2 if inclinar == "esquerda" else 0.0), h_cm / 200),
                angulo=math.pi / 2)
        return f.objetos[n0:]


    def fendilhamento(self) -> list:
        """D-666: estribos horizontais do fendilhamento sob os pilares (peças «estribo fendilhamento»)."""
        return [p for p in self.arm.pecas if p.familia == "estribo fendilhamento"]

    def _fendilhamento_no_corte(self, eixo: str, v: float, h: float) -> None:
        """D-666: as camadas do estribo em volta do pilar que o plano do corte atravessa: os dois ramos perpendiculares
        ao corte cortados (círculos), da primeira camada (0,1·b abaixo do topo) para baixo, a cada `espacamento`."""
        for p in self.fendilhamento():
            xc, yc = p.centro
            a, b = p.trechos[0] / 100.0, p.trechos[1] / 100.0
            uc, wc, mu, mw = (xc, yc, a / 2, b / 2) if eixo == "x" else (yc, xc, b / 2, a / 2)
            if abs(v - wc) > mw + 1e-9:
                continue
            r = p.bitola / 2000.0
            with self.f.no_conjunto(f"N{p.marca}"):
                for i in range(p.quantidade):
                    z = h - p.zona[0] - r - i * (p.espacamento_cm or 0) / 100.0
                    for u in (uc - mu + r, uc + mu - r):
                        self._ponto(u, z, p.bitola)

    def fendilhamento_planta(self) -> None:
        """D-666: o estribo em planta, em verdadeira grandeza (barra horizontal), em volta do pilar: o eixo da barra a
        ø/2 por dentro das medidas externas, e a marca «N» no canto de cima à direita."""
        f, t = self.f, self.t
        for p in self.fendilhamento():
            xc, yc = p.centro
            r = p.bitola / 2000.0
            ma, mb = p.trechos[0] / 200.0 - r, p.trechos[1] / 200.0 - r
            with f.no_conjunto(f"N{p.marca}"):
                f.prim(N_BARRA_PLANTA, "Polilinha", [(xc - ma, yc - mb), (xc + ma, yc - mb), (xc + ma, yc + mb),
                                                        (xc - ma, yc + mb)], fechada=True)
                f.texto(N_FERRO, f"N{p.marca}", (xc + ma + 0.8 * t, yc + mb + 0.6 * t), alinhar="esquerda")

    @_da_peca
    def estribo_como_viga(self, peca: ar.Peca) -> list:
        """Croqui do estribo no padrão do estribo das vigas (Eng. Rodrigo, 27/11/2026: «mesmo padrão de estribo de
        vigas»): `viga_desenho.forma_estribo_normal` (gancho em cima à esquerda, a perna de cima inclinada), a medida
        do lado vertical girada à esquerda e a do lado de cima paralela ao gancho inclinado, por cima dele; canto de
        baixo à esquerda em (0, 0), medidas externas b × h da peça em verdadeira grandeza."""
        from estructo.aplicacoes import bloco_duas_estacas_desenho as b2
        from estructo.aplicacoes.viga_desenho import forma_estribo_normal
        f, t = self.f, self.t
        n0 = len(f.objetos)
        b_cm, h_cm = peca.trechos[0], peca.trechos[1]
        w, h = b_cm / 100.0, h_cm / 100.0
        f.objetos.append(dd.ObjetoDesenho(nivel=N_FERRO, ferro=Ferro(
            ponta_faixa="seta", pontos=forma_estribo_normal(0.0, 0.0, w, h), bitola=peca.bitola,
            aco=aco_da_bitola(peca.bitola), marca=peca.marca, quantidade=peca.quantidade, tipo="estribo",
            uso="estribo", esquematico=True, comprimento_cm=peca.comprimento_cm,
            chamada=[w / 2.0, -b2.CHAMADA_U_MM * f.mm], chamada_uma_linha=True)))
        f.texto(N_COTA, f"{h_cm:g}", (-0.9 * t, h / 2), angulo=math.pi / 2)
        wg = min(w, 0.4)
        xa, ya, xb, yb = w, h, 0.065 * wg, h + 0.35 * wg
        ang = math.atan2(ya - yb, xa - xb)
        ux, uy = math.cos(ang), math.sin(ang)
        f.texto(N_COTA, f"{b_cm:g}", ((xa + xb) / 2 - uy * 1.3 * t, (ya + yb) / 2 + ux * 1.3 * t), angulo=ang)
        return f.objetos[n0:]


ABERTURA_MM, RECUO_MM, DESCIDA_MM = 2.8, 0.15, 0.23     # medidas de papel da 005 (B35) e da 006
DESLOCA_ANEL_MM = 1.2                                    # 2º U da pele no croqui do anel (006/007)
R_CIRCULO_T = 0.225                                      # raio do círculo da barra cortada (sapata: 0,225·t)
RAIO_GRUPO_T = 3.0                                       # altura (em t) da marca do grupo da faixa no corte


SIMB_TRACO_MM, SIMB_TRI_MM, SIMB_LETRA_U_MM, SIMB_LETRA_N_MM = 9.0, 3.0, 3.1, 2.3   # símbolo de corte do BE25

def croquis_fendilhamento(d: "_Desenho", x: float, topo: float, vao: float) -> float:
    """D-666: os croquis dos estribos do fendilhamento lado a lado a partir de x, o topo em `topo` (uma marca para os
    pilares de medidas iguais, com a soma das quantidades). Devolve o x livre à direita do último."""
    from dataclasses import replace
    f = d.f
    por_marca: dict[int, list] = {}
    for p in d.fendilhamento():
        por_marca.setdefault(p.marca, []).append(p)
    for ps in por_marca.values():
        novos = d.estribo_como_viga(replace(ps[0], quantidade=sum(q.quantidade for q in ps)))
        c = f.caixa(novos)
        _mover(novos, x - c[0], topo - c[3])
        x = f.caixa(novos)[2] + 2 * vao
    return x


def simbolo_corte(f, p, u, n, letra: str) -> None:
    """Símbolo de corte do BE25 (medidas de papel): traço de 9 mm na direção do corte saindo de `p` para fora
    (`u`), triângulo vazado de 3 × 3 mm na ponta de fora, voltado para o lado visto (`n`), e a letra do mesmo lado,
    na parte de dentro do traço (vertical no corte vertical, lida de baixo para cima)."""
    mm = f.mm
    q = (p[0] + u[0] * SIMB_TRACO_MM * mm, p[1] + u[1] * SIMB_TRACO_MM * mm)
    f.prim(N_CORTE, "Linha", [p, q])
    b0 = (q[0] - u[0] * SIMB_TRI_MM * mm, q[1] - u[1] * SIMB_TRI_MM * mm)
    topo = (q[0] - u[0] * SIMB_TRI_MM / 2 * mm + n[0] * SIMB_TRI_MM * mm,
            q[1] - u[1] * SIMB_TRI_MM / 2 * mm + n[1] * SIMB_TRI_MM * mm)
    f.prim(N_CORTE, "Polilinha", [b0, topo, q], fechada=True)
    d = SIMB_LETRA_U_MM * mm
    c = (p[0] + u[0] * d + n[0] * SIMB_LETRA_N_MM * mm, p[1] + u[1] * d + n[1] * SIMB_LETRA_N_MM * mm)
    f.texto(N_CORTE, letra, c, altura_mm=TITULO_MM, angulo=0.0 if abs(u[1]) < 1e-9 else math.pi / 2)


def _gancho_135(canto, vindo_de, centro, comprimento):
    """Ponta do gancho a 135° no `canto` da barra que chega de `vindo_de`: a perna faz 45° com o trecho anterior
    (dobra de 135°), do lado de dentro (o mais perto do `centro`)."""
    rx, ry = vindo_de[0] - canto[0], vindo_de[1] - canto[1]
    n = math.hypot(rx, ry)
    rx, ry = rx / n, ry / n
    c = math.sqrt(0.5)
    candidatos = [(canto[0] + comprimento * (rx * c - s * ry * c), canto[1] + comprimento * (s * rx * c + ry * c))
                  for s in (1.0, -1.0)]
    return min(candidatos, key=lambda p: math.dist(p, centro))


def _estribo_escritorio(b: float, h: float, mm: float, inclinar: str, g: float) -> list:
    """Pontos do estribo desenhado (m), canto de baixo à esquerda em (0, 0); ver `Desenhista.estribo`."""
    a, r = ABERTURA_MM * mm, RECUO_MM * mm
    centro = (b / 2, h / 2)
    if inclinar == "topo":
        q = (r, h + a)                                       # ponta do lado de cima, levantada
        miolo = [(0.0, h), (0.0, 0.0), (b, 0.0), (b, h), q]
        return [_gancho_135((0.0, h), (0.0, 0.0), centro, g)] + miolo + [_gancho_135(q, (b, h), centro, g)]
    if inclinar == "esquerda":
        q = (-a, h - DESCIDA_MM * mm)                        # ponta do lado esquerdo, aberta para fora
        miolo = [q, (0.0, 0.0), (b, 0.0), (b, h), (0.0, h)]
        return [_gancho_135(q, (0.0, 0.0), centro, g)] + miolo + [_gancho_135((0.0, h), (b, h), centro, g)]
    raise ValueError("inclinar deve ser 'topo' ou 'esquerda'")


def _mover(objetos: list, dx: float, dy: float) -> None:
    sd._mover_croqui(objetos, dx, dy)


def _mover_corte(objetos: list, dx: float, dy: float) -> None:
    sd._transladar(objetos, dx, dy)


def lastro(f, la: float, lb: float) -> None:
    """Lastro de concreto magro (LASTRO de altura) sob o bloco entre u = la e u = lb, com linhas a 45° de passo 1,2·LASTRO
    como a prancha 005 (Q.9e3); trecho de largura nula não sai."""
    if lb - la < 1e-6:
        return
    f.prim(N_LASTRO, "Polilinha", [(la, -LASTRO), (lb, -LASTRO), (lb, 0.0), (la, 0.0)], fechada=True)
    xs = la - LASTRO                    # linhas a 45°: y = −L + (x − xs), recortadas em [la, lb]
    while xs < lb:
        xa, xb_ = max(la, xs), min(lb, xs + LASTRO)
        if xb_ - xa > 1e-4:
            f.prim(N_LASTRO, "Linha", [(xa, -LASTRO + xa - xs), (xb_, -LASTRO + xb_ - xs)])
        xs += 1.2 * LASTRO


def documento(bloco: Bloco, arm: ar.ArmacaoBloco, escala: int = ESCALA,
              estribo_lados_cm: tuple[float, float] | None = None,
              estacas_bloco_maior: int = 4) -> dd.DocumentoDesenho:
    """Documento "armadura_fundacao" do bloco no arranjo do modelo do escritório (cabeçalho do módulo). Com mais
    estacas que `estacas_bloco_maior` (critério blocos_estacas_bloco_maior, D-253), o arranjo de bloco maior das
    pranchas 006/007 (Q.9f)."""
    d = _Desenho(bloco, arm, escala, estacas_bloco_maior)
    f, t = d.f, d.t
    vao = VAO * t
    d.planta()
    d.fendilhamento_planta()                          # Q.6g4 (D-666): estribos em volta do pilar
    planta = f.caixa()

    # dobra da pele à direita da planta; a faixa dela vai no CORTE A-A (feito antes, para ter a posição)
    n_aa = len(f.objetos)
    aa = d.corte("x")
    faixa_pele_aa = d.faixa_pele
    cx = f.caixa(aa)
    dy_cortes = planta[1] - 2.5 * vao - cx[3]
    dx_aa = 0.0              # alinhado com a planta, como o de 2 estacas (pedido de 21/11/2026, BE25 em todos os blocos)
    _mover_corte(aa, dx_aa, dy_cortes)
    faixa_pele = [(faixa_pele_aa[0][0] + dx_aa, faixa_pele_aa[0][1] + dy_cortes),
                  (faixa_pele_aa[1][0] + dx_aa, faixa_pele_aa[1][1] + dy_cortes)] + faixa_pele_aa[2:]
    caixa_aa = f.caixa(f.objetos[n_aa:])
    f.texto(N_VISTAS, "CORTE  A - A", (caixa_aa[0], caixa_aa[3] + 2.5 * t), altura_mm=TITULO_MM, alinhar="esquerda")

    n_bb = len(f.objetos)
    bb = d.corte("y")
    cx = f.caixa(bb)
    dx_bb = caixa_aa[2] + vao + AFASTA_BB_T * t - cx[0]
    _mover_corte(bb, dx_bb, dy_cortes)
    caixa_bb = f.caixa(f.objetos[n_bb:])
    f.texto(N_VISTAS, "CORTE  B - B", (caixa_bb[0], caixa_bb[3] + 2.5 * t), altura_mm=TITULO_MM, alinhar="esquerda")
    xb = d.faixa_pele[0][0] + caixa_bb[0] - cx[0]
    with f.no_conjunto(f"N{d.pecas['pele'].marca}"):     # o texto da faixa da pele (23/11/2026)
        f.texto(N_COTA, _texto_faixa_pele(d.pecas["pele"]),
                (xb - 0.6 * t, (caixa_bb[1] + caixa_bb[3]) / 2), angulo=math.pi / 2)

    pele = d.pecas["pele"]
    novos = d.ferro_u(pele, faixa_pele, para_cima=True, grupos=pele.grupos)
    if d.maior:
        novos += d.segundo_u_da_pele(pele)
    cx = f.caixa(novos)
    yf = _caixa_bloco(bloco)[3]                     # o topo do croqui na face de cima da forma em planta (BE25)
    _mover(novos, max(caixa_bb[0], planta[2] + vao) - cx[0], yf - cx[3])
    topo_pele = f.caixa(novos)[3]

    # dobras embaixo dos cortes
    # (fatia de blocos, 21/11/2026) as faixas das barras a mais sobre as estacas embaixo do corte da direção delas,
    # depois da malha inferior, como o tirante N2 do BE25 da prancha 007; sem faixa própria, a quantidade no ferro
    x0, y0, x1, y1 = _caixa_bloco(bloco)
    for familias, caixa, eixo, meio in ((("superior x", "inferior x"), caixa_aa, "x", (x0 + x1) / 2 + dx_aa),
                                        (("superior y", "inferior y"), caixa_bb, "y", (y0 + y1) / 2 + dx_bb)):
        baixo = caixa[1] - vao
        itens = [(d.pecas[fam], d.faixa[fam], fam.startswith("inferior"), 1) for fam in familias]
        # as faixas da mesma marca num croqui só, «kxn» quando iguais (B10 da 006: «2x9 N2», 21/11/2026)
        por_marca: dict[int, list] = {}
        for p in arm.pecas:
            if p.familia == f"faixa {eixo}":
                por_marca.setdefault(p.marca, []).append(p)
        for ps in por_marca.values():
            iguais = len({p.quantidade for p in ps}) == 1
            itens.append((ps[0], None, True, sum(p.quantidade for p in ps), len(ps) if iguais else 1))
        for peca, faixa, para_cima, quantidade, *k in itens:
            novos = d.ferro_u(peca, faixa, para_cima=para_cima, quantidade=quantidade, grupos=k[0] if k else 1)
            cx = f.caixa(novos)
            # as pernas do U embaixo das da forma no corte (o croqui começa em x = 0 e tem o reto de largura)
            _mover(novos, meio - peca.trechos[1] / 200.0, baixo - cx[3])
            baixo = f.caixa(novos)[1] - vao
    xd = f.caixa()[2] + vao
    # arranque e estribo à direita
    topo = caixa_aa[1]
    faixa_estribo = None
    if "arranque" in d.pecas:
        novos = d.ferro_reto(d.pecas["arranque"])
        cx = f.caixa(novos)
        _mover(novos, xd - cx[0], topo - cx[3])
        xa = novos[0].ferro.pontos[0][0]
        y1a = novos[0].ferro.pontos[1][1]
        xd = f.caixa(novos)[2] + 2 * vao
        if "estribo" in d.pecas:              # os estribos do arranque se distribuem ao longo dele
            e = d.pecas["estribo"]
            se = (e.espacamento_cm or 1) / 100
            faixa_estribo = [(xa + 1.5 * t, y1a - (e.quantidade - 1) * se), (xa + 1.5 * t, y1a), se, e.quantidade]
    if "estribo" in d.pecas and estribo_lados_cm is not None:
        novos = d.estribo(d.pecas["estribo"], *estribo_lados_cm, faixa=faixa_estribo)
        cx = f.caixa(novos)
        _mover(novos, xd - cx[0], topo - 3 * vao - cx[3])

    # Q.6g4 (D-666): os croquis dos estribos do fendilhamento à direita de tudo, o topo no do croqui da pele
    croquis_fendilhamento(d, f.caixa()[2] + vao, topo_pele, vao)
    # «PLANTA» na mesma posição relativa dos títulos dos cortes, como o de 2 estacas (21/11/2026): na face esquerda da
    # forma, 2,5·t acima do texto da faixa de cima; o título e a escala acima de tudo
    topo_planta = max(fx[0][1] for fx in d.faixa.values()) + (AFASTAMENTO_TEXTO_MM + TEXTO_MM) * f.mm
    f.texto(N_VISTAS, "PLANTA", (x0, topo_planta + 2.5 * t), altura_mm=TITULO_MM, alinhar="esquerda")
    ytopo = f.caixa()[3]
    f.texto(N_VISTAS, f"(ESCALA 1:{escala})", (planta[0], ytopo + 1.5 * t), altura_mm=TITULO_MM, alinhar="esquerda")
    f.texto(N_TITULO, bloco.id, (planta[0], ytopo + 4.0 * t), altura_mm=NOME_MM, alinhar="esquerda")
    doc = dd.DocumentoDesenho(tipo="armadura_fundacao", nome=bloco.id, escala=escala,
                              niveis=[dd.NivelDesenho(n, nome) for n, nome in NIVEIS], objetos=f.objetos)
    doc.aplicacao = {"tipo": "bloco", "formato": FORMATO_ESCRITORIO, "escala": escala,
                     "dados": bloco_para_dict(bloco), "pecas": [asdict(p) for p in arm.pecas],
                     "folgas_3d": arm.folgas_3d,
                     "objetos": [o.id for o in doc.objetos]}
    return doc


def _texto_faixa_pele(p: ar.Peca) -> str:
    return f"{p.grupos}x{p.quantidade} N{p.marca} C/{p.espacamento_cm}"


def vista_alem(contorno, eixo: str, v: float) -> tuple:
    """(trechos, us) do pilar ALÉM do plano de corte, em vista, na mesma convenção das sapatas: o A-A (eixo "x") é
    visto de baixo e vê o que fica em y > v; o B-B (eixo "y") é visto da direita e vê o que fica em x < v. `trechos`:
    a projeção dessa parte em u; `us`: as arestas verticais dela (vértices projetados)."""
    pts = [tuple(p) for p in contorno]

    def lado(p):                                     # > 0 além do plano
        return (p[1] - v) if eixo == "x" else (v - p[0])
    rec = []
    for a, b in zip(pts, pts[1:] + pts[:1]):
        la, lb = lado(a), lado(b)
        if la >= -1e-12:
            rec.append(a)
        if la * lb < 0:
            k = la / (la - lb)
            rec.append((a[0] + k * (b[0] - a[0]), a[1] + k * (b[1] - a[1])))
    if len(rec) < 3 or max(lado(p) for p in rec) < 1e-6:
        return [], []
    us = sorted({round(p[0] if eixo == "x" else p[1], 9) for p in rec if lado(p) > 1e-6})
    proj = [p[0] if eixo == "x" else p[1] for p in rec]
    return [(min(proj), max(proj))], us


def _menos(intervalos, cortes) -> list:
    """`intervalos` sem os trechos `cortes`."""
    saida = []
    for a, b in intervalos:
        x = a
        for u0, u1 in sorted(cortes):
            if u1 <= x + 1e-9 or u0 >= b - 1e-9:
                continue
            if u0 > x + 1e-9:
                saida.append((x, u0))
            x = max(x, u1)
        if b > x + 1e-9:
            saida.append((x, b))
    return saida
