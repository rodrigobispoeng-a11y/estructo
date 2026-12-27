"""PRE.23j (D-4102 a D-4104): planta com a armadura que o vento pede na capa das lajes de painéis, uma por pavimento. Sem Qt.

A fôrma do pavimento com as barras corridas junto das bordas, as que ligam o piso a cada pilar e a região da tela a mais; embaixo, o quadro
das ligações, as notas e, ampliados, o corte de cada borda e a planta e o corte de cada tipo de ligação. É ferro da obra, posto antes da capa: não entra
na prancha nem na tabela das peças.
"""
from __future__ import annotations

import math
import re
from dataclasses import replace

from estructo import criterios as cr
from estructo.aplicacoes import laje_desenho as ld
from estructo.aplicacoes import peca_pre_moldada_desenho as pd
from estructo.aplicacoes import sapata_desenho as sd
from estructo.aplicacoes import trelicada_desenho as td
from estructo.aplicacoes import viga_desenho as vd
from estructo.desenho import documento as dd
from estructo.desenho.ferro_desenho import FORMATO_LAJE, Ferro
from estructo.desenho.ferros import texto_bitola
from estructo.geometria.solidos import solidos_do_pilar
from estructo.lajes import diafragma_armadura as da
from estructo.lajes.nervurada import TELAS_Q
from estructo.modelo import alveolares as al
from estructo.modelo.elementos import DesenhoPlanta
from estructo.unidades import KN_POR_TF

APLICACAO = "diafragma"
N_TELA = td.N_TELA
N_CAPA = vd.N_HACHURA_SECAO
# as cotas dos detalhes (`sd.N_COTA`) têm o número do nome das lajes: um nível só
NIVEIS = (*(x for x in ld.NIVEIS if x[0] != ld.N_NUMERO), (N_TELA, "Tela a mais"), (N_CAPA, "Hachura do concreto"), (pd.N_AUXILIAR, "Bainhas e linhas tracejadas"),
          (sd.N_SECAO, "Peças nos detalhes"), (pd.N_SUBTITULO, "Títulos dos detalhes"),
          (td.N_TABELA, "Linhas da tabela"), (td.N_TABELA_TEXTO, "Textos da tabela"))
DO_DETALHE = 20                      # 1:N dos detalhes
TEXTO_MM, NOTA_MM, ENTRE_MM = 2.0, 3.6, 14.0
DETALHE_MM = 4.0                     # título de detalhe de armadura
NOMES_NO_TITULO = 3
DEGRAU_MM = 1.6                      # entre as barras emendadas, no desenho
PONTO_MM = 0.5
CHAMADA_MM = 24.0                    # do texto de uma barra
RISCO_MM = 7.0                       # entre os riscos da tela
TRACO_MM, VAZIO_MM = 2.0, 1.0
COLUNAS = (("Pilares", "", 24.0), ("N", "tf", 13.0), ("V", "tf", 13.0), ("As", "cm²", 13.0), ("Barras", "", 22.0), ("Bainha", "mm", 15.0),
           ("Na capa", "cm", 15.0), ("Compr.", "cm", 15.0))


def documentos(projeto, edificio, diafragmas, ocupadas=None, pavimentos=None) -> tuple[list[dd.DocumentoDesenho], list[str]]:
    """Um por pavimento com laje de painéis verificada, e os avisos."""
    saida, avisos = [], []
    por_id = {p.id: p for p in edificio.pavimentos}
    for nome in dict.fromkeys(por_id[d.pavimento_id].nome for d in diafragmas or () if d.tem_sem_capa and (pavimentos is None or d.pavimento_id in pavimentos)):
        avisos.append(f"{nome}: laje sem capa: o aço do vento vai na viga de contorno ou numa cinta, e não está em desenho; as forças estão no relatório "
                      "das peças pré-moldadas")
    for arm in da.do_edificio(projeto, edificio, diafragmas, ocupadas, pavimentos):
        pav = por_id[arm.pavimento_id]
        avisos += [f"{pav.nome}: {a}" for a in arm.avisos]
        if not arm.bordas and not arm.tela and all(x.motivo for x in arm.ligacoes):
            continue

        def valor(chave, pav=pav):
            return cr.valor_efetivo(chave, projeto.criterios, edificio.norma, edificio=edificio.id, pavimento=pav.id).valor
        escala, titulos = int(str(valor("lajes_escala_planta")).split(":")[1]), bool(valor("lajes_titulos_forma"))
        for n in sorted({escala, *(x for x in ld.ESCALAS_PLANTA_LAJES if x > escala)}):
            doc = documento(edificio, pav, arm, n, titulos)
            if ld._cabe_na_folha(doc):  # noqa: SLF001
                break
        saida.append(doc)
    return saida, avisos


