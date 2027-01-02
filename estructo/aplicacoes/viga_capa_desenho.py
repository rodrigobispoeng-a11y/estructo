"""Desenho da armadura da capa da viga pré-moldada com engaste na ligação (PRE.11b, D-2928). Sem Qt.

É ferro da obra, colocado depois da montagem: sai em documento próprio, no pavimento da viga, fora da prancha e da tabela da peça. No
formato do detalhe das vigas moldadas no local (`viga_desenho`): a elevação com os pilares, as peças e a capa em cinza, as barras de cima
extraídas acima dela e uma seção em cada apoio que muda, com o estribo da peça dentro da capa.
"""
from __future__ import annotations

import math
from types import SimpleNamespace

from estructo.aplicacoes import pilar_detalhe as pdt
from estructo.aplicacoes import viga_desenho as vd
from estructo.colisao import capa_3d
from estructo.desenho import documento as dd
from estructo.desenho.ferro_desenho import FORMATO_TQS
from estructo.desenho.ferros import texto_bitola
from estructo.geometria.secao_composta import faixas_da_capa
from estructo.modelo.elementos import DesenhoPlanta
from estructo.vigas import capa_negativa as cn

APLICACAO = "viga_capa"
DO_APOIO_AO_CORTE = 0.60            # m, da face do pilar ao símbolo do corte, livre do nome do pilar
ENTRE_NOTAS = 0.36                  # cm de papel


def documentos(edificio, armadas) -> list[dd.DocumentoDesenho]:
    """Um por viga com armadura de capa, na ordem das peças."""
    from estructo.modelo.elementos import nomes_exibidos
    capas, saida = {a.capa.viga_id: a.capa for a in armadas if a.capa is not None}, []
    for pav in edificio.pavimentos:
        exibidos = nomes_exibidos(edificio, pav)
        for viga in pav.vigas:
            if viga.id in capas:
                saida.append(documento(viga, capas[viga.id], exibidos.get(viga.nome, viga.nome)))
    return saida


def documento(viga, capa, nome: str) -> dd.DocumentoDesenho:
    v = _Desenho(viga, capa)
    v.desenhar(f"{nome} - ARMADURA DA CAPA")
    d = v.d
    doc = dd.DocumentoDesenho(tipo="armadura_viga", nome=f"{nome} (capa)", escala=vd.E, niveis=[dd.NivelDesenho(n, t) for n, t in vd.NIVEIS],
                              objetos=d.objetos)
    doc.pavimento_id = capa.pavimento_id
    doc.aplicacao = {"tipo": APLICACAO, "formato": FORMATO_TQS, "escala": vd.E, "escala_corte": vd.S, "viga_id": capa.viga_id,
                     "apoios": [{"nome": a.nome, "msd": round(a.msd, 3), "d": round(a.d, 4), "fck": a.fck, "necessaria": round(a.necessaria, 3),
                                 "adotada": round(a.adotada, 3)} for a in capa.apoios],
                     "modelo_3d": capa_3d.dados(capa, v.faixas), "objetos": [o.id for o in d.objetos]}
    return doc


