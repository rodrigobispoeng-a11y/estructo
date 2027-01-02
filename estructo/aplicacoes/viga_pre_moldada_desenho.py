"""Prancha de armadura da viga pré-moldada (PRE.16c, D-2821). Sem Qt.

No formato do módulo de pré-moldados do TQS, na arrumação de uma obra detalhada com ele: a fôrma à esquerda e, à direita, a
elevação armada com as faixas de estribos em cima e as barras extraídas entre as linhas das pontas, as negativas acima dela e as
de pele e positivas abaixo, como nas vigas moldadas no local (Eng. Rodrigo, 24/12/2026), a seção com o número de cada
barra, a seção com os estribos e as formas deles, e o detalhe de cada ponta (dente ou apoio) com os laços e os estribos dela.
Coordenadas em cm de papel; a origem é o fundo da ponta inicial da peça.
"""
from __future__ import annotations

import itertools
import math
from dataclasses import dataclass

from estructo.aplicacoes import alca_da_peca as al
from estructo.aplicacoes import peca_pre_moldada_armadura as pa
from estructo.aplicacoes import peca_pre_moldada_desenho as pd
from estructo.aplicacoes import pilar_detalhe as pdt
from estructo.aplicacoes import viga_pre_moldada_armadura as va
from estructo.colisao import viga_pre_3d as vp3
from estructo.desenho import documento as dd
from estructo.desenho.ferro_desenho import FORMATO_TQS, Ferro
from estructo.desenho.ferros import texto_bitola
from estructo.modelo import pecas_pre_moldadas as pc
from estructo.normas import pre_moldados_9062 as nb
from estructo.vigas import peca_unica as pv
from estructo.vigas.armacao import perna_minima

APLICACAO = "viga_peca"
T = pdt.T
SUB = pd.SUBTITULO_MM / 10.0
N_CONTORNO, N_DENTRO = pd.N_SECAO, pdt.N_NA_SECAO
N_ESTRIBO = pdt.N_INDICACAO          # os estribos e laços na elevação, mais finos que as barras
ENTRE_LINHAS = 1.35                 # entre as barras extraídas
ENTRE_EMENDADAS = 0.95              # entre os dois pedaços da barra emendada
LINHA_TEXTO = 0.32
INCLINACAO = 0.23                   # subida do lado de cima do estribo aberto, fração da largura
LACO = 0.35                         # projeção da largura do laço, em perspectiva
QUEBRA = 0.12
CHAMADA_DA_FAIXA = 0.8               # da linha de cota à chamada da faixa curta de estribos
CAUDA_CM = 10.0                     # ponta do estribo da mesa dentro da alma
COLUNA = 1.6                        # entre a peça e a fôrma e entre os grupos


# --- posições ---------------------------------------------------------------------------------------
@dataclass(eq=False)
class Posicao:
    phi: float
    comprimento: int
    aco: str
    forma: tuple
    numero: int = 0


class Posicoes:
    """N1, N2… na ordem em que as formas aparecem; a mesma forma leva o mesmo número."""

    def __init__(self):
        self.por_forma: dict[tuple, Posicao] = {}

    def __call__(self, phi: float, comprimento: int, *forma) -> Posicao:
        chave = (phi, comprimento, *forma)
        if chave not in self.por_forma:
            self.por_forma[chave] = Posicao(phi, comprimento, pdt.ACO_FERRO["CA-60" if phi < 6.0 else "CA-50"], chave,
                                            len(self.por_forma) + 1)
        return self.por_forma[chave]


def comprimento_do_estribo(b_cm: float, h_cm: float, phi: float) -> int:
    """Estribo fechado com os dois ganchos: 2·(b + h) mais, em cada um, o maior entre 5 cm e 5φ e mais 5φ da dobra, como no
    módulo de pré-moldados do TQS (15 × 65, ø 5: 175; ø 6,3: 176)."""
    return round(2 * (b_cm + h_cm) + 2 * (max(5.0, phi / 2.0) + phi / 2.0))


def _cm(v: float) -> int:
    return math.floor(v * 100.0 + 1e-6)


# --- documento --------------------------------------------------------------------------------------
def documentos(edificio, armadas, criterios=()) -> list[dd.DocumentoDesenho]:
    """Um por grupo de peças de fôrma e armadura iguais, «VP1», «VP2»…"""
    grupos: dict[tuple, list] = {}
    for a in armadas:
        grupos.setdefault(va.assinatura(a), []).append(a)
    sentidos = _sentidos_da_forma(edificio, criterios, armadas)
    return [documento(edificio, membros, criterios, f"VP{k}", sentidos) for k, membros in enumerate(grupos.values(), 1)]


def _sentidos_da_forma(edificio, criterios, armadas) -> dict[tuple, bool]:
    """PRE.15d: {fôrma: o sentido em que a prancha de fôrma a desenha, o da primeira peça dela no edifício}; vazio se todas são simétricas."""
    if all(pc.simetrica(a.peca) for a in armadas):
        return {}
    return {pc.de_fabrica(g.peca)[0]: pc.de_fabrica(g.peca)[1] for g in pc.grupos(pc.pecas(edificio, criterios)) if g.peca.elemento == pc.VIGA}


