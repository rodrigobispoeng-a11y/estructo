"""PRE.23j (D-4102 a D-4104): planta com a armadura que o vento pede na capa das lajes de painéis, uma por pavimento. Sem Qt.

Na laje sem capa (PRE.23n, D-4210), o aço vai na cinta sobre as vigas, e as pontas dos painéis levam uma barra em cada junta.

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
from estructo.lajes import diafragma_armadura as da
from estructo.lajes.diafragma_cinta import altura_no_painel
from estructo.lajes.nervurada import TELAS_Q
from estructo.modelo import alveolares as al
from estructo.modelo import topo_na_capa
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
DO_DETALHE_MENOR = 25                # quando os do pilar com bainhas nas duas direções não deixam a planta na escala
TEXTO_MM, NOTA_MM, ENTRE_MM = 2.0, 3.6, 14.0
LARGURA_DOS_DETALHES_MM = 420.0       # de cada fila deles, quando quebram
DETALHE_MM = 4.0                     # título de detalhe de armadura
NOMES_NO_TITULO = 3
DEGRAU_MM = 1.6                      # entre as barras emendadas, no desenho
PONTO_MM = 0.5
CHAMADA_MM = 28.0                    # do texto de uma barra
RISCO_MM = 7.0                       # entre os riscos da tela
TRACO_MM, VAZIO_MM = 2.0, 1.0
COTA_JUNTA = 0.10                    # m: abaixo disso, as distâncias iguais entre as barras saem numa cota só
VIGA_NO_DETALHE, PAINEL_NO_DETALHE = 0.16, 0.30                      # m, até a linha de interrupção
COLUNAS = (("Pilares", "", 24.0), ("N", "tf", 13.0), ("V", "tf", 13.0), ("As", "cm²", 13.0), ("Barras", "", 22.0), ("Bainha", "mm", 15.0),
           ("Na capa", "cm", 15.0), ("Compr.", "cm", 15.0))
DAS_VIGAS = (("Vigas", "", 24.0), *COLUNAS[1:6], ("No pedaço", "cm", 18.0), ("Pilares", "", 18.0))


def documentos(projeto, edificio, diafragmas, ocupadas=None, pavimentos=None) -> tuple[list[dd.DocumentoDesenho], list[str]]:
    """Um por pavimento com laje de painéis verificada, e os avisos."""
    saida, avisos = [], []
    por_id = {p.id: p for p in edificio.pavimentos}
    for arm in da.do_edificio(projeto, edificio, diafragmas, ocupadas, pavimentos):
        pav = por_id[arm.pavimento_id]
        avisos += [f"{pav.nome}: {a}" for a in arm.avisos]
        if not arm.bordas and not arm.tela and not arm.pontas and all(x.motivo for x in (*arm.ligacoes, *arm.vigas)):
            continue

        def valor(chave, pav=pav):
            return cr.valor_efetivo(chave, projeto.criterios, edificio.norma, edificio=edificio.id, pavimento=pav.id).valor
        escala, titulos = int(str(valor("lajes_escala_planta")).split(":")[1]), bool(valor("lajes_titulos_forma"))
        # numa fila só, os detalhes podem passar da folha: vão para mais de uma antes de a planta diminuir
        arranjos = [*dict.fromkeys(((arm.cinta, DO_DETALHE), (True, DO_DETALHE))), *([(True, DO_DETALHE_MENOR)] if any(x.desce for x in arm.ligacoes) else [])]
        for n, (em_filas, do_detalhe) in ((n, x) for n in sorted({escala, *(x for x in ld.ESCALAS_PLANTA_LAJES if x > escala)}) for x in arranjos):
            doc = documento(edificio, pav, arm, n, titulos, em_filas, do_detalhe)
            if ld._cabe_na_folha(doc):  # noqa: SLF001
                break
        saida.append(doc)
    return saida, avisos


def documento(edificio, pavimento, arm: da.ArmaduraDoPiso, escala: int, titulos: bool = True, em_filas: bool | None = None, do_detalhe: int = DO_DETALHE) -> dd.DocumentoDesenho:
    """`em_filas`: os detalhes quebram em mais de uma fila; em branco, só com a cinta. `do_detalhe`: a escala deles."""
    d = _Desenho(edificio, pavimento, arm, escala, do_detalhe)
    d.planta(titulos)
    x0, y0, _x1, y1 = d.f.caixa()
    y = d.quadro_e_notas(x0, y0 - 8.0 * d.mm)
    d.detalhes(d.direita + ENTRE_MM * d.mm, y0 - 8.0 * d.mm, arm.cinta if em_filas is None else em_filas)
    nome = f"{pavimento.nome} - Armadura do diafragma"
    base = y1 + ld.ESPACO_TITULO_MM * d.mm
    objetos = d.f.objetos
    objetos.append(ld._texto(ld.N_ESCALA, f"(ESCALA 1:{escala}, DETALHES 1:{do_detalhe})", (x0, base), ld.ESCALA_MM))
    objetos.append(ld._texto(ld.N_TITULO, ld.titulo_da_planta(pavimento, nome), (x0, base + 2.2 * ld.ESCALA_MM * d.mm), ld.TITULO_MM))
    doc = dd.DocumentoDesenho(tipo="armadura_laje", nome=nome, escala=escala, niveis=[dd.NivelDesenho(n, t) for n, t in NIVEIS], objetos=list(objetos))
    doc.pavimento_id = pavimento.id
    doc.aplicacao = {"tipo": APLICACAO, "formato": FORMATO_LAJE, "escala": escala, "lajes": [x.id for x in pavimento.lajes if al.e_de_paineis(x)],
                     "tela": arm.tela, "bordas": [{"necessaria": round(b.necessaria, 3), "adotada": round(b.adotada, 3)} for b in arm.bordas],
                     "ligacoes": [{"pilar": x.nome, "n": round(x.n_kn, 2), "v": round(x.v_kn, 2), "necessaria": round(x.necessaria, 3), "barras": x.n,
                                   "bitola": x.phi} for x in arm.ligacoes if not x.motivo],
                     **({"vigas": [{"viga": x.nome, "n": round(x.n_kn, 2), "v": round(x.v_kn, 2), "necessaria": round(x.necessaria, 3), "barras": x.n, "bitola": x.phi}
                                   for x in vigas]} if (vigas := [x for x in arm.vigas if not x.motivo]) else {}),
                     "objetos": [o.id for o in doc.objetos]}
    return doc


class _Desenho:
    def __init__(self, edificio, pavimento, arm, escala: int, do_detalhe: int = DO_DETALHE):
        self.edificio, self.pav, self.arm = edificio, pavimento, arm
        self.f = sd._Folha(escala)  # noqa: SLF001
        self.mm, self.k = self.f.mm, escala / do_detalhe
        self.marcas: dict = {}
        self.direita = self.fim_do_titulo = 0.0

    def marca(self, phi: float, comprimento: float) -> int:
        return self.marcas.setdefault((phi, math.ceil(comprimento * 100 - 1e-6)), len(self.marcas) + 1)

    # --- planta ----------------------------------------------------------------------------------------------------------
    def planta(self, titulos: bool) -> None:
        f, mm, rotulos = self.f, self.mm, []
        ld._forma(f.objetos, self.edificio, self.pav.id, mm, titulos, rotulos)  # noqa: SLF001
        ferros = [*self._das_bordas(), *self._das_ligacoes(), *self._das_vigas(), *self._das_pontas()]
        self._tela(ferros)
        self._nomes(ferros)
        ld._deslocar_titulos_das_vigas(f.objetos, rotulos, ferros, f.escala, mm)  # noqa: SLF001
        self._nomes_dos_pilares(ferros)
        self._limpar(ferros)
        self._esperas()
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
                if self.arm.cinta:
                    self._chamada_por_fora(saida[-1], b.dentro, b.recuo + fora)
        return saida

    def _das_ligacoes(self) -> list[Ferro]:
        saida = []
        x0, y0, x1, y1 = _caixa_da_laje(self.pav)
        for x in self.arm.ligacoes:
            if x.motivo or x.esperas:
                continue
            meio = ((x.a[0] + x.b[0]) / 2, (x.a[1] + x.b[1]) / 2)
            u = ((x.b[0] - x.a[0]) / x.comprimento, (x.b[1] - x.a[1]) / x.comprimento)
            para_fora = (meio[0] - (x0 + x1) / 2, meio[1] - (y0 + y1) / 2)
            saida.append(self._ferro(x.a, x.b, x.phi, x.n, _lado(u, para_fora)))
            if x.desce:                                           # PRE.23v: duas no mesmo pilar: cada texto na ponta de cima ou da direita, fora da viga
                p, w = max((x.a, x.b), key=lambda q: (round(q[0], 2), round(q[1], 2))), (abs(u[0]), abs(u[1]))
                deitada = w[0] > w[1]
                n, fora = (w[1], -w[0]), (0.50 if deitada else 0.25) + TEXTO_MM * self.mm              # a deitada, abaixo das barras das juntas
                saida[-1].chamada_externa = [p[k] + n[k] * fora for k in (0, 1)]
                saida[-1].angulo_chamada_externa, saida[-1].alinhamento_chamada_externa = math.atan2(w[1], w[0]), 0.0
            elif self.arm.cinta:                                  # fora da viga, a partir da ponta de cima ou da direita: antes dela fica o texto da cinta
                f, u = saida[-1], (u if u[0] > 1e-6 or (abs(u[0]) <= 1e-6 and u[1] > 0.0) else (-u[0], -u[1]))
                p, lado = max((x.a, x.b), key=lambda q: q[0] * u[0] + q[1] * u[1]), f.lado_chamada_laje
                n = (-u[1] * lado, u[0] * lado)
                fora = self._secao(x)[1] / 2 + (2.4 + TEXTO_MM) * self.mm             # do lado de cima, depois da linha do nome da viga
                f.chamada_externa = [p[k] + n[k] * fora for k in (0, 1)]
                f.angulo_chamada_externa, f.alinhamento_chamada_externa = math.atan2(u[1], u[0]), 0.0
                no_titulo = abs(u[0]) <= 1e-6 and p[1] + CHAMADA_MM * self.mm > y1    # no alto do piso o texto desce, ao lado do da cinta
                if no_titulo:
                    f.alinhamento_chamada_externa = 1.0
                    if lado < 0:                                      # e, do lado de baixo, na linha seguinte à dele
                        fora += TEXTO_MM * self.mm
                        f.chamada_externa = [p[k] + n[k] * fora for k in (0, 1)]
                sentido = -1.0 if no_titulo else 1.0
                base = fora if lado > 0 else fora - TEXTO_MM * self.mm
                f.meio_chamada = [p[k] + n[k] * base + sentido * u[k] * CHAMADA_MM / 2 * self.mm for k in (0, 1)]
        return saida

    def _das_vigas(self) -> list[Ferro]:
        """PRE.23t: as barras que ligam os pedaços da laje pela viga, com o texto para dentro do piso."""
        saida = []
        x0, y0, x1, y1 = _caixa_da_laje(self.pav)
        for x in self.arm.vigas:
            if x.motivo:
                continue
            u = _direcao(x.a, x.b)
            para_dentro = ((x0 + x1) / 2 - (x.a[0] + x.b[0]) / 2, (y0 + y1) / 2 - (x.a[1] + x.b[1]) / 2)
            lado = _lado(u, para_dentro)
            n = (-u[1], u[0])
            sinal = 1.0 if n[0] * para_dentro[0] + n[1] * para_dentro[1] >= 0.0 else -1.0
            for k, (s, c) in enumerate(x.pecas):
                fora = sinal * (1 + k % 2) * DEGRAU_MM * self.mm   # ao lado das barras da ligação com o pilar e das emendadas
                p = (x.a[0] + u[0] * s + n[0] * fora, x.a[1] + u[1] * s + n[1] * fora)
                saida.append(self._ferro(p, (p[0] + u[0] * c, p[1] + u[1] * c), x.phi, x.n, lado))
        return saida

    def _das_pontas(self) -> list[Ferro]:
        """PRE.23n: as barras das juntas numa ponta da laje: todas desenhadas, e a do meio leva a chamada, no vão."""
        saida = []
        for deles in self._pontas_iguais(lambda b: (b.peca != "", b.laje_id, *(round(q, 3) for q in _direcao(b.a, b.b)))):
            if deles[0].peca:                                     # PRE.23u: já vêm no painel, na prancha dele: só as linhas
                for b in deles:
                    for p, q in zip(b.pontos, b.pontos[1:]):
                        self.f.prim(ld.N_FERRO, "Linha", [p, q])
                continue
            meio = sorted(deles, key=lambda b: b.a)[len(deles) // 2]
            for b in deles:
                if b is not meio:
                    for p, q in zip(b.pontos, b.pontos[1:]):
                        self.f.prim(ld.N_FERRO, "Linha", [p, q])
            u, mm = _direcao(meio.a, meio.b), self.mm
            ferro = Ferro(pontos=[tuple(q) for q in meio.pontos], bitola=meio.phi, marca=self.marca(meio.phi, meio.comprimento), quantidade=len(deles),
                          tipo="generico" if meio.gancho else "reto", chamada_uma_linha=True, lado_chamada_laje=1.0, comprimento_cm=round(meio.comprimento * 100),
                          meio_chamada=[meio.a[k] - u[k] * (CHAMADA_MM / 2 + 2.0) * mm for k in (0, 1)], medidas_na_planta=False)
            if meio.gancho:                                       # a chamada em linha com a barra, do lado de dentro dela
                ang = math.atan2(u[1], u[0])
                para_tras = ang > math.pi / 2 + 1e-6 or ang <= -math.pi / 2 + 1e-6
                legivel = ang + math.pi if para_tras else ang
                n = (-math.sin(legivel), math.cos(legivel))
                ferro.chamada_externa = [meio.a[k] - u[k] * 2.0 * mm - n[k] * TEXTO_MM / 2 * mm for k in (0, 1)]
                ferro.angulo_chamada_externa, ferro.alinhamento_chamada_externa = legivel, 0.0 if para_tras else 1.0
            saida.append(ferro)
        return saida

    def _chamada_por_fora(self, ferro, dentro, recuo: float) -> None:
        """PRE.23n: a chamada da barra da cinta fora do piso, no fim dela, longe das barras das juntas e do nome da viga."""
        a, b = ferro.pontos
        u = _direcao(a, b)
        if u[0] < -1e-6 or (abs(u[0]) <= 1e-6 and u[1] < 0.0):
            b, u = a, (-u[0], -u[1])
        n = (-u[1], u[0])                                         # para cima, na leitura
        acima = -(n[0] * dentro[0] + n[1] * dentro[1]) > 0.0
        fora = recuo + (1.2 if acima else 1.2 + TEXTO_MM) * self.mm
        ferro.chamada_externa = [b[k] - dentro[k] * fora for k in (0, 1)]
        ferro.angulo_chamada_externa, ferro.alinhamento_chamada_externa = math.atan2(u[1], u[0]), 1.0
        meio = [b[k] - u[k] * CHAMADA_MM / 2 * self.mm - dentro[k] * recuo for k in (0, 1)]
        ferro.meio_chamada, ferro.lado_chamada_laje = meio, 1.0 if acima else -1.0

    def _pontas_iguais(self, extra=lambda _b: ()) -> list[list]:
        saida: dict = {}
        for b in self.arm.pontas:
            saida.setdefault((b.phi, b.na_junta, b.na_cinta, bool(b.gancho), b.n, *extra(b)), []).append(b)
        return list(saida.values())

    def _esperas(self) -> None:
        """PRE.23o: as abas das barras que saem do topo dos pilares. São aço deles: na planta vão só as linhas, fora da tabela desta prancha."""
        for x in self.arm.ligacoes:
            pilar = next(q for q in self.edificio.pilares if q.id == x.pilar_id)
            for a, b in self._abas(pilar, x):
                self.f.prim(ld.N_FERRO, "Linha", [a, b])
                self._cheio(ld.N_FERRO, [(a[0] + PONTO_MM * self.mm * math.cos(t), a[1] + PONTO_MM * self.mm * math.sin(t)) for t in (math.radians(30 * i) for i in range(12))])

    def _abas(self, pilar, x) -> list[tuple]:
        """[(pé, ponta)] em planta."""
        if not x.esperas:
            return []
        c, s = math.cos(pilar.angulo), math.sin(pilar.angulo)
        locais = [((px - pilar.x) * c + (py - pilar.y) * s, -(px - pilar.x) * s + (py - pilar.y) * c) for p in topo_na_capa.solidos(self.edificio, pilar) for px, py in p.contorno]
        u0, v0 = (min(q[k] for q in locais) for k in (0, 1))

        def mundo(u, v):
            return pilar.x + (u + u0) * c - (v + v0) * s, pilar.y + (u + u0) * s + (v + v0) * c
        return [(mundo(e.u, e.v), mundo(e.u + e.sentido * e.aba, e.v) if e.eixo == "u" else mundo(e.u, e.v + e.sentido * e.aba)) for e in x.esperas]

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
            capa = float(laje.nervura.capa)
            detalhe = "" if not self.arm.mista else f"capa {sd.texto_cm(capa).replace('.', ',')} cm" if capa > 0.0 else "sem capa"
            td._nome_horizontal(self.f.objetos, laje.nome, detalhe, c, self.mm)  # noqa: SLF001

    def _nomes_dos_pilares(self, ferros) -> None:
        """O nome do pilar que uma barra ou uma linha da fôrma corta passa para outro canto da seção."""
        from shapely.geometry import LineString, Polygon, box
        barras = [g for x in ferros for g in (LineString(x.pontos).buffer(0.5 * self.mm), self._faixa_do_texto(x))]
        por_id = {q.id: q for q in self.edificio.pilares}
        barras += [LineString(x).buffer(0.5 * self.mm) for lig in self.arm.ligacoes for x in self._abas(por_id[lig.pilar_id], lig)]
        linhas = [LineString([*p.pontos, *p.pontos[:p.fechada]]) for p in (o.primitiva for o in self.f.objetos) if p is not None and p.tipo in ("Linha", "Polilinha") and len(p.pontos) > 1]
        cota = self.edificio.instancias_de(self.pav.id)[0].cota
        for pilar in self.edificio.pilares:
            for o in self.f.objetos:
                if o.anotacao is None or o.anotacao.tipo != "Texto" or o.anotacao.texto != pilar.nome:
                    continue
                aqui = self._prisma(pilar, cota)
                x0, y0, x1, y1 = td._caixa(o.anotacao, self.mm)  # noqa: SLF001
                if aqui is None or not any(b.intersects(box(x0, y0, x1, y1)) for b in (*barras, *linhas)):
                    continue
                textos = [box(*td._caixa(q.anotacao, self.mm)) for q in self.f.objetos  # noqa: SLF001
                          if q is not o and q.anotacao is not None and q.anotacao.tipo == "Texto"]
                w, h, folga, longe = x1 - x0, y1 - y0, 0.8 * self.mm, 2.5 * self.mm
                a0, b0, a1, b1 = Polygon(aqui.contorno).bounds
                lugares = [(a1 + folga, b1 - h), (a1 + folga, b0), (a0 - folga - w, b1 - h), (a0 - folga - w, b0), (a0, b1 + folga), (a0, b0 - folga - h),
                           (a0, b1 + longe), (a0, b0 - longe - h), (a0 - longe - w, b1 - h), (a1 + longe, b1 - h),
                           *((x, y) for d in (folga, longe, 2.0 * longe) for x in (a0 - d - w, a1 + d) for y in (b0 - d - h, b1 + d))]
                livres = [q for q in lugares if not any(b.intersects(box(*q, q[0] + w, q[1] + h)) for b in (*barras, *textos))]
                sem_linha = [q for q in livres if not any(x.intersects(box(*q, q[0] + w, q[1] + h)) for x in linhas)]
                if livres:
                    (x, y), (px, py) = (sem_linha or livres)[0], o.anotacao.pontos[0]
                    o.anotacao.pontos[0] = (px + x - x0, py + y - y0)

    def _prisma(self, pilar, cota: float):
        """O lance que passa pela capa do piso ou acaba no fundo dela; None se não chega."""
        z = cota - self.arm.capa / 2
        return next((p for p in topo_na_capa.solidos(self.edificio, pilar) if p.z0 - 1e-3 <= z < p.z1 + self.arm.capa / 2 + da.JUNTO_DA_JUNTA), None)

    def _faixa_do_texto(self, ferro):
        """O retângulo do texto da barra: no meio dela, do lado da chamada."""
        from shapely.geometry import LineString
        (ax, ay), (bx, by) = ferro.pontos[:2]
        n = math.dist(*ferro.pontos[:2])
        ux, uy = (bx - ax) / n, (by - ay) / n
        if ux < -1e-6 or (abs(ux) <= 1e-6 and uy < 0.0):
            ux, uy = -ux, -uy
        c, d = ferro.meio_chamada or ((ax + bx) / 2, (ay + by) / 2), CHAMADA_MM / 2 * self.mm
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
                saida.setdefault((x.phi, x.n, x.passa, round(x.comprimento, 3), x.posicoes, x.bainha, x.esperas, x.desce, self._termina(x), self._alturas(x)), []).append(x)
        # os nomes em ordem: P2, P3, P10
        return [sorted(x, key=lambda q: _em_ordem(q.nome)) for x in saida.values()]

    def _alturas(self, lig) -> tuple[float, float]:
        """m, da cinta de cada lado do pilar, na direção das barras; na capa, a dela."""
        return tuple(self._painel_em(p)[0] if lig.a else self.arm.capa for p in (lig.a, lig.b))

    def _termina(self, lig) -> float | None:
        """PRE.23n: m, do nível do piso ao topo do pilar que acaba na cinta (PRE.23w: abaixo dele no fundo da capa); None se o pilar segue."""
        pilar = next(q for q in self.edificio.pilares if q.id == lig.pilar_id)
        topo = max(p.z1 for p in topo_na_capa.solidos(self.edificio, pilar))
        return next((round(max(i.cota - topo, 0.0), 3) for i in self.edificio.instancias_de(self.pav.id) if self.arm.cinta and abs(topo - i.cota) < self.arm.capa / 2), None)

    def quadro_e_notas(self, x0: float, topo: float) -> float:
        def n(v, casas=2):
            return da.dg._n(v, casas)  # noqa: SLF001
        linhas = []
        for tipo in self.tipos():
            pior = max(tipo, key=lambda x: x.necessaria)
            nomes = pd.lista_de_nomes([x.nome for x in tipo])
            linhas.append((", ".join(nomes), n(pior.n_kn / KN_POR_TF), n(pior.v_kn / KN_POR_TF), n(pior.necessaria), f"{pior.n} ø {texto_bitola(pior.phi)}",
                           n(pior.bainha * 1000, 0) if pior.bainha else "-", n(pior.ancoragem * 100, 0), str(math.ceil(pior.comprimento * 100 - 1e-6))))
        y = topo
        colunas = [("Na cinta", *c[1:]) if c[0] == "Na capa" and self.arm.cinta else c for c in COLUNAS]
        self.direita = x0
        if linhas:
            y = td.quadro_simples(self.f.objetos, "Ligação do piso com os pilares", colunas, linhas, x0, topo, self.mm) - 6.0 * self.mm
        y = self._quadro_das_vigas(x0, y)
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

    def _vigas_iguais(self) -> list[list]:
        saida: dict = {}
        for x in self.arm.vigas:
            if not x.motivo:
                saida.setdefault((x.phi, x.n, x.posicoes, x.largura, tuple(c for _s, c in x.pecas), x.nos_pedacos, x.bainha), []).append(x)
        return [sorted(x, key=lambda q: _em_ordem(q.nome)) for x in saida.values()]

    def _quadro_das_vigas(self, x0: float, topo: float) -> float:
        """PRE.23t: a ligação das vigas entre os pedaços; devolve o fundo, com a folga."""
        n, linhas = da.dg._n, []  # noqa: SLF001
        for deles in self._vigas_iguais():
            pior = max(deles, key=lambda x: x.necessaria)
            entra = " e ".join(dict.fromkeys(n(v * 100, 0) for v in pior.nos_pedacos if v)) or "-"
            pilares = pd.lista_de_nomes(sorted({q for x in deles for q in x.pilares}, key=_em_ordem))
            linhas.append((", ".join(pd.lista_de_nomes([x.nome for x in deles])), n(pior.n_kn / KN_POR_TF), n(pior.v_kn / KN_POR_TF), n(pior.necessaria),
                           f"{pior.n} ø {texto_bitola(pior.phi)}", n(pior.bainha * 1000, 0) if pior.bainha else "-", entra, ", ".join(pilares) or "-"))
        if not linhas:
            return topo
        return td.quadro_simples(self.f.objetos, "Ligação das vigas com a laje, no vazio", DAS_VIGAS, linhas, x0, topo, self.mm) - 6.0 * self.mm

    def _na_altura(self) -> str:
        if self.arm.mista:                                        # PRE.23w: a cinta tem alturas diferentes, e as barras ficam todas no mesmo nível
            return f"a {sd.texto_cm(self.arm.capa / 2).replace('.', ',')} cm do topo do piso"
        return f"no meio da {'cinta' if self.arm.cinta else 'capa'}"

    def notas(self) -> list[str]:
        a, n = self.arm, da.dg._n  # noqa: SLF001
        notas = [f"Armadura do vento na capa, a mais da que a laje já tem. Colocar antes de concretar a capa de {n(a.capa * 100, 1)} cm, com fck {n(a.fck, 0)} MPa. Aço CA-50."]
        if a.cinta:
            notas = self._notas_da_cinta()
        elif a.bordas:
            lt = sorted({(b.phi, b.traspasse) for b in a.bordas if len(b.pecas) > 1})
            notas.append("Barras de borda retas e corridas, por dentro dos pilares" + (", com traspasse de "
                         + " e ".join(f"{t * 100:.0f} cm no ø {texto_bitola(p)}" for p, t in lt) if lt else "") + ".")
        if a.tela:
            _phi, _s, kg = TELAS_Q[a.tela]
            area = sum(p.area for p in a.onde)
            notas.append(f"Região riscada: tela {a.tela} a mais, sobre a que a capa já tem, em {n(area, 1)} m² ({n(area * kg, 0)} kg, sem os traspasses).")
        if any(x.esperas for x in a.ligacoes):
            notas.append("Pilar que termina neste piso: a peça para no fundo da capa, que passa por cima dela. As barras saem do topo do pilar e estão na prancha dele, "
                         "fora da tabela desta. Dobrar na capa, a 90°, depois de montar as lajes; limpar e molhar o topo antes de concretar.")
        if any(not x.motivo and not x.esperas for x in a.ligacoes):
            notas.append(f"Ligação com o pilar: barras retas por bainhas corrugadas na fôrma dele, {self._na_altura()}{', menos no pilar do canto reentrante' if any(x.desce for x in a.ligacoes) else ''}; grautear com fck de pelo menos {n(da.FCK_GRAUTE, 0)} MPa.")
        if any(x.desce for x in a.ligacoes):
            notas.append("Pilar no canto reentrante: as bainhas passam nas duas direções, as de uma embaixo das da outra, nas alturas dos cortes.")
        if any(not x.motivo for x in a.ligacoes):
            notas.append("N: força do piso ao longo das barras; V: de través, por atrito na face do pilar. Valores de cálculo do pior pilar do grupo.")
        if self._vigas_iguais():
            notas.append(f"Viga que passa pelo vazio da laje: barras retas {self._na_altura()}, sobre ela, de um pedaço ao outro ou ao pilar em que ela acaba, por bainhas nos pilares que sobem acima do piso. "
                         "Preencher a folga entre a viga e o pilar na mesma concretagem.")
            lt = sorted({(x.phi, x.traspasse) for x in a.vigas if len(x.pecas) > 1})
            if lt:
                notas.append("Emenda dessas barras: traspasse de " + " e ".join(f"{t * 100:.0f} cm no ø {texto_bitola(p)}" for p, t in lt) + ", fora dos pilares.")
        vezes = len(self.edificio.instancias_de(self.pav.id))
        if vezes > 1:
            notas.append(f"A planta se repete em {vezes} pavimentos; as quantidades são de um.")
        return [*notas, *(f"ATENÇÃO: {x}." for x in a.avisos)]

    def _notas_da_cinta(self) -> list[str]:
        a, n = self.arm, da.dg._n  # noqa: SLF001
        altura = self._na_altura() if a.mista else "no meio da altura"
        notas = [f"Laje sem capa: o aço do vento vai na cinta concretada sobre as vigas, entre os painéis, com {n(a.capa * 100, 1).removesuffix(',0')} cm de altura e fck {n(a.fck, 0)} MPa. Aço CA-50."
                 if not a.mista else
                 f"Piso com capa em parte das lajes: o aço do vento vai todo na cinta concretada sobre as vigas, entre os painéis, também nas lajes com capa, com fck {n(a.fck, 0)} MPa. Aço CA-50.",
                 f"Grautear as juntas e concretar a cinta{' e a capa' if a.mista else ''} juntas, com o graute das juntas de resistência igual ou maior que a da cinta."
                 + (" A tela da capa passa sobre a cinta, até a borda do piso ou o painel da laje sem capa." if a.mista else "")]
        if a.bordas:
            notas.append(f"Barras da cinta retas, de pilar a pilar, {altura}, dentro dos estribos que saem da viga. Nos pilares do meio de cada lado, as da ligação emendam "
                         "nelas; o traspasse já conta a distância entre umas e outras.")
        if any(b.por_dentro for b in a.bordas):
            notas.append("No canto reentrante as barras seguem na cinta da viga de dentro, em linha com as da borda. Onde duas filas se cruzam fora do pilar, uma passa por cima da outra.")
        if any(b.peca for b in a.pontas):
            notas.append("Ponta dos painéis DUPLO T: esperas que já vêm na mesa, na prancha de cada painel e fora da tabela desta. Ficam na cinta, por cima das barras dela.")
        if any(not b.peca for b in a.pontas):
            notas.append(f"Ponta dos painéis{' sem capa' if a.mista else ''}: uma barra em cada junta, {altura}" + ("; o gancho fica deitado na cinta, por cima das barras dela." if any(b.gancho for b in a.pontas) else ".")
                         + (" As retas, no apoio do meio, passam por cima das barras da cinta." if any(b.por_dentro for b in a.bordas) and any(not b.peca and not b.gancho for b in a.pontas) else ""))
        return notas

    # --- detalhes ------------------------------------------------------------------------------------------------------------
    def detalhes(self, x: float, topo: float, em_filas: bool) -> None:
        desenhos = [(self._corte_da_cinta if self.arm.cinta else self._corte_da_borda, b) for b in self._bordas_iguais()]
        desenhos += [(self._ponta_do_painel, b) for b in self._pontas_iguais()]
        desenhos += [(self._ligacao_do_topo if tipo[0].esperas else self._ligacao, tipo) for tipo in self.tipos()]
        desenhos += [(self._corte_da_viga, x) for x in self._vigas_iguais()]
        inicio, mm, da_fila = x, self.mm, len(self.f.objetos)
        for k, (desenhar, deles) in enumerate(desenhos):
            antes = len(self.f.objetos)
            fim = max(desenhar(deles, x, topo), self.fim_do_titulo)
            if em_filas and k and fim - inicio > LARGURA_DOS_DETALHES_MM * mm and x > inicio:
                del self.f.objetos[antes:]                        # não cabe nesta fila: vai para a de baixo
                x, topo, da_fila = inicio, self.f.caixa(self.f.objetos[da_fila:])[1] - ENTRE_MM * mm, antes       # embaixo da fila de cima, ao lado das notas
                fim = max(desenhar(deles, x, topo), self.fim_do_titulo)
            x = fim + ENTRE_MM * mm

    def _bordas_iguais(self) -> list[list]:
        saida: dict = {}
        for b in self.arm.bordas:
            lados = tuple(self._painel_da_borda(b, s) for s in (-1.0, 1.0)) if b.por_dentro else self._painel_da_borda(b)[0]
            saida.setdefault((b.phi, b.n, b.recuo, b.largura, b.por_dentro, b.antes, lados), []).append(b)
        return [sorted(x, key=lambda b: -self._painel_da_borda(b)[1]) for x in saida.values()]        # no piso misto, o corte é o da laje com capa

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

    def _viga_e_cinta(self, x0: float, x1: float, viga: tuple, y: float, lados: tuple = ()) -> float:
        """A cinta cortada, de `x0` a `x1`, sobre a viga, de face a face em `viga`; do lado em que a face é a da cinta, não há painel. `lados`: m, a altura dela no painel
        de cada lado. Devolve o y do fundo."""
        f, k, mm = self.f, self.k, self.mm
        esq, dir_ = lados or (self.arm.capa, self.arm.capa)
        alto = max(esq, dir_) * k
        if x1 - x0 > 1e-6:                                         # painéis até o eixo: um encosta no outro
            self._cheio(N_CAPA, [(x0, y - alto), (x1, y - alto), (x1, y), (x0, y)])
            f.prim(sd.N_SECAO, "Linha", [(x0, y), (x1, y)])
            f.prim(sd.N_SECAO, "Linha", [(x0, y - alto), (x1, y - alto)])
        fundo = y - alto - VIGA_NO_DETALHE * k
        f.prim(sd.N_SECAO, "Linha", [(viga[0], y if abs(viga[0] - x0) < 1e-6 else y - esq * k), (viga[0], fundo)])
        f.prim(sd.N_SECAO, "Linha", [(viga[1], y - dir_ * k), (viga[1], fundo)])
        for face, dela, h in ((x0, viga[0], esq * k), (x1, viga[1], dir_ * k)):
            if alto - h > 1e-6 and abs(face - dela) > 1e-6:       # PRE.23w: o painel mais raso assenta num degrau da viga
                f.prim(sd.N_SECAO, "Polilinha", [(dela, y - h), (face, y - h), (face, y - alto)])
        self._ruptura((viga[0] - 2.0 * mm, fundo), (viga[1] + 2.0 * mm, fundo))
        return fundo

    def _painel_no_corte(self, face: float, sentido: float, comprimento: float, y: float, lado: tuple = ()) -> None:
        """O painel que chega à cinta em `face`. `lado`: m, (do nível do piso ao fundo dele, a capa em cima dele)."""
        f, k, mm = self.f, self.k, self.mm
        alto, capa = lado or (self.arm.capa, 0.0)
        longe, baixo, cima = face + sentido * comprimento * k, y - alto * k, y - capa * k
        if capa > 0.0:
            p, q = sorted((face, longe))
            self._cheio(N_CAPA, [(p, cima), (q, cima), (q, y), (p, y)])
            f.prim(sd.N_SECAO, "Linha", [(face, y), (longe, y)])
        f.prim(sd.N_SECAO, "Polilinha", [(longe, cima), (face, cima), (face, baixo), (longe, baixo)])
        self._ruptura((longe, y + 2.0 * mm), (longe, baixo - 2.0 * mm))

    def _da_capa(self, *lados) -> list[str]:
        """O texto da capa sobre os painéis do corte."""
        capas = sorted({c for _h, c in lados if c > 0.0})
        return [f"capa de {' e '.join(sd.texto_cm(c).replace('.', ',') for c in capas)} cm{' sobre o painel' if len(lados) == 1 or all(c for _h, c in lados) else ' de um lado'}"] if capas else []

    def _painel_da_borda(self, b, sentido: float = 1.0) -> tuple[float, float]:
        """`_painel_em` ao lado da cinta, no meio da fila."""
        return self._painel_em(self._ao_lado(b, sentido))

    def _das_lajes(self, bordas) -> list[str]:
        """No piso misto, onde o corte vale."""
        if not self.arm.mista:
            return []
        nomes = {self._laje_em(self._ao_lado(b, s)).nome for b in bordas for s in ((-1.0, 1.0) if b.por_dentro else (1.0,))}
        return ["junto a " + ", ".join(pd.lista_de_nomes(sorted(nomes, key=_em_ordem)))]

    @staticmethod
    def _ao_lado(b, sentido: float) -> list[float]:
        meio = [(b.a[i] + b.b[i]) / 2.0 + b.dentro[i] * (b.antes + b.largura / 2.0 - b.recuo) for i in (0, 1)]
        return [meio[i] + b.dentro[i] * sentido * (b.largura / 2.0 + 0.30) for i in (0, 1)]

    def _laje_em(self, p):
        from shapely.geometry import Point, Polygon
        return min((x for x in self.pav.lajes if x.contorno and al.e_de_paineis(x)), key=lambda x: Polygon(x.contorno).distance(Point(p)))

    def _painel_em(self, p) -> tuple[float, float]:
        """m, (da cinta ao lado do painel em `p`, a capa dele)."""
        if not self.arm.mista:
            return self.arm.capa, 0.0
        dela = self._laje_em(p)
        return altura_no_painel(dela), float(dela.nervura.capa)

    def _largura_da_viga(self, p, u) -> float:
        """m, da viga em `p` que corre de través a `u`; 0 se não há."""
        from shapely.geometry import LineString, Point
        achadas = [float(v.b) for v in self.pav.vigas for a, b in zip(v.pontos, v.pontos[1:])
                   if abs(_direcao(a, b)[0] * u[0] + _direcao(a, b)[1] * u[1]) < 0.7 and LineString([a, b]).distance(Point(p)) <= float(v.b) / 2.0 + 0.05]
        return max(achadas, default=0.0)

    def _corte_da_cinta(self, bordas, x: float, topo: float) -> float:
        """PRE.23n: da borda do piso para dentro: a cinta sobre a viga, o painel e as barras."""
        f, k, mm, t, b, alto = self.f, self.k, self.mm, self.f.t, bordas[0], self.arm.capa
        numeros = sorted({self.marca(q.phi, c) for q in bordas for c in q.pecas})
        dela = self._painel_da_borda(b)
        y = self._titulo(("CINTA DE DENTRO: " if b.por_dentro else "CINTA: ") + ", ".join(f"N{i}" for i in numeros), x, topo)
        if b.por_dentro:
            return self._corte_da_cinta_de_dentro(bordas, x, y)
        x1 = x + b.largura * k
        meio = [(b.a[i] + b.b[i]) / 2.0 for i in (0, 1)]
        entra = max(self._largura_da_viga(meio, b.dentro) - b.largura, 0.0)
        entra = entra if entra > 0.005 else 0.0
        painel = max(PAINEL_NO_DETALHE, entra + 0.12)
        fundo = self._viga_e_cinta(x, x1, (x, x1 + entra * k), y, (dela[0], dela[0]))
        self._painel_no_corte(x1, 1.0, painel, y, dela)
        centros = [(x + (b.recuo + i * da.ENTRE_BARRAS) * k, y - alto / 2 * k) for i in range(b.n)]
        alto = dela[0]
        for c in centros:
            self._barra_cortada(c, b.phi)
        self._cota((x, y), (x1, y), (0.0, 1.0), 2.5 * t, b.largura)
        if entra:
            self._cota((x1, y), (x1 + entra * k, y), (0.0, 1.0), 2.5 * t, entra)
        self._cota((x, y - alto * k), (x, y), (-1.0, 0.0), 2.5 * t, alto)
        td._txt(f.objetos, sd.N_COTA, "Painel", x1 + painel / 2 * k, y - (alto * k + TEXTO_MM * mm) / 2, TEXTO_MM, "c", mm=mm)  # noqa: SLF001
        td._txt(f.objetos, sd.N_COTA, "Viga", centros[-1][0] + 1.5 * mm, fundo + (VIGA_NO_DETALHE * k - TEXTO_MM * mm) / 2, TEXTO_MM, mm=mm)  # noqa: SLF001
        for i, texto in enumerate((f"{b.n} ø {texto_bitola(b.phi)} a cada {da.ENTRE_BARRAS * 100:.0f} cm", f"a primeira a {b.recuo * 100:.0f} cm da borda", *(self._da_capa(dela) if all(self._painel_da_borda(q)[1] for q in bordas) else [f"{x.removesuffix(' sobre o painel')} onde a laje tem" for x in self._da_capa(dela)]), *self._das_lajes(bordas))):
            td._txt(f.objetos, sd.N_COTA, texto, x, fundo - 6.0 * mm - i * NOTA_MM * mm, TEXTO_MM, mm=mm)  # noqa: SLF001
        self.fim_do_titulo = max(self.fim_do_titulo, *(td._caixa(o.anotacao, mm)[2] for o in f.objetos[-3:] if o.anotacao is not None))  # noqa: SLF001
        f.prim(sd.N_COTA, "Linha", [(centros[-1][0], centros[-1][1] - 1.2 * mm), (centros[-1][0], fundo - 3.4 * mm)])
        return x1 + painel * k

    def _corte_da_cinta_de_dentro(self, bordas, x: float, y: float) -> float:
        """PRE.23v: depois do canto reentrante, a cinta entre dois painéis."""
        b = bordas[0]
        f, k, mm, t, alto = self.f, self.k, self.mm, self.f.t, self.arm.capa
        meio = [(b.a[i] + b.b[i]) / 2.0 + b.dentro[i] * (b.antes + b.largura / 2.0 - b.recuo) for i in (0, 1)]
        entra = max(self._largura_da_viga(meio, b.dentro) - b.largura, 0.0) / 2.0
        painel = max(PAINEL_NO_DETALHE, entra + 0.12)
        x0 = x + painel * k
        x1 = x0 + b.largura * k
        fora, dela = (self._painel_da_borda(b, s) for s in (-1.0, 1.0))
        fundo = self._viga_e_cinta(x0, x1, (x0 - entra * k, x1 + entra * k), y, (fora[0], dela[0]))
        self._painel_no_corte(x0, -1.0, painel, y, fora)
        self._painel_no_corte(x1, 1.0, painel, y, dela)
        centros = [(x0 + (b.recuo - b.antes + i * da.ENTRE_BARRAS) * k, y - alto / 2 * k) for i in range(b.n)]
        alto = max(fora[0], dela[0])
        for c in centros:
            self._barra_cortada(c, b.phi)
        self._cota((x0, y), (x1, y), (0.0, 1.0), 2.5 * t, b.largura)
        self._cota((x, y - alto * k), (x, y), (-1.0, 0.0), 2.5 * t, alto)
        for xx in ((x + x0) / 2.0, (x1 + painel / 2 * k)):
            td._txt(f.objetos, sd.N_COTA, "Painel", xx, y - (alto * k + TEXTO_MM * mm) / 2, TEXTO_MM, "c", mm=mm)  # noqa: SLF001
        for i, texto in enumerate((f"{b.n} ø {texto_bitola(b.phi)} a cada {da.ENTRE_BARRAS * 100:.0f} cm", f"a primeira a {sd.texto_cm(b.recuo - b.antes).replace('.', ',')} cm do painel", *self._da_capa(fora, dela), *self._das_lajes(bordas))):
            td._txt(f.objetos, sd.N_COTA, texto, x, fundo - 6.0 * mm - i * NOTA_MM * mm, TEXTO_MM, mm=mm)  # noqa: SLF001
        self.fim_do_titulo = max(self.fim_do_titulo, *(td._caixa(o.anotacao, mm)[2] for o in f.objetos[-2:]))  # noqa: SLF001
        return x1 + painel * k

    def _ponta_do_painel(self, deles, x: float, topo: float) -> float:
        """PRE.23n: o corte pela junta entre painéis, com a barra; na borda, com o gancho rebatido."""
        f, k, mm, t, b, alto = self.f, self.k, self.mm, self.f.t, deles[0], self.arm.capa
        if b.peca:
            return self._ponta_do_pi(deles, x, topo)
        numero, gancho = self.marca(b.phi, b.comprimento), bool(b.gancho)
        y = self._titulo(f"{'PONTA DOS PAINÉIS' if gancho else 'APOIO DO MEIO'}: N{numero}", x, topo)
        u = _direcao(b.a, b.b)
        ponta = [b.a[i] + u[i] * b.na_junta for i in (0, 1)]
        cinta = b.na_cinta + (da.COBRIMENTO if gancho else 0.0)
        na_borda = gancho and not self._tem_laje([ponta[i] + u[i] * (cinta + 0.15) for i in (0, 1)])
        sobra = max(self._largura_da_viga([ponta[i] + u[i] * b.na_cinta / 2.0 for i in (0, 1)], u) - cinta, 0.0)
        entra = sobra if na_borda else sobra / 2.0
        fora = max(b.na_junta + 0.10, entra + 0.12)
        x0 = x if na_borda else x + fora * k
        x1 = x0 + cinta * k
        em_frente, dela = (self._painel_em([ponta[i] + u[i] * s for i in (0, 1)]) for s in (cinta + 0.30, -0.30))
        lados = (dela[0], dela[0]) if na_borda else (em_frente[0], dela[0])
        fundo = self._viga_e_cinta(x0, x1, (x0 - (0.0 if na_borda else entra * k), x1 + entra * k), y, lados)
        if not na_borda:
            self._painel_no_corte(x0, -1.0, fora, y, em_frente)
        self._painel_no_corte(x1, 1.0, fora, y, dela)
        meio = y - alto / 2 * k
        ini, fim = (x0 + da.COBRIMENTO * k if gancho else x0 - b.na_junta * k), x1 + b.na_junta * k
        f.prim(ld.N_FERRO, "Linha", [(ini, meio), (fim, meio)])
        if gancho:
            self._barra_cortada((ini, meio), b.phi)
        cotas = [ini, x0, x1, fim] if not gancho else [ini, x1, fim]
        for p, q in zip(cotas, cotas[1:]):
            if q - p > 1e-6:
                self._cota((p, y), (q, y), (0.0, 1.0), 2.5 * t, (q - p) / k)
        yt = fundo - 6.0 * mm
        textos = [f"N{numero} ø {texto_bitola(b.phi)} C={math.ceil(b.comprimento * 100 - 1e-6)}, uma por junta"]
        if gancho:
            textos.append(f"gancho de {math.dist(b.b, b.gancho) * 100:.0f} cm deitado na cinta")
        textos += self._da_capa(dela) if na_borda else self._da_capa(em_frente, dela)
        for i, texto in enumerate(textos):
            td._txt(f.objetos, sd.N_COTA, texto, x, yt - i * NOTA_MM * mm, TEXTO_MM, mm=mm)  # noqa: SLF001
        self.fim_do_titulo = max(self.fim_do_titulo, *(td._caixa(o.anotacao, mm)[2] for o in f.objetos[-len(textos):]))  # noqa: SLF001
        return x1 + fora * k

    def _tem_laje(self, p) -> bool:
        from shapely.geometry import Point, Polygon
        return any(x.contorno and al.e_de_paineis(x) and Polygon(x.contorno).covers(Point(p)) for x in self.pav.lajes)

    def _ponta_do_pi(self, deles, x: float, topo: float) -> float:
        """PRE.23u: o corte pela ponta do painel π, com a barra que sai da mesa e acaba na cinta. Na viga da borda, se há."""
        from estructo.geometria import secao_pi
        b = next((q for q in deles if self._em_volta_da_ponta(q, _direcao(q.a, q.b))[2] is None), deles[0])
        f, k, mm, t, alto = self.f, self.k, self.mm, self.f.t, self.arm.capa
        nomes = sorted({q.peca for q in deles}, key=_em_ordem)
        y = self._titulo("PONTA DO DUPLO T: " + ", ".join(pd.lista_de_nomes(nomes)), x, topo)
        laje = next(q for q in self.pav.lajes if q.id == b.laje_id)
        mesa, u = secao_pi.ler(laje.nervura.painel.contorno).mesa, _direcao(b.a, b.b)
        frente, sobra, do_outro = self._em_volta_da_ponta(b, u)
        fora, x0 = max(b.na_junta + 0.10, frente + 0.12), x + (do_outro + 0.12) * k if do_outro is not None else x
        x1 = x0 + sobra * k
        ponta = [b.a[i] + u[i] * b.na_junta for i in (0, 1)]
        em_frente, dela = (self._painel_em([ponta[i] + u[i] * s for i in (0, 1)]) for s in (sobra + 0.30, -0.30))
        fundo = self._viga_e_cinta(x0, x1, (x0 - (do_outro or 0.0) * k, x1 + frente * k), y, (em_frente[0] if do_outro is not None else dela[0], dela[0]))
        if do_outro is not None:
            self._painel_no_corte(x0, -1.0, do_outro + 0.12, y, em_frente)
        self._painel_no_corte(x1, 1.0, fora, y, dela)
        td._tracejado(f.objetos, pd.N_AUXILIAR, (x1, y - mesa * k), (x1 + fora * k, y - mesa * k), TRACO_MM * mm, VAZIO_MM * mm)  # noqa: SLF001
        meio, ini, fim = y - mesa / 2.0 * k, x1 - b.na_cinta * k, x1 + b.na_junta * k
        f.prim(ld.N_FERRO, "Linha", [(ini, meio), (fim, meio)])
        for p, q in ((ini, x1), (x1, fim)):
            self._cota((p, y), (q, y), (0.0, 1.0), 2.5 * t, (q - p) / k)
        self._cota((x, y - alto * k), (x, y), (-1.0, 0.0), 2.5 * t, alto)
        texto = f"{b.n} ø {texto_bitola(b.phi)} C={math.ceil(b.comprimento * 100 - 1e-6)} por ponta, já no painel"
        td._txt(f.objetos, sd.N_COTA, texto, x, fundo - 6.0 * mm, TEXTO_MM, mm=mm)  # noqa: SLF001
        self.fim_do_titulo = max(self.fim_do_titulo, td._caixa(f.objetos[-1].anotacao, mm)[2])  # noqa: SLF001
        return x1 + fora * k

    def _em_volta_da_ponta(self, b, u) -> tuple[float, float, float | None]:
        """m, na linha da barra: o que o painel entra na viga, a cinta até a borda ou o painel em frente e o que este entra na viga; None na borda."""
        from shapely.geometry import LineString, Polygon
        ponta = [b.a[i] + u[i] * b.na_junta for i in (0, 1)]
        linha = LineString([[ponta[i] + s * u[i] for i in (0, 1)] for s in (-1.0, 2.0)])

        def trechos(planta):
            g = linha.intersection(planta)
            return [sorted(sum((c[i] - ponta[i]) * u[i] for i in (0, 1)) for c in (q.coords[0], q.coords[-1])) for q in getattr(g, "geoms", [g]) if q.length > 1e-6]
        vigas = [s for v in self.pav.vigas for s in trechos(LineString(v.pontos).buffer(float(v.b) / 2.0, cap_style=2)) if s[0] < b.na_cinta and s[1] > 0.0 and s[1] - s[0] < 2.0]
        de, ate = min(vigas, key=lambda s: s[1] - s[0], default=(0.0, b.na_cinta + da.COBRIMENTO))
        frente = min((s[0] for x in self.pav.lajes if x.contorno and x.nervura for q in x.nervura.paineis or () for s in trechos(Polygon(q.contorno)) if s[0] > 0.01), default=math.inf)
        return max(-de, 0.0), min(ate, frente), ate - frente if frente < ate else None

    def _corte_da_viga(self, vigas, x: float, topo: float) -> float:
        """PRE.23t: a viga cortada no vazio, com o concreto do local sobre ela e as barras."""
        f, k, mm, t, v, alto = self.f, self.k, self.mm, self.f.t, vigas[0], self.arm.capa
        numeros = sorted({self.marca(v.phi, c) for _s, c in v.pecas})
        y = self._titulo_da_ligacao("VIGA " + ", ".join(f"N{i}" for i in numeros), vigas, x, topo)
        x1 = x + v.largura * k
        fundo = self._viga_e_cinta(x, x1, (x, x1), y)
        f.prim(sd.N_SECAO, "Linha", [(x1, y), (x1, y - alto * k)])
        centros = [(x + p * k, y - alto / 2 * k) for p in v.posicoes]
        for c in centros:
            self._barra_cortada(c, v.phi)
        juntas = min(v.posicoes[0], v.largura - v.posicoes[-1], *(q - p for p, q in zip(v.posicoes, v.posicoes[1:]))) < COTA_JUNTA
        niveis = [x, x1] if juntas else [x, *(c[0] for c in centros), x1]
        for p, q in zip(niveis, niveis[1:]):
            self._cota((p, y), (q, y), (0.0, 1.0), 2.5 * t, (q - p) / k)
        self._cota((x1, y - alto * k), (x1, y), (1.0, 0.0), 2.5 * t, alto)
        td._txt(f.objetos, sd.N_COTA, "Viga", (x + x1) / 2, fundo + (VIGA_NO_DETALHE * k - TEXTO_MM * mm) / 2, TEXTO_MM, "c", mm=mm)  # noqa: SLF001
        textos = [f"{v.n} ø {texto_bitola(v.phi)} {self._na_altura()}"]
        if juntas:                                                # estreitas demais para uma cota cada
            cm = [sd.texto_cm(p).replace(".", ",") for p in v.posicoes]
            textos.append(f"a {', '.join(cm[:-1])} e {cm[-1]} cm da face")
        if v.bainha:
            textos.append(f"bainhas ø{v.bainha * 1000:.0f} grauteadas nos pilares")
        for i, texto in enumerate(textos):
            td._txt(f.objetos, sd.N_COTA, texto, x, fundo - 6.0 * mm - i * NOTA_MM * mm, TEXTO_MM, mm=mm)  # noqa: SLF001
        return x1 + 6.0 * t

    def _titulo_da_ligacao(self, nome: str, tipo, x: float, topo: float) -> float:
        nomes = ", ".join(pd.lista_de_nomes([q.nome for q in tipo]))
        if len(tipo) <= NOMES_NO_TITULO:
            return self._titulo(f"{nome}: {nomes}", x, topo)
        y = self._titulo(nome, x, topo) - NOTA_MM * self.mm      # os nomes embaixo, para o título não passar do detalhe
        td._txt(self.f.objetos, pd.N_SUBTITULO, nomes, x, topo - (DETALHE_MM + 1.5 + TEXTO_MM) * self.mm, TEXTO_MM, mm=self.mm)  # noqa: SLF001
        return y

    def _ligacao_do_topo(self, tipo, x: float, topo: float) -> float:
        """PRE.23o: a planta do topo do pilar com as barras já dobradas e, embaixo, o corte ao longo delas."""
        f, k, mm, t, lig, capa = self.f, self.k, self.mm, self.f.t, tipo[0], self.arm.capa
        e, folga, embaixo = lig.esperas[0], 0.12, lig.esperas[0].embutida + 0.08
        y = self._titulo_da_ligacao("LIGAÇÃO NO TOPO", tipo, x, topo)
        ao_longo, de_traves = self._secao(lig)
        # no eixo das barras (s) e de través (p), do canto da seção
        barras = sorted(((q.u, q.v) if q.eixo == "u" else (q.v, q.u), q.sentido) for q in lig.esperas)
        antes = max((e.aba - s for (s, _p), sg in barras if sg < 0.0), default=0.0)
        depois = max((s + e.aba - ao_longo for (s, _p), sg in barras if sg > 0.0), default=0.0)
        xp0 = x + (antes + (folga if antes else 0.0)) * k
        xp1 = xp0 + ao_longo * k
        x0, x1 = x, xp1 + (depois + (folga if depois else 0.0)) * k
        # planta
        y0 = y - de_traves * k
        f.prim(sd.N_SECAO, "Polilinha", [(xp0, y0), (xp1, y0), (xp1, y), (xp0, y)], fechada=True)
        for (s, p), sg in barras:
            f.prim(ld.N_FERRO, "Linha", [(xp0 + s * k, y0 + p * k), (xp0 + (s + sg * e.aba) * k, y0 + p * k)])
            self._barra_cortada((xp0 + s * k, y0 + p * k), e.phi)
        pes = sorted({round(s, 4) for (s, _p), _sg in barras})
        cadeia = sorted({0.0, *pes, round(ao_longo, 4), *([-antes] if antes else []), *([ao_longo + depois] if depois else [])})
        for p, q in zip(cadeia, cadeia[1:]):
            self._cota((xp0 + p * k, y), (xp0 + q * k, y), (0.0, 1.0), 2.5 * t, q - p)
        direita = x1 if depois else xp1
        niveis = sorted({0.0, *(round(p, 4) for (_s, p), _sg in barras), round(de_traves, 4)})
        for p, q in zip(niveis, niveis[1:]):
            self._cota((direita, y0 + p * k), (direita, y0 + q * k), (1.0, 0.0), 2.5 * t, q - p)
        # corte: a capa passa por cima do pilar
        yc = y0 - 16.0 * mm
        junta, fundo = yc - capa * k, yc - (capa + embaixo) * k
        self._cheio(N_CAPA, [(x0, junta), (x1, junta), (x1, yc), (x0, yc)])
        f.prim(sd.N_SECAO, "Linha", [(x0, yc), (x1, yc)])
        f.prim(sd.N_SECAO, "Linha", [(x0, junta), (x1, junta)])
        for xx, ha in ((x0, antes), (x1, depois)):
            if ha:
                self._ruptura((xx, yc + 2.0 * mm), (xx, junta - 2.0 * mm))
            else:
                f.prim(sd.N_SECAO, "Linha", [(xx, yc), (xx, junta)])
        for xx in (xp0, xp1):
            f.prim(sd.N_SECAO, "Linha", [(xx, junta), (xx, fundo)])
        self._ruptura((xp0 - 2.0 * mm, fundo), (xp1 + 2.0 * mm, fundo))
        r, aba = da.RAIO_DA_DOBRA * e.phi / 1000.0 * k, junta + e.altura * k
        for s, sg in sorted({(round(s, 4), sg) for (s, _p), sg in barras}):
            xs = xp0 + s * k
            dobra = [(xs + sg * r * (1.0 - math.cos(a)), aba - r + r * math.sin(a)) for a in (math.pi / 16 * i for i in range(9))]
            f.prim(ld.N_FERRO, "Polilinha", [(xs, junta - e.embutida * k), *dobra, (xs + sg * e.aba * k, aba)])
        lado = 1.0 if depois else -1.0
        fora = x1 if depois else x0
        self._cota((fora, junta), (fora, yc), (lado, 0.0), 2.5 * t, capa)
        livre = 1.0 if antes and not depois else -1.0            # do lado sem aba, longe da cota da capa
        self._cota((xp1 if livre > 0 else xp0, junta - e.embutida * k), (xp1 if livre > 0 else xp0, junta), (livre, 0.0), 2.5 * t, e.embutida)
        yt = fundo - 6.0 * mm
        for i, texto in enumerate((f"{lig.n} ø {texto_bitola(lig.phi)} C={math.ceil(lig.comprimento * 100 - 1e-6)} do pilar", "dobradas na obra")):
            td._txt(f.objetos, sd.N_COTA, texto, (xp0 + xp1) / 2, yt - i * NOTA_MM * mm, TEXTO_MM, "c", mm=mm)  # noqa: SLF001
        return max(x1, direita) + 6.0 * t

    def _ligacao(self, tipo, x: float, topo: float) -> float:
        """A planta e, embaixo, o corte ao longo das barras."""
        f, k, mm, t, lig, capa = self.f, self.k, self.mm, self.f.t, tipo[0], self.arm.capa
        numero = self.marca(lig.phi, lig.comprimento)
        y = self._titulo_da_ligacao(f"LIGAÇÃO N{numero}", tipo, x, topo)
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
        passos = [(q - p) / k for p, q in zip(niveis[1:-1], niveis[2:-1])]
        if len(passos) > 1 and max(passos) < COTA_JUNTA and max(passos) - min(passos) < 1e-3:
            medida = sd.texto_cm(passos[0]).replace(".", ",")      # estreitas demais para uma cota cada
            self._cota((direita, niveis[1]), (direita, niveis[-2]), (1.0, 0.0), 2.5 * t, sum(passos), texto=f"{len(passos)}x{medida}")
            niveis = [niveis[0], niveis[1], None, niveis[-2], niveis[-1]]
        for p, q in zip(niveis, niveis[1:]):
            if None not in (p, q):
                self._cota((direita, p), (direita, q), (1.0, 0.0), 2.5 * t, (q - p) / k)
        # corte
        yc = y0 - 16.0 * mm
        falta = self._termina(lig)
        no_topo = falta is not None
        esq, dir_ = self._alturas(lig)
        capa, meio = max(esq if antes else 0.0, dir_ if depois else 0.0), yc - (capa / 2 + lig.desce) * k
        acima, abaixo = -falta if no_topo else 0.18, 0.20
        if falta:                                                 # a capa passa por cima da peça
            self._cheio(N_CAPA, [(xp0, yc - falta * k), (xp1, yc - falta * k), (xp1, yc), (xp0, yc)])
            f.prim(sd.N_SECAO, "Linha", [(xp0, yc), (xp1, yc)])
        for p, q, alto in ((x, xp0, esq), (xp1, x1, dir_)):
            if q - p > 1e-6:
                self._cheio(N_CAPA, [(p, yc - alto * k), (q, yc - alto * k), (q, yc), (p, yc)])
                f.prim(sd.N_SECAO, "Linha", [(p, yc), (q, yc)])
                f.prim(sd.N_SECAO, "Linha", [(p, yc - alto * k), (q, yc - alto * k)])
                fora = p if p == x else q
                self._ruptura((fora, yc + 2.0 * mm), (fora, yc - alto * k - 2.0 * mm))
        for xx in (xp0, xp1):
            f.prim(sd.N_SECAO, "Linha", [(xx, yc + acima * k), (xx, yc - (capa + abaixo) * k)])
        if no_topo:
            f.prim(sd.N_SECAO, "Linha", [(xp0, yc - falta * k), (xp1, yc - falta * k)])
        for yy in (yc + acima * k, yc - (capa + abaixo) * k)[no_topo:]:
            self._ruptura((xp0 - 2.0 * mm, yy), (xp1 + 2.0 * mm, yy))
        f.prim(ld.N_FERRO, "Linha", [(a, meio), (b, meio)])
        for lado in (-1.0, 1.0):
            td._tracejado(f.objetos, pd.N_AUXILIAR, (xp0, meio + lado * lig.bainha / 2 * k), (xp1, meio + lado * lig.bainha / 2 * k), TRACO_MM * mm, VAZIO_MM * mm)  # noqa: SLF001
        lado = 1.0 if depois else -1.0
        fora = x1 if depois else x
        alto = dir_ if depois else esq
        self._cota((fora, yc - alto * k), (fora, yc), (lado, 0.0), 2.5 * t, alto)
        dois = antes and depois and abs(esq - dir_) > 1e-3
        if dois:
            self._cota((x, yc - esq * k), (x, yc), (-1.0, 0.0), 2.5 * t, esq)
        if lig.desce:                                             # a outra direção passa em outra altura
            self._cota((x1 if fora == x else x, meio), (x1 if fora == x else x, yc), (-lado, 0.0), (6.0 if dois else 2.5) * t, self.arm.capa / 2 + lig.desce)
        yt = yc - (capa + abaixo) * k - 6.0 * mm
        for i, texto in enumerate((f"{lig.n} N{numero} ø {texto_bitola(lig.phi)} C={math.ceil(lig.comprimento * 100 - 1e-6)}",
                                   f"{lig.n} bainhas ø{lig.bainha * 1000:.0f} grauteadas")):
            td._txt(f.objetos, sd.N_COTA, texto, (xp0 + xp1) / 2, yt - i * NOTA_MM * mm, TEXTO_MM, "c", mm=mm)  # noqa: SLF001
        return max(x1, direita) + 6.0 * t

    def _secao(self, lig) -> tuple[float, float]:
        """(ao longo das barras, de través), m, da seção do pilar neste piso."""
        pilar = next(q for q in self.edificio.pilares if q.id == lig.pilar_id)
        cota = self.edificio.instancias_de(self.pav.id)[0].cota
        p = self._prisma(pilar, cota)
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


def _em_ordem(nome: str) -> list:
    return [int(t) if t.isdigit() else t for t in re.split(r"(\d+)", nome)]


def _direcao(a, b) -> tuple:
    n = math.dist(a, b)
    return (b[0] - a[0]) / n, (b[1] - a[1]) / n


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
