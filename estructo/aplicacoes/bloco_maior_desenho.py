"""D-433 (Eng. Rodrigo, 21/11/2026: «Sim, igual ao B10»): documento de desenho da armação dos blocos de 4 ou mais
estacas no arranjo do B10 da prancha 006 do escritório (DXF só na pasta privada do projeto, nunca no repositório).
Sem Qt. Peças de `fundacoes.blocos.armacao.armar_maior`: pele, faixas (tirantes) e gaiolas x e y.

Arranjo do B10 (com as regras do de 2 estacas, BE25, que valem para todos os blocos desde 21/11/2026):
- título, «(ESCALA 1:25)» e «PLANTA» como o de 2 estacas; símbolo de corte do BE25, faixas com seta aberta;
- planta: forma, pilar, estacas, as barras de baixo desenhadas (gaiolas e tirantes), a faixa da gaiola y em cima
  («2x26 N5 C/15») e a da gaiola x à esquerda («2x36 N3 C/6.7»); cotas totais;
- à direita da planta, o croqui da pele com o 2º U da camada por cima (as emendas lado a lado);
- CORTE A-A pela linha de estacas em x e CORTE B-B pela linha em y: a gaiola paralela ao corte em vista (o ∩ de cima e
  o U de baixo, pernas sobrepostas no meio da altura), o tirante paralelo com os cantos no raio de dobra, as barras da
  outra direção cortadas (gaiola em cima e embaixo, tirantes agrupados sobre as estacas, sem marca nem leque), a pele
  cortada nas faces, faixa da pele à esquerda, cotas à direita;
- croquis: embaixo do A-A a gaiola x (∩ com a sobreposição indicada) e o tirante x («2x9 N2», cantos arredondados);
  embaixo do B-B a gaiola y e o tirante y; chamadas numa linha embaixo, como o BE25.
Coordenadas em m, origem no centro do bloco em planta.
"""
from __future__ import annotations

import math
from dataclasses import asdict

from estructo.aplicacoes import bloco_desenho as bd
from estructo.aplicacoes import bloco_duas_estacas_desenho as b2
from estructo.desenho import documento as dd
from estructo.desenho.ferro_desenho import AFASTAMENTO_TEXTO_MM, FORMATO_ESCRITORIO, Ferro
from estructo.fundacoes.blocos import armacao as ar
from estructo.fundacoes.blocos.contrato import Bloco, bloco_para_dict

SOBREPOSICAO_MM = 0.7        # o ∩ da gaiola no croqui, mais largo que o U de cada lado (N3 do B10)
AFASTA_BB_T = bd.AFASTA_BB_T + 8.0   # o B-B mais à direita que no de 2 estacas (Eng. Rodrigo, 21/11/2026)
FAIXA_PLANTA_T = 1.2         # faixa da gaiola a 1,2·t da forma (como as faixas do bloco comum)


