"""Q.9g (D-481): documento de desenho do bloco de contorno não retangular (triangular, 2-3, pentagonal, hexagonal) no
modelo do escritório «B2=B3=B22» (bloco de 3 estacas triangular; DXF só na pasta privada do projeto). Sem Qt.

Arranjo do modelo:
- planta: forma, pilar, estacas com o eixo em cruz e só os tirantes em barras (uma linha por barra, os feixes sobre os
  lados do polígono das estacas); a faixa da malha y em cima («2x13 N4 C/15») e a da x à esquerda («2x10 N1 C/20»),
  com a seta aberta; cotas totais (largura embaixo, altura à direita) e uma cota alinhada por medida distinta de lado
  (o de baixo, «172», e um chanfro, «47»); marcas dos cortes A (na linha com mais estacas) e B;
- à direita da planta, os croquis da cinta (duas barras abertas transpassadas, uma embaixo da outra) com as medidas e a chamada
  («6 N3 ø6.3 C/12.5 C=649»);
- CORTE A-A e CORTE B-B lado a lado embaixo da planta, como os outros blocos: forma, toco do pilar, estacas, lastro,
  a gaiola da direção do corte em vista (∩ e U da barra mais perto do plano), o tirante paralelo ao corte em vista,
  as barras que atravessam o plano em círculos (malha da outra direção, tirantes oblíquos, cinta nas faces), a faixa
  da cinta à esquerda («6 N3 C/12.5»), as cotas da altura e do embutimento à direita;
- croquis: embaixo do A-A a malha x («2x10 N1 ø6.3 C/20 C=VAR», reto «VAR») e o tirante («3x4 N2 ø12.5 C=298»);
  embaixo do B-B a malha y; ao lado, as tabelas dos comprimentos («N1A 259», «N1B 282»…).
Coordenadas em m, origem no centro do estaqueamento; níveis os dos outros blocos (`bloco_desenho.NIVEIS`) e o das
tabelas de comprimentos.
"""
from __future__ import annotations

import math
from dataclasses import asdict

from estructo.aplicacoes import bloco_desenho as bd
from estructo.aplicacoes import bloco_duas_estacas_desenho as b2
from estructo.aplicacoes import bloco_maior_desenho as bm
from estructo.desenho import documento as dd
from estructo.desenho.ferro_desenho import AFASTAMENTO_TEXTO_MM, FORMATO_ESCRITORIO, Ferro, seta_aberta
from estructo.desenho.ferros import texto_bitola
from estructo.fundacoes.blocos import armacao as ar
from estructo.fundacoes.blocos import poligonal as pg
from estructo.fundacoes.blocos.contrato import Bloco, bloco_para_dict

N_TABELA_VAR = 239
NIVEIS = bd.NIVEIS + ((N_TABELA_VAR, "Tabela dos comprimentos variáveis"),)
LINHA_TABELA_MM = 3.0               # altura de cada linha da tabela de comprimentos (modelo: 7,5 cm em 1:25)
COTA_LADO_T = 1.2                   # cota alinhada do lado a 1,2·t da face


def letras(i: int) -> str:
    """A, B… Z, AA, AB… (sufixo da barra variável: N1A, N1B, como o modelo)."""
    s = ""
    i += 1
    while i:
        i, r = divmod(i - 1, 26)
        s = chr(65 + r) + s
    return s