def documento(edificio, membros, criterios=(), marca: str = "VP1", sentidos=None) -> dd.DocumentoDesenho:
    E = round(pc._criterio("pre_moldados_escala_armadura", edificio, criterios))
    S = round(pc._criterio("pre_moldados_escala_armadura_secao", edificio, criterios))
    quantos = sum(m.peca.quantidade for m in membros)
    forma, sentido = pc.de_fabrica(membros[0].peca)
    sentido = (sentidos or {}).get(forma, sentido)
    # no sentido da prancha de fôrma, se alguma peça do grupo estiver nele
    primeiro = next((m for m in membros if pc.de_fabrica(m.peca)[1] == sentido), membros[0])
    d = pdt._Det(E, S, pdt.ESTILOS[pdt.MODELO_LANCE])
    com_estribos = pc._criterio("pre_moldados_estribos_na_elevacao", edificio, criterios) >= 0.5
    prancha = _Prancha(d, primeiro, com_estribos)
    prancha.desenhar(marca, quantos)
    modelo_3d = vp3.dados(prancha)                                  # PRE.13e: só os ferros da peça, antes da fôrma e das notas
    com_forma = bool(pc._criterio("pre_moldados_forma_com_armadura", edificio, criterios))
    grupo = pc.GrupoPecas(primeiro.peca, [m.peca for m in membros])
    _notas(d, primeiro, ao_contrario=pc.de_fabrica(primeiro.peca)[1] != sentido, giradas=() if com_forma else pd.nota_das_giradas(grupo))
    if com_forma:
        _forma_a_esquerda(d, edificio, grupo, criterios, marca)
    nomes = list(dict.fromkeys(m.peca.nome for m in membros))
    proprios = {n for n, _t in pdt.NIVEIS} | {pa.N_CALICE}
    niveis = [(n, "Seção" if n == pdt.N_PILAR else t) for n, t in pdt.NIVEIS]
    niveis += [x for x in pd.NIVEIS if x[0] not in proprios]
    doc = dd.DocumentoDesenho(tipo="armadura_viga", nome="=".join(nomes), escala=E,
                              niveis=[dd.NivelDesenho(n, t) for n, t in niveis], objetos=d.objetos)
    a = max((m.armada for m in membros), key=lambda x: x.msd)       # a mais solicitada do grupo
    flecha = max((m.armada.flecha for m in membros if m.armada.flecha), key=lambda f: f.fases[-1].flecha, default=None)
    doc.pasta = pd.PASTA
    doc.multiplicador = quantos
    doc.aplicacao = {"tipo": APLICACAO, "peca_pre_moldada": True, "formato": FORMATO_TQS, "escala": E, "escala_secao": S,
                     "marca": marca, "titulo": marca, "forma_ao_lado": com_forma, "pecas": nomes,
                     "vigas": [m.peca.elemento_id for m in membros], "comprimento": round(primeiro.peca.comprimento, 6),
                     "flexao": {"msd": round(a.msd, 2), "mrd": round(a.mrd, 2), "wk": a.wk},
                     "etapas": [{"nome": e.nome, "fck": e.fck, "msd": [round(v, 2) for v in e.msd], "mrd": [round(v, 2) for v in e.mrd],
                                 "vsd": round(e.vsd, 2)} for e in a.etapas],
                     "ligacao": {"tau": round(a.ligacao.tau_sd, 3), "limite": round(a.ligacao.limite, 3),
                                 "asw": round(a.ligacao.asw, 3), "fck": a.ligacao.fck} if a.ligacao else None,
                     "flechas": [{"fase": f.nome, "cm": round(f.flecha * 100, 3), "limite_cm": round(f.limite * 100, 3), "den": f.den}
                                 for f in flecha.fases] if flecha else [],
                     "pontas": [{k: round(v, 3) for k, v in p.necessarias.items()} for p in a.pontas],
                     "modelo_3d": modelo_3d, "elementos": [[m.peca.elemento_id, m.peca.pavimento_id, m.peca.ordem] for m in membros],
                     "giradas": [[m.peca.elemento_id, m.peca.pavimento_id, m.peca.ordem] for m in membros if pc.girada_em_relacao(m.peca, primeiro.peca)],
                     "objetos": [o.id for o in d.objetos]}
    return doc


def _forma_a_esquerda(d, edificio, grupo, criterios, marca: str) -> None:
    """O desenho de fôrma, com o topo na mesma altura do da armadura e o nome do grupo em cima."""
    da_forma = pd.documento_do_grupo(edificio, grupo, criterios, com_titulo=False)
    k = d.E / da_forma.escala
    caixa = pd.caixa(da_forma)
    dx = pdt.caixa_de(d.objetos, d.m)[0] - COLUNA * d.m - caixa[2] * k
    titulos = [o.anotacao for o in d.objetos if o.nivel == pdt.N_TITULO]
    topo = titulos[0].pontos[0][1]
    dy = topo - 0.45 * d.m - caixa[3] * k
    for o in da_forma.objetos:
        alvo = o.primitiva if o.primitiva is not None else o.anotacao
        alvo.pontos = [(x * k + dx, y * k + dy) for x, y in alvo.pontos]
        if o.primitiva is not None and o.primitiva.raio:
            o.primitiva.raio *= k
    d.objetos += da_forma.objetos
    d.texto(pdt.N_TITULO, marca, ((caixa[0] * k + dx) / d.m, topo / d.m), pdt.T_TITULO)


def _notas(d, p: va.PecaArmada, ao_contrario: bool = False, giradas=()) -> None:
    c, comprimento, i = p.armada.dados, p.peca.comprimento, p.armada.icamento

    def n(v, casas=1):
        return pc._numero(v, casas).removesuffix(",0")
    menos, mais = nb.TOLERANCIA_SECAO
    fases = f"; no saque e transporte {n(c.fck_saque)} MPa"
    if c.fck_levantamento is not None:
        fases += f"; no içamento e na montagem {n(c.fck_levantamento)} MPa"
    linhas = [f"Concreto: fck {n(c.fck)} MPa{fases}",
              f"Aço: CA-50 e CA-60 (ø 5); cobrimento {n(c.cobrimento * 100)} cm",
              f"Içamento: alças a {n(c.alca * 100, 0)} cm das pontas",
              *al.notas(i.dispositivo if i else None, i.sem_dispositivo if i else "", "com o laço ao longo da viga",
                        "" if i is None or i.dispensa else "Içar com os cabos na vertical, com balancim",
                        "da montagem, antes da capa" if c.capa else "da montagem"),
              f"Tolerâncias: comprimento ± {n(nb.tolerancia_comprimento(comprimento))} mm; seção {n(menos)} e + {n(mais)} mm"]
    if c.capa:
        linhas.append(f"Capa no local, com {n(c.capa.altura * 100)} cm e fck {n(c.capa.fck)} MPa, com os estribos da peça dentro dela")
        linhas.append("Face de cima da peça rugosa, com 0,5 cm a cada 3 cm, limpa e molhada antes da concretagem")
    if ao_contrario:
        linhas.append("Peça desenhada girada 180° em relação à prancha de fôrma dela e ao ponto da planta de montagem")
    linhas += giradas                                               # sem a fôrma ao lado, que já diz
    _x0, y0, _x1, _y1 = pdt.caixa_de(d.objetos, d.m)
    for k, linha in enumerate(linhas):
        d.texto(pdt.N_TEXTOS, linha, (0.0, y0 / d.m - 0.6 - 0.36 * k), T)


