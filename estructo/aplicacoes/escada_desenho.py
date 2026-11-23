"""P.6g2: documento de desenho da armação da escada lisa, no padrão das pranchas do escritório. Sem Qt.

Arranjo pela prancha de escada do escritório (privado/REF-ESCADAS, fora do repositório) e pelo detalhe de blocos
(`bloco_desenho`), que fixou o formato dos textos (Q.9b):
- título com o nome do lance e "(ESCALA 1:25)"; "PLANTA" em cima;
- planta: contorno do lance, divisas dos degraus, seta de subida com "SOBE", marcas do corte A-A no eixo e as faixas de
  distribuição: a da N1 no meio do lance e as das N2 a 1/8 do vão de cada ponta (no meio da negativa), na largura;
- "Corte A-A" (ao longo da linha de subida) embaixo da planta: perfil de concreto (`escadas.perfil_da_lisa`), N1 a c
  do fundo com os ganchos subindo, N2 a c da face de cima nas duas pontas com os ganchos descendo, N3 cortadas
  (pontos) sobre a N1 e sob a N2; os apoios nas pontas (viga, pilar, laje, P.6g3a, `escada_apoios`); cotas do vão em projeção, da subida e da espessura;
- dobras da N1 e das duas N2 (uma por ponta, cada uma com a sua faixa) inclinadas, paralelas ao lance, como na
  prancha de escada do escritório (D-352, item 7): a N1 por baixo do lance e as N2 em cima do gabarito, com os ganchos
  para baixo (pedido de 15/11/2026); a N3 reta embaixo do corte;
- sem tabela e sem notas no detalhe: a tabela é a geral da folha (decisão do Eng. Rodrigo, 14/11/2026).

Cada posição é um `Ferro` com o comprimento declarado pelo arranjo (`escada_lisa.armar`); as tabelas, o resumo e a
conferência saem dos ferros, como nos outros documentos da Fase P. Coordenadas em m: planta com o pé do lance na
origem e a subida em +x; corte em (s, z) com o pé em z = 0.
"""
from __future__ import annotations

import math
from dataclasses import asdict

from estructo.aplicacoes import escada_lisa as el
from estructo.aplicacoes import sapata_desenho as sd
from estructo.desenho import documento as dd
from estructo.desenho.ferro_desenho import FORMATO_ESCRITORIO, Ferro
from estructo.modelo import escadas as es

N_FORMA, N_FERRO, N_COTA, N_TITULO = 216, 220, 221, 222
N_BARRA_CORTE, N_CORTE, N_CIRCULO = 224, 225, 226
N_VISTAS, N_INDICACAO = 235, 240
# Camadas da prancha de escada do escritório (P.7q): a forma, «Corte A-A», o sentido e o multiplicador «6X» em
# INDICACAO; «PLANTA» e a escala em TEXTARM; só o nome do lance em TITULOS
NIVEIS = ((N_FORMA, "Forma (indicação)"), (N_FERRO, "Armaduras"), (N_COTA, "Cotas"), (N_TITULO, "Título"),
          (N_BARRA_CORTE, "Barras cortadas"), (N_CORTE, "Marcas de corte"), (N_CIRCULO, "Círculos das barras"),
          (N_VISTAS, "Títulos das vistas"), (N_INDICACAO, "Indicações"))
ESCALA = 25
NOME_MM, TITULO_MM, TEXTO_MM = 4.0, 3.0, 2.0      # como o detalhe de blocos (10, 7,5 e 5 cm de texto em 1:25)
VAO = 4.0                                         # t entre as vistas


