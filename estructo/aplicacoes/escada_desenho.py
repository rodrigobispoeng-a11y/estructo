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

from estructo.desenho.titulos import TITULO_DETALHE_MM
import math
from functools import wraps
from dataclasses import asdict

from estructo.aplicacoes import escada_lisa as el
from estructo.aplicacoes import sapata_desenho as sd
from estructo.desenho import documento as dd
from estructo.desenho.ferro_desenho import FORMATO_ESCRITORIO, Ferro
from estructo.modelo import escadas as es

N_FORMA, N_FERRO, N_COTA, N_TITULO = 216, 220, 221, 222
N_BARRA_CORTE, N_CORTE, N_CIRCULO = 224, 225, 226
N_VISTAS, N_INDICACAO = 235, 240
N_PROJECAO = 241                                  # D-543: degraus atrás da viga do balanço, no corte A-A
# Camadas da prancha de escada do escritório (P.7q): a forma, «Corte A-A», o sentido e o multiplicador «6X» em
# INDICACAO; «PLANTA» e a escala em TEXTARM; só o nome do lance em TITULOS
NIVEIS = ((N_FORMA, "Forma (indicação)"), (N_FERRO, "Armaduras"), (N_COTA, "Cotas"), (N_TITULO, "Título"),
          (N_BARRA_CORTE, "Barras cortadas"), (N_CORTE, "Marcas de corte"), (N_CIRCULO, "Círculos das barras"),
          (N_VISTAS, "Títulos das vistas"), (N_INDICACAO, "Indicações"),
          (N_PROJECAO, "Projeção dos degraus (tracejada TQS)"))
ESCALA = 25
NOME_MM, TITULO_MM, TEXTO_MM = TITULO_DETALHE_MM, 3.0, 2.0      # como o detalhe de blocos (10, 7,5 e 5 cm de texto em 1:25)
VAO = 4.0                                         # t entre as vistas


def _legivel(ang: float) -> float:
    """esc:ang-leg: ângulo entre −90° e +90° (texto de pé)."""
    ang = ang % (2 * math.pi)
    return ang - math.pi if math.pi / 2 < ang <= 1.5 * math.pi else (ang - 2 * math.pi if ang > 1.5 * math.pi else ang)


def _da_peca(fn):
    """O que o método desenha é do conjunto da peça (1º argumento depois de self, «N<marca>»): o ferro como conjunto
    (pedido do Eng. Rodrigo de 23/11/2026: a barra, o croqui, os círculos do corte e os textos saem juntos)."""
    @wraps(fn)
    def g(self, peca, *a, **k):
        with self.f.no_conjunto(f"N{peca.marca}"):
            return fn(self, peca, *a, **k)
    return g