def documento(edificio, pavimento, arm: da.ArmaduraDoPiso, escala: int, titulos: bool = True) -> dd.DocumentoDesenho:
    d = _Desenho(edificio, pavimento, arm, escala)
    d.planta(titulos)
    x0, y0, _x1, y1 = d.f.caixa()
    y = d.quadro_e_notas(x0, y0 - 8.0 * d.mm)
    d.detalhes(d.direita + ENTRE_MM * d.mm, y0 - 8.0 * d.mm)
    nome = f"{pavimento.nome} - Armadura do diafragma"
    base = y1 + ld.ESPACO_TITULO_MM * d.mm
    objetos = d.f.objetos
    objetos.append(ld._texto(ld.N_ESCALA, f"(ESCALA 1:{escala}, DETALHES 1:{DO_DETALHE})", (x0, base), ld.ESCALA_MM))
    objetos.append(ld._texto(ld.N_TITULO, ld.titulo_da_planta(pavimento, nome), (x0, base + 2.2 * ld.ESCALA_MM * d.mm), ld.TITULO_MM))
    doc = dd.DocumentoDesenho(tipo="armadura_laje", nome=nome, escala=escala, niveis=[dd.NivelDesenho(n, t) for n, t in NIVEIS], objetos=list(objetos))
    doc.pavimento_id = pavimento.id
    doc.aplicacao = {"tipo": APLICACAO, "formato": FORMATO_LAJE, "escala": escala, "lajes": [x.id for x in pavimento.lajes if al.e_de_paineis(x)],
                     "tela": arm.tela, "bordas": [{"necessaria": round(b.necessaria, 3), "adotada": round(b.adotada, 3)} for b in arm.bordas],
                     "ligacoes": [{"pilar": x.nome, "n": round(x.n_kn, 2), "v": round(x.v_kn, 2), "necessaria": round(x.necessaria, 3), "barras": x.n,
                                   "bitola": x.phi} for x in arm.ligacoes if not x.motivo],
                     "objetos": [o.id for o in doc.objetos]}
    return doc