class _Desenho:
    def __init__(self, escada, arm: el.ArmacaoEscada, escala: int, apoios=()):
        self.e, self.arm = escada, arm
        self.apoios = tuple(apoios)
        self.f = sd._Folha(escala)
        self.t = self.f.t
        self.pecas = {p.familia: p for p in arm.pecas}
        self.faixas: dict[str, list] = {}

    # ------------------------------------------------------------------ planta
    def planta(self) -> None:
        f, t, e, arm = self.f, self.t, self.e, self.arm
        L, b, c = arm.vao, arm.largura, arm.cobrimento
        f.prim(N_FORMA, "Polilinha", [(0.0, -b / 2), (L, -b / 2), (L, b / 2), (0.0, b / 2)], fechada=True)
        for s in es.inicios_dos_pisos(e)[1:-1]:
            f.prim(N_FORMA, "Linha", [(s, -b / 2), (s, b / 2)])
        # seta de subida no eixo, ponta no topo (como a planta de fôrmas, `escadas.linhas_da_planta`)
        f.prim(N_FORMA, "Linha", [(0.0, 0.0), (L, 0.0)])
        perna = min(b / 4, L / 4)
        for sg in (1, -1):
            a = math.radians(30)
            f.prim(N_FORMA, "Linha", [(L, 0.0), (L - perna * math.cos(a), sg * perna * math.sin(a))])
        f.texto(N_INDICACAO, "SOBE", (0.6 * t, 0.8 * t), alinhar="esquerda")
        f.cota((0.0, -b / 2), (L, -b / 2), (0.0, -1.0), 1.6 * t, L)
        f.cota((L, -b / 2), (L, b / 2), (1.0, 0.0), 1.6 * t, b)
        # faixas: a da N1 no meio do lance; as das N2 no meio de cada negativa (1/8 do vão a partir da ponta)
        n1, n2 = self.pecas["inferior"], self.pecas["negativa"]
        ya, yb = -b / 2 + c, b / 2 - c
        self.faixas["inferior"] = [(L / 2, ya), (L / 2, yb), n1.espacamento, n1.quantidade]
        x_neg = el.ParametrosEscada().fracao_negativa * L / 2
        n_ponta = n2.quantidade // 2
        self.faixas["negativa pé"] = [(x_neg, ya), (x_neg, yb), n2.espacamento, n_ponta]
        self.faixas["negativa topo"] = [(L - x_neg, ya), (L - x_neg, yb), n2.espacamento, n_ponta]
        # marcas do corte A-A no eixo, fora das cotas
        for xa, xb in ((-4.0 * t, -2.4 * t), (L + 4.0 * t, L + 5.6 * t)):
            f.prim(N_CORTE, "Linha", [(xa, 0.0), (xb, 0.0)])
            f.prim(N_CORTE, "Linha", [(xa, 0.0), (xa, -0.8 * t)])
            f.texto(N_CORTE, "A", ((xa + xb) / 2, 0.9 * t), altura_mm=TITULO_MM)

    # ------------------------------------------------------------------ corte
    def corte(self) -> list:
        f, t, e, arm = self.f, self.t, self.e, self.arm
        n0 = len(f.objetos)
        L, h, c = arm.vao, arm.espessura, arm.cobrimento
        perfil = es.perfil_da_lisa(e)
        f.prim(N_FORMA, "Polilinha", perfil, fechada=True)
        self._apoios(perfil)
        (s0, z0), (s1, z1) = perfil[0], perfil[1]               # o fundo, do pé ao topo (tg α = espelho / piso)
        tg = (z1 - z0) / (s1 - s0)
        comp = math.hypot(1.0, tg)
        d = (1.0 / comp, tg / comp)                           # ao longo do fundo
        n = (-d[1], d[0])                                     # normal para cima

        def p(s: float, off: float) -> tuple:
            """Ponto no fundo em projeção s, afastado `off` na normal."""
            return (s + n[0] * off, z0 + (s - s0) * tg + n[1] * off)

        g = h - 2 * c
        n1, n2, n3 = self.pecas["inferior"], self.pecas["negativa"], self.pecas["distribuicao"]
        a, bb = p(c, c), p(L - c, c)
        f.prim(N_FERRO, "Polilinha", [(a[0] + n[0] * g, a[1] + n[1] * g), a, bb, (bb[0] + n[0] * g, bb[1] + n[1] * g)])
        reto2 = n2.reto_cm / 100.0 / arm.um_sobre_cos           # em projeção
        for sa, sb in ((c, c + reto2), (L - c - reto2, L - c)):
            a, bb = p(sa, h - c), p(sb, h - c)
            f.prim(N_FERRO, "Polilinha", [(a[0] - n[0] * g, a[1] - n[1] * g), a, bb,
                                          (bb[0] - n[0] * g, bb[1] - n[1] * g)])
        # N3 cortadas: sobre a N1 em todo o lance e sob a N2 nas pontas, no espaçamento ao longo da rampa
        r1 = c + (n1.bitola + n3.bitola / 2) / 1000
        r2 = h - c - (n2.bitola + n3.bitola / 2) / 1000
        passo = n3.espacamento / arm.um_sobre_cos
        k = el._n((L - 2 * c) * arm.um_sobre_cos, n3.espacamento)
        for i in range(k):
            self._ponto(*p(c + i * passo, r1), n3.bitola)
        k2 = el._n(reto2 * arm.um_sobre_cos, n3.espacamento)
        for sa, sinal in ((c, 1), (L - c, -1)):
            for i in range(k2):
                self._ponto(*p(sa + sinal * i * passo, r2), n3.bitola)
        # faixa da distribuição paralela abaixo do fundo do lance, como na rotina de escadas do Eng. Rodrigo (lisa.lsp,
        # 23/11/2026): linha a 4,2 t do fundo, chamadas do concreto (folga de 0,5 t) até 1 t além da linha, setas abertas
        # nas pontas e «N3 ø 6.3 C/15» acima da linha, a 40 % dela
        from estructo.desenho.ferro_desenho import seta_aberta
        D = 4.2 * t
        k1, k2 = (s0, z0), (s1, z1)
        la, lb_ = ((k[0] - n[0] * D, k[1] - n[1] * D) for k in (k1, k2))
        f.prim(N_COTA, "Linha", [la, lb_])
        for k, q in ((k1, la), (k2, lb_)):
            f.prim(N_COTA, "Linha", [(k[0] - n[0] * 0.5 * t, k[1] - n[1] * 0.5 * t),
                                     (q[0] - n[0] * 1.0 * t, q[1] - n[1] * 1.0 * t)])
        for q, u in ((la, (-d[0], -d[1])), (lb_, d)):
            for r in seta_aberta(q, u, f.mm):
                f.prim(N_COTA, "Linha", list(r))
        rot = f"N{n3.marca} ø {n3.bitola:g} C/{el._cm(n3.espacamento):g}"
        m = (la[0] + 0.4 * (lb_[0] - la[0]) + n[0] * 0.9 * t, la[1] + 0.4 * (lb_[1] - la[1]) + n[1] * 0.9 * t)
        f.texto(N_COTA, rot, m, angulo=math.atan(tg))
        # dobras inclinadas, paralelas ao lance e afastadas por baixo dele, como na prancha de escada do escritório
        # (D-352, item 7): a N1 de ponta a ponta e as N2 debaixo da ponta de cada uma
        # (pedido do Eng. Rodrigo, 15/11/2026): as N2 negativas ficam em cima do gabarito, com os ganchos para baixo,
        # afastadas da quina dos degraus (h + espelho·cos α na normal) mais o gancho e uma folga
        alfa = math.atan(tg)
        acima = h + float(e.espelho) / comp + n2.gancho_cm / 100 + 3.0 * t
        for peca, faixa, cima, s_ini, off in (
                (n1, self.faixas["inferior"], True, c, -(4.2 + 3.0) * t - n1.gancho_cm / 100),   # abaixo da faixa
                (n2, self.faixas["negativa pé"], False, c, acima),
                (n2, self.faixas["negativa topo"], False, L - c - reto2, acima)):
            self._inclinar(self.ferro_u(peca, faixa, cima), alfa, p(s_ini, off))
        # cotas: vão em projeção embaixo de tudo, subida à direita, espessura na normal no meio
        # as linhas de chamada das cotas saem de fora do desenho (pedido do Eng. Rodrigo, 23/11/2026: a da subida
        # cruzava a chegada e o ferro, a do vão cortava a viga da base): os pontos medidos ficam na borda da caixa do
        # corte, na mesma projeção, e a linha de cota no mesmo lugar de antes
        cx = self.f.caixa(f.objetos[n0:])
        f.cota((0.0, cx[1]), (L, cx[1]), (0.0, -1.0), 1.6 * t, L)
        topo = max(q[1] for q in perfil)
        f.cota((cx[2], 0.0), (cx[2], topo), (1.0, 0.0), 1.6 * t, topo)
        m = p(L * 0.3, 0.0)
        f.cota(m, (m[0] + n[0] * h, m[1] + n[1] * h), (d[1], -d[0]), 1.0 * t, h)
        return f.objetos[n0:]

    def _apoios(self, perfil) -> None:
        """P.6g3a: os apoios (viga, pilar, laje) nas pontas, unidos e sem o perfil do lance (`escada_apoios`); o nome da
        viga e do pilar embaixo da seção."""
        from estructo.aplicacoes import escada_apoios as eap
        f, t = self.f, self.t
        for pol in eap.poligonos(self.apoios, perfil):
            f.prim(N_FORMA, "Polilinha", pol, fechada=True)
        for a in self.apoios:
            if a.tipo in ("Viga", "Pilar"):
                f.texto(N_INDICACAO, a.nome, ((a.s0 + a.s1) / 2, a.z_topo - a.altura - 1.2 * t))

    def _ponto(self, u: float, z: float, bitola: float) -> None:
        r = max(bitola / 2000, 0.2 * self.t)
        self.f.prim(N_CIRCULO, "Círculo", [(u, z)], raio=r)
        self.f.prim(N_BARRA_CORTE, "Círculo", [(u, z)], raio=0.5 * r)

    def _inclinar(self, objetos: list, alfa: float, origem: tuple) -> None:
        """Gira a dobra (feita na horizontal, base na origem) de `alfa` e leva a origem para `origem`."""
        ca, sa = math.cos(alfa), math.sin(alfa)

        def girar(q):
            return (origem[0] + ca * q[0] - sa * q[1], origem[1] + sa * q[0] + ca * q[1])

        for o in objetos:
            if o.ferro is not None:
                o.ferro.pontos = [girar(q) for q in o.ferro.pontos]
        sd._mover(objetos, girar, alfa)

    # ------------------------------------------------------------------ dobras
    def ferro_u(self, peca: el.PecaEscada, faixa, para_cima: bool) -> list:
        f, t = self.f, self.t
        n0 = len(f.objetos)
        perna, reto = peca.gancho_cm / 100, peca.reto_cm / 100
        s = 1.0 if para_cima else -1.0
        pts = [(0.0, s * perna), (0.0, 0.0), (reto, 0.0), (reto, s * perna)]
        f.objetos.append(dd.ObjetoDesenho(nivel=N_FERRO, ferro=Ferro(
            pontos=pts, bitola=peca.bitola, aco="50A", marca=peca.marca, faixa=faixa,
            comprimento_cm=peca.comprimento_cm)))
        f.texto(N_COTA, f"{peca.reto_cm:g}", (reto / 2, s * 0.9 * t))
        for u in (-0.9 * t, reto + 0.9 * t):
            f.texto(N_COTA, f"{peca.gancho_cm:g}", (u, s * perna / 2), angulo=math.pi / 2)
        return f.objetos[n0:]

    def ferro_reto(self, peca: el.PecaEscada) -> list:
        f, t = self.f, self.t
        n0 = len(f.objetos)
        reto = peca.reto_cm / 100
        f.objetos.append(dd.ObjetoDesenho(nivel=N_FERRO, ferro=Ferro(
            pontos=[(0.0, 0.0), (reto, 0.0)], bitola=peca.bitola, aco="50A" if peca.bitola >= 6.3 else "60A",
            marca=peca.marca, quantidade=peca.quantidade, tipo="reto", comprimento_cm=peca.comprimento_cm)))
        f.texto(N_COTA, f"{peca.reto_cm:g}", (reto / 2, -0.9 * t))
        return f.objetos[n0:]