# --- prancha ----------------------------------------------------------------------------------------
class _Prancha:
    vezes = 1                                           # elevações iguais na peça: as nervuras do painel π (PRE.23)

    def __init__(self, d, p: va.PecaArmada, estribos_na_elevacao: bool = True):
        self.d, self.p, self.a = d, p, p.armada
        self.estribos_na_elevacao = estribos_na_elevacao
        self.c = self.a.dados
        self.k = 100.0 / d.E                            # cm de papel por m
        self.pos = Posicoes()
        self.comprimento = p.peca.comprimento
        self.altura = self.c.secao.h
        self.estribo_ate = self.c.altura                # PRE.11a: com capa, os estribos sobem até ela
        self.corpo = tuple(x[0] if x else 0.0 for x in p.peca.dentes)

    def _conta(self, n: int) -> str:
        return f"{self.vezes}x{n}" if self.vezes > 1 else str(n)

    def x(self, s: float) -> float:
        return s * self.k

    def desenhar(self, marca: str, quantos: int) -> None:
        self._posicoes()
        topo = self._elevacao()
        em_cima = [x for x in self.longitudinais if x[3] != "(Costela)" and x[5][0][1] > self.altura / 2]
        embaixo = [x for x in self.longitudinais if x not in em_cima]
        # as de cima sobem a partir da faixa de estribos: a mais longe da peça é a primeira
        topo += 0.6 + sum(ENTRE_LINHAS + (ENTRE_EMENDADAS if len(x[0]) > 1 else 0.0) for x in em_cima)
        self._extraidas(em_cima, topo)
        topo -= ENTRE_LINHAS - 0.45
        y = self._extraidas(embaixo, -1.0 - (0.6 if self.a.mesas else 0.0))
        y = self._secoes(y - 0.9)
        self._detalhes(y - 0.9)
        pdt._titulo(self.d, marca, quantos, 0.0, topo + 0.45)

    # posições na ordem da leitura: de cima para baixo na elevação, estribos e pontas
    def _posicoes(self) -> None:
        a, c, cob = self.a, self.c, self.c.cobrimento
        inteiro = _cm(self.comprimento - 2 * cob)
        do_corpo = _cm(self.comprimento - sum(self.corpo) - 2 * cob)
        self.longitudinais = []          # (itens, quantidade, em cima, rótulo, início, [(u, v) de cada barra na seção])
        dobra = perna_minima(a.cima.phi)
        sec, H = c.secao, self.altura
        self._reta(a.cima.phi, inteiro, dobra, True, "", 0.0,
                   [(sec.cima[0] + b.x / 100.0, H - b.prof / 100.0) for b in a.cima.barras])
        cima = [x for x in a.construtivas if x[1] > H / 2]
        baixo = [x for x in a.construtivas if x[1] <= H / 2]
        if cima:
            self._reta(pv.PHI_CONSTRUTIVA, inteiro, 0, None, "(Construtivo)", 0.0, cima)
        if a.pele is not None:
            self._reta(a.pele.phi, do_corpo, 0, None, "(Costela)", self.corpo[0],
                       [(sec.alma[0] + b.x / 100.0, H - b.prof / 100.0) for b in a.pele.barras])
        if baixo:
            self._reta(pv.PHI_CONSTRUTIVA, do_corpo, 0, None, "(Construtivo)", self.corpo[0], baixo)
        self._reta(a.baixo.phi, do_corpo, perna_minima(a.baixo.phi), False, "", self.corpo[0],
                   [(sec.baixo[0] + b.x / 100.0, b.prof / 100.0) for b in a.baixo.barras])
        h = _cm(self.estribo_ate - 2 * cob)
        self.estribos = {}                              # largura do concreto → posição, a da alma primeiro
        for largura in dict.fromkeys((c.secao.bw, *(f.largura for f in a.faixas))):
            b = _cm(largura - 2 * cob)
            self.estribos[largura] = self.pos(a.estribo_mm, comprimento_do_estribo(b, h, a.estribo_mm), "estribo", b, h)
        self.mesas = [(m, self.pos(m.phi, _comprimento_da_mesa(c, m), "mesa", m.onde)) for m in a.mesas]

    def _reta(self, phi, total, dobra, em_cima, rotulo, desde, barras) -> None:
        """Uma linha das barras extraídas. A que passa de 12 m sai em dois pedaços; metade das barras leva o comprido na outra
        ponta, e cada metade é uma linha."""
        partes = pv.pedacos(total, dobra, pv.traspasse_cm(self.c.fck, phi, em_cima is False))
        linhas = [partes] if len(partes) == 1 else [partes, partes[::-1]]
        for k, linha in enumerate(linhas):
            itens = []
            for i, reto in enumerate(linha):
                e, f = (dobra if i == 0 else 0), (dobra if i == len(linha) - 1 else 0)
                itens.append((self.pos(phi, reto + e + f, "reta", reto, *sorted((e, f))), reto, e, f,
                              (total - reto) / 100.0 if i else 0.0))
            destas = barras[k::len(linhas)]
            if destas:
                self.longitudinais.append((itens, len(destas), em_cima, rotulo, desde + self.c.cobrimento, destas))

    # --- elevação
    def _contorno(self) -> tuple[list, list]:
        baixo, cima = [], []
        for t in self.p.peca.trechos:
            for lista, v in ((baixo, t.v0), (cima, t.v1)):
                lista += [(self.x(t.s0), v * self.k), (self.x(t.s1), v * self.k)]
        return pd._sem_alinhados(_sem_repetidos(baixo)), pd._sem_alinhados(_sem_repetidos(cima))

    def _elevacao(self) -> float:
        d, a, k, cob = self.d, self.a, self.k, self.c.cobrimento
        baixo, cima = self._contorno()
        d.poli(N_CONTORNO, baixo + cima[::-1], fechada=True)
        H, alca = self.altura * k, pd.ALCA_MM / 10.0
        for s in (self.c.alca, self.comprimento - self.c.alca):
            d.poli(pd.N_ALCA, [(self.x(s) + alca * math.cos(g), H + alca * math.sin(g))
                               for g in (math.pi * i / 8 for i in range(9))])
        for itens, _n, em_cima, _rotulo, desde, barras in self.longitudinais:
            for _pos, reto, e, f, inicio in itens:
                x0 = self.x(desde + inicio)
                for y in sorted({round(v, 4) for _u, v in barras}):
                    d.poli(N_DENTRO, _dobrada(x0, x0 + reto / d.E, y * k, e / d.E, f / d.E, em_cima))
        if self.estribos_na_elevacao:
            self._estribos_na_elevacao()
        y = max(H + alca, self.estribo_ate * k) + 0.35
        self.com_chamada = False
        for f in a.faixas:
            self._cota_da_faixa(f.s0, f.s1, y, f"N{self.estribos[f.largura].numero}", f.quantidade, f.espacamento_cm, 1.0)
        for j, (m, pos) in enumerate(self.mesas):
            s0, s1 = (0.0, 0.0) if m.onde == "cima" else self.corpo
            self._cota_da_faixa(s0 + cob, self.comprimento - s1 - cob, -0.45 - 0.75 * j, f"N{pos.numero}", m.quantidade,
                                m.espacamento_cm, -1.0)
        return y + 0.85 + (0.4 if self.com_chamada else 0.0)

    def _estribos_na_elevacao(self) -> None:
        """Cada estribo das faixas, das mesas e das pontas num traço em pé, e cada camada dos laços num traço deitado
        (PRE.16f, D-2824)."""
        a, k, cob, H, ate = self.a, self.k, self.c.cobrimento, self.altura, self.estribo_ate - self.c.cobrimento

        def em_pe(posicoes, v0, v1):
            for s in posicoes:
                self.d.linha(N_ESTRIBO, (self.x(s), v0 * k), (self.x(s), v1 * k))
        for f in a.faixas:
            em_pe(_ao_longo(f.s0, f.s1, f.quantidade), cob, ate)
        for m, _pos in self.mesas:
            s0, s1 = (0.0, 0.0) if m.onde == "cima" else self.corpo
            vs = [v for _u, v in _linha_da_mesa(self.c, m.onde)[0]]
            em_pe(_ao_longo(s0 + cob, self.comprimento - s1 - cob, m.quantidade), min(vs), max(vs))
        for ponta, final in zip(a.pontas, (False, True)):
            def da_ponta(s, final=final):
                return self.comprimento - s if final else s
            dente = ponta.dados.dente
            lugares = lugares_dos_verticais(ponta)
            em_pe([da_ponta(s) for s in lugares.get("suspensao", ())], cob, ate)
            em_pe([da_ponta(s) for s in lugares["estribos"]], (H - dente[1] if dente else 0.0) + cob, ate)
            for laco, desde in ((ponta.costura, 0.0), (ponta.tirante, 0.0), (ponta.adicionais, dente[0] if dente else 0.0)):
                for v in laco.y if laco else ():
                    self.d.linha(N_ESTRIBO, *((self.x(da_ponta(s)), v * k)
                                             for s in (desde + cob, desde + cob + laco.perna_cm / 100.0)))

    def _cota_da_faixa(self, s0, s1, y, nome, n, s, lado) -> None:
        d = self.d
        x0, x1 = self.x(s0), self.x(s1)
        meio, livre = (x0 + x1) / 2, x1 - x0 - 0.2
        with d.no_conjunto(nome):
            d.linha(pdt.N_TEXTOS, (x0 - 0.12, y), (x1 + 0.12, y))
            for x in (x0, x1):
                d.linha(pdt.N_TEXTOS, (x, y - 0.2), (x, y + 0.2))
                d.circulo(pdt.N_TEXTOS, (x, y), pdt.R_BARRA)
            linhas = [f"{nome} {n} C/{texto_bitola(s)}"]
            if pdt.largura(linhas[0]) > livre:
                linhas = [f"C/{texto_bitola(s)}", f"{nome} {n}"]
            medida = f"({round((s1 - s0) * 100)})"
            if lado > 0.0 and max(pdt.largura(t) for t in (*linhas, medida)) > livre:
                # faixa curta: o texto numa chamada, por cima da faixa vizinha e para o meio da peça
                texto, alto = f"{nome} {n} C/{texto_bitola(s)} {medida}", y + CHAMADA_DA_FAIXA
                sinal = 1.0 if meio < self.x(self.comprimento) / 2 else -1.0
                ate = meio + sinal * (pdt.largura(texto) + 0.15)
                d.poli(pdt.N_TEXTOS, [(meio, y), (meio, alto), (ate, alto)])
                d.texto(pdt.N_TEXTOS, texto, (min(meio, ate) + 0.08, alto + 0.06), T)
                self.com_chamada = True
                return
            if lado < 0.0:
                self._centrado(f"{linhas[0]} {medida}" if len(linhas) == 1 else linhas[1], meio, y + 0.08)
                return
            for k, t in enumerate(linhas):
                self._centrado(t, meio, y + 0.08 + 0.27 * k)
            self._centrado(medida, meio, y - 0.08 - T)

    def _centrado(self, texto, x, y, nivel=pdt.N_TEXTOS) -> None:
        self.d.texto(nivel, texto, (x - pdt.largura(texto) / 2, y), T)

    # --- barras extraídas
    def _extraidas(self, linhas, y: float) -> float:
        """Uma linha por posição, de `y` para baixo, entre as linhas das pontas; devolve onde elas acabam."""
        d, alto = self.d, y
        for itens, n, em_cima, rotulo, desde, _barras in linhas:
            if rotulo == "(Costela)":                   # as duas faces: a de trás tracejada
                y -= ENTRE_LINHAS
                a = self.x(desde)
                b = a + (itens[-1][4] * self.k + itens[-1][1] / d.E)
                while a < b:
                    d.linha(pdt.N_FERRO, (a, y), (min(a + 0.4, b), y))
                    a += 0.55
                y += ENTRE_LINHAS - 0.65
            y -= ENTRE_LINHAS + (0.35 if any(e or f for _p, _r, e, f, _i in itens) and em_cima is False else 0.0)
            for k, (pos, reto, e, f, inicio) in enumerate(itens):
                yy = y - ENTRE_EMENDADAS * (k % 2)
                x0 = self.x(desde + inicio)
                x1 = x0 + reto / d.E
                with d.no_conjunto(f"N{pos.numero}"):
                    pts = _dobrada(x0, x1, yy, e / d.E, f / d.E, em_cima)
                    arcos = [[i, _raio(pos.phi) / d.E] for i in range(1, len(pts) - 1)]
                    d.ferro(Ferro(pontos=pts, bitola=pos.phi, aco=pos.aco, marca=pos.numero, quantidade=n * self.vezes, tipo="reto",
                                  comprimento_cm=pos.comprimento, arcos=arcos))
                    meio = (x0 + x1) / 2
                    if e or f:
                        self._centrado(str(reto), meio, yy + 0.08)
                    elif rotulo:
                        self._centrado(rotulo, meio, yy + 0.08)
                    self._chamada(n, pos, meio, yy - 0.09 - T)
                    lado = -1.0 if em_cima else 1.0
                    for v, x, sinal in ((e, x0, -1.0), (f, x1, 1.0)):
                        if v:
                            t = str(v)
                            d.texto(pdt.N_TEXTOS, t, (x + (0.1 if sinal > 0 else -0.1 - pdt.largura(t)),
                                                      yy + lado * v / d.E / 2 - T / 2), T)
                            if pos.phi >= 20.0:
                                t = f"R={round(_raio(pos.phi))}"
                                d.texto(pdt.N_TEXTOS, t, (x + (-0.35 - pdt.largura(t) if sinal > 0 else 0.35),
                                                          yy + lado * v / d.E / 2 - T / 2 + 0.05), T)
            y -= ENTRE_EMENDADAS if len(itens) > 1 else 0.0
        fim = y - 0.45
        for x in (0.0, self.x(self.comprimento)):
            _traco_ponto(d, x, alto - ENTRE_LINHAS + 0.4, fim)
        return fim

    def _chamada(self, n, pos, x, y, espacamento=None, prefixo: str = "") -> None:
        palavras = [prefixo or self._conta(n), f"N{pos.numero}", pdt.palavras_bitola(pos.phi)]
        if espacamento is not None:
            palavras.append(f"C/{texto_bitola(espacamento)}")
        palavras.append(f"C={pos.comprimento}")
        self.d.palavras(pdt.N_TEXTOS, palavras, (x - pdt.comprimento_linha(palavras) / 2, y), T)

    # --- seções e estribos
    def _secoes(self, topo: float) -> float:
        d, s = self.d, self.c.secao
        g = 100.0 / d.S
        H = self.estribo_ate * g
        y0 = topo - max(H, max((f[3] for f in self.c.capa.faixas), default=0.0) * g if self.c.capa else 0.0)
        # a capa mais larga que a peça abre espaço dos dois lados
        faixas = self.c.capa.faixas if self.c.capa else ()
        antes, depois = max((-f[0] for f in faixas), default=0.0), max((f[1] - s.b for f in faixas), default=0.0)
        antes, depois = max(antes, 0.0) * g, max(depois, 0.0) * g
        x = 0.75 + antes
        self._contorno_da_secao(x, y0, g)
        if faixas:
            self._centrado("Capa no local", x + s.b * g / 2, topo + 0.1)
        self._numeros(x, y0, g)
        x += s.b * g + max(1.5, depois + antes + 0.5)
        self._contorno_da_secao(x, y0, g)
        self._barras_na_secao(x, y0, g)
        fundo = self._estribos_na_secao(x, y0, g)
        x += s.b * g + max(1.2, depois + 0.6)
        fundo = min(fundo, y0)
        for largura, pos in self.estribos.items():
            faixas = [f for f in self.a.faixas if f.largura == largura]
            espacamentos = {f.espacamento_cm for f in faixas}
            unico = espacamentos.pop() if len(espacamentos) == 1 else None
            bw, h = pos.forma[3:]
            _x, fundo_1 = self._estribo(x, topo, bw, h, pos, sum(f.quantidade for f in faixas), unico)
            x = max(_x, x + bw / d.S) + 1.0
            fundo = min(fundo, fundo_1)
        empilhadas = len(self.mesas) == 2 and all(pv.mesa_com_misula(s, m.onde) for m, _p in self.mesas) and H > 2.6
        for m, pos in self.mesas:
            if empilhadas and m.onde != "cima":         # as duas mesas na mesma coluna, a de baixo no pé da seção
                x = coluna
            coluna = x
            x, f_m = self._estribo_da_mesa(x, topo if m.onde == "cima" else None, y0, m, pos)
            fundo = min(fundo, f_m)
            x += 0.8
        return fundo

    def _contorno_da_secao(self, x, y, g) -> None:
        self.d.poli(pdt.N_PILAR, [(x + u * g, y + v * g) for u, v in self.c.secao.contorno], fechada=True)
        for u0, u1, v0, v1 in self.c.capa.faixas if self.c.capa else ():
            self.d.poli(N_ESTRIBO, [(x + u * g, y + v * g) for u, v in ((u0, v0), (u1, v0), (u1, v1), (u0, v1))], fechada=True)

    def _todas(self) -> list[tuple[float, float, int]]:
        """(u, v, número) m das barras da seção."""
        return [(u, v, x[0][0][0].numero) for x in self.longitudinais for u, v in x[5]]

    def _barras_na_secao(self, x, y, g) -> None:
        for u, v, _n in self._todas():
            self.d.simbolo((x + u * g, y + v * g), "cheia")

    def _numeros(self, x, y, g) -> None:
        """O N de cada barra ao lado da seção, à esquerda e à direita, sem repetir o da mesma linha."""
        self._barras_na_secao(x, y, g)
        s = self.c.secao
        meio = (s.alma[0] + s.alma[1]) / 2
        for sinal in (-1.0, 1.0):
            linhas: dict[float, tuple] = {}
            for u, v, n in self._todas():
                if (u - meio) * sinal > 0.0:
                    atual = linhas.get(round(v, 3))
                    if atual is None or (u - atual[0]) * sinal > 0.0:
                        linhas[round(v, 3)] = (u, n)
            anterior, ys = None, []
            for v, (_u, n) in sorted(linhas.items(), reverse=True):
                yy = y + v * g - T / 2
                if ys and yy > ys[-1] - T - 0.04:
                    if n == anterior:
                        continue
                    yy = ys[-1] - T - 0.04
                ys.append(yy)
                anterior = n
                t = f"N{n}"
                borda = _borda(s.contorno, min(max((yy + T / 2 - y) / g, 0.001), s.h - 0.001), sinal, T / 2 / g)
                xx = x + borda * g + (0.08 if sinal > 0 else -0.08 - pdt.largura(t))
                self.d.texto(pdt.N_TEXTOS, t, (xx, yy), T)

    def _estribos_na_secao(self, x, y, g) -> float:
        d, s, cob = self.d, self.c.secao, self.c.cobrimento
        u0, u1, alto = s.alma[0] + cob, s.alma[1] - cob, self.estribo_ate - cob
        d.poli(N_DENTRO, [(x + u * g, y + v * g) for u, v in ((u0, cob), (u1, cob), (u1, alto), (u0, alto))],
               fechada=True)
        for m, _pos in self.mesas:
            d.poli(N_DENTRO, [(x + u * g, y + v * g) for u, v in _linha_da_mesa(self.c, m.onde)[0]])
        return y

    def _estribo(self, x, topo, b_cm, h_cm, pos, n, espacamento) -> tuple[float, float]:
        """A forma do estribo fechado como na referência: o lado de cima inclinado, com os dois ganchos no mesmo canto. Devolve
        a direita e o fundo ocupados."""
        d = self.d
        w, h = b_cm / d.S, h_cm / d.S
        sobe = min(INCLINACAO * w, 0.3)
        g = min(0.3 * w, 0.2)
        y0 = topo - sobe - h
        pts = [(x + g, y0 + h), (x, y0 + h), (x, y0), (x + w, y0), (x + w, y0 + h), (x - 0.02, y0 + h + sobe),
               (x - 0.05, y0 + h + sobe - g * 0.8)]
        with d.no_conjunto(f"N{pos.numero}"):
            d.ferro(Ferro(pontos=pts, bitola=pos.phi, aco=pos.aco, uso="estribo", marca=pos.numero, quantidade=n * self.vezes, tipo="estribo",
                          comprimento_cm=pos.comprimento, arcos=[], esquematico=True))
            t = str(round(h_cm))
            if h > pdt.largura(t):
                d.texto(pdt.N_TEXTOS, t, (x - 0.08, y0 + h / 2 - pdt.largura(t) / 2), T, 90.0)
            else:
                d.texto(pdt.N_TEXTOS, t, (x - 0.1 - pdt.largura(t), y0 + h / 2 - T / 2), T)
            t = str(round(b_cm))
            self._centrado(t, x + w / 2 + 0.03, y0 + h + sobe + 0.06)
            palavras = pdt.comprimento_linha([self._conta(n), f"N{pos.numero}", pdt.palavras_bitola(pos.phi), f"C={pos.comprimento}"]
                                             + ([f"C/{texto_bitola(espacamento)}"] if espacamento is not None else []))
            centro = max(x + w / 2, x - 0.3 + palavras / 2)
            self._chamada(n, pos, centro, y0 - 0.12 - T, espacamento)
        return centro + palavras / 2, y0 - 0.12 - T

    def _estribo_da_mesa(self, x, topo, base, m, pos) -> tuple[float, float]:
        d, s = self.d, self.c.secao
        if not pv.mesa_com_misula(s, m.onde):
            b, h = pos_medidas(self.c, m)
            y = topo if topo is not None else base + h / d.S + 0.75
            return self._estribo(x, y, b, h, pos, m.quantidade, m.espacamento_cm)
        g = 100.0 / d.S
        linha, medidas = _linha_da_mesa(self.c, m.onde)
        u0, v0, v1 = min(u for u, _v in linha), min(v for _u, v in linha), max(v for _u, v in linha)
        y0 = (topo - (v1 - v0) * g) if topo is not None else base + 0.6
        pts = [(x + (u - u0) * g, y0 + (v - v0) * g) for u, v in linha]
        largura = (max(u for u, _v in linha) - u0) * g
        with d.no_conjunto(f"N{pos.numero}"):
            d.ferro(Ferro(pontos=pts, bitola=pos.phi, aco=pos.aco, uso="estribo", marca=pos.numero, quantidade=m.quantidade,
                          tipo="estribo", comprimento_cm=pos.comprimento, arcos=[], esquematico=True))
            w, lado, diag, cauda = (str(round(v)) for v in medidas)
            em_cima = m.onde == "cima"
            yb = y0 + (v1 - v0) * g if em_cima else y0
            self._centrado(w, x + largura / 2, yb + 0.07 if em_cima else yb + 0.06)
            d.texto(pdt.N_TEXTOS, lado, (x + largura + 0.08, (pts[3][1] + pts[4][1]) / 2 - T / 2), T)
            p, q = pts[4], pts[5]
            d.texto(pdt.N_TEXTOS, diag, ((p[0] + q[0]) / 2 + 0.12, (p[1] + q[1]) / 2 + (-0.05 - T if em_cima else 0.05)), T)
            t = pts[0]
            d.texto(pdt.N_TEXTOS, cauda, (max(pts[0][0], pts[-1][0]) + 0.08,
                                          t[1] + (0.0 if em_cima else -T)), T)
            palavras = pdt.comprimento_linha([str(m.quantidade), f"N{pos.numero}", pdt.palavras_bitola(pos.phi),
                                              f"C/{texto_bitola(m.espacamento_cm)}", f"C={pos.comprimento}"])
            centro = max(x + largura / 2, x - 0.3 + palavras / 2)
            self._chamada(m.quantidade, pos, centro, y0 - 0.12 - T, m.espacamento_cm)
        return centro + palavras / 2, y0 - 0.12 - T

    # --- pontas
    def _detalhes(self, topo: float) -> float:
        x, fundo = 0.75, topo
        for k, (ponta, nome) in enumerate(zip(self.a.pontas, ("DETALHE INICIAL", "DETALHE FINAL"))):
            largura, baixo = self._detalhe(ponta, nome, x, topo, k == 1)
            x += largura + 1.2
            fundo = min(fundo, baixo)
        alca = getattr(getattr(self.a, "icamento", None), "dispositivo", None)      # a nervura do painel π leva as dele
        if alca is not None:
            _direita, baixo = al.detalhe(self.d, alca, self.altura, x + 0.6, topo)
            fundo = min(fundo, baixo)
        return fundo

    def _detalhe(self, ponta, nome: str, x0: float, topo: float, final: bool) -> tuple[float, float]:
        d, k, cob = self.d, self.k, self.c.cobrimento
        dente = ponta.dados.dente
        maior = max(x.perna_cm for x in (ponta.tirante, ponta.costura, ponta.adicionais) if x) / 100.0
        visto = min(maior + 0.45, self.comprimento * 0.6)
        L, H = visto * k, self.altura * k

        def X(s):                                       # da ponta da peça para dentro
            return x0 + (L - s * k if final else s * k)
        d.texto(pdt.N_INDICACAO, nome, (x0, topo - SUB), SUB)
        y = topo - SUB - 2.0
        base = y - H
        c = dente[0] if dente else 0.0
        fundo = (self.altura - dente[1]) if dente else 0.0
        # contorno com a linha de quebra
        q = QUEBRA if not final else -QUEBRA
        xq, ym = X(visto), base + H / 2
        d.poli(N_CONTORNO, [(xq, base), (X(c), base), (X(c), base + fundo * k), (X(0.0), base + fundo * k), (X(0.0), y), (xq, y)]
               if dente else [(xq, base), (X(0.0), base), (X(0.0), y), (xq, y)])
        d.poli(N_CONTORNO, [(xq, base - 0.15), (xq, ym - 0.12), (xq - q, ym - 0.05), (xq + q, ym + 0.05), (xq, ym + 0.12),
                            (xq, y + 0.15)])
        # laços dentro da peça e o número deles
        lacos = [(ponta.costura, "costura", 0.0), (ponta.tirante, "tirante", 0.0)]
        if ponta.adicionais:
            lacos.append((ponta.adicionais, "adicionais", c))
        medidas = medidas_dos_estribos(ponta, cob, self.estribo_ate, self.c.acima)
        posicoes, usados = posicoes_da_ponta(ponta, self.pos, medidas), []
        for laco, chave, desde in lacos:
            pos = posicoes[chave]
            fim = X(desde + cob + laco.perna_cm / 100.0)
            for v in laco.y:
                d.linha(N_DENTRO, (X(desde + cob), base + v * k), (fim, base + v * k))
            t = f"N{pos.numero}"
            yy = base + (laco.y[0] + laco.y[-1]) / 2 * k - T / 2
            while any(abs(yy - o) < T + 0.03 for o in usados):
                yy -= 0.05
            usados.append(yy)
            d.texto(pdt.N_TEXTOS, t, (fim + 0.1 if not final else fim - 0.1 - pdt.largura(t), yy), T)
        # alturas da costura, do lado da ponta
        ys = ponta.costura.y
        lado = (1.0, 0.0) if final else (-1.0, 0.0)
        xc = X(0.0)
        pontos = [0.0, ys[0]] + ([ys[1]] if len(ys) > 1 else [])
        for i, (v0, v1) in enumerate(itertools.pairwise(pontos)):
            p, r = (xc, base + v0 * k), (xc, base + v1 * k)
            medida = texto_bitola(round((v1 - v0) * 100, 1))
            if i == 0 and pdt.largura(medida) > (v1 - v0) * k - 0.1:
                medida = str(round((v1 - v0) * 100))    # no limite do vão da cota: sem o milímetro
            d.cota(p, r, lado, medida, afastamento=0.55 + 0.6 * i,
                   fora="b" if i else "a", origem=0.9 if i else None)
        # estribos do trecho: a cota de cada região com a chamada em cima
        regioes = [(ponta.estribos, "estribos")] + ([(ponta.suspensao, "suspensao")] if ponta.suspensao else [])
        yl = y + 0.4
        for i, (v, chave) in enumerate(regioes):
            pos = posicoes[chave]
            xa, xb = sorted((X(v.s0), X(v.s1)))
            with d.no_conjunto(f"N{pos.numero}"):
                d.linha(pdt.N_TEXTOS, (xa - 0.12, yl), (xb + 0.12, yl))
                for xx in (xa, xb):
                    d.linha(pdt.N_TEXTOS, (xx, yl - 0.2), (xx, yl + 0.2))
                    d.circulo(pdt.N_TEXTOS, (xx, yl), pdt.R_BARRA)
                t = f"({round((v.s1 - v.s0) * 100)})"
                fora = (i == 0) != final                # a primeira região escreve para fora da peça
                d.texto(pdt.N_TEXTOS, t, (xa - 0.18 - pdt.largura(t) if fora else xb + 0.18, yl + 0.06), T)
                t = f"{v.quantidade} N{pos.numero} C/{texto_bitola(v.espacamento_cm)}"
                xm, ych = (xa + xb) / 2, yl + (0.95 if i == 0 else 0.55)
                ate = xm + (pdt.largura(t) + 0.15) * (-1.0 if final else 1.0)
                d.poli(pdt.N_TEXTOS, [(xm, yl), (xm, ych), (ate, ych)])
                d.texto(pdt.N_TEXTOS, t, (min(xm, ate) + 0.08, ych + 0.06), T)
        # formas: os laços embaixo, os estribos ao lado
        yy, direita = base - 0.4 - _projecao(ponta.costura), x0 + L + (1.1 if final else 0.0)
        for laco, chave, _desde in lacos:
            pos = posicoes[chave]
            yy, xd = self._laco(x0 + 0.35, yy, laco, pos, final)
            direita = max(direita, xd)
        fundo_1 = yy
        xe, topo_e = direita + 1.0, y + 0.1
        for v, chave in regioes:
            b, a = medidas[chave]
            xd, f = self._estribo(xe, topo_e, b, a, posicoes[chave], v.quantidade, None)
            direita, topo_e = max(direita, xd), f - 0.55
            fundo_1 = min(fundo_1, f)
        return direita - x0, fundo_1

    def _laco(self, x: float, y: float, laco, pos, final: bool) -> tuple[float, float]:
        """O laço em perspectiva: as duas pernas paralelas e a largura a 45° na ponta da peça. Devolve (y seguinte, direita)."""
        d = self.d
        w = _projecao(laco)
        L, vezes = laco.perna_cm / d.E, self._conta(laco.camadas) if self.vezes > 1 else f"{laco.camadas}x1" if laco.camadas > 1 else "1"
        if final:
            pts = [(x, y), (x + L, y), (x + L + w, y + w), (x + w, y + w)]
        else:
            pts = [(x + w + L, y + w), (x + w, y + w), (x, y), (x + L, y)]
        with d.no_conjunto(f"N{pos.numero}"):
            d.ferro(Ferro(pontos=pts, bitola=pos.phi, aco=pos.aco, marca=pos.numero, quantidade=laco.camadas * self.vezes,
                          tipo="generico", comprimento_cm=pos.comprimento, arcos=[], esquematico=True))
            t = str(laco.largura_cm)
            meio = (x + L + w / 2 if final else x + w / 2, y + w / 2)
            d.texto(pdt.N_TEXTOS, t, (meio[0] + 0.12, meio[1] - T) if final else (meio[0] - 0.08 - pdt.largura(t), meio[1] + 0.02), T)
            self._centrado(str(laco.perna_cm), x + L / 2, y - 0.08 - T)
            self._chamada(0, pos, x + L / 2 + 0.2, y - 0.08 - T - LINHA_TEXTO, prefixo=vezes)
            palavras = pdt.comprimento_linha([vezes, f"N{pos.numero}", pdt.palavras_bitola(pos.phi),
                                              f"C={pos.comprimento}"])
        return y - 0.08 - T - LINHA_TEXTO - 0.95, max(x + L + w, x + L / 2 + 0.2 + palavras / 2)


