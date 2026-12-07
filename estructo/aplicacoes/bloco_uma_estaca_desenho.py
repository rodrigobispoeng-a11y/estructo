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
from estructo.aplicacoes import bloco_duas_estacas_desenho as b2
from estructo.desenho import documento as dd
from estructo.desenho.ferro_desenho import FORMATO_ESCRITORIO, seta_aberta
from estructo.fundacoes.blocos import armacao as ar
from estructo.fundacoes.blocos.contrato import Bloco, bloco_para_dict
from estructo.fundacoes.blocos.uma_estaca import ParametrosUmaEstaca

N_LASTRO = bd.N_LASTRO
NIVEIS = bd.NIVEIS                # com o do lastro (Q.9e4: o bloco de várias estacas também tem)
LASTRO = bd.LASTRO
FUNDO_N3, FUNDO_N2 = 0.05, 0.08   # m, base do N3 e do N2 acima do fundo do bloco (medidas do modelo, D-250)
AFAST_COTA_MM = 6.0               # papel: cotas dos cortes afastadas da face (Eng. Rodrigo, 22/11/2026, blocos)


class _DesenhoUmaEstaca(bd._Desenho):
    def __init__(self, bloco: Bloco, arm: ar.ArmacaoBloco, escala: int, par: ParametrosUmaEstaca):
        super().__init__(bloco, arm, escala)
        self.par = par
        self.n1 = self.pecas["estribo horizontal"]
        self.n2 = self.pecas["estribo vertical x"]
        self.n3 = self.pecas["estribo vertical y"]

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
        with f.no_conjunto(f"N{self.n1.marca}"):
            f.prim(bd.N_FERRO, "Polilinha", [(x0 + c, y0 + c), (x1 - c, y0 + c), (x1 - c, y1 - c), (x0 + c, y1 - c)],
                   fechada=True)
        f.cota((x0, y0), (x1, y0), (0.0, -1.0), 2.2 * t, x1 - x0)
        f.cota((x1, y0), (x1, y1), (1.0, 0.0), 2.2 * t, y1 - y0)
        # faixas dos estribos verticais no lado útil: N2 (plano xz, distribuído em y) à esquerda, N3 em cima
        with f.no_conjunto(f"N{self.n2.marca}"):
            self._rotulo((x0 - 1.1 * t, y0 + c), (x0 - 1.1 * t, y1 - c), f"{self.n2.quantidade} N{self.n2.marca}")
        with f.no_conjunto(f"N{self.n3.marca}"):
            self._rotulo((x0 + c, y1 + 1.1 * t), (x1 - c, y1 + 1.1 * t), f"{self.n3.quantidade} N{self.n3.marca}")
        # a marca B de cima acima do título «PLANTA», que fica na face esquerda da forma, como no BE25
        self._marcas(x0, y0, x1, y1, acima_t=7.4)

    def _rotulo(self, a, b, texto: str) -> None:
        """Linha de distribuição com setas nas pontas e o texto do lado de fora (como as faixas "3 N2" do modelo)."""
        f, t = self.f, self.t
        f.prim(bd.N_COTA, "Linha", [a, b])
        ux, uy = (b[0] - a[0], b[1] - a[1])
        n = math.hypot(ux, uy)
        ux, uy = ux / n, uy / n
        for p, s in ((a, -1.0), (b, 1.0)):      # seta aberta nas pontas (Eng. Rodrigo, 21/11/2026, blocos)
            for ramo in seta_aberta(p, (s * ux, s * uy), f.mm):
                f.prim(bd.N_COTA, "Linha", list(ramo))
        meio = ((a[0] + b[0]) / 2, (a[1] + b[1]) / 2)
        vertical = abs(ux) < 0.5
        centro = (meio[0] - 0.6 * t, meio[1]) if vertical else (meio[0], meio[1] + 0.6 * t)
        f.texto(bd.N_COTA, texto, centro, angulo=math.pi / 2 if vertical else 0.0)

    # ------------------------------------------------------------------ cortes
    def corte(self, eixo: str) -> list:
        f, t, b = self.f, self.t, self.b
        n0 = len(f.objetos)
        x0, y0, x1, y1 = bd._caixa_bloco(b)
        u0, u1 = (x0, x1) if eixo == "x" else (y0, y1)
        h, c, emb = b.altura, b.cobrimento, b.embutimento
        e = b.estacas[0]
        v = e.y if eixo == "x" else e.x
        # forma, pilar e estaca como o BE25 (pilar sem linha no topo do bloco, cota do pilar, estaca 5 mm abaixo do
        # lastro, cabeça embutida tracejada); a cota do diâmetro da estaca só no A-A (BE4, 22/11/2026)
        self._forma_e_pilar(eixo, v, u0, u1)
        self._estacas_no_corte(eixo, v, u0, u1)
        if eixo == "x":
            r = e.diametro / 2
            fundo = -(LASTRO + bd.ESTACA_ABAIXO_MM * f.mm)
            f.cota((e.x - r, fundo), (e.x + r, fundo), (0.0, -1.0), AFAST_COTA_MM * f.mm, 2 * r)
        # estribo vertical do plano (em vista) e o do outro plano (cortado em cima e embaixo)
        visto, outro = (self.n2, self.n3) if eixo == "x" else (self.n3, self.n2)
        zv = FUNDO_N2 if eixo == "x" else FUNDO_N3
        zo = FUNDO_N3 if eixo == "x" else FUNDO_N2
        hv, ho = visto.trechos[1] / 100, outro.trechos[1] / 100
        rv = (u1 - u0 - visto.trechos[0] / 100) / 2          # centrado: a largura da peça (D-436)
        with f.no_conjunto(f"N{visto.marca}"):
            f.prim(bd.N_FERRO, "Polilinha", [(u0 + rv, zv), (u1 - rv, zv), (u1 - rv, zv + hv), (u0 + rv, zv + hv)],
                   fechada=True)
        meio = (u0 + u1) / 2
        so = self.par.s_vertical / 100
        # os círculos das barras cortadas tangentes à linha do estribo em vista, do lado em que a barra está, sem
        # sobrepor a linha (regra das sapatas e blocos, 20–21/11/2026): o outro estribo vertical em cima e embaixo
        # (o de baixo do N3 abaixo do N2, o de cima abaixo; no B-B, o N2 acima das duas linhas do N3) e o N1 por fora
        ev = visto.bitola / 2000
        ro = self._r(outro.bitola)
        z_o = []
        for zo_, zv_ in ((zo, zv), (zo + ho, zv + hv)):
            z_o.append(zv_ - ev - ro if zo_ < zv_ else zv_ + ev + ro)
        with f.no_conjunto(f"N{outro.marca}"):
            for i in range(outro.quantidade):
                u = meio + (i - (outro.quantidade - 1) / 2) * so
                for z in z_o:
                    self._ponto(u, z, outro.bitola)
        # N1 cortado nas duas faces, do fundo_n1 para cima
        s1 = (self.n1.espacamento_cm or 1) / 100
        z1 = [self.par.fundo_n1 / 100 + i * s1 for i in range(self.n1.quantidade)]
        with f.no_conjunto(f"N{self.n1.marca}"):
            for z in z1:
                r1 = self._r(self.n1.bitola)
                for u in (u0 + rv - ev - r1, u1 - rv + ev + r1):
                    self._ponto(u, z, self.n1.bitola)
        self.faixa_n1 = [(u0 - 1.4 * t, z1[0]), (u0 - 1.4 * t, z1[-1]), s1, self.n1.quantidade]
        # cotas à direita como o BE4 (22/11/2026): no A-A o lastro e a altura; no B-B o embutimento e o resto
        a_ = AFAST_COTA_MM * f.mm
        if eixo == "x":
            f.cota((u1, -LASTRO), (u1, 0.0), (1.0, 0.0), a_, LASTRO)
            f.cota((u1, 0.0), (u1, h), (1.0, 0.0), a_, h)
        else:
            f.cota((u1, 0.0), (u1, emb), (1.0, 0.0), a_, emb)
            f.cota((u1, emb), (u1, h), (1.0, 0.0), a_, h - emb)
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
    # o A-A alinhado com a forma em planta (mesmo x; Eng. Rodrigo, 22/11/2026), e o croqui do N2 embaixo dele
    dx_aa, dy_cortes = 0.0, planta[1] - 1.5 * vao - cx[3]
    bd._mover_corte(aa, dx_aa, dy_cortes)
    faixa_n1 = [(faixa_aa[0][0] + dx_aa, faixa_aa[0][1] + dy_cortes),
                (faixa_aa[1][0] + dx_aa, faixa_aa[1][1] + dy_cortes)] + faixa_aa[2:]
    caixa_aa = f.caixa(f.objetos[n_aa:])
    f.texto(bd.N_VISTAS, "CORTE  A - A", (caixa_aa[0], caixa_aa[3] + 2.5 * t), altura_mm=bd.TITULO_MM,
            alinhar="esquerda")

    n_bb = len(f.objetos)
    bb = d.corte("y")
    cx = f.caixa(bb)
    # o B-B na coluna do croqui do N1, à direita da planta (BE4, 22/11/2026)
    dx_bb = max(caixa_aa[2], planta[2]) + vao - cx[0]
    bd._mover_corte(bb, dx_bb, dy_cortes)
    caixa_bb = f.caixa(f.objetos[n_bb:])
    f.texto(bd.N_VISTAS, "CORTE  B - B", (caixa_bb[0], caixa_bb[3] + 2.5 * t), altura_mm=bd.TITULO_MM,
            alinhar="esquerda")
    xb = d.faixa_n1[0][0] + dx_bb
    zb = (d.faixa_n1[0][1] + d.faixa_n1[1][1]) / 2 + dy_cortes
    s = d.n1.espacamento_cm
    with f.no_conjunto(f"N{d.n1.marca}"):
        # o texto a 1 mm de papel da linha e dos ramos da seta (regra do Eng. Rodrigo de 22/11/2026; achado pelo teste
        # de colisão de textos em 07/12/2026: a 0,6 t o «2 N1 C/25», mais longo que a faixa, encostava nas setas)
        from estructo.desenho.ferro_desenho import SETA_FAIXA_GRAUS, SETA_FAIXA_MM
        afasta = (bd.AFASTAMENTO_TEXTO_MM + SETA_FAIXA_MM * math.sin(math.radians(SETA_FAIXA_GRAUS))
                  + bd.TEXTO_MM / 2) * f.mm
        f.texto(bd.N_COTA, f"{d.n1.quantidade} N{d.n1.marca} C/{s}", (xb - afasta, zb), angulo=math.pi / 2)
        pa, pb = (xb, d.faixa_n1[0][1] + dy_cortes), (xb, d.faixa_n1[1][1] + dy_cortes)
        f.prim(bd.N_COTA, "Linha", [pa, pb])
        for p_, u_ in ((pa, (0.0, -1.0)), (pb, (0.0, 1.0))):        # seta aberta nas pontas, como no A-A (BE4)
            for ramo in seta_aberta(p_, u_, f.mm):
                f.prim(bd.N_COTA, "Linha", list(ramo))

    # N1 à direita da planta, alinhado com o B-B; N2 e N3 embaixo dos cortes
    # croquis dos estribos como o BE25 e o BE4 (Eng. Rodrigo, 22/11/2026: «verifique a dobra do estribo»)
    novos = b2.croqui_fechado(f, d.n1, faixa_n1, inclinar="topo")
    # alinhamentos do BE4: o N1 centrado sobre o B-B, com o topo do fecho na altura do topo da forma em planta; o N2 e
    # o N3 centrados embaixo da forma de cada corte, com os topos na mesma linha
    x0, y0, x1, y1 = bd._caixa_bloco(bloco)
    a_ = bd.ABERTURA_MM * f.mm
    bd._mover(novos, (y0 + y1) / 2 + dx_bb - d.n1.trechos[0] / 200.0, y1 - d.n1.trechos[1] / 100.0 - a_)
    topo = min(caixa_aa[1], caixa_bb[1]) - vao
    for peca, meio in ((d.n2, (x0 + x1) / 2 + dx_aa), (d.n3, (y0 + y1) / 2 + dx_bb)):
        novos = b2.croqui_fechado(f, peca, None)
        cx = f.caixa(novos)
        bd._mover(novos, meio - peca.trechos[0] / 200.0, topo - cx[3])

    # «PLANTA» como no BE25 (pedido de 21/11/2026, lembrado em 22/11/2026): na face esquerda da forma, 2,5·t acima do
    # que está em cima do desenho (o texto da faixa «3 N3»; a marca B fica de fora, como nos cortes)
    topo_faixa = y1 + 1.7 * t + bd.TEXTO_MM / 2 * f.mm        # topo do texto «3 N3» (`_rotulo`: centro a 1,7·t)
    f.texto(bd.N_VISTAS, "PLANTA", (x0, topo_faixa + 2.5 * t), altura_mm=bd.TITULO_MM, alinhar="esquerda")
    ytopo = f.caixa()[3]
    f.texto(bd.N_VISTAS, f"(ESCALA 1:{escala})", (planta[0], ytopo + 1.5 * t), altura_mm=bd.TITULO_MM,
            alinhar="esquerda")
    f.texto(bd.N_TITULO, bloco.id, (planta[0], ytopo + 4.0 * t), altura_mm=bd.NOME_MM, alinhar="esquerda")
    doc = dd.DocumentoDesenho(tipo="armadura_fundacao", nome=bloco.id, escala=escala,
                              niveis=[dd.NivelDesenho(n, nome) for n, nome in NIVEIS], objetos=f.objetos)
    doc.aplicacao = {"tipo": "bloco", "formato": FORMATO_ESCRITORIO, "escala": escala,
                     "dados": bloco_para_dict(bloco), "pecas": [asdict(p) for p in arm.pecas],
                     "folgas_3d": arm.folgas_3d,
                     "objetos": [o.id for o in doc.objetos]}
    return doc