class GeometriaB10:
    """Geometria (m) das barras do bloco maior no arranjo do B10 (D-433), a mesma no desenho e na colocação 3D
    (`colisao.colocacao.barras_bloco`). Coordenadas da planta do bloco, z = 0 no fundo.
    - gaiola x por fora (eixo das pernas a c + ø_pele + ø/2 das faces x), o ∩ de cima com as pernas por fora e o U de
      baixo um ø para dentro; a gaiola y por dentro da x (as barras dela começam depois da perna do U da x);
    - no fundo a malha (o U da gaiola x sobre a cabeça das estacas e o da y sobre ele); os tirantes por cima da malha,
      o y sobre o x (Eng. Rodrigo, 21/11/2026); em cima, a gaiola x por fora e a y logo abaixo dela;
    - em planta, as barras da gaiola que caem na faixa de um tirante ficam nos vãos dele (`_arranjo`), para as pernas
      de um e de outro, junto das faces, não se cruzarem."""

    def __init__(self, bloco: Bloco, pecas):
        self.b = bloco
        por = {p.familia: p for p in pecas}
        self.gx, self.gy = por["gaiola x"], por["gaiola y"]
        self.pele = por["pele"]
        # tirantes sobre as linhas de estacas, ou a malha uniforme dos blocos fora de grade (D-437), que ocupa o lugar
        # deles (U assentado na gaiola, posicao None, na largura toda)
        self.tirantes = {d: [p for p in pecas if p.familia in (f"faixa {d}", f"malha {d}")] for d in ("x", "y")}
        self.uniforme = any(p.familia.startswith("malha") for p in pecas)
        x0, x1, y0, y1 = ar._retangulo(bloco)
        self.caixa = (x0, y0, x1, y1)
        c = bloco.cobrimento
        self.fp, self.fgx, self.fgy = (q.bitola / 1000.0 for q in (self.pele, self.gx, self.gy))
        # da face do bloco à face de fora da pele: c, ou um pouco mais quando o reto dela é arredondado para baixo
        self.cp = cp = (x1 - x0 - self.pele.trechos[1] / 100.0) / 2.0
        self.o_gx = cp + self.fp + self.fgx / 2.0                 # das faces x0/x1 ao eixo das pernas do ∩ da gaiola x
        self.o_gy = cp + self.fp + self.fgy / 2.0                  # das faces y0/y1 ao eixo das pernas do ∩ da gaiola y
        emb, h = bloco.embutimento, bloco.altura
        # malha no fundo (gaiola x e, sobre ela, a y); os tirantes por cima da malha, o y sobre o x (Eng. Rodrigo,
        # 21/11/2026: «os tirantes ficam acima da malha»)
        self.malha = self.fgx + self.fgy
        self.camada_x = max([0.0] + [self._topo_tirante(p) for p in self.tirantes["x"]])
        self.z_bx, self.z_tx = emb + self.fgx / 2.0, h - c - self.fgx / 2.0               # gaiola x: fundo e topo
        self.z_by, self.z_ty = emb + self.fgx + self.fgy / 2.0, h - c - self.fgx - self.fgy / 2.0

    @staticmethod
    def _topo_tirante(peca: ar.Peca) -> float:
        """Do fundo do tirante ao topo da camada dele (m): ø, ou ø + av + ø na 2ª camada (Q.9f5)."""
        f_ = peca.bitola / 1000.0
        return f_ if peca.camada != 2 else 2 * f_ + max(ar.LIVRE_MIN / 100.0, f_, 0.5 * ar.DMAX_AGREGADO / 100.0)

    def z_tirante(self, peca: ar.Peca) -> float:
        """Eixo (m) do tirante: na camada da direção dele; o da 2ª camada (Q.9f5) a ø + av acima."""
        f_ = peca.bitola / 1000.0
        base = self.b.embutimento + self.malha + (0.0 if peca.familia.endswith(" x") else self.camada_x)
        z = base + f_ / 2.0
        if peca.camada == 2:
            z += f_ + max(ar.LIVRE_MIN / 100.0, f_, 0.5 * ar.DMAX_AGREGADO / 100.0)
        return z

    def meia_tirante(self, peca: ar.Peca) -> float:
        """Meio reto (m) do tirante, pelo eixo das pernas: a medida da peça menos ø, sem passar da face de dentro da
        pele (o reto da peça é arredondado para cima, como o N2 do B10: 382 de 381,5)."""
        x0, y0, x1, y1 = self.caixa
        lado = (x1 - x0) if peca.familia.endswith(" x") else (y1 - y0)
        livre = lado - 2 * (self.cp + self.fp)
        return (min(peca.trechos[1] / 100.0, livre) - peca.bitola / 1000.0) / 2.0

    def _faixa_eixos(self, peca: ar.Peca) -> tuple:
        """(a, b): eixos extremos (m) da faixa do tirante, centrada na estaca e com a meia largura da mais estreita das
        faixas da direção (Eng. Rodrigo, 21/11/2026: as faixas com o mesmo espaçamento de barras)."""
        d = peca.familia.split()[1]
        if peca.posicao is None:
            # malha uniforme (D-437), por cima da gaiola: a barra da ponta fica fora da dobra dos U de baixo da outra
            # direção (a gaiola y para a malha x; a gaiola x e a malha x para a malha y), que sobem junto das faces
            x0, y0, x1, y1 = self.caixa
            lo, hi = (y0, y1) if d == "x" else (x0, x1)
            outras = [self.fgy] if d == "x" else [self.fgx] + [q.bitola / 1000.0 for q in self.tirantes["x"]]
            # (o U de baixo da gaiola fica um ø para dentro do ∩, `GeometriaB10`)
            borda = max(self._borda(d), self.cp + self.fp + max(o + self._dobra(o) for o in outras)
                        + peca.bitola / 2000.0)
            return lo + borda, hi - borda
        meia = min(self._meia_faixa(p) for p in self.tirantes[d] if p.bitola == peca.bitola
                   and p.quantidade == peca.quantidade and p.camada == peca.camada)
        return peca.posicao - meia, peca.posicao + meia

    def _meia_faixa(self, peca: ar.Peca) -> float:
        """Meia largura (m) entre os eixos extremos da faixa do tirante, centrada na linha: 0,8·φ da estaca se as barras
        cabem nela, senão 1,2·φ (NBR 6118:2023 22.7.4.1.1), `armacao.largura_faixa_desenho` (D-480)."""
        em_x = peca.familia == "faixa x"
        sob = [e.largura((0.0, 1.0) if em_x else (1.0, 0.0)) for e in self.b.estacas
               if abs((e.y if em_x else e.x) - peca.posicao) < 1e-6]
        g = self.gx if em_x else self.gy
        k = peca.quantidade if peca.camada != 2 else max(q.quantidade for q in self.tirantes[peca.familia.split()[1]]
                                                         if q.posicao == peca.posicao)
        larg = ar.largura_faixa_desenho(100 * min(sob, default=0.0), k, peca.bitola, g.bitola,
                                        g.espacamento_cm or 1e9) / 100.0 - peca.bitola / 1000.0
        a, b = peca.posicao - larg / 2.0, peca.posicao + larg / 2.0
        if not em_x:
            # o tirante y assenta na camada x: a faixa da estaca de canto não entra na dobra dos U dela (`_borda`)
            x0, _y0, x1, _y1 = self.caixa
            borda = self._borda("y") - self.fgy / 2.0 + peca.bitola / 2000.0
            # nem nas pernas da 2ª camada do tirante x, um U por dentro do da 1ª (Q.9f5)
            borda += max([ar.recuo_segunda_camada(p.bitola, ar.LIVRE_MIN) / 100.0 for p in self.tirantes["x"]
                          if p.camada == 2], default=0.0)
            a, b = max(a, x0 + borda), min(b, x1 - borda)
        else:
            # nem o tirante x entra na dobra dos U de baixo da gaiola y (um ø por dentro do ∩), que sobem junto das
            # faces y: a faixa larga (1,2·φ) da estaca de canto chegava nela (catálogo até 24, 22/11/2026)
            _x0, y0, _x1, y1 = self.caixa
            borda = self.cp + self.fp + self.fgy + self._dobra(self.fgy) + peca.bitola / 2000.0
            a, b = max(a, y0 + borda), min(b, y1 - borda)
        # a faixa sempre centrada na estaca (Eng. Rodrigo, 21/11/2026): cortada de um lado, encolhe dos dois
        return min(peca.posicao - a, b - peca.posicao)

    def posicoes_tirante(self, peca: ar.Peca) -> list:
        """Coordenadas transversais (m) das barras do tirante. Na camada de baixo, as barras da gaiola que caem na faixa
        entram nela: tirante e gaiola por igual na largura, as da gaiola intercaladas (`_arranjo`); na 2ª camada
        (Q.9f5), n barras por igual na largura."""
        if peca.camada != 2 and peca.posicao is not None:
            d = peca.familia.split()[1]
            return self._arranjo(d)[1][id(peca)]
        a, b = self._faixa_eixos(peca)
        n = peca.quantidade
        return [a + (b - a) * i / (n - 1) if n > 1 else (a + b) / 2.0 for i in range(n)]

    def _dobra(self, phi_m: float) -> float:
        """ø + D/2 (m) da barra de ø_m (D: pino da NBR 6118:2023 Tabela 9.1), como a regra das camadas do bloco comum
        (`colisao.colocacao.barras_bloco`, D-384)."""
        from estructo.desenho import barra as br
        pino = br.pino_minimo(round(phi_m * 1000.0, 1), "50A", "longitudinal") or 0.0
        return phi_m + pino / 2000.0

    def _borda(self, d: str) -> float:
        """Da face ao eixo da 1ª barra da gaiola `d` (m). A x: logo por dentro das pernas do ∩ da y e fora da dobra da
        pele. A y, que assenta
        na camada x: depois da dobra dos U de baixo dessa camada (o U da gaiola x um ø para dentro do ∩, os tirantes
        com as pernas junto da pele), para não entrar na curva deles."""
        c = self.cp
        if d == "x":    # e fora da dobra dos cantos da pele, onde as pernas do ∩ da 1ª e da última barra passam
            return max(self.o_gy + self.fgy / 2.0, c + self._dobra(self.fp)) + self.fgx / 2.0
        de_fora = c + self.fp                                     # face de fora das pernas de fora da camada x
        recuo = max([de_fora + self.fgx + self._dobra(self.fgx)]
                    + [de_fora + self._dobra(p.bitola / 1000.0) for p in self.tirantes["x"]])
        return recuo + self.fgy / 2.0

    def _arranjo(self, d: str) -> tuple:
        """(posições da gaiola `d`, {id da peça do tirante: posições}) na camada de baixo. A gaiola por igual entre as
        bordas (`_borda`); as barras dela a menos de a_h + ømáx da faixa de um tirante (a_h = máx(2 cm; ømáx;
        1,2·dmáx), NBR 6118:2023 18.3.2.2) entram na faixa: as k barras do tirante e as m da gaiola por igual na largura
        dela, as da gaiola intercaladas, nunca nas pontas. A bitola do tirante já foi escolhida para caber assim
        (`armacao._faixa_com_gaiola`; Eng. Rodrigo, 21/11/2026: espaçamento pequeno pede bitola maior)."""
        cache = self.__dict__.setdefault("_cache_arranjo", {})
        if d in cache:
            return cache[d]
        x0, y0, x1, y1 = self.caixa
        peca = self.gx if d == "x" else self.gy
        fg = peca.bitola / 1000.0
        lo, hi = (y0, y1) if d == "x" else (x0, x1)
        borda = self._borda(d)
        n = peca.quantidade
        a, b = lo + borda, hi - borda
        us = [a + (b - a) * i / (n - 1) if n > 1 else (a + b) / 2.0 for i in range(n)]
        tir: dict = {}
        tomadas: set = set()
        zonas: list = []
        for p in self.tirantes[d]:
            if p.camada == 2 or p.posicao is None:      # a malha uniforme não divide a largura com a gaiola
                continue
            ta, tb = self._faixa_eixos(p)
            fmax = max(fg, p.bitola / 1000.0)
            a_h = max(ar.LIVRE_MIN / 100.0, fmax, 1.2 * ar.DMAX_AGREGADO / 100.0)
            dentro = [i for i, u in enumerate(us) if ta - a_h - fmax < u < tb + a_h + fmax]
            k, m = p.quantidade, len(dentro)
            # o tirante por igual na faixa, espaçamento igual (Eng. Rodrigo, 21/11/2026); a gaiola, que fica por baixo
            # dele (na malha), no meio dos vãos, espalhada por igual entre eles: as pernas de um e de outro, junto das
            # faces, não se cruzam
            ts = [ta + (tb - ta) * i / (k - 1) if k > 1 else p.posicao for i in range(k)]
            vaos = max(k - 1, 1)
            vao_de = [min(int((j + 0.5) * vaos / m), vaos - 1) for j in range(m)]
            for j, i in enumerate(dentro):
                q = vao_de[j]
                if k == 1:
                    us[i] = ts[0] + (j - (m - 1) / 2.0) * 2 * fmax
                    continue
                no_vao = [jj for jj in range(m) if vao_de[jj] == q]       # mais de uma no vão: por igual nele
                r = no_vao.index(j)
                us[i] = ts[q] + (ts[q + 1] - ts[q]) * (r + 1) / (len(no_vao) + 1)
            tir[id(p)] = ts
            tomadas.update(dentro)
            d_t = (p.bitola / 1000.0 + fg) / 2.0 + a_h       # livre a_h até a barra da ponta do tirante
            zonas.append((ts[0] - d_t, ts[-1] + d_t))
        # as demais por igual (mesmo passo) no que sobra da largura fora das faixas: sem buraco entre as faixas e a
        # malha de cima completa no corte (Eng. Rodrigo, 21/11/2026: «faltou a representação de alguns ferros no
        # corte B na malha superior»)
        resto = [i for i in range(n) if i not in tomadas]
        if zonas and resto:
            trechos, ini = [], a
            for za, zb in sorted(zonas):
                if za > ini:
                    trechos.append((ini, za))
                ini = max(ini, zb)
            if b > ini:
                trechos.append((ini, b))
            # cada barra no trecho em que estava (ou no mais perto), e por igual dentro dele: meio passo junto das
            # faixas, a barra na borda do bloco quando o trecho chega nela
            def _trecho(u):
                return min(range(len(trechos)), key=lambda q: 0.0 if trechos[q][0] <= u <= trechos[q][1]
                           else min(abs(u - trechos[q][0]), abs(u - trechos[q][1])))
            por_trecho: dict = {}
            for i in resto:
                por_trecho.setdefault(_trecho(us[i]), []).append(i)
            for q, idx in por_trecho.items():
                q0, q1 = trechos[q]
                o0 = 0.0 if abs(q0 - a) < 1e-9 else 0.5
                o1 = 0.0 if abs(q1 - b) < 1e-9 else 0.5
                vaos_t = len(idx) - 1 + o0 + o1
                passo = (q1 - q0) / vaos_t if vaos_t > 0 else 0.0
                for j, i in enumerate(sorted(idx, key=lambda i: us[i])):
                    us[i] = q0 + (j + o0) * passo if vaos_t > 0 else (q0 + q1) / 2.0
        # malha uniforme (D-437): a gaiola que cairia sobre uma barra da malha (as pernas de uma e de outra junto das
        # faces se cruzariam) sai de lado o bastante para o livre a_h (NBR 6118:2023 18.3.2.2), para o lado em que já
        # estava; o espaçamento da gaiola (C/20) é bem maior que esse desvio
        for p in self.tirantes[d]:
            if p.posicao is not None:
                continue
            fm = p.bitola / 1000.0
            a_h = max(ar.LIVRE_MIN / 100.0, max(fg, fm), 1.2 * ar.DMAX_AGREGADO / 100.0)
            dmin = (fg + fm) / 2.0 + a_h
            for i, u in enumerate(us):
                m = min(self.posicoes_tirante(p), key=lambda w: abs(w - u))
                if abs(u - m) < dmin:
                    lado = 1.0 if (u > m + 1e-6 or (abs(u - m) <= 1e-6 and u < (a + b) / 2.0)) else -1.0
                    if not a - 1e-9 <= m + lado * dmin <= b + 1e-9:      # nunca para fora das bordas
                        lado = -lado
                    us[i] = m + lado * dmin
        cache[d] = (us, tir)
        return cache[d]

    def posicoes_gaiola(self, d: str) -> list:
        """Coordenadas transversais (m) das barras da gaiola `d` na camada de baixo, o U (`_arranjo`)."""
        return self._arranjo(d)[0]

    def posicoes_gaiola_cima(self, d: str) -> list:
        """Coordenadas transversais (m) do ∩ da gaiola `d`, a malha de cima: espaçamento regular entre as bordas
        (Eng. Rodrigo, 22/11/2026: «a malha superior do bloco deve ter espaçamento regular»). Só o U de baixo divide a
        largura com os tirantes (`_arranjo`). As pernas do ∩ descem junto das faces, no plano das pernas dos tirantes:
        o ∩ que cairia a menos do livre a_h (NBR 6118:2023 18.3.2.2) de uma barra de tirante vai para o ponto livre mais perto
        (passo de 1 mm), sem encostar em outro ∩ (como a gaiola sobre a malha uniforme, D-437); os demais ficam no passo
        regular."""
        cache = self.__dict__.setdefault("_cache_cima", {})
        if d in cache:
            return cache[d]
        x0, y0, x1, y1 = self.caixa
        lo, hi = (y0, y1) if d == "x" else (x0, x1)
        peca = self.gx if d == "x" else self.gy
        n, fg = peca.quantidade, peca.bitola / 1000.0
        borda = self._borda(d)
        a, b = lo + borda, hi - borda
        us = [a + (b - a) * i / (n - 1) if n > 1 else (a + b) / 2.0 for i in range(n)]
        # trechos proibidos: a menos de (øg + øt)/2 + a_h de uma barra de tirante, juntos quando se sobrepõem
        proib = []
        for p in self.tirantes[d]:
            fm = p.bitola / 1000.0
            dmin = (fg + fm) / 2.0 + max(ar.LIVRE_MIN / 100.0, max(fg, fm), 1.2 * ar.DMAX_AGREGADO / 100.0)
            proib += [(w - dmin, w + dmin) for w in self.posicoes_tirante(p)]
        juntos: list = []
        for p0, p1 in sorted(proib):
            if juntos and p0 <= juntos[-1][1] + 1e-12:
                juntos[-1] = (juntos[-1][0], max(juntos[-1][1], p1))
            else:
                juntos.append((p0, p1))
        livre_g = fg + max(ar.LIVRE_MIN / 100.0, fg, 1.2 * ar.DMAX_AGREGADO / 100.0)

        def _proibido(v):
            return any(p0 + 1e-9 < v < p1 - 1e-9 for p0, p1 in juntos)
        fixas = [i for i, u in enumerate(us) if not _proibido(u)]
        postas = [us[i] for i in fixas]
        for i in sorted(set(range(n)) - set(fixas), key=lambda i: abs(us[i] - (a + b) / 2.0)):
            # a ponta livre mais perto: a menos do livre de uma barra de tirante não pode (as pernas no mesmo plano);
            # nem a menos de ø + a_h de outro ∩ já posto
            u0 = us[i]
            for k in range(1, 2001):
                achou = None
                for v in (u0 - 0.001 * k, u0 + 0.001 * k):
                    if a - 1e-9 <= v <= b + 1e-9 and not _proibido(v) \
                            and all(abs(v - w) >= livre_g - 1e-9 for w in postas):
                        achou = v
                        break
                if achou is not None:
                    us[i] = achou
                    postas.append(achou)
                    break
        cache[d] = us
        return us

    def encostos(self, d: str) -> list:
        """Barras da gaiola encostadas em tirantes: nenhuma, elas vão para os vãos da faixa (`_arranjo`)."""
        return []