# --- formas -----------------------------------------------------------------------------------------
def medidas_dos_estribos(ponta, cob: float, estribo_ate: float, acima: float = 0.0) -> dict:
    """{«estribos» e «suspensao»: (largura, altura) externas em cm}. `acima`: o que o estribo sobe na capa, em m."""
    bw_ponta, bw_viga = (_cm(b - 2 * cob) for b in ponta.larguras_dos_estribos)
    h, dente = _cm(estribo_ate - 2 * cob), ponta.dados.dente
    return {"estribos": (bw_ponta, _cm(dente[1] + acima - 2 * cob) if dente else h), "suspensao": (bw_viga, h)}


def posicoes_da_ponta(ponta, pos: Posicoes, medidas: dict) -> dict[str, Posicao]:
    """A posição de cada armadura da ponta, na ordem da leitura: os laços e depois os estribos."""
    saida = {}
    for chave in ("costura", "tirante", "adicionais", "estribos", "suspensao"):
        x = getattr(ponta, chave)
        if x is None:
            continue
        if chave in medidas:
            b, a = medidas[chave]
            saida[chave] = pos(x.phi, comprimento_do_estribo(b, a, x.phi), "estribo", b, a)
        else:
            saida[chave] = pos(x.phi, x.comprimento_cm, "laco", x.perna_cm, x.largura_cm)
    return saida


