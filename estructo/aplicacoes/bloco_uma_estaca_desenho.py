"""Q.9e3: documento de desenho do bloco sobre uma estaca, no arranjo da prancha 005 do escritório (D-250). Sem Qt.

O arranjo é o da prancha de locação e armação de fundações enviada pelo Eng. Rodrigo em 15/11/2026 (DXF e PDF só na
pasta privada do projeto, nunca no repositório):
- título com o nome do bloco e "(ESCALA 1:25)"; "PLANTA" em cima;
- planta: forma, pilar, estaca (com o eixo em cruz), o N1 em planta, as faixas "3 N2" (à esquerda) e "3 N3" (em cima)
  sobre o lado útil, as cotas totais e as marcas dos cortes A e B; à direita da planta, a dobra do N1 com a chamada;
- CORTE A-A (plano xz) e CORTE B-B (plano yz) lado a lado, embaixo da planta: forma, toco do pilar com a cota da
  largura, cabeça da estaca embutida, lastro de 5 cm dos dois lados da estaca, o estribo vertical do plano em vista
  (N2 no A-A, N3 no B-B), os ramos do N1 cortados nas faces, os do outro estribo vertical cortados em cima e embaixo,
  a faixa "4 N1 C/15" à esquerda e as cotas da altura e do lastro à direita;
- dobras do N2 embaixo do A-A e do N3 embaixo do B-B, com as medidas e a chamada "3 N2 ø 10 C=231";
- sem tabela de ferros e sem notas no detalhe: a tabela é a geral da folha (decisão do Eng. Rodrigo, 14/11/2026).

Cada posição é um `Ferro` com o comprimento declarado por `blocos.uma_estaca` (D-250); o N1 tem a faixa no corte A-A
(no B-B vai o texto dela, como no modelo); os N2 e N3 não têm espaçamento na chamada (3 barras), como o modelo.
Níveis os mesmos de `bloco_desenho` (Q.9b) mais o do lastro; as camadas e cores da prancha 005 entram no Q.9e1.
Coordenadas em m, origem no centro do bloco em planta; nos cortes, base do bloco em z = 0.
"""
from __future__ import annotations

import math
from dataclasses import asdict

from estructo.aplicacoes import bloco_desenho as bd
from estructo.desenho import documento as dd
from estructo.desenho.ferro_desenho import FORMATO_ESCRITORIO
from estructo.fundacoes.blocos import armacao as ar
from estructo.fundacoes.blocos.contrato import Bloco, bloco_para_dict
from estructo.fundacoes.blocos.uma_estaca import ParametrosUmaEstaca

N_LASTRO = 232
NIVEIS = bd.NIVEIS + ((N_LASTRO, "Lastro"),)
LASTRO = 0.05                     # m, lastro de concreto magro sob o bloco (cota "5" do modelo)
FUNDO_N3, FUNDO_N2 = 0.05, 0.08   # m, base do N3 e do N2 acima do fundo do bloco (medidas do modelo, D-250)
ESTACA_ABAIXO = 3.0               # × t (unidade do arranjo), trecho da estaca desenhado abaixo do bloco