class _Desenho(vd._Viga):
    y_simbolo = vd.Y_SIMBOLO - 0.35       # sem a fila dos estribos acima da viga, a seta desce e não encosta na cota da ponta solta

    def __init__(self, viga, capa):
        super().__init__(capa.dimensionamento, capa.armacao)
        self.capa = capa
        self.corpo = max((t for p in capa.pecas for t in p.trechos), key=lambda t: t.s1 - t.s0)
        self.faixas = faixas_da_capa(viga, self.corpo.poligono)

    def desenhar(self, titulo: str) -> None:
        d, ent = self.d, self.ent
        self._concreto()
        self.elevacao()
        self.barras_na_elevacao()
        self.rebatidas()
        apoios = sorted(ent.apoios, key=lambda a: a.s0)
        x, fundo = max(self.X(apoios[-1].s1), self.X(ent.s_fim)) + vd.DX_CORTE, 0.0
        for letra, (a, s) in zip("ABCDEFGHIJKLMNOPQRSTUVWXYZ", self._cortes(apoios)):
            self.simbolos_corte(SimpleNamespace(s=s), letra)
            x, y = self._secao(a, letra, x, self.H + vd.Y_SUP + 0.1)
            x, fundo = x + vd.DX_CORTE, min(fundo, y)
        self.faces(-1.0, self.H + vd.FACES_ACIMA)        # depois dos cortes: param nas letras deles
        x_esq = self.X(apoios[0].s0)
        y = max([self.topo_faces + vd.TITULO_ACIMA] + [c[3] + 0.35 for c in self.cotas_pontas])
        d.texto(vd.N_TITULO, titulo, (x_esq, y), vd.T_TITULO)
        y = min(self.fundo_faces, -vd.PILAR_ABAIXO) - 0.8
        for k, linha in enumerate(self._notas()):
            d.texto(vd.N_NOTAS, linha, (x_esq, y - k * ENTRE_NOTAS), vd.T)

    def _concreto(self) -> None:
        """A capa em cinza e o contorno de cada peça, com o dente, na elevação."""
        d, ent = self.d, self.ent
        junta = self.H - (ent.h - self.capa.h_peca) * 100.0 / vd.E
        x0, x1 = self.X(ent.s_inicio), self.X(ent.s_fim)
        self._hachura([(x0, junta), (x1, junta), (x1, self.H), (x0, self.H)])
        for p in self.capa.pecas:
            de = p.no_eixo[0]
            topo = max(t.v1 for t in p.trechos)
            pontos = []
            for t in p.trechos:
                y = junta - (topo - t.v0) * 100.0 / vd.E
                pontos += [(self.X(de + t.s0), y), (self.X(de + t.s1), y)]
            d.poli(vd.N_TEXTOS, [(pontos[0][0], junta), *pontos, (pontos[-1][0], junta)], fechada=True)

    def _hachura(self, pontos) -> None:
        self.d._add(vd.N_HACHURA_SECAO, anotacao=DesenhoPlanta(tipo="Hachura", pontos=[self.d.pt(q) for q in pontos], padrao_hachura="Sólida"))

    def _cortes(self, apoios) -> list[tuple]:
        """[(apoio, abscissa do símbolo)]: um por arranjo de barras diferente."""
        vistos, saida = set(), []
        for a in self.capa.apoios:
            chave = tuple(sorted((x, y, n) for x, y, _phi, n in a.posicoes))
            if chave in vistos:
                continue
            vistos.add(chave)
            ap = next(x for x in apoios if x.nome == a.nome)
            ultimo = ap is apoios[-1] and len(apoios) > 1
            saida.append((a, ap.s0 - DO_APOIO_AO_CORTE if ultimo else ap.s1 + DO_APOIO_AO_CORTE))
        return saida

    def _secao(self, a, letra: str, x0: float, y_topo: float) -> tuple[float, float]:
        """A seção com a capa em cinza, a peça e o estribo dela; devolve (direita, fundo)."""
        d, topo = self.d, self.ent.h
        k = 100.0 / vd.S
        poligono = self.corpo.poligono
        esquerda = min([u for u, _v in poligono] + [f[0] for f in self.faixas])
        direita = max([u for u, _v in poligono] + [f[1] for f in self.faixas])
        base = min(v for _u, v in poligono)

        def q(u, v):
            return x0 + (u - esquerda) * k, y_topo - (topo - (v - base)) * k
        d.texto(vd.N_TEXTOS, f"Corte {letra}", (x0, y_topo + 0.5), vd.T_CORTE)
        for u0, u1, v0, v1 in self.faixas:
            self._hachura([q(u0, v0), q(u1, v0), q(u1, v1), q(u0, v1)])
        d.poli(vd.N_TEXTOS, [q(u, v) for u, v in poligono], fechada=True)
        for trecho in self._contorno_da_capa():
            d.poli(vd.N_TEXTOS, [q(u, v) for u, v in trecho])
        # o estribo é da peça: sobe até a capa e aqui só aparece
        u0, u1 = (f(u for u, _v in poligono) for f in (min, max))
        alma = self.ent.alma(self.ent.b)
        c = self.par.cobrimento + self.capa.estribo_mm / 2000.0
        e0, e1 = q((u0 + u1 - alma) / 2.0 + c, base + c), q((u0 + u1 + alma) / 2.0 - c, base + topo - c)
        raio = 2.0 * self.capa.estribo_mm / 1000.0 * k
        d.poli(vd.N_NA_SECAO, vd._retangulo_arredondado(*e0, *e1, raio))
        centro = (self.faixas[0][0] + self.faixas[0][1]) / 2.0
        camadas: dict[float, list] = {}
        for x, y, phi, n in a.posicoes:
            px, py = q(centro - a.largura / 2.0 + x, base + y)
            with d.no_conjunto(f"N{n}"):
                d.circulo(vd.N_PONTOS, (px, py), vd.R_PONTO)
                self._ponto(px, py)
            camadas.setdefault(round(y, 3), []).append((px, py, phi, n))
        xr, anterior, chamada = q(direita, 0.0)[0], None, 1.0
        for _y, pontos in sorted(camadas.items(), reverse=True):
            px, py = max(p[:2] for p in pontos)
            yt = py if anterior is None else min(py, anterior - vd.T_ROT_CORTE - 0.06)
            anterior = yt
            palavras = []
            for n in sorted({p[3] for p in pontos}):
                iguais = [p for p in pontos if p[3] == n]
                palavras += (["+"] if palavras else []) + [str(len(iguais)), f"N{n}", f"ø {texto_bitola(iguais[0][2])}"]
            d.linha(vd.N_COTA_PONTA, (px, py), (xr + vd.ROT_CORTE_DX - 0.09, yt))
            chamada = max(chamada, pdt.largura(" ".join(palavras), vd.T_ROT_CORTE))
            d.palavras(vd.N_TEXTOS_ARMACAO, palavras, (xr + vd.ROT_CORTE_DX, yt - vd.ROT_CORTE_BASE), vd.T_ROT_CORTE)
        meio, texto = q((u0 + u1) / 2.0, base + self.capa.h_peca / 2.0), pdt.largura("Peça")
        cabe = texto + 0.2 <= (alma - 2.0 * c) * k                 # na alma estreita, o nome vai ao lado dela
        d.texto(vd.N_TEXTOS, "Peça", (meio[0] + (-texto / 2.0 if cabe else alma / 2.0 * k + 0.15), meio[1]), vd.T)
        cantos = [q(esquerda, base + v)[1] for v in (0.0, self.capa.h_peca, topo)]
        for ya, yb, valor in ((cantos[0], cantos[1], self.capa.h_peca), (cantos[1], cantos[2], topo - self.capa.h_peca)):
            d.cota((x0, ya), (x0, yb), (-1.0, 0.0), vd._cm(valor * 100.0), nivel=vd.N_COTAS, fora="a" if ya == cantos[0] else "b")
        return xr + vd.ROT_CORTE_DX + chamada, cantos[0]

    def _ponto(self, x: float, y: float) -> None:
        r, cantos = vd.R_PONTO, [math.radians(45.0 * i) for i in range(8)]
        self.d._add(vd.N_PONTOS, anotacao=DesenhoPlanta(
            tipo="Hachura", pontos=[self.d.pt((x + r * math.cos(t), y + r * math.sin(t))) for t in cantos], padrao_hachura="Sólida"))

    def _contorno_da_capa(self) -> list[list]:
        """Os dois lados e o topo da capa, sem a linha entre a alma e a mesa dela."""
        baixo, mesa = self.faixas[0], self.faixas[-1]
        if len(self.faixas) == 1:
            u0, u1, v0, v1 = baixo
            return [[(u0, v0), (u0, v1), (u1, v1), (u1, v0)]]
        return [[(baixo[0], baixo[2]), (baixo[0], mesa[2]), (mesa[0], mesa[2]), (mesa[0], mesa[3]), (mesa[1], mesa[3]), (mesa[1], mesa[2]),
                 (baixo[1], mesa[2]), (baixo[1], baixo[2])]]

    def _notas(self) -> list[str]:
        c = self.capa
        dentro = max(a.largura for a in c.apoios) <= self.ent.alma(self.ent.b) + 1e-6
        return ["Armadura colocada na obra, depois da montagem das peças e antes da concretagem da capa",
                f"Concreto da capa: fck {_n(c.fck)} MPa; aço CA-50; cobrimento {_n(self.par.cobrimento * 100.0)} cm",
                f"Junta entre a peça e o pilar: graute ou concreto com fck de pelo menos {_n(cn.FCK_GRAUTE)} MPa",
                *([f"As barras passam pelo pilar em bainhas corrugadas de ø{_n(max(b.diametro for b in c.bainhas) * 1000.0)} mm, na fôrma dele; grautear "
                   f"com fck de pelo menos {_n(cn.FCK_GRAUTE)} MPa"] if c.bainhas else []),
                "Os estribos são os da peça: as barras passam por dentro deles" if dentro else
                "Os estribos são os da peça: as barras fora deles se amarram na armadura transversal da capa"]


def _n(v: float) -> str:
    return f"{v:.1f}".replace(".", ",").removesuffix(",0")