class _Poligonal(bd._Desenho):
    def __init__(self, bloco: Bloco, arm: ar.ArmacaoBloco, escala: int):
        super().__init__(bloco, arm, escala, 0)
        self.maior = True
        self.afast_cota_corte = bm.AFAST_COTA_CORTE_MM * self.f.mm
        self.contorno = pg.anti_horario(bloco.contorno)
        por: dict = {}
        for p in arm.pecas:
            por.setdefault(p.familia, []).append(p)
        self.cintas = por["cinta"]
        self.cinta, self.mx, self.my = self.cintas[0], por["malha x"][0], por["malha y"][0]
        self.marca_pele: dict = {}
        self.tirantes = por.get("tirante lado", [])
        self.barras = pg.barras_3d(bloco, arm.pecas)
        self.interno = pg.interno_das_pernas(bloco, self.cinta.bitola)

    # ------------------------------------------------------------------ planta
    def planta(self) -> None:
        f, t, b = self.f, self.t, self.b
        x0, y0, x1, y1 = bd._caixa_bloco(b)
        f.prim(bd.N_FORMA, "Polilinha", list(self.contorno), fechada=True)
        bd.pilares_planta(f, b)
        for e in b.estacas:
            r = e.diametro / 2
            f.prim(bd.N_ESTACA, "Círculo", [(e.x, e.y)], raio=r)
            f.prim(bd.N_EIXO, "Linha", [(e.x - 0.3 * r, e.y), (e.x + 1.3 * r, e.y)])
            f.prim(bd.N_EIXO, "Linha", [(e.x, e.y + 0.3 * r), (e.x, e.y - 1.3 * r)])
        # só os tirantes em barras (modelo B2=B3=B22): o trecho reto de cada barra
        for _p, fam, pts, _k in self.barras:
            if fam == "tirante lado":
                with f.no_conjunto(f"N{_p.marca}"):     # cada barra do conjunto dela (23/11/2026)
                    f.prim(bd.N_BARRA_PLANTA, "Linha", [pts[1][:2], pts[2][:2]])
        # cotas: uma alinhada por medida distinta de lado, por fora; a de baixo antes das totais
        lados = list(zip(self.contorno, self.contorno[1:] + self.contorno[:1]))
        feitos = set()

        def chave_lado(a, b_):
            horizontal_baixo = abs(a[1] - b_[1]) < 1e-6 and abs(a[1] - y0) < 1e-6
            return (0 if horizontal_baixo else 1, -(a[0] + b_[0]), (a[1] + b_[1]))
        afast_baixo = 0.0
        afast_dir = 1.6 * t
        for a, b_ in sorted(lados, key=lambda ab: chave_lado(*ab)):
            comp = math.hypot(b_[0] - a[0], b_[1] - a[1])
            medida = round(comp * 100)
            eixo_alinhado = abs(a[0] - b_[0]) < 1e-6 or abs(a[1] - b_[1]) < 1e-6
            if medida in feitos or comp < 1e-6:
                continue
            if eixo_alinhado and not (abs(a[1] - b_[1]) < 1e-6 and abs(a[1] - y0) < 1e-6 and comp < x1 - x0 - 1e-6):
                continue          # lado vertical ou horizontal de cima: já nas cotas totais
            feitos.add(medida)
            nx, ny = (b_[1] - a[1]) / comp, -(b_[0] - a[0]) / comp     # normal para fora (anti-horário)
            f.cota(a, b_, (nx, ny), COTA_LADO_T * t, comp)
            if abs(ny + 1.0) < 1e-6:
                afast_baixo = COTA_LADO_T * t
            if nx > 0.3:              # cota de lado à direita: a total por fora dela
                afast_dir = 4.2 * t
        f.cota((x0, y0), (x1, y0), (0.0, -1.0), afast_baixo + 2.6 * t if afast_baixo else 1.6 * t, x1 - x0)
        f.cota((x1, y0), (x1, y1), (1.0, 0.0), afast_dir, y1 - y0)
        self._faixas_planta(x0, y0, x1, y1)
        self._marcas(x0, y0, x1, y1)

    def _faixas_planta(self, x0, y0, x1, y1) -> None:
        t = self.t
        self.faixa = {}
        for peca, d in ((self.my, "y"), (self.mx, "x")):
            pos = pg.posicoes_malha(self.b, peca, self.interno, self.mx.bitola / 1000.0 if d == "y" else 0.0,
                                    pg.extremos_malha(self.b, d, self.cinta.bitola,
                                                      self.mx.bitola if d == "y" else 0.0),
                                    pg.pernas_malha_x(self.b, self.mx, self.cinta.bitola) if d == "y" else None,
                                    self.mx.bitola / 1000.0)
            v0, v1 = pos[0][0], pos[-1][0]
            s = (peca.espacamento_cm or 1) / 100.0
            if d == "y":
                self.faixa[f"malha {d}"] = [(v0, y1 + bm.FAIXA_PLANTA_T * t), (v1, y1 + bm.FAIXA_PLANTA_T * t), s,
                                            peca.quantidade]
            else:
                self.faixa[f"malha {d}"] = [(x0 - bm.FAIXA_PLANTA_T * t, v0), (x0 - bm.FAIXA_PLANTA_T * t, v1), s,
                                            peca.quantidade]

    # ------------------------------------------------------------------ cortes
    def corte(self, eixo: str) -> list:
        """Corte em coordenadas locais (u ao longo do corte, z para cima, base do bloco em z = 0)."""
        f, t, b = self.f, self.t, self.b
        n0 = len(f.objetos)
        h, emb = b.altura, b.embutimento
        v = self._corte_em(eixo)
        k = 1 if eixo == "x" else 0
        ponto = (0.0, v) if eixo == "x" else (v, 0.0)
        u0, u1 = pg.corda(self.contorno, ponto, (1.0, 0.0) if eixo == "x" else (0.0, 1.0))
        trechos, topo = self._forma_e_pilar(eixo, v, u0, u1)
        na_linha = [e for e in b.estacas if abs((e.y if eixo == "x" else e.x) - v) <= 1e-6]
        cadeia = len(na_linha) < 2
        self._estacas_no_corte(eixo, v, u0, u1, alem=cadeia, cota_livre=cadeia)
        if cadeia:
            # uma estaca só no plano (B-B do modelo: «15.4», «108.3», «50»): cota em cadeia da face do bloco à face de
            # cada estaca, as de além do plano em vista, e o diâmetro da última
            us = sorted({round((e.x if eixo == "x" else e.y) - e.diametro / 2, 6) for e in b.estacas})
            ult = max(b.estacas, key=lambda e: (e.x if eixo == "x" else e.y))
            pts = [u0] + us + [(ult.x if eixo == "x" else ult.y) + ult.diametro / 2]
            fundo = -(bd.LASTRO + bd.ESTACA_ABAIXO_MM * f.mm)
            for qa, qb in zip(pts, pts[1:]):
                if qb - qa > 1e-6:
                    f.cota((qa, fundo), (qb, fundo), (0.0, -1.0), self.afast_cota_corte, qb - qa)
        # em vista: a barra da gaiola da direção mais perto do plano (∩ e U) e a do tirante paralelo
        fam = f"malha {eixo}"
        idx = {}
        for p, fm, pts, ch in self.barras:
            if fm == fam:
                idx.setdefault(ch[1], []).append((pts, p))
        if idx:
            melhor = min(idx, key=lambda i: abs(idx[i][0][0][0][k] - v))
            for pts, p in idx[melhor]:
                with f.no_conjunto(f"N{p.marca}"):        # cada barra no corte com o conjunto dela (23/11/2026)
                    f.prim(bd.N_FERRO, "Polilinha", [(q[1 - k], q[2]) for q in pts])
        feixes: dict = {}
        for p, fm, pts, ch in self.barras:
            if fm == "tirante lado" and abs(pts[1][k] - pts[2][k]) <= 1e-6:
                feixes.setdefault(ch[1], []).append((p, pts))
        for grupo in feixes.values():
            ws = [g[1][1][k] for g in grupo]
            r = grupo[0][0].bitola / 2000.0
            if min(ws) - r - 1e-6 <= v <= max(ws) + r + 1e-6:       # o plano passa pelo feixe
                _p, pts = min(grupo, key=lambda g: abs(g[1][1][k] - v))
                with f.no_conjunto(f"N{_p.marca}"):
                    f.prim(bd.N_FERRO, "Polilinha", [(q[1 - k], q[2]) for q in pts])
        # cortadas: o que atravessa o plano
        cortados, _ = pg.cortes_3d(self.barras, eixo, v)
        z_topo_malha = emb
        for u, z, p in cortados:
            with f.no_conjunto(f"N{p.marca}"):
                self._ponto(u, z, p.bitola)
            if p.familia.startswith("malha") and z < h / 2:
                z_topo_malha = max(z_topo_malha, z + self._r(p.bitola))
        if "arranque" not in self.pecas:
            self._arranques(trechos, topo, z_topo_malha)
        # faixa da cinta à esquerda, das camadas
        esq = [(u, z, p) for u, z, p in cortados if p.familia == "cinta" and u < (u0 + u1) / 2]
        zs = sorted(z for _u, z, _p in esq)
        if esq:
            self.marca_pele[eixo] = min(esq, key=lambda q: q[0])[2].marca      # a barra da cinta mais de fora
        if zs:
            self.faixa_pele = [(u0 - 1.4 * t, zs[0]), (u0 - 1.4 * t, zs[-1]), (self.cinta.espacamento_cm or 1) / 100.0,
                               self.cinta.quantidade]
        f.cota((u1, 0.0), (u1, emb), (1.0, 0.0), 1.6 * t, emb)
        f.cota((u1, emb), (u1, h), (1.0, 0.0), 1.6 * t, h - emb)
        return f.objetos[n0:]

    # ------------------------------------------------------------------ croquis
    @bd._da_peca
    def croqui_u(self, peca: ar.Peca, faixa=None, quantidade: int = 1, grupos: int = 1) -> list:
        """U com as pernas para cima, como o modelo: reto por dentro («VAR» na peça variável), pernas ao lado, chamada
        numa linha embaixo."""
        f = self.f
        mm = f.mm
        n0 = len(f.objetos)
        perna, reto = peca.trechos[0] / 100.0, peca.trechos[1] / 100.0
        var = bool(peca.variaveis)
        f.objetos.append(dd.ObjetoDesenho(nivel=bd.N_FERRO, ferro=Ferro(
            ponta_faixa="seta", pontos=bd._u(reto, perna, True), bitola=peca.bitola, aco=bd.aco_da_bitola(peca.bitola), marca=peca.marca,
            faixa=faixa, quantidade=1 if faixa else quantidade, grupos=grupos, comprimento_cm=peca.comprimento_cm,
            arcos=[], chamada=[reto / 2.0, -b2.CHAMADA_U_MM * mm], chamada_uma_linha=True,
            comprimento_variavel=var, esquematico=var)))
        f.texto(bd.N_COTA, "VAR" if var else str(peca.trechos[1]), (reto / 2.0, b2.MEDIDA_MM * mm))
        for u in (-b2.MEDIDA_MM * mm, reto + b2.MEDIDA_MM * mm):
            f.texto(bd.N_COTA, str(peca.trechos[0]), (u, perna / 2.0), angulo=math.pi / 2)
        return f.objetos[n0:]

    def croqui_cinta(self, faixa, peca: ar.Peca | None = None) -> list:
        """A barra da cinta pela face de fora com a medida de cada trecho e a chamada embaixo: o anel fechado, ou a
        barra aberta (`Peca.lados`, a cinta em duas barras transpassadas)."""
        f, t = self.f, self.t
        n0 = len(f.objetos)
        p = peca or self.cinta
        with f.no_conjunto(f"N{p.marca}"):             # a barra da cinta e as medidas (23/11/2026)
            self._croqui_cinta(f, t, p, faixa)
        return f.objetos[n0:]

    def _croqui_cinta(self, f, t, p, faixa) -> None:
        if p.lados:
            curta = p.lados == pg.lados_cinta(self.contorno)[0]
            pts = pg.polilinha_cinta(self.contorno, p.lados, self.b.cobrimento, p.bitola / 1000.0, curta,
                                     pg.perna_cinta(p))
            segs, medidas, linha = list(zip(pts, pts[1:])), list(p.trechos), pts
        else:
            anel = pg.recuar(self.contorno, self.b.cobrimento)
            i0 = min(range(len(anel)), key=lambda i: (anel[i][1], anel[i][0]))     # fecho no canto de baixo
            pts = anel[i0:] + anel[:i0]
            segs, medidas, linha = list(zip(pts, pts[1:] + pts[:1])), self._lados_cinta(pts), pts + [pts[0]]
        xs, ys = [q[0] for q in pts], [q[1] for q in pts]
        f.objetos.append(dd.ObjetoDesenho(nivel=bd.N_FERRO, ferro=Ferro(
            ponta_faixa="seta", pontos=linha, bitola=p.bitola, aco=bd.aco_da_bitola(p.bitola), marca=p.marca, faixa=faixa,
            quantidade=1 if faixa else p.quantidade, comprimento_cm=p.comprimento_cm, arcos=[], esquematico=True,
            chamada=[(min(xs) + max(xs)) / 2.0, min(ys) - 3.0 * t], chamada_uma_linha=True)))
        gx, gy = sum(xs) / len(xs), sum(ys) / len(ys)
        for (a, b_), medida in zip(segs, medidas):
            comp = math.hypot(b_[0] - a[0], b_[1] - a[1])
            nx, ny = (b_[1] - a[1]) / comp, -(b_[0] - a[0]) / comp
            mx_, my_ = (a[0] + b_[0]) / 2, (a[1] + b_[1]) / 2
            if (mx_ - gx) * nx + (my_ - gy) * ny < 0:           # a medida sempre por fora da barra
                nx, ny = -nx, -ny
            ang = math.atan2(b_[1] - a[1], b_[0] - a[0])
            if ang > math.pi / 2 + 1e-9 or ang < -math.pi / 2 - 1e-9:
                ang += math.pi
            f.texto(bd.N_COTA, str(medida), (mx_ + nx * 0.9 * t, my_ + ny * 0.9 * t), angulo=ang)

    def cintas_na_ordem_da_planta(self) -> list:
        """As barras da cinta de cima para baixo, pela altura do meio de cada uma na planta."""
        def meio_y(p):
            if not p.lados:
                return 0.0
            ys = [q[1] for q in pg.polilinha_cinta(self.contorno, p.lados, self.b.cobrimento, p.bitola / 1000.0,
                                                   p.lados == pg.lados_cinta(self.contorno)[0], pg.perna_cinta(p))]
            return (min(ys) + max(ys)) / 2.0
        return sorted(self.cintas, key=meio_y, reverse=True)

    def _lados_cinta(self, pts) -> list[int]:
        return [ar._mais_proximo(100 * math.hypot(b_[0] - a[0], b_[1] - a[1]))
                for a, b_ in zip(pts, pts[1:] + pts[:1])]

    @bd._da_peca
    def tabela_var(self, peca: ar.Peca, faixa_n: int | None = None) -> list:
        """Tabela dos comprimentos da peça variável: cabeçalho «2x10 N1 ø6.3 C/20» e uma linha por barra
        («N1A 259»), com a moldura, como o modelo."""
        f, t = self.f, self.t
        mm = f.mm
        n0 = len(f.objetos)
        q = f"{peca.grupos}x{peca.quantidade}" if peca.grupos > 1 else str(peca.quantidade)
        cab = f"{q}  N{peca.marca}  ø {texto_bitola(peca.bitola)}  C/{peca.espacamento_cm}"
        linha = LINHA_TABELA_MM * mm
        largura = max(len(cab) * 0.75 * bd.TEXTO_MM * mm + 2 * t, 12 * t)
        f.texto(N_TABELA_VAR, cab, (0.0, 0.0), alinhar="esquerda")
        topo = -0.6 * linha
        for i, c in enumerate(peca.comprimentos_cm):
            y = topo - (i + 0.6) * linha
            f.texto(N_TABELA_VAR, f"N{peca.marca}{letras(i)}", (0.5 * t, y), alinhar="esquerda")
            f.texto(N_TABELA_VAR, str(c), (largura - 0.5 * t, y), alinhar="direita")
        fundo = topo - (len(peca.comprimentos_cm) + 0.2) * linha
        f.prim(N_TABELA_VAR, "Polilinha", [(0.0, topo), (largura, topo), (largura, fundo), (0.0, fundo)], fechada=True)
        return f.objetos[n0:]