class _Desenho:
    def __init__(self, edificio, pavimento, arm, escala: int):
        self.edificio, self.pav, self.arm = edificio, pavimento, arm
        self.f = sd._Folha(escala)  # noqa: SLF001
        self.mm, self.k = self.f.mm, escala / DO_DETALHE
        self.marcas: dict = {}
        self.direita = self.fim_do_titulo = 0.0

    def marca(self, phi: float, comprimento: float) -> int:
        return self.marcas.setdefault((phi, math.ceil(comprimento * 100 - 1e-6)), len(self.marcas) + 1)

    # --- planta ----------------------------------------------------------------------------------------------------------
    def planta(self, titulos: bool) -> None:
        f, mm, rotulos = self.f, self.mm, []
        ld._forma(f.objetos, self.edificio, self.pav.id, mm, titulos, rotulos)  # noqa: SLF001
        ferros = [*self._das_bordas(), *self._das_ligacoes()]
        self._tela(ferros)
        self._nomes(ferros)
        ld._deslocar_titulos_das_vigas(f.objetos, rotulos, ferros, f.escala, mm)  # noqa: SLF001
        self._nomes_dos_pilares(ferros)
        self._limpar(ferros)
        f.objetos.extend(dd.ObjetoDesenho(nivel=ld.N_FERRO, ferro=x) for x in ferros)

    def _ferro(self, a, b, phi: float, n: int, lado: float) -> Ferro:
        return Ferro(pontos=[tuple(a), tuple(b)], bitola=phi, marca=self.marca(phi, math.dist(a, b)), quantidade=n, tipo="reto",
                     chamada_uma_linha=True, lado_chamada_laje=lado)

    def _das_bordas(self) -> list[Ferro]:
        saida = []
        for b in self.arm.bordas:
            u = ((b.b[0] - b.a[0]) / b.comprimento, (b.b[1] - b.a[1]) / b.comprimento)
            for k, (s, c) in enumerate(zip(b.inicios(), b.pecas)):
                fora = (k % 2) * DEGRAU_MM * self.mm              # emendadas, uma ao lado da outra
                p = (b.a[0] + u[0] * s + b.dentro[0] * fora, b.a[1] + u[1] * s + b.dentro[1] * fora)
                saida.append(self._ferro(p, (p[0] + u[0] * c, p[1] + u[1] * c), b.phi, b.n, _lado(u, b.dentro)))
        return saida

    def _das_ligacoes(self) -> list[Ferro]:
        saida = []
        x0, y0, x1, y1 = _caixa_da_laje(self.pav)
        for x in self.arm.ligacoes:
            if x.motivo:
                continue
            meio = ((x.a[0] + x.b[0]) / 2, (x.a[1] + x.b[1]) / 2)
            u = ((x.b[0] - x.a[0]) / x.comprimento, (x.b[1] - x.a[1]) / x.comprimento)
            para_fora = (meio[0] - (x0 + x1) / 2, meio[1] - (y0 + y1) / 2)
            saida.append(self._ferro(x.a, x.b, x.phi, x.n, _lado(u, para_fora)))
        return saida

    def _tela(self, ferros) -> None:
        if not self.arm.tela:
            return
        f, passo = self.f, RISCO_MM * self.mm * math.sqrt(2.0)
        for p in self.arm.onde:
            for anel in (p.exterior, *p.interiors):
                f.prim(N_TELA, "Polilinha", list(anel.coords)[:-1], fechada=True)
            for g in _riscos(p, passo):
                f.prim(N_TELA, "Linha", g)
            c = self._lugar_do_nome(p, ferros)
            for texto, dy in ((f"TELA {self.arm.tela}", 0.6), ("A MAIS", -0.6 - TEXTO_MM)):
                td._txt(f.objetos, ld.N_NOME, texto, c.x, c.y + dy * self.mm, TEXTO_MM, "c", mm=self.mm)  # noqa: SLF001

    def _lugar_do_nome(self, p, ferros):
        """O ponto da região mais perto do meio dela em que o nome da tela não encosta em barra nem no texto da barra, que fica no meio dela."""
        from shapely.geometry import LineString, Point, box
        w, h, x0, y0, x1, y1 = 8.0 * self.mm, 3.5 * self.mm, *p.bounds
        barras = [g for x in ferros for g in (LineString(x.pontos).buffer(self.mm), self._faixa_do_texto(x))]
        meio = p.representative_point()
        lugares = sorted((Point(x0 + (x1 - x0) * i / 12, y0 + (y1 - y0) * j / 12) for i in range(1, 12) for j in range(1, 12)), key=meio.distance)
        for c in (meio, *lugares):
            aqui = box(c.x - w, c.y - h, c.x + w, c.y + h)
            if p.covers(aqui) and not any(aqui.intersects(b) for b in barras):
                return c
        return meio

    def _nomes(self, ferros) -> None:
        """O nome da laje no meio dela ou, se a tela ou um ferro passa ali, mais perto de um canto."""
        from shapely.geometry import LineString, Polygon, box
        ocupado = [LineString(x.pontos).buffer(4.0 * self.mm) for x in ferros]
        ocupado += [box(*td._caixa(o.anotacao, self.mm)).buffer(self.mm) for o in self.f.objetos if o.anotacao is not None and o.anotacao.tipo == "Texto"]  # noqa: SLF001
        for laje in self.pav.lajes:
            if not al.e_de_paineis(laje):
                continue
            x0, y0, x1, y1 = Polygon(laje.contorno).bounds
            w = 7.0 * self.mm
            for fx, fy in ((0.5, 0.5), (0.5, 0.3), (0.5, 0.7), (0.3, 0.5), (0.7, 0.5), (0.3, 0.3), (0.7, 0.7)):
                c = (x0 + (x1 - x0) * fx, y0 + (y1 - y0) * fy)
                aqui = box(c[0] - w, c[1] - w / 2, c[0] + w, c[1] + w / 2)
                if not any(aqui.intersects(q) for q in ocupado):
                    break
            td._nome_horizontal(self.f.objetos, laje.nome, "", c, self.mm)  # noqa: SLF001

    def _nomes_dos_pilares(self, ferros) -> None:
        """O nome do pilar que uma barra corta passa para outro canto da seção."""
        from shapely.geometry import LineString, Polygon, box
        barras = [g for x in ferros for g in (LineString(x.pontos).buffer(0.5 * self.mm), self._faixa_do_texto(x))]
        cota = self.edificio.instancias_de(self.pav.id)[0].cota
        for pilar in self.edificio.pilares:
            for o in self.f.objetos:
                if o.anotacao is None or o.anotacao.tipo != "Texto" or o.anotacao.texto != pilar.nome:
                    continue
                aqui = next((p for p in solidos_do_pilar(self.edificio, pilar) if p.z0 - 1e-3 <= cota - self.arm.capa / 2 < p.z1), None)
                x0, y0, x1, y1 = td._caixa(o.anotacao, self.mm)  # noqa: SLF001
                if aqui is None or not any(b.intersects(box(x0, y0, x1, y1)) for b in barras):
                    continue
                w, h, folga = x1 - x0, y1 - y0, 0.8 * self.mm
                a0, b0, a1, b1 = Polygon(aqui.contorno).bounds
                for x, y in ((a1 + folga, b1 - h), (a1 + folga, b0), (a0 - folga - w, b1 - h), (a0 - folga - w, b0), (a0, b1 + folga), (a0, b0 - folga - h)):
                    if not any(b.intersects(box(x, y, x + w, y + h)) for b in barras):
                        px, py = o.anotacao.pontos[0]
                        o.anotacao.pontos[0] = (px + x - x0, py + y - y0)
                        break

    def _faixa_do_texto(self, ferro):
        """O retângulo do texto da barra: no meio dela, do lado da chamada."""
        from shapely.geometry import LineString
        (ax, ay), (bx, by) = ferro.pontos
        n = math.dist(*ferro.pontos)
        ux, uy = (bx - ax) / n, (by - ay) / n
        if ux < -1e-6 or (abs(ux) <= 1e-6 and uy < 0.0):
            ux, uy = -ux, -uy
        c, d = ((ax + bx) / 2, (ay + by) / 2), CHAMADA_MM / 2 * self.mm
        faixa = LineString([(c[0] - ux * d, c[1] - uy * d), (c[0] + ux * d, c[1] + uy * d)])
        return faixa.buffer(ferro.lado_chamada_laje * 4.0 * self.mm, cap_style=2, single_sided=True)

    def _limpar(self, ferros) -> None:
        """O risco da tela para antes dos textos da planta e das barras."""
        from shapely.geometry import LineString, box
        from shapely.ops import unary_union
        mm = self.mm
        fora = [box(*td._caixa(o.anotacao, mm)).buffer(0.8 * mm) for o in self.f.objetos  # noqa: SLF001
                if o.anotacao is not None and o.anotacao.tipo == "Texto"]
        fora += [self._faixa_do_texto(x) for x in ferros]
        fora, saida = unary_union(fora), []
        for o in self.f.objetos:
            if o.nivel != N_TELA or o.primitiva is None or o.primitiva.tipo != "Linha":
                saida.append(o)
                continue
            resto = LineString(o.primitiva.pontos).difference(fora)
            for g in getattr(resto, "geoms", [resto]):
                if g.length > 1.0 * mm:
                    saida.append(dd.ObjetoDesenho(nivel=N_TELA, primitiva=replace(o.primitiva, pontos=[tuple(q) for q in g.coords])))
        self.f.objetos[:] = saida

    # --- quadro e notas ----------------------------------------------------------------------------------------------------
    def tipos(self) -> list[list]:
        """As ligações iguais, juntas."""
        saida: dict = {}
        for x in self.arm.ligacoes:
            if not x.motivo:
                saida.setdefault((x.phi, x.n, x.passa, round(x.comprimento, 3), x.posicoes, x.bainha), []).append(x)
        # os nomes em ordem: P2, P3, P10
        return [sorted(x, key=lambda q: [int(t) if t.isdigit() else t for t in re.split(r"(\d+)", q.nome)]) for x in saida.values()]

    def quadro_e_notas(self, x0: float, topo: float) -> float:
        def n(v, casas=2):
            return da.dg._n(v, casas)  # noqa: SLF001
        linhas = []
        for tipo in self.tipos():
            pior = max(tipo, key=lambda x: x.necessaria)
            nomes = pd.lista_de_nomes([x.nome for x in tipo])
            linhas.append((", ".join(nomes), n(pior.n_kn / KN_POR_TF), n(pior.v_kn / KN_POR_TF), n(pior.necessaria), f"{pior.n} ø {texto_bitola(pior.phi)}",
                           n(pior.bainha * 1000, 0), n(pior.ancoragem * 100, 0), str(math.ceil(pior.comprimento * 100 - 1e-6))))
        y = topo
        self.direita = x0
        if linhas:
            y = td.quadro_simples(self.f.objetos, "Ligação do piso com os pilares", COLUNAS, linhas, x0, topo, self.mm) - 6.0 * self.mm
        for texto in self.notas():
            for linha in sd.quebrar(texto, 92):
                td._txt(self.f.objetos, td.N_TABELA_TEXTO, linha, x0, y - TEXTO_MM * self.mm, TEXTO_MM, mm=self.mm)  # noqa: SLF001
                y -= NOTA_MM * self.mm
        for o in self.f.objetos:
            pontos = o.primitiva.pontos if o.primitiva is not None and o.nivel == td.N_TABELA else ()
            if o.anotacao is not None and o.nivel == td.N_TABELA_TEXTO:
                c = td._caixa(o.anotacao, self.mm)  # noqa: SLF001
                pontos = [(c[2], 0.0)]
            self.direita = max([self.direita, *(p[0] for p in pontos)])
        return y

    def notas(self) -> list[str]:
        a, n = self.arm, da.dg._n  # noqa: SLF001
        notas = [f"Armadura do vento na capa, a mais da que a laje já tem. Colocar antes de concretar a capa de {n(a.capa * 100, 1)} cm, com fck {n(a.fck, 0)} MPa. Aço CA-50."]
        if a.bordas:
            lt = sorted({(b.phi, b.traspasse) for b in a.bordas if len(b.pecas) > 1})
            notas.append("Barras de borda retas e corridas, por dentro dos pilares" + (", com traspasse de "
                         + " e ".join(f"{t * 100:.0f} cm no ø {texto_bitola(p)}" for p, t in lt) if lt else "") + ".")
        if a.tela:
            _phi, _s, kg = TELAS_Q[a.tela]
            area = sum(p.area for p in a.onde)
            notas.append(f"Região riscada: tela {a.tela} a mais, sobre a que a capa já tem, em {n(area, 1)} m² ({n(area * kg, 0)} kg, sem os traspasses).")
        if any(not x.motivo for x in a.ligacoes):
            notas.append(f"Ligação com o pilar: barras retas por bainhas corrugadas na fôrma dele, no meio da capa; grautear com fck de pelo menos {n(da.FCK_GRAUTE, 0)} MPa.")
            notas.append("N: força do piso ao longo das barras; V: de través, por atrito na face do pilar. Valores de cálculo do pior pilar do grupo.")
        vezes = len(self.edificio.instancias_de(self.pav.id))
        if vezes > 1:
            notas.append(f"A planta se repete em {vezes} pavimentos; as quantidades são de um.")
        return [*notas, *(f"ATENÇÃO: {x}." for x in a.avisos)]

    # --- detalhes ------------------------------------------------------------------------------------------------------------
    def detalhes(self, x: float, topo: float) -> None:
        for bordas in self._bordas_iguais():
            x = max(self._corte_da_borda(bordas, x, topo), self.fim_do_titulo) + ENTRE_MM * self.mm
        for tipo in self.tipos():
            x = max(self._ligacao(tipo, x, topo), self.fim_do_titulo) + ENTRE_MM * self.mm

    def _bordas_iguais(self) -> list[list]:
        saida: dict = {}
        for b in self.arm.bordas:
            saida.setdefault((b.phi, b.n, b.recuo), []).append(b)
        return list(saida.values())

    def _titulo(self, texto: str, x: float, topo: float) -> float:
        td._txt(self.f.objetos, pd.N_SUBTITULO, texto, x, topo - DETALHE_MM * self.mm, DETALHE_MM, mm=self.mm)  # noqa: SLF001
        self.fim_do_titulo = td._caixa(self.f.objetos[-1].anotacao, self.mm)[2]  # noqa: SLF001
        return topo - (DETALHE_MM + 12.0) * self.mm

    def _cota(self, a, b, lado, afastamento: float, valor: float, texto: str | None = None) -> None:
        self.f.cota(a, b, lado, afastamento, valor, texto or sd.texto_cm(valor).replace(".", ","))

    def _cheio(self, nivel: int, pontos) -> None:
        self.f.objetos.append(dd.ObjetoDesenho(nivel=nivel, anotacao=DesenhoPlanta(tipo="Hachura", pontos=[tuple(p) for p in pontos], padrao_hachura="Sólida")))

    def _barra_cortada(self, c, phi: float) -> None:
        r = max(phi / 2000.0 * self.k, PONTO_MM * self.mm)
        self.f.prim(ld.N_FERRO, "Círculo", [c], raio=r)
        self._cheio(ld.N_FERRO, [(c[0] + r * math.cos(t), c[1] + r * math.sin(t)) for t in (math.radians(30 * i) for i in range(12))])

    def _corte_da_borda(self, bordas, x: float, topo: float) -> float:
        """Da borda da laje para dentro: a capa cortada, os painéis e as barras, com as distâncias."""
        f, k, mm, b, capa = self.f, self.k, self.mm, bordas[0], self.arm.capa
        numeros = sorted({self.marca(q.phi, c) for q in bordas for c in q.pecas})
        y = self._titulo("BORDA: " + ", ".join(f"N{i}" for i in numeros), x, topo)
        largura, baixo = b.recuo + (b.n - 1) * da.ENTRE_BARRAS + 0.25, 0.14
        x1 = x + largura * k
        self._cheio(N_CAPA, [(x, y - capa * k), (x1, y - capa * k), (x1, y), (x, y)])
        f.prim(sd.N_SECAO, "Polilinha", [(x1, y), (x, y), (x, y - (capa + baixo) * k)])
        f.prim(sd.N_SECAO, "Linha", [(x, y - capa * k), (x1, y - capa * k)])
        self._ruptura((x1, y + 2.0 * mm), (x1, y - (capa + baixo) * k - 2.0 * mm))
        self._ruptura((x - 2.0 * mm, y - (capa + baixo) * k), (x1 + 2.0 * mm, y - (capa + baixo) * k))
        centros = [(x + (b.recuo + i * da.ENTRE_BARRAS) * k, y - capa / 2 * k) for i in range(b.n)]
        for c in centros:
            self._barra_cortada(c, b.phi)
        t = f.t
        self._cota((x, y), (centros[0][0], y), (0.0, 1.0), 2.5 * t, b.recuo)
        self._cota((centros[0][0], y), (centros[-1][0], y), (0.0, 1.0), 2.5 * t, (b.n - 1) * da.ENTRE_BARRAS,
               texto=f"{b.n - 1}x{da.ENTRE_BARRAS * 100:.0f}" if b.n > 2 else None)
        self._cota((x, y - capa * k), (x, y), (-1.0, 0.0), 2.5 * t, capa)
        td._txt(f.objetos, sd.N_COTA, "Viga ou painel", x + 2.0 * mm, y - capa * k - (baixo * k + TEXTO_MM * mm) / 2, TEXTO_MM, mm=mm)  # noqa: SLF001
        td._txt(f.objetos, sd.N_COTA, f"{b.n} ø {texto_bitola(b.phi)}", centros[-1][0], y - (capa + baixo) * k - 6.0 * mm, TEXTO_MM, "c", mm=mm)  # noqa: SLF001
        f.prim(sd.N_COTA, "Linha", [(centros[-1][0], centros[-1][1] - 1.2 * mm), (centros[-1][0], y - (capa + baixo) * k - 3.4 * mm)])
        return x1

    def _ligacao(self, tipo, x: float, topo: float) -> float:
        """A planta e, embaixo, o corte ao longo das barras."""
        f, k, mm, t, lig, capa = self.f, self.k, self.mm, self.f.t, tipo[0], self.arm.capa
        numero = self.marca(lig.phi, lig.comprimento)
        nomes = ", ".join(pd.lista_de_nomes([q.nome for q in tipo]))
        if len(tipo) <= NOMES_NO_TITULO:
            y = self._titulo(f"LIGAÇÃO N{numero}: {nomes}", x, topo)
        else:                                                 # os nomes embaixo, para o título não passar do detalhe
            y = self._titulo(f"LIGAÇÃO N{numero}", x, topo) - NOTA_MM * mm
            td._txt(f.objetos, pd.N_SUBTITULO, nomes, x, topo - (DETALHE_MM + 1.5 + TEXTO_MM) * mm, TEXTO_MM, mm=mm)  # noqa: SLF001
        ao_longo, de_traves = self._secao(lig)
        antes = lig.ancoragem if lig.passa or self._laje_antes(lig) else 0.0
        depois = lig.ancoragem if lig.passa or not antes else 0.0
        folga = 0.12
        xp0 = x + (antes + (folga if antes else 0.0)) * k
        xp1 = xp0 + ao_longo * k
        x1 = xp1 + (depois + (folga if depois else 0.0)) * k
        # planta
        y0 = y - de_traves * k
        f.prim(sd.N_SECAO, "Polilinha", [(xp0, y0), (xp1, y0), (xp1, y), (xp0, y)], fechada=True)
        a = xp0 - antes * k if antes else xp0 + da.COBRIMENTO * k
        b = xp1 + depois * k if depois else xp1 - da.COBRIMENTO * k
        linhas = [y0 + p * k for p in lig.posicoes]
        for yy in linhas:
            f.prim(ld.N_FERRO, "Linha", [(a, yy), (b, yy)])
            for lado in (-1.0, 1.0):
                td._tracejado(f.objetos, pd.N_AUXILIAR, (xp0, yy + lado * lig.bainha / 2 * k), (xp1, yy + lado * lig.bainha / 2 * k), TRACO_MM * mm, VAZIO_MM * mm)  # noqa: SLF001
        for p, q in ((a, xp0), (xp1, b)):
            if q - p > 1e-6:
                self._cota((p, y), (q, y), (0.0, 1.0), 2.5 * t, (q - p) / k)
        self._cota((xp0, y), (xp1, y), (0.0, 1.0), 2.5 * t, ao_longo)
        niveis = [y0, *sorted(linhas), y]
        direita = x1 if depois else xp1
        for p, q in zip(niveis, niveis[1:]):
            self._cota((direita, p), (direita, q), (1.0, 0.0), 2.5 * t, (q - p) / k)
        # corte
        yc = y0 - 16.0 * mm
        acima, abaixo = 0.18, 0.20
        for p, q in ((x, xp0), (xp1, x1)):
            if q - p > 1e-6:
                self._cheio(N_CAPA, [(p, yc - capa * k), (q, yc - capa * k), (q, yc), (p, yc)])
                f.prim(sd.N_SECAO, "Linha", [(p, yc), (q, yc)])
                f.prim(sd.N_SECAO, "Linha", [(p, yc - capa * k), (q, yc - capa * k)])
                fora = p if p == x else q
                self._ruptura((fora, yc + 2.0 * mm), (fora, yc - capa * k - 2.0 * mm))
        for xx in (xp0, xp1):
            f.prim(sd.N_SECAO, "Linha", [(xx, yc + acima * k), (xx, yc - (capa + abaixo) * k)])
        for yy in (yc + acima * k, yc - (capa + abaixo) * k):
            self._ruptura((xp0 - 2.0 * mm, yy), (xp1 + 2.0 * mm, yy))
        meio = yc - capa / 2 * k
        f.prim(ld.N_FERRO, "Linha", [(a, meio), (b, meio)])
        for lado in (-1.0, 1.0):
            td._tracejado(f.objetos, pd.N_AUXILIAR, (xp0, meio + lado * lig.bainha / 2 * k), (xp1, meio + lado * lig.bainha / 2 * k), TRACO_MM * mm, VAZIO_MM * mm)  # noqa: SLF001
        lado = 1.0 if depois else -1.0
        fora = x1 if depois else x
        self._cota((fora, yc - capa * k), (fora, yc), (lado, 0.0), 2.5 * t, capa)
        yt = yc - (capa + abaixo) * k - 6.0 * mm
        for i, texto in enumerate((f"{lig.n} N{numero} ø {texto_bitola(lig.phi)} C={math.ceil(lig.comprimento * 100 - 1e-6)}",
                                   f"{lig.n} bainhas ø{lig.bainha * 1000:.0f} grauteadas")):
            td._txt(f.objetos, sd.N_COTA, texto, (xp0 + xp1) / 2, yt - i * NOTA_MM * mm, TEXTO_MM, "c", mm=mm)  # noqa: SLF001
        return max(x1, direita) + 6.0 * t

    def _secao(self, lig) -> tuple[float, float]:
        """(ao longo das barras, de través), m, da seção do pilar neste piso."""
        pilar = next(q for q in self.edificio.pilares if q.id == lig.pilar_id)
        cota = self.edificio.instancias_de(self.pav.id)[0].cota
        p = next(p for p in solidos_do_pilar(self.edificio, pilar) if p.z0 - 1e-3 <= cota - self.arm.capa / 2 < p.z1)
        c, s = math.cos(pilar.angulo), math.sin(pilar.angulo)
        us, vs = zip(*((x * c + y * s, -x * s + y * c) for x, y in p.contorno))
        u, v = max(us) - min(us), max(vs) - min(vs)
        return (u, v) if lig.eixo == "u" else (v, u)

    def _laje_antes(self, lig) -> bool:
        """Se a única face com laje é a do começo da barra."""
        pilar = next(q for q in self.edificio.pilares if q.id == lig.pilar_id)
        return math.dist(lig.a, (pilar.x, pilar.y)) > math.dist(lig.b, (pilar.x, pilar.y))

    def _ruptura(self, a, b) -> None:
        """Linha de interrupção, com o zigue-zague no meio."""
        n = math.dist(a, b)
        u = ((b[0] - a[0]) / n, (b[1] - a[1]) / n)
        z = min(1.2 * self.mm, n / 6)

        def q(s, t):
            return a[0] + u[0] * s - u[1] * t, a[1] + u[1] * s + u[0] * t
        self.f.prim(sd.N_COTA, "Polilinha", [a, q(n / 2 - z, 0.0), q(n / 2 - z / 2, z), q(n / 2 + z / 2, -z), q(n / 2 + z, 0.0), b])