def lugares_dos_verticais(ponta) -> dict[str, list[float]]:
    """m da ponta da peça a cada estribo da ponta e da suspensão."""
    cob, v, saida = ponta.dados.cobrimento, ponta.estribos, {}
    saida["estribos"] = [max(s, cob) for s in _ao_longo(v.s0, v.s1, v.quantidade)]
    if (v := ponta.suspensao) is not None:
        recuo = cob if ponta.dados.dente else 0.0           # a suspensão começa na face do rebaixo, com o cobrimento
        saida["suspensao"] = [v.s0 + recuo + v.espacamento_cm / 100.0 * i for i in range(v.quantidade)]
    return saida


def _ao_longo(s0: float, s1: float, n: int) -> list[float]:
    """As posições de `n` estribos iguais no trecho, a meio passo das pontas dele, para duas faixas vizinhas não porem dois no
    mesmo lugar."""
    return [s0 + (s1 - s0) * (i + 0.5) / n for i in range(n)]


def _projecao(laco) -> float:
    return LACO * min(laco.largura_cm / 15.0, 1.4)


def _raio(phi: float) -> float:
    """cm, raio interno da dobra a 90° (tabela 9.1): 2,5φ e, a partir de ø 20, 4φ."""
    return (4.0 if phi >= 20.0 else 2.5) * phi / 10.0