def documento(bloco: Bloco, arm: ar.ArmacaoBloco, escala: int = bd.ESCALA) -> dd.DocumentoDesenho:
    """Documento "armadura_fundacao" do bloco de contorno não retangular (cabeçalho do módulo)."""
    d = _Poligonal(bloco, arm, escala)
    f, t = d.f, d.t
    vao = bd.VAO * t
    d.planta()
    planta = f.caixa()
    x0, y0, x1, y1 = bd._caixa_bloco(bloco)

    n_aa = len(f.objetos)
    aa = d.corte("x")
    cx = f.caixa(aa)
    # os croquis da cinta ficam à direita da planta, um embaixo do outro: o corte desce abaixo do último
    fundo_croquis = y1
    for p in d.cintas:
        if p.lados:
            pts = pg.polilinha_cinta(d.contorno, p.lados, bloco.cobrimento, p.bitola / 1000.0,
                                     p.lados == pg.lados_cinta(d.contorno)[0], pg.perna_cinta(p))
        else:
            pts = pg.recuar(d.contorno, bloco.cobrimento)
        alt = max(q[1] for q in pts) - min(q[1] for q in pts)
        fundo_croquis -= alt + 3.0 * t + b2.CHAMADA_T * t + vao
    dy = min(planta[1], fundo_croquis) - 2.5 * vao - cx[3]
    bd._mover_corte(aa, 0.0, dy)
    faixa_pele = [(d.faixa_pele[0][0], d.faixa_pele[0][1] + dy),
                  (d.faixa_pele[1][0], d.faixa_pele[1][1] + dy)] + d.faixa_pele[2:]
    caixa_aa = f.caixa(f.objetos[n_aa:])

    n_bb = len(f.objetos)
    bb = d.corte("y")
    cx = f.caixa(bb)
    dx_bb = caixa_aa[2] + vao + bm.AFASTA_BB_T * t - cx[0]
    bd._mover_corte(bb, dx_bb, dy)
    caixa_bb = f.caixa(f.objetos[n_bb:])
    y_titulos = max(caixa_aa[3], caixa_bb[3]) + 2.5 * t          # os dois títulos na mesma linha
    f.texto(bd.N_VISTAS, "CORTE  A - A", (caixa_aa[0], y_titulos), altura_mm=bd.TITULO_MM, alinhar="esquerda")
    f.texto(bd.N_VISTAS, "CORTE  B - B", (caixa_bb[0], y_titulos), altura_mm=bd.TITULO_MM, alinhar="esquerda")
    # a faixa da cinta também no B-B, só a linha e o texto (a quantidade conta no A-A)
    xb = d.faixa_pele[0][0] + dx_bb
    cinta_bb = next((p for p in d.cintas if p.marca == d.marca_pele.get("y")), d.cinta)
    f.conjunto = f"N{cinta_bb.marca}"               # o texto e a linha da faixa da cinta (23/11/2026)
    f.texto(bd.N_COTA, f"{cinta_bb.quantidade} N{cinta_bb.marca} C/{cinta_bb.espacamento_cm}", (xb - 0.6 * t, (d.faixa_pele[0][1] + d.faixa_pele[1][1]) / 2 + dy),
            angulo=math.pi / 2)
    pa, pb = (xb, d.faixa_pele[0][1] + dy), (xb, d.faixa_pele[1][1] + dy)
    f.prim(bd.N_COTA, "Linha", [pa, pb])
    for p_, u_ in ((pa, (0.0, -1.0)), (pb, (0.0, 1.0))):
        for ramo in seta_aberta(p_, u_, f.mm):
            f.prim(bd.N_COTA, "Linha", list(ramo))
    f.conjunto = ""

    # cinta à direita da planta, o topo na face de cima da forma; em duas barras, uma embaixo da outra na posição da
    # planta (a curta embaixo quando o lado maior é o de baixo, croqui do Eng. Rodrigo de 22/11/2026); a da faixa do
    # A-A leva a quantidade nela, a outra na chamada
    topo_c = y1
    for p in d.cintas_na_ordem_da_planta():
        com_faixa = p.marca == d.marca_pele.get("x", d.cinta.marca)
        novos = d.croqui_cinta(faixa_pele if com_faixa else None, p)
        c = f.caixa(novos)
        b2._mover(novos, max(caixa_bb[0], planta[2] + vao) - c[0], topo_c - c[3])
        topo_c = f.caixa(novos)[1] - b2.CHAMADA_T * t - vao

    # croquis: malha x e tirantes embaixo do A-A, malha y embaixo do B-B; as tabelas à direita de cada malha
    por_marca: dict[int, list] = {}
    for p in d.tirantes:
        por_marca.setdefault(p.marca, []).append(p)
    itens_aa = [(d.mx, d.faixa["malha x"], 1, 2)]
    for ps in por_marca.values():
        iguais = len({p.quantidade for p in ps}) == 1
        itens_aa.append((ps[0], None, sum(p.quantidade for p in ps), len(ps) if iguais else 1))
    for caixa, itens, meio in ((caixa_aa, itens_aa, (x0 + x1) / 2),
                               (caixa_bb, [(d.my, d.faixa["malha y"], 1, 2)], (y0 + y1) / 2 + dx_bb)):
        baixo = caixa[1] - vao
        for peca, faixa, q, k in itens:
            novos = d.croqui_u(peca, faixa=faixa, quantidade=q, grupos=k)
            c = f.caixa(novos)
            b2._mover(novos, meio - peca.trechos[1] / 200.0, baixo - c[3])
            baixo = f.caixa(novos)[1] - b2.CHAMADA_T * t - vao
    # tabelas dos comprimentos lado a lado, embaixo de tudo, a partir do A-A
    yt = f.caixa()[1] - vao
    xt = caixa_aa[0]
    for peca in (d.mx, d.my):
        novos = d.tabela_var(peca)
        c = f.caixa(novos)
        bd._mover_corte(novos, xt - c[0], yt - c[3])
        xt = f.caixa(novos)[2] + vao

    topo_planta = max(fx[0][1] for fx in d.faixa.values() if abs(fx[0][1] - fx[1][1]) < 1e-9) \
        + (AFASTAMENTO_TEXTO_MM + bd.TEXTO_MM) * f.mm
    f.texto(bd.N_VISTAS, "PLANTA", (x0, topo_planta + 2.5 * t), altura_mm=bd.TITULO_MM, alinhar="esquerda")
    ytopo = f.caixa()[3]
    f.texto(bd.N_VISTAS, f"(ESCALA 1:{escala})", (planta[0], ytopo + 1.5 * t), altura_mm=bd.TITULO_MM,
            alinhar="esquerda")
    f.texto(bd.N_TITULO, bloco.id, (planta[0], ytopo + 4.0 * t), altura_mm=bd.NOME_MM, alinhar="esquerda")
    doc = dd.DocumentoDesenho(tipo="armadura_fundacao", nome=bloco.id, escala=escala,
                              niveis=[dd.NivelDesenho(n, nome) for n, nome in NIVEIS], objetos=f.objetos)
    doc.aplicacao = {"tipo": "bloco", "formato": FORMATO_ESCRITORIO, "escala": escala, "arranjo": "bloco poligonal",
                     "dados": bloco_para_dict(bloco), "pecas": [asdict(p) for p in arm.pecas],
                     "folgas_3d": arm.folgas_3d, "objetos": [o.id for o in doc.objetos]}
    return doc