def _lado(u, para) -> float:
    """O lado da chamada (+1: o da normal de leitura) que fica na direção `para`."""
    ang = math.atan2(u[1], u[0])
    if ang > math.pi / 2 + 1e-6 or ang <= -math.pi / 2 + 1e-6:
        u = (-u[0], -u[1])
    return 1.0 if -u[1] * para[0] + u[0] * para[1] >= 0.0 else -1.0


def _caixa_da_laje(pavimento) -> tuple:
    pontos = [p for x in pavimento.lajes for p in x.contorno]
    return min(p[0] for p in pontos), min(p[1] for p in pontos), max(p[0] for p in pontos), max(p[1] for p in pontos)


def _riscos(poligono, passo: float) -> list[list]:
    """Riscos a 45° dentro do polígono."""
    from shapely.geometry import LineString
    x0, y0, x1, y1 = poligono.bounds
    alto, saida = y1 - y0, []
    for i in range(1, int((x1 - x0 + alto) / passo) + 1):
        corte = poligono.intersection(LineString([(x0 - alto + i * passo, y0), (x0 + i * passo, y1)]))
        saida += [[g.coords[0], g.coords[-1]] for g in getattr(corte, "geoms", [corte]) if g.geom_type == "LineString" and g.length > 1e-6]
    return saida