# o espaço entre a ponta do leque e a marca «Nk» (t; Eng. Rodrigo, 21/11/2026: «aumente o espaço entre o leque e a
# posição do ferro»), medido ao centro do texto
FOLGA_MARCA_T = 1.3
AFAST_COTA_CORTE_MM = 6.0         # papel: da face do bloco (ou do fim da estaca) à linha de cota nos cortes


class _Maior(bd._Desenho):
    """Bloco maior no arranjo do B10 (D-433)."""

    def __init__(self, bloco: Bloco, arm: ar.ArmacaoBloco, escala: int):
        super().__init__(bloco, arm, escala, 0)
        # cotas dos cortes mais afastadas da face (Eng. Rodrigo, 22/11/2026: «estão muito próximas da face do bloco»)
        self.afast_cota_corte = AFAST_COTA_CORTE_MM * self.f.mm
        self.maior = True
        self.g = GeometriaB10(bloco, arm.pecas)
        for k in ("gx", "gy", "pele", "tirantes", "uniforme", "caixa", "fp", "fgx", "fgy", "o_gx", "o_gy", "camada_x", "z_bx",
                  "z_tx", "z_by", "z_ty"):
            setattr(self, k, getattr(self.g, k))
        self.z_tirante, self.meia_tirante = self.g.z_tirante, self.g.meia_tirante
        self.posicoes_tirante, self.posicoes_gaiola = self.g.posicoes_tirante, self.g.posicoes_gaiola
        self.posicoes_gaiola_cima = self.g.posicoes_gaiola_cima

    # ------------------------------------------------------------------ planta
    def _faixas_planta(self, x0, y0, x1, y1) -> None:
        """A faixa da gaiola y em cima (barras paralelas a y distribuídas em x) e a da x à esquerda, como o B10."""
        t = self.t
        self.faixa = {"gaiola y": self._faixa(self.gy, "y", FAIXA_PLANTA_T * t, x0, y0, x1, y1),
                      "gaiola x": self._faixa(self.gx, "x", FAIXA_PLANTA_T * t, x0, y0, x1, y1)}
        # malha uniforme (D-437) por fora da gaiola, como o B1 («8 N4 C/25» acima de «2x10 N5 C/20»)
        for d in ("y", "x"):
            for p in self.tirantes[d]:
                if p.posicao is None:
                    self.faixa[f"malha {d}"] = self._faixa(p, d, (FAIXA_PLANTA_T + 2.6) * t, x0, y0, x1, y1)

    def _barras_planta(self) -> None:
        """As barras de baixo em planta, uma linha por barra no trecho reto: os tirantes; a gaiola só sem tirantes."""
        x0, y0, x1, y1 = self.caixa
        f = self.f
        if self.uniforme:       # B1, B2 e B13 do escritório: sem barras em planta, só as faixas (D-437)
            return
        if not (self.tirantes["x"] or self.tirantes["y"]):     # com tirantes, a gaiola fora da planta (21/11/2026)
            self._gaiola_planta()
        for d in ("x", "y"):
            for peca in self.tirantes[d]:
                with f.no_conjunto(f"N{peca.marca}"):     # o tirante em planta é do conjunto dele (23/11/2026)
                    for v in self.posicoes_tirante(peca):
                        if d == "x":
                            f.prim(bd.N_BARRA_PLANTA, "Linha", [(x0 + self.o_gx, v), (x1 - self.o_gx, v)])
                        else:
                            f.prim(bd.N_BARRA_PLANTA, "Linha", [(v, y0 + self.o_gy), (v, y1 - self.o_gy)])

    def _gaiola_planta(self) -> None:
        x0, y0, x1, y1 = self.caixa
        f = self.f
        with f.no_conjunto(f"N{self.gx.marca}"):
            for y in self.posicoes_gaiola("x"):
                f.prim(bd.N_BARRA_PLANTA, "Linha", [(x0 + self.o_gx, y), (x1 - self.o_gx, y)])
        with f.no_conjunto(f"N{self.gy.marca}"):
            for x in self.posicoes_gaiola("y"):
                f.prim(bd.N_BARRA_PLANTA, "Linha", [(x, y0 + self.o_gy), (x, y1 - self.o_gy)])

    # ------------------------------------------------------------------ cortes
    def corte(self, eixo: str) -> list:
        """Corte em coordenadas locais (u ao longo do corte, z para cima, base do bloco em z = 0)."""
        f, t, b = self.f, self.t, self.b
        n0 = len(f.objetos)
        x0, y0, x1, y1 = self.caixa
        u0, u1 = (x0, x1) if eixo == "x" else (y0, y1)
        h, c = b.altura, b.cobrimento
        v = self._corte_em(eixo)
        trechos, topo = self._forma_e_pilar(eixo, v, u0, u1)
        self._estacas_no_corte(eixo, v, u0, u1, cota_livre=eixo == "y", alem=self.uniforme)
        outra = "y" if eixo == "x" else "x"
        g = self.gx if eixo == "x" else self.gy
        fg = g.bitola / 1000.0
        o = self.o_gx if eixo == "x" else self.o_gy
        zb, zt = (self.z_bx, self.z_tx) if eixo == "x" else (self.z_by, self.z_ty)
        if eixo == "y":     # no papel, a gaiola x cortada (círculo maior que a barra) cabe sobre a cabeça das estacas
            zb = max(zb, b.embutimento + 2 * self._r(self.gx.bitola) + fg / 2)
        perna = g.trechos[0] / 100.0
        # gaiola em vista: o ∩ de cima (pernas por fora) e o U de baixo (pernas um ø para dentro), sobrepostas
        ua, ub = u0 + o, u1 - o
        with f.no_conjunto(f"N{g.marca}"):           # cada barra no corte com o conjunto dela (23/11/2026)
            f.prim(bd.N_FERRO, "Polilinha", [(ua, zt + fg / 2 - perna), (ua, zt), (ub, zt),
                                             (ub, zt + fg / 2 - perna)])
            f.prim(bd.N_FERRO, "Polilinha", [(ua + fg, zb - fg / 2 + perna), (ua + fg, zb), (ub - fg, zb),
                                             (ub - fg, zb - fg / 2 + perna)])
        # malha no fundo e tirantes por cima dela (Eng. Rodrigo, 21/11/2026). Barras da outra direção cortadas,
        # tangentes às linhas em vista sem sobrepor (regra das sapatas): no A-A a gaiola y sobre o U da gaiola x e o
        # tirante y sobre o tirante x; no B-B a gaiola x sob o U da gaiola y e o tirante x entre a malha e o tirante y
        go = self.gy if eixo == "x" else self.gx
        ro = self._r(go.bitola)
        s = 1.0 if eixo == "x" else -1.0
        livre = 0.95                                       # um fio de papel entre os círculos vizinhos

        def _caber(fila):
            """Raios no papel: o círculo cresce com a bitola (`bd._r`) e, onde a fila é densa, diminui até encostar
            no vizinho, um fator só por grupo de círculos que se tocariam (mantém a proporção entre as bitolas)."""
            raios = [self._r(b_) for _u, b_ in fila]
            cap, k = list(raios), 0
            while k < len(fila):
                m = k
                while m + 1 < len(fila) and raios[m] + raios[m + 1] > (fila[m + 1][0] - fila[m][0]) * livre:
                    m += 1
                if m > k:
                    f_ = min((fila[q + 1][0] - fila[q][0]) * livre / (raios[q] + raios[q + 1]) for q in range(k, m))
                    for q in range(k, m + 1):
                        cap[q] = raios[q] * f_
                k = m + 1
            return cap

        fila_g = sorted((u, go.bitola) for u in self.posicoes_gaiola(outra) if ua + fg < u < ub - fg)
        cap_g = _caber(fila_g)
        if eixo == "x":
            topo_malha = zb + fg / 2 + 2 * max(cap_g, default=0.0)
        else:
            topo_malha = zb + fg / 2
            with f.no_conjunto(f"N{go.marca}"):
                for (u, b_), r in zip(fila_g, cap_g):
                    self.f.prim(bd.N_CIRCULO, "Círculo", [(u, zb - fg / 2 - r)], raio=r)
        if eixo == "x":
            with f.no_conjunto(f"N{go.marca}"):
                for (u, b_), r in zip(fila_g, cap_g):
                    self.f.prim(bd.N_CIRCULO, "Círculo", [(u, zb + fg / 2 + r)], raio=r)
        fila_t3 = sorted((u, peca.bitola, peca.marca) for peca in self.tirantes[outra] if peca.camada != 2
                         for u in self.posicoes_tirante(peca))
        fila_t = [(u, b_) for u, b_, _m in fila_t3]
        marcas_t = [m for _u, _b, m in fila_t3]
        cap_t = _caber(fila_t)
        r1 = max(cap_t, default=0.0)
        meio_u = (u0 + u1) / 2.0

        def _tirante_em_vista(z_min):
            """O tirante da linha do corte em vista, cantos no raio de dobra, pernas pela medida da peça; devolve o
            topo da camada dele (no papel)."""
            topo = z_min
            for peca in self.tirantes[eixo]:
                if peca.posicao is not None and abs(peca.posicao - v) > 1e-6:
                    continue
                ft = peca.bitola / 1000.0
                r = (ar._pino(peca.bitola, "50A") / 2.0 + peca.bitola / 20.0) / 100.0
                m = self.meia_tirante(peca)
                z = max(self.z_tirante(peca), z_min + ft / 2)
                with f.no_conjunto(f"N{peca.marca}"):
                    f.prim(bd.N_FERRO, "Polilinha", b2._u_arredondado(meio_u - m, z, meio_u + m,
                                                                      z - ft / 2 + peca.trechos[0] / 100.0, r))
                topo = max(topo, z + ft / 2)
            return topo

        def _tirantes_cortados(z_base):
            """Os tirantes da outra direção cortados, sobre `z_base`; devolve o topo deles (no papel)."""
            zc = z_base + r1
            topo = z_base + 2 * r1
            notas: list = []
            for (u, b_), r, m_ in zip(fila_t, cap_t, marcas_t):
                with f.no_conjunto(f"N{m_}"):
                    self.f.prim(bd.N_CIRCULO, "Círculo", [(u, zc)], raio=r)
            for peca in self.tirantes[outra]:      # a 2ª camada do tirante (Q.9f5) logo acima da 1ª
                if peca.camada != 2:
                    continue
                us = self.posicoes_tirante(peca)
                f.conjunto = f"N{peca.marca}"      # a 2ª camada, o leque e a marca dela (23/11/2026)
                r = self._r(peca.bitola)
                if len(us) > 1:
                    r = min(r, (us[1] - us[0]) * livre / 2.0)
                for u in us:
                    self.f.prim(bd.N_CIRCULO, "Círculo", [(u, zc + r1 + 0.2 * t + r)], raio=r)
                topo = max(topo, zc + r1 + 0.2 * t + 2 * r)
                # as duas camadas identificadas (Eng. Rodrigo, 21/11/2026, como a prancha 006): a marca da de cima
                # acima do grupo e a da de baixo abaixo do bloco, cada uma ligada às barras por um leque de chamadas
                baixo = next((q for q in self.tirantes[outra] if q.camada != 2
                              and abs(q.posicao - peca.posicao) < 1e-6), None)
                z2 = zc + r1 + 0.2 * t + r
                zr = z2 + r + 4.0 * t
                for u in us:
                    f.prim(bd.N_LEQUE, "Linha", [(peca.posicao, zr), (u, z2 + r)])
                f.texto(bd.N_COTA, f"N{peca.marca}", (peca.posicao, zr + FOLGA_MARCA_T * t))
                f.conjunto = ""
                if baixo is not None:
                    f.conjunto = f"N{baixo.marca}"
                    zl = -1.2 * t                  # logo abaixo do fundo do bloco, na estaca (prancha 006)
                    for u in self.posicoes_tirante(baixo):
                        f.prim(bd.N_LEQUE, "Linha", [(baixo.posicao, zl), (u, zc - r1)])
                    f.texto(bd.N_COTA, f"N{baixo.marca}", (baixo.posicao + (FOLGA_MARCA_T + 0.3) * t, zl - 0.2 * t))   # ao lado: abaixo fica a quebra da estaca
                f.conjunto = ""
                if not notas:
                    notas.append(1)
                    self._nota_2_camadas(peca, zr + (FOLGA_MARCA_T + 1.2) * t)
            return topo

        if eixo == "x":     # A-A: tirante x em vista sobre a malha, tirante y cortado sobre ele
            _tirantes_cortados(_tirante_em_vista(topo_malha))
        else:               # B-B: tirante x cortado sobre a malha, tirante y em vista sobre ele
            _tirante_em_vista(_tirantes_cortados(topo_malha))
        with f.no_conjunto(f"N{go.marca}"):
            for u in self.posicoes_gaiola_cima(outra):
                if ua + fg < u < ub - fg:
                    self._ponto(u, zt - s * (fg / 2 + ro), go.bitola)
        # sem o arranque do pilar no corte (Eng. Rodrigo, 21/11/2026: «elimine a representação do arranque»)
        # pele cortada nas faces, por fora das pernas da gaiola e tangente a elas
        pele = self.pele
        n = pele.quantidade
        rp = self._r(pele.bitola)
        za, zz = zb + 4 * ro, zt - 4 * ro
        passo = (zz - za) / (n - 1) if n > 1 else 0.0
        with f.no_conjunto(f"N{pele.marca}"):
            for i in range(n):
                for u in (ua - fg / 2 - rp, ub + fg / 2 + rp):
                    self._ponto(u, za + i * passo, pele.bitola)
        self.faixa_pele = [(u0 - 1.4 * t, za), (u0 - 1.4 * t, zz), (pele.espacamento_cm or 1) / 100.0, n]
        self._fendilhamento_no_corte(eixo, v, h)
        f.cota((u1, -bd.LASTRO), (u1, 0.0), (1.0, 0.0), self.afast_cota_corte, bd.LASTRO)
        f.cota((u1, 0.0), (u1, h), (1.0, 0.0), self.afast_cota_corte, h)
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
                f.prim(bd.N_BARRA_PLANTA, "Polilinha", [(xc - ma, yc - mb), (xc + ma, yc - mb), (xc + ma, yc + mb),
                                                        (xc - ma, yc + mb)], fechada=True)
                f.texto(bd.N_FERRO, f"N{p.marca}", (xc + ma + 0.8 * t, yc + mb + 0.6 * t), alinhar="esquerda")

    @bd._da_peca
    def estribo_como_viga(self, peca: ar.Peca) -> list:
        """Croqui do estribo no padrão do estribo das vigas (Eng. Rodrigo, 27/11/2026: «mesmo padrão de estribo de
        vigas»): `viga_desenho.forma_estribo_normal` (gancho em cima à esquerda, a perna de cima inclinada), a medida
        do lado vertical girada à esquerda e a do lado de cima paralela ao gancho inclinado, por cima dele; canto de
        baixo à esquerda em (0, 0), medidas externas b × h da peça em verdadeira grandeza."""
        from estructo.aplicacoes.viga_desenho import forma_estribo_normal
        f, t = self.f, self.t
        n0 = len(f.objetos)
        b_cm, h_cm = peca.trechos[0], peca.trechos[1]
        w, h = b_cm / 100.0, h_cm / 100.0
        f.objetos.append(dd.ObjetoDesenho(nivel=bd.N_FERRO, ferro=Ferro(
            ponta_faixa="seta", pontos=forma_estribo_normal(0.0, 0.0, w, h), bitola=peca.bitola,
            aco=bd.aco_da_bitola(peca.bitola), marca=peca.marca, quantidade=peca.quantidade, tipo="estribo",
            uso="estribo", esquematico=True, comprimento_cm=peca.comprimento_cm,
            chamada=[w / 2.0, -b2.CHAMADA_U_MM * f.mm], chamada_uma_linha=True)))
        f.texto(bd.N_COTA, f"{h_cm:g}", (-0.9 * t, h / 2), angulo=math.pi / 2)
        wg = min(w, 0.4)
        xa, ya, xb, yb = w, h, 0.065 * wg, h + 0.35 * wg
        ang = math.atan2(ya - yb, xa - xb)
        ux, uy = math.cos(ang), math.sin(ang)
        f.texto(bd.N_COTA, f"{b_cm:g}", ((xa + xb) / 2 - uy * 1.3 * t, (ya + yb) / 2 + ux * 1.3 * t), angulo=ang)
        return f.objetos[n0:]

    def _nota_2_camadas(self, peca: ar.Peca, z_alvo: float) -> None:
        """Nota da faixa em duas camadas (prancha 006): «GARANTIR ESPAÇAMENTO (HORIZONTAL E VERTICAL) DE NO MÍNIMO a cm
        ENTRE AS BARRAS», com seta para o grupo de cima; a = máx(2,5 cm do Eng. Rodrigo, 21/11/2026; ø; 1,2·dmáx)
        (NBR 6118:2023 18.3.2.2), ao meio cm para cima."""
        f, t = self.f, self.t
        a = math.ceil(max(ar.LIVRE_MIN, peca.bitola / 10.0, 1.2 * ar.DMAX_AGREGADO) * 2.0 - 1e-9) / 2.0
        alvo = (peca.posicao, z_alvo)
        x0, y0 = peca.posicao + 3.0 * t, z_alvo + 6.0 * t
        linhas = ("GARANTIR ESPAÇAMENTO", "(HORIZONTAL E VERTICAL)", f"DE NO MÍNIMO {a:.1f}cm", "ENTRE AS BARRAS")
        for k, texto in enumerate(linhas):
            f.texto(bd.N_COTA, texto, (x0, y0 - k * 1.5 * t), altura_mm=2.0, alinhar="esquerda")   # 2 mm impresso
        f.prim(bd.N_COTA, "Linha", [(x0 - 0.3 * t, y0 + 0.4 * t), (alvo[0], y0 + 0.4 * t)])
        f.prim(bd.N_COTA, "Linha", [(alvo[0], y0 + 0.4 * t), alvo])
        f.prim(bd.N_COTA, "Linha", [alvo, (alvo[0] - 0.25 * t, alvo[1] + 0.6 * t)])
        f.prim(bd.N_COTA, "Linha", [alvo, (alvo[0] + 0.25 * t, alvo[1] + 0.6 * t)])

    # ------------------------------------------------------------------ croquis
    @bd._da_peca
    def croqui(self, peca: ar.Peca, faixa=None, quantidade: int = 1, grupos: int = 1, arredondado: bool = False,
               altura_gaiola: float | None = None) -> list:
        """U com as pernas para cima como o B10 e o BE25: medida do reto por dentro, junto da linha, pernas ao lado,
        chamada numa linha embaixo. Na gaiola (`altura_gaiola`, m), o ∩ de cima desenhado por cima do U, um pouco
        mais largo, com as pernas descendo até a metade de baixo (a sobreposição das duas peças, como o N3 do B10);
        o ∩ é só desenho: a quantidade e o comprimento ficam no U (`grupos` = 2)."""
        f = self.f
        mm = f.mm
        n0 = len(f.objetos)
        perna, reto = peca.trechos[0] / 100.0, peca.trechos[1] / 100.0
        f.objetos.append(dd.ObjetoDesenho(nivel=bd.N_FERRO, ferro=Ferro(
            ponta_faixa="seta", pontos=bd._u(reto, perna, True), bitola=peca.bitola, aco=bd.aco_da_bitola(peca.bitola), marca=peca.marca,
            faixa=faixa, quantidade=1 if faixa else quantidade, grupos=grupos, comprimento_cm=peca.comprimento_cm,
            arcos=None if arredondado else [], chamada=[reto / 2.0, -b2.CHAMADA_U_MM * mm], chamada_uma_linha=True)))
        f.texto(bd.N_COTA, str(peca.trechos[1]), (reto / 2.0, b2.MEDIDA_MM * mm))
        for u in (-b2.MEDIDA_MM * mm, reto + b2.MEDIDA_MM * mm):
            f.texto(bd.N_COTA, str(peca.trechos[0]), (u, perna / 2.0), angulo=math.pi / 2)
        if altura_gaiola is not None:
            k = SOBREPOSICAO_MM * mm
            topo = altura_gaiola
            f.prim(bd.N_ANEL_PELE, "Polilinha", [(-k, topo - perna), (-k, topo), (reto + k, topo),
                                                 (reto + k, topo - perna)])
        return f.objetos[n0:]