class _Desenho:
    def __init__(self, escada, arm: el.ArmacaoEscada, escala: int, apoios=()):
        self.e, self.arm = escada, arm
        self.apoios = tuple(apoios)
        self.f = sd._Folha(escala)
        self.t = self.f.t
        self.pecas = {p.familia: p for p in arm.pecas}
        self.faixas: dict[str, list] = {}
        self.viga = es.tipo(escada) in ("Espinha de peixe", "Balanço")   # D-543: viga inclinada (escada_viga)
        self.plissada = not self.viga and not isinstance(arm, el.ArmacaoEscada)   # D-542: plissada pela rotina
        self.rotina = any(p.pontos for p in arm.pecas)       # D-541: barras pela rotina de escadas (com apoios)

    # ------------------------------------------------------------------ planta
    def planta(self) -> None:
        f, t, e, arm = self.f, self.t, self.e, self.arm
        L, b, c = arm.vao, arm.largura, arm.cobrimento
        f.prim(N_FORMA, "Polilinha", [(0.0, -b / 2), (L, -b / 2), (L, b / 2), (0.0, b / 2)], fechada=True)
        for s in es.inicios_dos_pisos(e)[1:-1]:
            f.prim(N_FORMA, "Linha", [(s, -b / 2), (s, b / 2)])
        # seta de subida no eixo, ponta no topo (como a planta de fôrmas, `escadas.linhas_da_planta`)
        perna = min(b / 4, L / 4)
        for sg in (1, -1):
            a = math.radians(30)
            f.prim(N_FORMA, "Linha", [(L, 0.0), (L - perna * math.cos(a), sg * perna * math.sin(a))])
        # cotas (23/11, pedido do Eng. Rodrigo): o texto da cota fica do lado da peça, então a linha vai a 2,5 t para
        # sobrar 1 t entre o texto e a geometria; a largura de cada degrau em cadeia e o comprimento total por fora
        sk = es.inicios_dos_pisos(e)
        # D-543: no balanço a viga lateral fica ao lado dos degraus; as cotas saem da face de fora dela
        fv = es.faixa_da_viga(e) if es.tipo(e) == "Balanço" else None
        yb_ = min(-b / 2, fv[0]) if fv else -b / 2
        for s0, s1 in zip(sk[:-1], sk[1:]):
            if s1 - s0 > 1e-6:
                f.cota((s0, yb_), (s1, yb_), (0.0, -1.0), 2.5 * t, s1 - s0)
        f.cota((0.0, yb_), (L, yb_), (0.0, -1.0), 5.0 * t, L)
        f.cota((L, -b / 2), (L, b / 2), (1.0, 0.0), 2.5 * t, b)
        if fv:
            f.cota((L, fv[0]), (L, fv[1]), (1.0, 0.0), 2.5 * t, fv[1] - fv[0])
        self._perna_seta = perna * math.cos(math.radians(30))
        ya, yb = -b / 2 + c, b / 2 - c
        if self.plissada or self.viga:
            pass                                        # a rotina da plissada não tem faixas na planta (D-542)
        elif self.rotina:
            # D-541: cada faixa no meio do trecho da barra dentro do lance (o reforço a 4/5 do dele, para não cair
            # sobre a da chegada)
            for fam, p_ in self.pecas.items():
                if not p_.pontos or fam == "distribuicao":
                    continue
                if fam == "inferior":
                    x = L / 2
                else:
                    (sa_, _za), (sb_, _zb) = p_.pontos[2], p_.pontos[3]
                    k = 0.8 if fam == "reforco" else 0.5
                    x = min(max(sa_ + k * (sb_ - sa_), 0.0), L)
                self.faixas[fam] = [(x, ya), (x, yb), p_.espacamento, p_.quantidade]
        else:
            self._faixas_partida(L, ya, yb)
        self._afastar_faixas(L)
        # «SOBE» no começo do eixo, fora dos textos das faixas (escritos à esquerda da linha delas)
        # e fora das divisas dos degraus (P.12d6f, 07/12/2026: na escada curta o «SOBE» cruzava a do 1º degrau), com a
        # largura da Romans
        from estructo.desenho.fonte_romans import largura_do_texto
        x_sobe = 0.6 * t
        w_sobe = max(4.5 * t, largura_do_texto("SOBE", sd.TEXTO_MM) * f.mm)
        xs_f = sorted(v[0][0] for v in self.faixas.values())
        ocupado = [(x - 1.8 * t, x + 0.3 * t) for x in xs_f] + \
            [(s - 0.3 * t, s + 0.3 * t) for s in es.inicios_dos_pisos(e)[1:-1]]
        for _ in range(len(ocupado) + 1):
            bate = [hi for lo, hi in ocupado if x_sobe + w_sobe > lo and x_sobe < hi]
            if not bate:
                break
            x_sobe = max(bate) + 0.3 * t
        f.texto(N_INDICACAO, "SOBE", (x_sobe, 0.8 * t), alinhar="esquerda")
        # a linha de subida interrompida sob os textos das faixas (texto nunca sobre linha, 23/11)
        x0 = 0.0
        for x in xs_f:
            if x - 1.8 * t > x0:
                f.prim(N_FORMA, "Linha", [(x0, 0.0), (x - 1.8 * t, 0.0)])
            x0 = max(x0, x + 0.2 * t)
        if L > x0:
            f.prim(N_FORMA, "Linha", [(x0, 0.0), (L, 0.0)])
        # marcas do corte A-A no eixo, fora das cotas
        for xa, xb in ((-4.0 * t, -2.4 * t), (L + 4.0 * t, L + 5.6 * t)):
            f.prim(N_CORTE, "Linha", [(xa, 0.0), (xb, 0.0)])
            f.prim(N_CORTE, "Linha", [(xa, 0.0), (xa, -0.8 * t)])
            f.texto(N_CORTE, "A", ((xa + xb) / 2, 0.9 * t), altura_mm=TITULO_MM)

    def _afastar_faixas(self, L) -> None:
        """23/11 (texto nunca sobre a geometria): as faixas da planta saem da ponta da seta de subida e ficam a 2 t
        umas das outras, para o texto de uma (em pé, à esquerda da linha) não cair na outra nem na seta."""
        t = self.t
        lim = L - getattr(self, "_perna_seta", 0.0) - 0.4 * t
        itens = sorted(self.faixas.items(), key=lambda kv: kv[1][0][0])
        for fam, v in reversed(itens):
            x = min(v[0][0], lim)
            v[0], v[1] = (x, v[0][1]), (x, v[1][1])
            lim = x - 2.0 * t

    def _faixas_partida(self, L, ya, yb) -> None:
        # faixas: a da N1 no meio do lance; as das N2 no meio de cada negativa
        n1, n2 = self.pecas["inferior"], self.pecas["negativa"]
        self.faixas["inferior"] = [(L / 2, ya), (L / 2, yb), n1.espacamento, n1.quantidade]
        x_neg = n2.reto_cm / 100.0 / self.arm.um_sobre_cos / 2      # o meio da negativa, em projeção
        n_ponta = n2.quantidade // 2
        self.faixas["negativa pé"] = [(x_neg, ya), (x_neg, yb), n2.espacamento, n_ponta]
        self.faixas["negativa topo"] = [(L - x_neg, ya), (L - x_neg, yb), n2.espacamento, n_ponta]

    # ------------------------------------------------------------------ corte
    def corte(self) -> list:
        f, t, e, arm = self.f, self.t, self.e, self.arm
        n0 = len(f.objetos)
        self.ocupacao_desde(n0)
        L, h, c = arm.vao, arm.espessura, arm.cobrimento
        perfil = es.perfil_da_lisa(e)
        if not self.apoios:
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
        if self.rotina:
            self._corte_da_rotina(math.atan(tg))
            return f.objetos[n0:]
        a, bb = p(c, c), p(L - c, c)
        with f.no_conjunto(f"N{n1.marca}"):              # o ferro como conjunto (23/11/2026)
            f.prim(N_FERRO, "Polilinha", [(a[0] + n[0] * g, a[1] + n[1] * g), a, bb,
                                          (bb[0] + n[0] * g, bb[1] + n[1] * g)])
        reto2 = n2.reto_cm / 100.0 / arm.um_sobre_cos           # em projeção
        for sa, sb in ((c, c + reto2), (L - c - reto2, L - c)):
            a, bb = p(sa, h - c), p(sb, h - c)
            with f.no_conjunto(f"N{n2.marca}"):
                f.prim(N_FERRO, "Polilinha", [(a[0] - n[0] * g, a[1] - n[1] * g), a, bb,
                                              (bb[0] - n[0] * g, bb[1] - n[1] * g)])
        # N3 cortadas: sobre a N1 em todo o lance e sob a N2 nas pontas, no espaçamento ao longo da rampa
        r1 = c + (n1.bitola + n3.bitola / 2) / 1000
        r2 = h - c - (n2.bitola + n3.bitola / 2) / 1000
        passo = n3.espacamento / arm.um_sobre_cos
        k = el._n((L - 2 * c) * arm.um_sobre_cos, n3.espacamento)
        with f.no_conjunto(f"N{n3.marca}"):
            for i in range(k):
                self._ponto(*p(c + i * passo, r1), n3.bitola)
            k2 = el._n(reto2 * arm.um_sobre_cos, n3.espacamento)
            for sa, sinal in ((c, 1), (L - c, -1)):
                for i in range(k2):
                    self._ponto(*p(sa + sinal * i * passo, r2), n3.bitola)
            self._faixa_n3(f, t, perfil, d, n, tg, n3)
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
        self._cotas(n0, perfil, z0, L, h, p, d, n)
        return f.objetos[n0:]

    def _faixa_n3(self, f, t, perfil, d, n, tg, n3) -> None:
        (s0, z0), (s1, z1) = perfil[0], perfil[1]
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

    def _cotas(self, n0, perfil, z0, L, h, p, d, n) -> None:
        f, t = self.f, self.t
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

    # ------------------------------------------------------------------ corte pela rotina de escadas (D-541)
    def _texto_base(self, nivel, texto, base, ang) -> None:
        """Texto da rotina: `base` é o meio da linha de base (esc:tx com just = 1)."""
        t = self.t
        self.f.texto(nivel, texto, (base[0] - math.sin(ang) * t / 2, base[1] + math.cos(ang) * t / 2), angulo=ang)

    def _corte_da_rotina(self, al: float) -> None:
        """O corte A-A como o esc:lisa-desenha da rotina de escadas do Eng. Rodrigo (lisa.lsp 1.9), com alt = t (texto
        de 2 mm de papel): as barras no corte; os círculos da distribuição (raio 0,2 t) encostados nas longitudinais,
        máx(1, ⌊ℓ/s⌋) centrados em cada trecho; a faixa da distribuição paralela abaixo do fundo do lance a 4,2 t, com
        chamadas, setas e «Nk ø C/s» acima, e as dos patamares; as barras desenhadas fora deslocadas na VERTICAL de
        múltiplos de D = 18 t (a de baixo do patamar superior −2D, a principal −D, as de cima +2D), com a medida de cada
        trecho do lado de fora e a chamada 3,5 t abaixo do trecho mais longo; a distribuição embaixo de tudo, 7 t abaixo
        da mais baixa, centrada no lance."""
        f, t, arm, r = self.f, self.t, self.arm, self.arm.rotina
        h, c = arm.espessura, arm.cobrimento
        P = self.pecas
        dist = P["distribuicao"]
        for p_ in arm.pecas:
            if p_.familia != "distribuicao":
                with f.no_conjunto(f"N{p_.marca}"):          # o ferro como conjunto (23/11/2026)
                    f.prim(N_FERRO, "Polilinha", [tuple(q) for q in p_.pontos])
        # círculos da distribuição
        f1 = P["inferior"].bitola
        raio = 0.2 * t
        off = raio + (f1 + dist.bitola) / 4000.0
        x0, Xe, xi, xs, ne, ti = r["x0"], r["Xe"], r["xi"], r["xs"], r["ne"], r["topo_i"]
        a = r["a"]
        with f.no_conjunto(f"N{dist.marca}"):
            self._pontos_dist(r["linha_distribuicao"], dist.espacamento, raio, off, 1)
            if r["temPI"]:
                self._pontos_dist([(x0, ti - a), (xi, ti - a)], dist.espacamento, raio, off, -1)
            if r["temPS"]:
                self._pontos_dist([(xs, ne - a), (Xe, ne - a)], dist.espacamento, raio, off, -1)
        # faixa da distribuição no lance
        from estructo.desenho.ferro_desenho import seta_aberta
        baixo = (math.sin(al), -math.cos(al))
        k1 = (xi, ti - h)
        k2 = (xs, ne - h) if r["temPS"] else (Xe, Xe * math.tan(al) - h * arm.um_sobre_cos)
        D = 4.2 * t
        pa = (k1[0] + baixo[0] * D, k1[1] + baixo[1] * D)
        pc = (k2[0] + baixo[0] * D, k2[1] + baixo[1] * D)
        rot = f"N{dist.marca} ø {dist.bitola:g} C/{el._cm(dist.espacamento):g}"
        with f.no_conjunto(f"N{dist.marca}"):
            self._faixa(k1, k2, pa, pc, baixo, rot)
            if r["temPI"]:
                self._faixa_patamar((x0, ti - h), (xi, ti - h), (0.0, -1.0), rot)
            if r["temPS"]:
                self._faixa_patamar((xs, ne), (Xe, ne), (0.0, 1.0), rot)
        # barras desenhadas fora
        Dv = 18.0 * t
        desl = {"chegada": -2 * Dv, "inferior": -Dv, "negativa": 2 * Dv, "reforco": 2 * Dv}
        yc = 0.0
        for p_ in arm.pecas:
            if p_.familia in desl:
                pts = [(x, z + desl[p_.familia]) for x, z in p_.pontos]
                self._barra_fora(p_, pts, self.faixas.get(p_.familia), horizontal=p_.familia == "reforco")
                yc = min(yc, min(z for _x, z in pts))
        # distribuição embaixo de tudo, centrada no lance
        larg = arm.largura - 2 * c
        dx = (xi + k2[0]) / 2 - larg / 2
        pts = [(x + dx, z + yc - 7.0 * t) for x, z in dist.pontos]
        self._barra_fora(dist, pts, None)

    def _pontos_dist(self, pts, s, raio, off, lado) -> None:
        """esc:pontos: máx(1, ⌊ℓ/s⌋) círculos ao longo de `pts`, centrados, afastados `off` à esquerda (lado 1) ou à
        direita (−1) do sentido de percurso."""
        segs = [(a, b, math.dist(a, b)) for a, b in zip(pts, pts[1:])]
        total = sum(x[2] for x in segs)
        if total <= 0:
            return
        k = max(1, int(math.trunc(total * 100.0 / (s * 100.0))))
        d = (total - (k - 1) * s) / 2.0
        for _i in range(k):
            resto = d
            for a, b, ln in segs:
                if resto <= ln + 1e-12 and ln > 0:
                    break
                resto -= ln
            ang = math.atan2(b[1] - a[1], b[0] - a[0])
            q = (a[0] + resto * math.cos(ang), a[1] + resto * math.sin(ang))
            ang_n = ang + lado * math.pi / 2
            self.f.prim(N_CIRCULO, "Círculo", [(q[0] + off * math.cos(ang_n), q[1] + off * math.sin(ang_n))],
                        raio=raio)
            d += s

    def _faixa(self, k1, k2, pa, pc, dirv, rot) -> None:
        """A faixa da rotina (esc:faixa): linha pa–pc, chamadas de 0,5 t do concreto até 1 t além, setas abertas e o
        rótulo a 0,4 t acima da linha, a 40 % dela (no lance) ou no meio (patamares)."""
        from estructo.desenho.ferro_desenho import seta_aberta
        f, t = self.f, self.t
        f.prim(N_COTA, "Linha", [pa, pc])
        for k, q in ((k1, pa), (k2, pc)):
            f.prim(N_COTA, "Linha", [(k[0] + dirv[0] * 0.5 * t, k[1] + dirv[1] * 0.5 * t),
                                     (q[0] + dirv[0] * 1.0 * t, q[1] + dirv[1] * 1.0 * t)])
        ln = math.dist(pa, pc)
        u = ((pc[0] - pa[0]) / ln, (pc[1] - pa[1]) / ln)
        for q, v in ((pa, (-u[0], -u[1])), (pc, u)):
            for rr in seta_aberta(q, v, f.mm):
                f.prim(N_COTA, "Linha", list(rr))
        ang = _legivel(math.atan2(u[1], u[0]))
        cima = (-math.sin(ang), math.cos(ang))
        m = (pa[0] + 0.4 * (pc[0] - pa[0]), pa[1] + 0.4 * (pc[1] - pa[1]))
        self._texto_base(N_COTA, rot, (m[0] + cima[0] * 0.4 * t, m[1] + cima[1] * 0.4 * t), ang)

    def _faixa_patamar(self, k1, k2, dirv, rot) -> None:
        t = self.t
        D = 4.2 * t
        pa = (k1[0] + dirv[0] * D, k1[1] + dirv[1] * D)
        pc = (k2[0] + dirv[0] * D, k2[1] + dirv[1] * D)
        # rótulo no meio (esc:faixa)
        f = self.f
        from estructo.desenho.ferro_desenho import seta_aberta
        f.prim(N_COTA, "Linha", [pa, pc])
        for k, q in ((k1, pa), (k2, pc)):
            f.prim(N_COTA, "Linha", [(k[0] + dirv[0] * 0.5 * t, k[1] + dirv[1] * 0.5 * t),
                                     (q[0] + dirv[0] * 1.0 * t, q[1] + dirv[1] * 1.0 * t)])
        for q, v in ((pa, (-1.0, 0.0)), (pc, (1.0, 0.0))):
            for rr in seta_aberta(q, v, f.mm):
                f.prim(N_COTA, "Linha", list(rr))
        m = ((pa[0] + pc[0]) / 2, (pa[1] + pc[1]) / 2)
        self._texto_base(N_COTA, rot, (m[0], m[1] + 0.4 * t), 0.0)

    @_da_peca
    def _barra_fora(self, peca, pts, faixa, horizontal: bool = False) -> None:
        """esc:barra-fora: o ferro, a medida de cada trecho (para cima em cm) do lado de fora em relação ao centro da
        caixa dele, a 0,5 t (de pé) ou 1,5 t (de cabeça) do trecho, e a chamada 3,5 t abaixo do trecho mais longo (o
        mais longo horizontal no reforço)."""
        f, t = self.f, self.t
        segs = [(k, a, b) for k, (a, b) in enumerate(zip(pts, pts[1:])) if math.dist(a, b) * 100.0 > 0.01]
        cand = [x for x in segs if not horizontal or abs(x[1][1] - x[2][1]) <= 1e-5] or segs
        best = max(cand, key=lambda x: math.dist(x[1], x[2]))[0]
        f.objetos.append(dd.ObjetoDesenho(nivel=N_FERRO, ferro=Ferro(
            pontos=pts, bitola=peca.bitola, aco="50A" if peca.bitola >= 6.3 else "60A", marca=peca.marca,
            faixa=faixa, quantidade=peca.quantidade, comprimento_cm=peca.comprimento_cm, arcos=[],   # cantos vivos
            espacamento_chamada=peca.espacamento or None, chamada_trecho=best, grupos=getattr(peca, "grupos", 1),
            # reforço do negativo: a chamada ACIMA do ferro, por cima da medida do trecho (pedido de 23/11/2026)
            chamada_abaixo_mm=(-2.5 if horizontal else 3.5) * TEXTO_MM)))
        xs, ys = [q[0] for q in pts], [q[1] for q in pts]
        cen = ((min(xs) + max(xs)) / 2, (min(ys) + max(ys)) / 2)
        # 23/11: nenhum texto sobre a geometria (escada_livre); a chamada, escrita só na representação, fica reservada
        oc = self._ocupacao()
        _k, a0, b0 = segs[[x[0] for x in segs].index(best)]
        ang0 = _legivel(math.atan2(b0[1] - a0[1], b0[0] - a0[0]))
        dch = (-2.5 if horizontal else 3.5) * TEXTO_MM * f.mm
        m0 = ((a0[0] + b0[0]) / 2 + math.sin(ang0) * dch, (a0[1] + b0[1]) / 2 - math.cos(ang0) * dch)
        g_ = getattr(peca, "grupos", 1)
        q_ = f"{g_}x{peca.quantidade // g_}" if g_ > 1 else f"{peca.quantidade}"
        s_ = f" C/{peca.espacamento * 100:g}" if peca.espacamento else ""
        rot = f"{q_} N{peca.marca} ø {peca.bitola:g}{s_} C={peca.comprimento_cm}"
        oc.reservar(rot, (m0[0] + math.sin(ang0) * t / 2, m0[1] - math.cos(ang0) * t / 2), ang0)
        for _k, a, b in segs:
            ang = _legivel(math.atan2(b[1] - a[1], b[0] - a[0]))
            m = ((a[0] + b[0]) / 2, (a[1] + b[1]) / 2)
            q = (cen[0] - m[0], cen[1] - m[1])
            v = math.cos(ang) * q[1] - math.sin(ang) * q[0]
            lado = -1 if v > 0 else 1
            txt = str(el._ceil_rotina(math.dist(a, b) * 100.0))
            w = len(txt) * sd.LARGURA_LETRA * t
            u = (math.cos(ang), math.sin(ang))
            meia = 0.5 * math.dist(a, b)
            cand = []
            # a posição da rotina (0,5 t de pé, 1,5 t de cabeça), o outro lado, mais longe e, por fim, além das pontas
            for desl in (0.0, meia + 0.5 * w + 0.6 * t, -(meia + 0.5 * w + 0.6 * t)):
                for folga in (0.5, 1.0, 1.5, 2.5):
                    for ld in (lado, -lado):
                        dd_ = folga * t if ld > 0 else (folga + 1.0) * t
                        an = ang + ld * math.pi / 2
                        cand.append(((m[0] + u[0] * desl + dd_ * math.cos(an),
                                      m[1] + u[1] * desl + dd_ * math.sin(an)), ang))
            base, ang = oc.escolher(txt, cand)
            oc.reservar(txt, base, ang)
            self._texto_base(N_COTA, txt, base, ang)

    def ocupacao_desde(self, n0: int) -> None:
        """Começa a ocupação de novo a partir do objeto n0 (o corte é montado na origem, sobre a planta)."""
        self._oc, self._oc_ini = None, n0

    def _ocupacao(self):
        from estructo.aplicacoes.escada_livre import Ocupacao
        n = len(self.f.objetos)
        if getattr(self, "_oc", None) is None:
            self._oc, self._oc_n = Ocupacao(self.f, self.f.objetos[getattr(self, "_oc_ini", 0):]), n
        else:
            for o in self.f.objetos[self._oc_n:]:
                self._oc.acrescentar(o)
            self._oc_n = n
        return self._oc

    def _apoios(self, perfil) -> None:
        """P.6g3a: os apoios (viga, pilar, laje) nas pontas, unidos e sem o perfil do lance (`escada_apoios`); o nome da
        viga e do pilar embaixo da seção."""
        from estructo.aplicacoes import escada_apoios as eap
        f, t = self.f, self.t
        # a escada e os apoios num contorno só, sem linhas entre o lance e a viga (pedido de 23/11/2026)
        for pol in (eap.contorno_unido(self.apoios, perfil) if self.apoios else []):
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
    @_da_peca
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

    @_da_peca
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
    if d.viga:
        from estructo.aplicacoes import escada_viga_desenho as evd
        return evd.documento(d, escada, arm, escala)
    if d.plissada:
        from estructo.aplicacoes import escada_plissada_desenho as epd
        return epd.documento(d, escada, arm, escala)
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
    if not d.rotina:                                    # na rotina a distribuição já está no corte (D-541)
        objs = d.ferro_reto(pecas["distribuicao"])      # a N3, transversal, reta embaixo do corte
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