class _DesenhoUmaEstaca(bd._Desenho):
    def __init__(self, bloco: Bloco, arm: ar.ArmacaoBloco, escala: int, par: ParametrosUmaEstaca):
        super().__init__(bloco, arm, escala)
        self.par = par
        self.n1 = self.pecas["estribo horizontal"]
        self.n2 = self.pecas["estribo vertical x"]
        self.n3 = self.pecas["estribo vertical y"]

    def _ponto(self, u: float, z: float, bitola: float) -> None:
        """Barra cortada: um círculo só, de raio 0,2·t (0,9 cm no modelo em 1:25), em LINHACOTA na folha (Q.9e1)."""
        self.f.prim(bd.N_CIRCULO, "Círculo", [(u, z)], raio=0.2 * self.t)

    # ------------------------------------------------------------------ planta
    def planta(self) -> None:
        f, t, b = self.f, self.t, self.b
        x0, y0, x1, y1 = bd._caixa_bloco(b)
        c = b.cobrimento
        f.prim(bd.N_FORMA, "Polilinha", list(b.contorno), fechada=True)
        bd.pilares_planta(f, b)
        e = b.estacas[0]
        r = e.diametro / 2
        if e.secao is None:
            f.prim(bd.N_ESTACA, "Círculo", [(e.x, e.y)], raio=r)
        else:
            f.prim(bd.N_ESTACA, "Polilinha", e.contorno_secao(), fechada=True)
        f.prim(bd.N_EIXO, "Linha", [(e.x - 1.375 * r, e.y), (e.x + 1.375 * r, e.y)])
        f.prim(bd.N_EIXO, "Linha", [(e.x, e.y - 1.375 * r), (e.x, e.y + 1.375 * r)])
        f.prim(bd.N_FERRO, "Polilinha", [(x0 + c, y0 + c), (x1 - c, y0 + c), (x1 - c, y1 - c), (x0 + c, y1 - c)],
               fechada=True)
        f.cota((x0, y0), (x1, y0), (0.0, -1.0), 2.2 * t, x1 - x0)
        f.cota((x1, y0), (x1, y1), (1.0, 0.0), 2.2 * t, y1 - y0)
        # faixas dos estribos verticais no lado útil: N2 (plano xz, distribuído em y) à esquerda, N3 em cima
        self._rotulo((x0 - 1.1 * t, y0 + c), (x0 - 1.1 * t, y1 - c), f"{self.n2.quantidade} N{self.n2.marca}")
        self._rotulo((x0 + c, y1 + 1.1 * t), (x1 - c, y1 + 1.1 * t), f"{self.n3.quantidade} N{self.n3.marca}")
        self._marcas(x0, y0, x1, y1)

    def _rotulo(self, a, b, texto: str) -> None:
        """Linha de distribuição com setas nas pontas e o texto do lado de fora (como as faixas "3 N2" do modelo)."""
        f, t = self.f, self.t
        f.prim(bd.N_COTA, "Linha", [a, b])
        ux, uy = (b[0] - a[0], b[1] - a[1])
        n = math.hypot(ux, uy)
        ux, uy = ux / n, uy / n
        for p, s in ((a, 1.0), (b, -1.0)):
            for k in (-1.0, 1.0):
                f.prim(bd.N_COTA, "Linha", [p, (p[0] + s * 0.6 * t * ux - k * 0.08 * t * uy,
                                                p[1] + s * 0.6 * t * uy + k * 0.08 * t * ux)])
        meio = ((a[0] + b[0]) / 2, (a[1] + b[1]) / 2)
        vertical = abs(ux) < 0.5
        centro = (meio[0] - 0.6 * t, meio[1]) if vertical else (meio[0], meio[1] + 0.6 * t)
        f.texto(bd.N_COTA, texto, centro, angulo=math.pi / 2 if vertical else 0.0)

    def _marcas(self, x0, y0, x1, y1) -> None:
        """Marcas dos cortes pelo eixo da estaca, fora das cotas e das faixas, com a seta para o lado visto."""
        f, t = self.f, self.t
        e = self.b.estacas[0]
        for xa, xb in ((x0 - 6.6 * t, x0 - 4.8 * t), (x1 + 4.4 * t, x1 + 6.2 * t)):
            f.prim(bd.N_CORTE, "Linha", [(xa, e.y), (xb, e.y)])
            f.prim(bd.N_CORTE, "Linha", [(xa, e.y), (xa, e.y - 0.8 * t)])
            f.texto(bd.N_CORTE, "A", ((xa + xb) / 2, e.y + 0.9 * t), altura_mm=bd.TITULO_MM)
        for ya, yb in ((y0 - 6.6 * t, y0 - 4.8 * t), (y1 + 4.4 * t, y1 + 6.2 * t)):
            f.prim(bd.N_CORTE, "Linha", [(e.x, ya), (e.x, yb)])
            f.prim(bd.N_CORTE, "Linha", [(e.x, ya), (e.x - 0.8 * t, ya)])
            f.texto(bd.N_CORTE, "B", (e.x - 0.9 * t, (ya + yb) / 2), altura_mm=bd.TITULO_MM, angulo=math.pi / 2)

    # ------------------------------------------------------------------ cortes
    def corte(self, eixo: str) -> list:
        f, t, b = self.f, self.t, self.b
        n0 = len(f.objetos)
        x0, y0, x1, y1 = bd._caixa_bloco(b)
        u0, u1 = (x0, x1) if eixo == "x" else (y0, y1)
        h, c, emb = b.altura, b.cobrimento, b.embutimento
        k = 0 if eixo == "x" else 1
        f.prim(bd.N_FORMA, "Polilinha", [(u0, 0.0), (u1, 0.0), (u1, h), (u0, h)], fechada=True)
        # toco do pilar com a interrupção e a cota da largura
        pil = b.pilares[0].contorno()
        a, bb = min(q[k] for q in pil), max(q[k] for q in pil)
        topo = h + 0.6 * t * 4
        f.prim(bd.N_FORMA, "Linha", [(a, h), (a, topo)])
        f.prim(bd.N_FORMA, "Linha", [(bb, h), (bb, topo)])
        m = bb - a
        f.prim(bd.N_FORMA, "Polilinha", [(a, topo), (a + 0.35 * m, topo), (a + 0.5 * m, topo + 0.4 * t),
                                         (a + 0.5 * m, topo - 0.4 * t), (a + 0.65 * m, topo), (bb, topo)])
        f.cota((a, topo), (bb, topo), (0.0, 1.0), 1.0 * t, m)
        # estaca: cabeça embutida, trecho abaixo do bloco com a interrupção e o eixo
        e = b.estacas[0]
        ue, r = (e.x if eixo == "x" else e.y), e.diametro / 2
        fundo = -ESTACA_ABAIXO * t
        f.prim(bd.N_EIXO, "Polilinha", [(ue - r, 0.0), (ue - r, emb), (ue + r, emb), (ue + r, 0.0)])   # embutida
        f.prim(bd.N_ESTACA, "Polilinha", [(ue - r, 0.0), (ue - r, fundo), (ue - 0.3 * r, fundo),
                                          (ue, fundo - 0.4 * t), (ue, fundo + 0.4 * t), (ue + 0.3 * r, fundo),
                                          (ue + r, fundo), (ue + r, 0.0)])
        f.prim(bd.N_EIXO, "Linha", [(ue, fundo + 0.4 * t), (ue, emb)])
        f.cota((ue - r, fundo), (ue + r, fundo), (0.0, -1.0), 1.6 * t, 2 * r)
        # lastro dos dois lados da estaca, hachurado a 45°
        for la, lb in ((u0, ue - r), (ue + r, u1)):
            if lb - la < 1e-6:
                continue
            f.prim(N_LASTRO, "Polilinha", [(la, -LASTRO), (lb, -LASTRO), (lb, 0.0), (la, 0.0)], fechada=True)
            xs = la - LASTRO                    # linhas a 45°: y = −L + (x − xs), recortadas em [la, lb]
            while xs < lb:
                xa, xb_ = max(la, xs), min(lb, xs + LASTRO)
                if xb_ - xa > 1e-4:
                    f.prim(N_LASTRO, "Linha", [(xa, -LASTRO + xa - xs), (xb_, -LASTRO + xb_ - xs)])
                xs += 1.2 * LASTRO
        # estribo vertical do plano (em vista) e o do outro plano (cortado em cima e embaixo)
        rv = self.par.recuo_vertical / 100
        visto, outro = (self.n2, self.n3) if eixo == "x" else (self.n3, self.n2)
        zv = FUNDO_N2 if eixo == "x" else FUNDO_N3
        zo = FUNDO_N3 if eixo == "x" else FUNDO_N2
        hv, ho = visto.trechos[1] / 100, outro.trechos[1] / 100
        f.prim(bd.N_FERRO, "Polilinha", [(u0 + rv, zv), (u1 - rv, zv), (u1 - rv, zv + hv), (u0 + rv, zv + hv)],
               fechada=True)
        meio = (u0 + u1) / 2
        so = self.par.s_vertical / 100
        for i in range(outro.quantidade):
            u = meio + (i - (outro.quantidade - 1) / 2) * so
            for z in (zo, zo + ho):
                self._ponto(u, z, outro.bitola)
        # N1 cortado nas duas faces, do fundo_n1 para cima
        s1 = (self.n1.espacamento_cm or 1) / 100
        z1 = [self.par.fundo_n1 / 100 + i * s1 for i in range(self.n1.quantidade)]
        for z in z1:
            for u in (u0 + c, u1 - c):
                self._ponto(u, z, self.n1.bitola)
        self.faixa_n1 = [(u0 - 1.4 * t, z1[0]), (u0 - 1.4 * t, z1[-1]), s1, self.n1.quantidade]
        # cotas: lastro e altura à direita
        f.cota((u1, -LASTRO), (u1, 0.0), (1.0, 0.0), 2.2 * t, LASTRO)
        f.cota((u1, 0.0), (u1, h), (1.0, 0.0), 2.2 * t, h)
        return f.objetos[n0:]