def documento(bloco: Bloco, arm: ar.ArmacaoBloco, escala: int = bd.ESCALA) -> dd.DocumentoDesenho:
    """Documento "armadura_fundacao" do bloco maior no arranjo do B10 da prancha 006 (D-433)."""
    d = _Maior(bloco, arm, escala)
    f, t = d.f, d.t
    vao = bd.VAO * t
    d.planta()
    d.fendilhamento_planta()                          # D-666: estribos em volta do pilar
    planta = f.caixa()
    x0, y0, x1, y1 = d.caixa

    n_aa = len(f.objetos)
    aa = d.corte("x")
    cx = f.caixa(aa)
    dy = planta[1] - 2.5 * vao - cx[3]
    bd._mover_corte(aa, 0.0, dy)                      # alinhado com a planta
    faixa_pele = [(d.faixa_pele[0][0], d.faixa_pele[0][1] + dy),
                  (d.faixa_pele[1][0], d.faixa_pele[1][1] + dy)] + d.faixa_pele[2:]
    caixa_aa = f.caixa(f.objetos[n_aa:])
    f.texto(bd.N_VISTAS, "CORTE  A - A", (caixa_aa[0], caixa_aa[3] + 2.5 * t), altura_mm=bd.TITULO_MM,
            alinhar="esquerda")

    n_bb = len(f.objetos)
    bb = d.corte("y")
    cx = f.caixa(bb)
    dx_bb = caixa_aa[2] + vao + AFASTA_BB_T * t - cx[0]
    bd._mover_corte(bb, dx_bb, dy)
    caixa_bb = f.caixa(f.objetos[n_bb:])
    f.texto(bd.N_VISTAS, "CORTE  B - B", (caixa_bb[0], caixa_bb[3] + 2.5 * t), altura_mm=bd.TITULO_MM,
            alinhar="esquerda")
    xb = d.faixa_pele[0][0] + dx_bb
    f.conjunto = f"N{d.pele.marca}"                 # o texto e a linha da faixa da pele (23/11/2026)
    f.texto(bd.N_COTA, bd._texto_faixa_pele(d.pele), (xb - 0.6 * t, (caixa_bb[1] + caixa_bb[3]) / 2),
            angulo=math.pi / 2)
    # a linha da faixa da pele também no B-B, com a seta aberta nas pontas (Eng. Rodrigo, 21/11/2026)
    from estructo.desenho.ferro_desenho import seta_aberta
    pa, pb = (xb, d.faixa_pele[0][1] + dy), (xb, d.faixa_pele[1][1] + dy)
    f.prim(bd.N_COTA, "Linha", [pa, pb])
    for p_, u_ in ((pa, (0.0, -1.0)), (pb, (0.0, 1.0))):
        for ramo in seta_aberta(p_, u_, f.mm):
            f.prim(bd.N_COTA, "Linha", list(ramo))
    f.conjunto = ""

    # pele à direita da planta, o topo na face de cima da forma (com o 2º U da camada)
    novos = d.ferro_u(d.pele, faixa_pele, para_cima=True, grupos=d.pele.grupos)
    novos += d.segundo_u_da_pele(d.pele)
    c = f.caixa(novos)
    b2._mover(novos, max(caixa_bb[0], planta[2] + vao) - c[0], y1 - c[3])
    # D-666: o croqui do estribo do fendilhamento à direita do da pele, o topo no mesmo nível (uma marca para os
    # pilares de medidas iguais)
    topo_croqui, x_croqui = f.caixa(novos)[3], f.caixa(novos)[2] + 2 * vao
    por_marca: dict[int, list] = {}
    for p in d.fendilhamento():
        por_marca.setdefault(p.marca, []).append(p)
    for ps in por_marca.values():
        from dataclasses import replace as _rep
        peca = _rep(ps[0], quantidade=sum(q.quantidade for q in ps))
        novos = d.estribo_como_viga(peca)
        c = f.caixa(novos)
        b2._mover(novos, x_croqui - c[0], topo_croqui - c[3])
        x_croqui = f.caixa(novos)[2] + 2 * vao

    # croquis: a gaiola (com a faixa da planta) e os tirantes da direção, embaixo do corte dela
    for caixa, eixo, meio in ((caixa_aa, "x", (x0 + x1) / 2), (caixa_bb, "y", (y0 + y1) / 2 + dx_bb)):
        g = d.gx if eixo == "x" else d.gy
        altura = (d.z_tx - d.z_bx) if eixo == "x" else (d.z_ty - d.z_by)
        itens = [(g, d.faixa[f"gaiola {eixo}"], 1, 2, False, altura)]
        por_marca: dict[int, list] = {}
        for p in d.tirantes[eixo]:
            if p.posicao is None:              # malha uniforme (D-437): croqui com a faixa da planta, «10 N2 C/25»
                itens.append((p, d.faixa[f"malha {eixo}"], 1, 1, p.bitola >= 12.5, None))
                continue
            por_marca.setdefault(p.marca, []).append(p)
        for ps in por_marca.values():          # faixas iguais num croqui só, «kxn» (B10: «2x9 N2»)
            iguais = len({p.quantidade for p in ps}) == 1
            itens.append((ps[0], None, sum(p.quantidade for p in ps), len(ps) if iguais else 1, True, None))
        baixo = caixa[1] - vao
        for peca, faixa, q, k, arred, altura_g in itens:
            novos = d.croqui(peca, faixa=faixa, quantidade=q, grupos=k, arredondado=arred, altura_gaiola=altura_g)
            c = f.caixa(novos)
            b2._mover(novos, meio - peca.trechos[1] / 200.0, baixo - c[3])
            baixo = f.caixa(novos)[1] - b2.CHAMADA_T * t - vao

    # «PLANTA», escala e título como o de 2 estacas
    topo_planta = max(fx[0][1] for fx in d.faixa.values() if abs(fx[0][1] - fx[1][1]) < 1e-9) \
        + (AFASTAMENTO_TEXTO_MM + bd.TEXTO_MM) * f.mm
    f.texto(bd.N_VISTAS, "PLANTA", (x0, topo_planta + 2.5 * t), altura_mm=bd.TITULO_MM, alinhar="esquerda")
    ytopo = f.caixa()[3]
    f.texto(bd.N_VISTAS, f"(ESCALA 1:{escala})", (planta[0], ytopo + 1.5 * t), altura_mm=bd.TITULO_MM,
            alinhar="esquerda")
    f.texto(bd.N_TITULO, bloco.id, (planta[0], ytopo + 4.0 * t), altura_mm=bd.NOME_MM, alinhar="esquerda")
    doc = dd.DocumentoDesenho(tipo="armadura_fundacao", nome=bloco.id, escala=escala,
                              niveis=[dd.NivelDesenho(n, nome) for n, nome in bd.NIVEIS], objetos=f.objetos)
    doc.aplicacao = {"tipo": "bloco", "formato": FORMATO_ESCRITORIO, "escala": escala, "arranjo": "bloco maior B10",
                     "dados": bloco_para_dict(bloco), "pecas": [asdict(p) for p in arm.pecas],
                     "folgas_3d": arm.folgas_3d, "objetos": [o.id for o in doc.objetos]}
    return doc