def _dobrada(x0, x1, y, e, f, em_cima) -> list:
    """A barra com as dobras para dentro da peça."""
    sinal = -1.0 if em_cima else 1.0
    pts = [(x0, y), (x1, y)]
    if e:
        pts.insert(0, (x0, y + sinal * e))
    if f:
        pts.append((x1, y + sinal * f))
    return pts


def _traco_ponto(d, x: float, y1: float, y0: float) -> None:
    y = y1
    while y > y0:
        d.linha(pdt.N_INDICACAO, (x, y), (x, max(y - 0.4, y0)))
        if y - 0.55 > y0:
            d.linha(pdt.N_INDICACAO, (x, y - 0.5), (x, max(y - 0.55, y0)))
        y -= 0.65


def _sem_repetidos(pontos: list) -> list:
    return [p for k, p in enumerate(pontos) if k == 0 or math.dist(p, pontos[k - 1]) > 1e-9]


def _borda(contorno, v: float, sinal: float, folga: float) -> float:
    """O u da face da seção mais para fora entre v ± folga, do lado `sinal`."""
    us = []
    for w in (v - folga, v, v + folga):
        for (ua, va_), (ub, vb) in zip(contorno, (*contorno[1:], contorno[0])):
            if min(va_, vb) - 1e-9 <= w <= max(va_, vb) + 1e-9:
                us += [ua, ub] if abs(vb - va_) < 1e-9 else [ua + (ub - ua) * (w - va_) / (vb - va_)]
    return max(us) if sinal > 0 else min(us)