def documento(bloco: Bloco, arm: ar.ArmacaoBloco, escala: int = bd.ESCALA,
              par: ParametrosUmaEstaca = ParametrosUmaEstaca()) -> dd.DocumentoDesenho:
    """Documento "armadura_fundacao" do bloco sobre uma estaca no arranjo da prancha 005 (cabeçalho do módulo)."""
    d = _DesenhoUmaEstaca(bloco, arm, escala, par)
    f, t = d.f, d.t
    vao = bd.VAO * t
    d.planta()
    planta = f.caixa()

    n_aa = len(f.objetos)
    aa = d.corte("x")
    faixa_aa = d.faixa_n1
    cx = f.caixa(aa)
    dx_aa, dy_cortes = planta[0] - cx[0], planta[1] - 1.5 * vao - cx[3]
    bd._mover_corte(aa, dx_aa, dy_cortes)
    faixa_n1 = [(faixa_aa[0][0] + dx_aa, faixa_aa[0][1] + dy_cortes),
                (faixa_aa[1][0] + dx_aa, faixa_aa[1][1] + dy_cortes)] + faixa_aa[2:]
    caixa_aa = f.caixa(f.objetos[n_aa:])
    f.texto(bd.N_VISTAS, "CORTE  A - A", (caixa_aa[0], caixa_aa[3] + 2.5 * t), altura_mm=bd.TITULO_MM,
            alinhar="esquerda")

    n_bb = len(f.objetos)
    bb = d.corte("y")
    cx = f.caixa(bb)
    dx_bb = caixa_aa[2] + vao - cx[0]
    bd._mover_corte(bb, dx_bb, dy_cortes)
    caixa_bb = f.caixa(f.objetos[n_bb:])
    f.texto(bd.N_VISTAS, "CORTE  B - B", (caixa_bb[0], caixa_bb[3] + 2.5 * t), altura_mm=bd.TITULO_MM,
            alinhar="esquerda")
    xb = d.faixa_n1[0][0] + dx_bb
    zb = (d.faixa_n1[0][1] + d.faixa_n1[1][1]) / 2 + dy_cortes
    s = d.n1.espacamento_cm
    f.texto(bd.N_COTA, f"{d.n1.quantidade} N{d.n1.marca} C/{s}", (xb - 0.6 * t, zb), angulo=math.pi / 2)
    f.prim(bd.N_COTA, "Linha", [(xb, d.faixa_n1[0][1] + dy_cortes), (xb, d.faixa_n1[1][1] + dy_cortes)])

    # N1 à direita da planta, alinhado com o B-B; N2 e N3 embaixo dos cortes
    novos = d.estribo(d.n1, d.n1.trechos[0], d.n1.trechos[1], faixa=faixa_n1)
    cx = f.caixa(novos)
    bd._mover(novos, max(caixa_bb[0], planta[2] + vao) - cx[0], planta[3] - cx[3])
    for peca, caixa in ((d.n2, caixa_aa), (d.n3, caixa_bb)):
        novos = d.estribo(peca, peca.trechos[0], peca.trechos[1])
        cx = f.caixa(novos)
        bd._mover(novos, (caixa[0] + caixa[2]) / 2 - (cx[0] + cx[2]) / 2, caixa[1] - vao - cx[3])

    y1 = f.caixa()[3]
    f.texto(bd.N_VISTAS, "PLANTA", (planta[0], y1 + 1.5 * t), altura_mm=bd.TITULO_MM, alinhar="esquerda")
    f.texto(bd.N_VISTAS, f"(ESCALA 1:{escala})", (planta[0], y1 + 4.0 * t), altura_mm=bd.TITULO_MM,
            alinhar="esquerda")
    f.texto(bd.N_TITULO, bloco.id, (planta[0], y1 + 6.5 * t), altura_mm=bd.NOME_MM, alinhar="esquerda")
    doc = dd.DocumentoDesenho(tipo="armadura_fundacao", nome=bloco.id, escala=escala,
                              niveis=[dd.NivelDesenho(n, nome) for n, nome in NIVEIS], objetos=f.objetos)
    doc.aplicacao = {"tipo": "bloco", "formato": FORMATO_ESCRITORIO, "escala": escala,
                     "dados": bloco_para_dict(bloco), "pecas": [asdict(p) for p in arm.pecas],
                     "folgas_3d": arm.folgas_3d,
                     "objetos": [o.id for o in doc.objetos]}
    return doc