def documento(escada, arm: el.ArmacaoEscada, escala: int = ESCALA, apoios=()) -> dd.DocumentoDesenho:
    """Documento "armadura_escada" do lance no arranjo do cabeçalho do módulo; `apoios` (`escada_apoios.ApoioNoCorte`)
    entram no corte A-A (P.6g3a)."""
    d = _Desenho(escada, arm, escala, apoios)
    f, t = d.f, d.t
    vao = VAO * t
    d.planta()
    planta = f.caixa()

    n_aa = len(f.objetos)
    aa = d.corte()
    cx = f.caixa(aa)
    sd._mover_croqui(aa, planta[0] - cx[0], planta[1] - 2.5 * vao - cx[3])      # com as dobras inclinadas
    caixa_aa = f.caixa(f.objetos[n_aa:])
    f.texto(N_INDICACAO, "Corte A-A", (caixa_aa[0], caixa_aa[3] + 2.0 * t), altura_mm=TITULO_MM, alinhar="esquerda")

    # dobras embaixo do corte, uma por linha, alinhadas à esquerda do corte
    baixo = caixa_aa[1] - vao
    pecas = d.pecas
    objs = d.ferro_reto(pecas["distribuicao"])          # a N3, transversal, reta embaixo do corte
    c = f.caixa(objs)
    # embaixo de tudo, centrada no lance (rotina de escadas do Eng. Rodrigo, 23/11/2026)
    sd._mover_croqui(objs, (caixa_aa[0] + caixa_aa[2]) / 2 - (c[0] + c[2]) / 2, baixo - c[3])

    y1 = f.caixa()[3]
    f.texto(N_VISTAS, "PLANTA", (planta[0], y1 + 1.5 * t), altura_mm=TITULO_MM, alinhar="esquerda")
    f.texto(N_VISTAS, f"(ESCALA 1:{escala})", (planta[0], y1 + 4.5 * t), altura_mm=TITULO_MM, alinhar="esquerda")
    f.texto(N_TITULO, escada.nome, (planta[0], y1 + 7.0 * t), altura_mm=NOME_MM, alinhar="esquerda")
    doc = dd.DocumentoDesenho(tipo="armadura_escada", nome=escada.nome, escala=escala,
                              niveis=[dd.NivelDesenho(nv, nome) for nv, nome in NIVEIS], objetos=f.objetos)
    doc.aplicacao = {"tipo": "escada", "formato": FORMATO_ESCRITORIO, "escala": escala, "escada_id": escada.id,
                     "pecas": [asdict(p) for p in arm.pecas], "objetos": [o.id for o in doc.objetos]}
    return doc