def pos_medidas(c, m) -> tuple[int, int]:
    """(largura, altura) externas, cm, do estribo retangular da mesa."""
    s = c.secao
    mesa, reta = (s.cima, s.h_cima) if m.onde == "cima" else (s.baixo, s.h_baixo)
    return _cm(mesa[1] - mesa[0] - 2 * c.cobrimento), _cm(reta - 2 * c.cobrimento)


def _linha_da_mesa(c, onde: str) -> tuple[list, tuple]:
    """(pontos do estribo da mesa na seção, em m; medidas em cm). Com mísula: cauda, diagonal, lado, base, lado, diagonal e cauda,
    cruzando na alma; senão, o retângulo fechado."""
    s, cob = c.secao, c.cobrimento
    em_cima = onde == "cima"
    mesa, reta, misula = (s.cima, s.h_cima, s.misula_cima) if em_cima else (s.baixo, s.h_baixo, s.misula_baixo)

    def v(y):                                           # y desde a face da mesa
        return s.h - y if em_cima else y
    if not pv.mesa_com_misula(s, onde):
        u0, u1 = mesa[0] + cob, mesa[1] - cob
        pts = [(u0, v(cob)), (u1, v(cob)), (u1, v(reta - cob)), (u0, v(reta - cob)), (u0, v(cob))]
        return pts, ((u1 - u0) * 100, (reta - 2 * cob) * 100)
    u0, u1, a0, a1 = mesa[0] + cob, mesa[1] - cob, s.alma[0] + cob, s.alma[1] - cob
    # a diagonal acompanha a mísula com o cobrimento medido na perpendicular a ela, e não sobe além do encontro com a alma (D-3703)
    tang = misula / max(s.alma[0] - mesa[0], 1e-6)
    lado = max(reta + tang * cob - cob * math.hypot(1.0, tang), cob + 0.02)
    no = min(reta + misula, lado + tang * (a1 - u0))
    pts = [(a1, no + CAUDA_CM / 100), (a1, no), (u0, lado), (u0, cob), (u1, cob), (u1, lado), (a0, no), (a0, no + CAUDA_CM / 100)]
    diag = math.dist(pts[1], pts[2])
    return [(u, v(y)) for u, y in pts], ((u1 - u0) * 100, (lado - cob) * 100, diag * 100, CAUDA_CM)


def _comprimento_da_mesa(c, m) -> int:
    if not pv.mesa_com_misula(c.secao, m.onde):
        return comprimento_do_estribo(*pos_medidas(c, m), m.phi)
    _pts, (w, lado, diag, cauda) = _linha_da_mesa(c, m.onde)
    return round(w) + 2 * (round(lado) + round(diag) + round(cauda))
