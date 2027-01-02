"""Os cortes em 1:5 e os detalhes típicos da laje de steel deck (AS.9j), no padrão de montagem do escritório: fôrma, fixações, tampa da onda, contenção
do concreto com a cinta, pinos, tela e barras. Medidas em mm, com o zero na face de cima da mesa. As fixações são as típicas de montagem. A contenção, a cinta, a
tampa da onda e a capa da emenda de topo são as dos modelos de steel deck do escritório no Tekla (AS.2z6, D-4588). Sem Qt."""
from __future__ import annotations

import math

import numpy as np
from shapely.geometry import LineString, Polygon

from estructo.aco import armadura_laje_mista as al
from estructo.aco import carga_concentrada_deck as cc
from estructo.aplicacoes import metalica_steel_deck as dk
from estructo.aplicacoes import metalica_viga_mista as vm
from estructo.aplicacoes import metalica_vistas as mv
from estructo.aplicacoes.metalica_folha import (
    COTA_1,
    COTA_2,
    LIGACOES,
    N_CHAPA,
    N_CONCRETO,
    N_FURO,
    N_MARCA,
    N_OCULTA,
    N_PERFIL,
    N_QUADRO,
    N_SOLDA,
    N_SUBTITULO,
    _documento,
    _Folha,
    _mm,
    _tracejar,
)
from estructo.desenho import simbolos_metalica as sm
from estructo.geometria import vista_de_solidos as vs
from estructo.modelo import fechamentos as fc
from estructo.modelo import perfis_metalicos as pf
from estructo.modelo import vigas_mistas as mistas

ESCALA = 5
MEIO = 300.0                 # mm de laje de cada lado do apoio
BALANCO_INTEIRO = 330.0      # mm: o balanço maior sai interrompido
ALMA = 190.0                 # mm da viga mostrados abaixo da mesa
ABA, LABIO = 50.0, 29.0      # da contenção do concreto: a aba embaixo da fôrma e o lábio de cima, dobrado a 45° para dentro
CINTA, PE_DA_CINTA = 50.0, 50.0             # mm: a largura da cinta, que desce a 45° do lábio até a fôrma, e o pé dela
TAMPA = 25.0                 # mm da aba da tampa da onda em cima da fôrma
CAPA = 50.0                  # mm da capa na emenda de topo, da mesma chapa da fôrma
FUROU = 12.7                 # mm: a maior mesa que o parafuso autoperfurante atravessa
LINHA_DO_TEXTO = 3.3         # mm de papel
NA_VIGA = ('PFS 12-24x1.1/2"', "CAB. LENTILHA")
NA_CHAPA = 'PFS 1/4"-14x1"'
CADA_ONDA = ("01x CADA ONDA,", "MÁX. 300 mm")
NOTA = "Fixações típicas de montagem (PFS: parafuso autoperfurante); conferir com o fornecedor da fôrma."


# --- peças ----------------------------------------------------------------------------------------------------------
def onda(produto, a: float, b: float) -> list[tuple[float, float]]:
    """A chapa cortada de través entre `a` e `b`, com a costura entre duas chapas em x = 0 e os vincos das mesas."""
    p, hf = mistas.passo_da_nervura(produto) * 1000, produto.altura * 1000
    ondas = max(1, round(produto.util * 1000 / p))
    alta, rampa = produto.crista * 1000, produto.rampa * 1000
    baixa = p - alta - 2 * rampa
    pontos = []
    for k in range(math.floor(a / p) - 1, math.ceil(b / p) + 1):
        x = k * p
        pontos += [(x - 9, 0.0), (x, 11.0), (x + 9, 0.0)] if k % ondas == 0 else [(x - 14, 0.0), (x - 12, 6.0), (x + 12, 6.0), (x + 14, 0.0)]
        c = x + p / 2
        pontos += [(x + baixa / 2, 0.0), (x + baixa / 2 + rampa, hf), (c - 13, hf), (c - 11, hf - 8), (c + 11, hf - 8), (c + 13, hf), (x + p - baixa / 2 - rampa, hf),
                   (x + p - baixa / 2, 0.0)]
    return list(LineString(pontos).intersection(Polygon([(a, -1), (b, -1), (b, hf + 1), (a, hf + 1)])).coords)


def ondas_no_corte(produto, chapas, t: float, a: float, b: float) -> list[list[tuple[float, float]]]:
    """As chapas cortadas entre `a` e `b` (mm), com o zero em `t` (m) da face e cada onda no lugar dela."""
    saida = []
    for c in sorted(chapas, key=lambda c: c.de):
        de, ate, fase = (1000 * (k - t) for k in (c.de, c.ate, c.fase))
        if min(ate, b) - max(de, a) > 1.0:
            saida.append([(u + fase, v) for u, v in onda(produto, max(de, a) - fase, min(ate, b) - fase)])
    return saida


def _baixa_perto(x: al.DaArea, chapas, t: float) -> float:
    """O meio da onda baixa mais perto de `t`, em mm a partir dele."""
    p = mistas.passo_da_nervura(x.produto)
    c = next((c for c in chapas if c.de <= t <= c.ate), chapas[0])
    return -1000 * ((t - c.fase + p / 2) % p - p / 2)


def _ao_longo(f: _Folha, produto, a: float, b: float, subir: float = 0.0, tracejada: bool = False) -> None:
    """A chapa vista ao longo das nervuras: a mesa de baixo, a de cima e os vincos."""
    hf = produto.altura * 1000
    for v in (0.0, 6.0, hf - 8, hf):
        f.reta(N_CHAPA, (a, v + subir), (b, v + subir), not tracejada or v in (0.0, hf))


def _grossa(f: _Folha, pontos, e: float = 1.2) -> None:
    """A chapa fina em linha grossa."""
    f.prim(N_CHAPA, "Polilinha", [f.p(q) for q in LineString(pontos).buffer(e, cap_style="flat", join_style="mitre").exterior.coords[:-1]], fechada=True)


def _quebra(f: _Folha, x: float, y0: float, y1: float) -> None:
    m = (y0 + y1) / 2
    f.prim(N_QUADRO, "Polilinha", [f.p(q) for q in ((x, y0 - 12), (x, m - 9), (x - 8, m - 4), (x + 8, m + 4), (x, m + 9), (x, y1 + 12))])


def _pfs(f: _Folha, x: float, y: float, compr: float, d: float = 5.5, giro: float = 0.0) -> None:
    """O parafuso autoperfurante, com a cabeça em (x, y) e a ponta para baixo; `giro` em graus."""
    c, s = math.cos(math.radians(giro)), math.sin(math.radians(giro))

    def q(u, v):
        return x + c * u - s * v, y + s * u + c * v
    f.anel(N_FURO, [q(*k) for k in ((-7, 0), (7, 0), (7, 1.5), (4, 1.5), (4, 6), (-4, 6), (-4, 1.5), (-7, 1.5))])
    f.anel(N_FURO, [q(*k) for k in ((-d / 2, 0), (d / 2, 0), (d / 2, -compr + 5), (0, -compr), (-d / 2, -compr + 5))])
    for k in range(1, int((compr - 6) / 4)):
        f.reta(N_FURO, q(-d / 2, -4.0 * k - 1), q(d / 2, -4.0 * k + 1))


def _nota(f: _Folha, textos, alvo, onde, lado: float) -> None:
    """A chamada com o texto em `onde` (mm de papel a partir do zero do corte), a linha na altura da primeira linha e a seta no alvo (mm da peça)."""
    x, y, desde = f.x0 + onde[0] * f.mm, f.y0 + onde[1] * f.mm, len(f.objetos)
    for k, t in enumerate(textos):
        f.texto(N_MARCA, t, (x, y - k * LINHA_DO_TEXTO * f.mm), alinhar="esquerda" if lado > 0 else "direita")
    cotovelo = (x - lado * 3.0 * f.mm, y)
    f.prim(N_MARCA, "Linha", [(x - lado * 0.8 * f.mm, y), cotovelo])
    mv.seta_cheia(f, N_MARCA, cotovelo, f.p(alvo))
    f.juntar(mv.MARCA, desde)


def _viga(f: _Folha, peca, marca: str, x: float, nome: float = 18.0) -> float:
    """A viga embaixo da laje, tracejada e interrompida na alma. Devolve a meia largura da mesa."""
    if not peca.perfil:                                                      # viga de concreto
        b, h = peca.b * 1000, min(peca.h * 1000, ALMA)
        mv.hachura(f, [(x - b / 2, -h), (x + b / 2, -h), (x + b / 2, 0.0), (x - b / 2, 0.0)], "Concreto", 0.6)
        f.texto(N_MARCA, f"{marca}  {_mm(peca.b * 100)}×{_mm(peca.h * 100)}", (f.p((x, 0))[0], f.p((0, -h))[1] - 3.0 * f.mm))
        return b / 2
    perfil = pf.perfil(peca.perfil)
    contorno = Polygon([(x + u * 1000, v * 1000 - perfil.h / 2) for u, v in pf.contorno(perfil)])
    fundo = -min(ALMA, perfil.h + 1.0)
    visto = contorno.intersection(Polygon([(x - 500, fundo), (x + 500, fundo), (x + 500, 1), (x - 500, 1)]))
    for parte in getattr(visto, "geoms", [visto]):
        borda = list(parte.exterior.coords)
        for a, b in zip(borda, borda[1:]):
            if not (abs(a[1] - fundo) < 1e-6 and abs(b[1] - fundo) < 1e-6 and perfil.h > ALMA):
                _tracejar(f, N_OCULTA if math.dist(a, b) < 12 else N_PERFIL, f.p(a), f.p(b), (2.2, 0.9))
    if perfil.h > ALMA:
        f.reta(N_QUADRO, (x - 28, fundo - 10), (x + 28, fundo + 10))
    f.texto(N_MARCA, f"{marca}  {perfil.nome}", f.p((x + nome, max(fundo + 60, -perfil.h / 2))), alinhar="esquerda")
    return perfil.b / 2


def _na_mesa(peca) -> tuple[str, ...]:
    """Como a fôrma prende na mesa: a mesa grossa não se fura, pede solda bujão."""
    if not peca.perfil:
        return "FIXADOR A PÓLVORA", *CADA_ONDA
    return ("SOLDA BUJÃO", *CADA_ONDA) if pf.perfil(peca.perfil).tf > FUROU else (*NA_VIGA, *CADA_ONDA)


def _prender(f: _Folha, peca, xs, y: float = 3.0) -> None:
    for x in xs:
        if peca.perfil and pf.perfil(peca.perfil).tf > FUROU:
            f.anel(N_SOLDA, [(x - 9, 0.0), (x + 9, 0.0), (x + 6, 4.0), (x - 6, 4.0)])
        else:
            _pfs(f, x, y, 38.0 if peca.perfil else 25.0)


def _longe(candidatos, pinos) -> float:
    return max(candidatos, key=lambda x: min((abs(x - p) for p in pinos), default=0.0) if pinos else 0.0)


def pe_da_cinta(linhas, ht: float, hf: float) -> float:
    """mm da borda ao pé da cinta, com a chapa cortada de través e a borda no zero: a 45°, ou mais deitada até o pé caber na onda alta."""
    altas = [sorted((-a[0], -b[0])) for linha in linhas for a, b in zip(linha, linha[1:]) if min(a[1], b[1]) > hf - 8.5 and a != b]
    juntas: list[list[float]] = []
    for a, b in sorted(altas):
        if juntas and a <= juntas[-1][1] + 1e-6:
            juntas[-1][1] = max(b, juntas[-1][1])
        else:
            juntas.append([a, b])
    return min((max(a, ht - hf) for a, b in juntas if max(a, ht - hf) + PE_DA_CINTA <= b + 1.0), default=ht - hf)


# --- cortes ---------------------------------------------------------------------------------------------------------
class _Corte:
    """Um corte em curso: a folha com o zero no eixo da viga e o que é da laje dele."""

    def __init__(self, f: _Folha, o, x: al.DaArea) -> None:
        self.f, self.o, self.x, self.produto = f, o, x, x.produto
        self.ht, self.hf = x.valores["laje"] * 1000, x.produto.altura * 1000
        self.alto = self.ht / ESCALA                                         # mm de papel, a face de cima da laje

    def concreto(self, a: float, b: float, quebra=(True, True)) -> None:
        self.f.reta(N_CONCRETO, (a, self.ht), (b, self.ht))
        for x, sim in ((a, quebra[0]), (b, quebra[1])):
            if sim:
                _quebra(self.f, x, 0.0, self.ht)

    def altura(self, a: float) -> None:
        self.f.cadeia([0.0, self.hf, self.ht], lambda v: (a, v), (-1.0, 0.0), COTA_1)
        self.f.medida((a, 0.0), (a, self.ht), (-1.0, 0.0), COTA_2)

    def tela(self, trechos, alvo: float, de_traves: bool = False, chamar: float | None = None) -> float:
        """O fio no plano e os de frente, e as barras da carga concentrada. `de_traves`: o corte atravessa as nervuras. `chamar`: a face direita do corte
        em que a chamada delas cabe. Devolve a altura."""
        self._distribuicao(trechos, de_traves, chamar)
        f, x = self.f, self.x
        y = self.ht - x.cobrimento * 1000 - 4.0
        malha = al.TELAS_Q[x.tela][1] * 10
        for a, b in trechos:
            f.prim(N_FURO, "Linha", [f.p((a, y)), f.p((b, y))])
            for k in range(int((b - a - 40) / malha) + 1):
                f.prim(N_FURO, "Círculo", [f.p((a + 20 + k * malha, y - 3.0))], raio=2.2 / 1000)
        _nota(f, [f"TELA {x.tela}"], (alvo, y), (alvo / ESCALA, self.alto + 9.0), -1.0)
        return y

    def _distribuicao(self, trechos, de_traves: bool, chamar: float | None) -> None:
        f, b = self.f, self.x.distribuicao                                    # AS.9i
        if b is None:
            return
        y, r = self.hf + cc.SOBRE_A_FORMA * 1000 + b.phi / 2, b.phi / 2
        for p, q in trechos:
            if de_traves:
                f.anel(mv.N_CHUMBADOR, [(p, y - r), (q, y - r), (q, y + r), (p, y + r)])
                continue
            for k in range(int((q - p - 60) / (b.passo * 1000)) + 1):
                f.prim(mv.N_CHUMBADOR, "Círculo", [f.p((q - 30 - k * b.passo * 1000, y))], raio=r / 1000)
        if chamar is not None:
            fim = trechos[-1][1] - (0.0 if de_traves else 30.0)
            _nota(f, ["DISTRIBUIÇÃO", f"ø{dk._bitola(b.phi)} c/{_mm(b.passo * 100)}"], (fim, y), (chamar / ESCALA + 8.0, y / ESCALA), 1.0)

    def barra(self, barra, a: float, b: float, y: float, onde: float, interrompida=None) -> None:
        z, (p, q) = y - 9.0, (a, b)
        for u, v in ([(p, interrompida[0]), (interrompida[1], q)] if interrompida else [(p, q)]):
            f = self.f
            f.anel(mv.N_CHUMBADOR, [(u, z - barra.phi / 2), (v, z - barra.phi / 2), (v, z + barra.phi / 2), (u, z + barra.phi / 2)])
        _nota(self.f, [dk.texto_da_barra(self.x, barra)], (onde * ESCALA - 8.0, z), (onde, self.alto + 9.0), 1.0)

    def pinos(self, ident: str, eixo: float = 0.0, lado: float = 1.0) -> list[float]:
        """Os pinos com cabeça da viga, com o eixo dela em `eixo` (mm), tracejados dentro do concreto. `lado`: -1 quando o corte olha para o começo da
        área. Devolve onde estão. A viga comum a duas áreas pode ter os pinos na outra."""
        f, x = self.f, self.x
        t = min((t for t in mistas.trechos(self.o.edificio)[0] if t.apoio.id == ident and t.linhas), key=lambda t: t.macro_id != x.macro.id, default=None)
        meu = next((a for a in x.face.paralelas if a.id == ident), None)
        if t is None or t.macro_id != x.macro.id and not (t.ao_longo and meu):
            return []
        us = t.na_secao
        if t.macro_id != x.macro.id:                                          # medidos na outra área, que pode correr ao contrário
            origem, outra = x.face.no_espaco(0.0, 0.0, 0.0), self._face(t)
            para_t = x.face.no_espaco(1.0, 0.0, 0.0) - origem
            us = [float((outra.no_espaco(*p, 0.0) - origem) @ para_t) - meu.s for p in t.pontos(outra)[:t.linha]]
        xs, d, h = sorted(eixo + lado * u * 1000 for u in us), t.d * 1000, t.hcs * 1000
        cabeca, alta = (v * 1000 for v in mistas.CABECAS[t.d])
        for u in xs:
            f.anel(mv.N_CHUMBADOR, [(u - cabeca / 2, h - alta), (u + cabeca / 2, h - alta), (u + cabeca / 2, h), (u - cabeca / 2, h)])
            for s in (-d / 2, d / 2):
                mv.reta_tracejada(f, mv.N_CHUMBADOR, (u + s, 0.0), (u + s, h - alta), (1.8, 0.7))
            f.anel(mv.N_CHUMBADOR, [(u - d / 2 - 4, 0.0), (u + d / 2 + 4, 0.0), (u + d / 2 + 4, 7.0), (u - d / 2 - 4, 7.0)])
        _nota(f, [f"{len(xs)} × " * (len(xs) > 1) + f"PINO ø{x.valores['conector_d']} × {_mm(h)}", "+ ANEL CERÂMICO"], (xs[0] - 3, h - alta - 12), (min(-8.0, xs[0] / ESCALA - 4.0), self.alto + 15.0), -1.0)
        return xs

    def _face(self, t):
        from estructo.modelo import cargas_steel_deck as csd
        return next(fs[t.face] for c, _v, fs in csd.horizontais(self.o.edificio) if c.id == t.macro_id)

    def forma(self, a: float, meia: float = 0.0, ate: float = 1e9, y: float = 0.0) -> None:
        """A chamada da fôrma, por baixo dela. `meia`: a meia largura do apoio, que o texto não pode cruzar; `ate`: onde ele acaba, em mm de papel;
        `y`: a altura da chapa ali."""
        _nota(self.f, [f"FÔRMA {self.produto.nome.upper()}, {self.x.valores['espessura']}"], (a - 35, y), (min(a / ESCALA - (18.0 if meia > 80 else 10.0), ate - 38.0), -5.5), 1.0)

    def contencao(self, x: float, direita: float, tampa: bool, na_viga: bool, peca=None, pe: float = 0.0) -> None:
        """A contenção do concreto na borda em `x`, a cinta e as chamadas, à direita. `pe`: mm da borda ao pé da cinta; 0: com ela a 45°."""
        f, ht, hf = self.f, self.ht, self.hf
        pe = pe or ht - hf
        meio = LABIO / 2 / math.sqrt(2)
        _grossa(f, [(x - ABA, -1.2), (x, -1.2), (x, ht), (x - 2 * meio, ht - 2 * meio)])
        col = x / ESCALA + direita
        pontos = [(x - 3.0, ht - 0.5), (x - pe, hf + 2.5), (x - pe - PE_DA_CINTA, hf + 2.5)]
        f.prim(N_CHAPA, "Polilinha", [f.p(q) for q in pontos])
        _pfs(f, x - meio - 2.0, ht - meio + 2.0, 25.0, 6.3, 45.0)
        _pfs(f, x - pe - PE_DA_CINTA / 2, hf + 2.5, 25.0, 6.3)
        u = 0.55
        notas = [([f"CINTA METÁLICA {_mm(CINTA)} mm", "01x A CADA 550 mm"], (x - 3.0 - u * (pe - 3.0), ht - 0.5 - u * (ht - hf - 3.0)), self.alto + 14.0),
                 ([NA_CHAPA, "01x CADA PONTA DE CINTA"], (x - meio, ht - meio + 6.0), self.alto + 5.0),
                 (["CONTENÇÃO DE CONCRETO", f"H={_mm(ht)}, ABA {_mm(ABA)},", f"LÁBIO {_mm(LABIO)} A 45°"], (x + 1, 0.70 * ht), self.alto - 4.5)]
        if tampa:
            _grossa(f, [(x - 4, 3.0), (x - 4, hf + 1.0), (x - 4 - TAMPA, hf + 1.0)], 0.8)
            _pfs(f, x - 17, hf + 2.0, 25.0, 6.3)
            notas.append(([f"TAMPA DA ONDA {_mm(TAMPA)}x{_mm(hf)}", NA_CHAPA, "01x CADA ONDA"], (x - 3, 0.6 * hf), self.alto - 14.5))
        if na_viga:
            _prender(f, peca, (x - ABA / 2,))
        else:
            _pfs(f, x - ABA / 2, 3.0, 25.0, 6.3)
        notas.append((_na_mesa(peca) if na_viga else (NA_CHAPA, "01x CADA ONDA BAIXA"), (x - ABA / 2 + 2, -16.0), -5.5))
        livre = math.inf                                                      # de cima para baixo, sem uma encostar na outra
        for textos, alvo, y in notas:
            y = min(y, livre)
            _nota(f, textos, alvo, (col, y), 1.0)
            livre = y - len(textos) * LINHA_DO_TEXTO - 1.2


def cortes(o, todas):
    """Os cortes de cada tipo de laje, com as fixações."""
    f = _Folha(ESCALA)
    tipos: dict[tuple, list[al.DaArea]] = {}
    for x in todas:
        tipos.setdefault((x.produto.nome, x.valores["laje"], x.tela, x.phi, x.passo, x.valores["viga_mista"], x.valores["conector_d"], x.valores["conector_h"],
                          x.valores["conector_linha"], x.valores["conector_linha_ao_longo"],
                          tuple(sorted({(a.phi, a.passo) for a in x.apoios if a.balanco})), x.distribuicao and (x.distribuicao.phi, x.distribuicao.passo)), []).append(x)
    y = 0.0
    for xs in tipos.values():
        nomes = ", ".join(dict.fromkeys(a.macro.nome for a in xs))
        f.em(0.0, 0.0)
        f.sublinhado(f"CORTES DA LAJE DE STEEL DECK - {nomes}", (0.0, y), "", vm.TITULO_DETALHE_MM, vm.N_TITULO)
        y = _do_tipo(f, o, xs, y - 16.0 * f.mm) - 20.0 * f.mm
    f.texto(N_QUADRO, NOTA, (0.0, y + 8.0 * f.mm), alinhar="esquerda")
    return _documento(f, dk.CORTES, LIGACOES, 997)


def _do_tipo(f: _Folha, o, xs, y: float) -> float:
    """Os cortes do tipo, três por fila; cada um sai da primeira área que o tem. Devolve o fundo."""
    fundo, x0 = y, 0.0
    for k, corte in enumerate(_do_mesmo_tipo(o, xs)):
        if k and k % 3 == 0:
            y, x0 = fundo - 12.0 * f.mm, 0.0
        caixa = _um_corte(f, o, corte, x0, y)
        fundo, x0 = min(fundo, caixa[1]), caixa[2] + 12.0 * f.mm
    return fundo


def _do_mesmo_tipo(o, xs) -> list[tuple]:
    return [c for c in (_apoio_interno(xs), _ponta(xs), _ao_lado(o, xs), _paralela(o, xs), _emenda(o, xs)) if c]


def _um_corte(f: _Folha, o, corte, x0: float, y: float) -> tuple:
    titulo, x, fazer, esquerda = corte
    desde, c = len(f.objetos), _Corte(f, o, x)
    f.em(x0 + (esquerda / ESCALA + 26.0) * f.mm, y - (c.alto + 27.0) * f.mm)
    fazer(c)
    caixa = f.caixa(f.objetos[desde:])
    f.sublinhado(titulo, (min(caixa[0], x0 + 3.0 * f.mm), y), f"1:{ESCALA}")
    return caixa


def avulsos(o, todas, nova=lambda: _Folha(ESCALA)) -> list[tuple[str, _Folha]]:
    """AS.2z7: cada corte e cada detalhe típico sozinho, [(título, folha)], para a biblioteca de detalhes típicos. `nova`: faz a folha de cada um."""
    saida = []
    for corte in _do_mesmo_tipo(o, todas):
        _um_corte(f := nova(), o, corte, 0.0, 0.0)
        saida.append((corte[0].split(" - ")[1], f))
    for titulo, fazer in _tipicos(o, todas):
        fazer(f := nova(), 0.0, 0.0)
        saida.append((titulo, f))
    return saida


def _apoio_interno(xs):
    x = next((x for x in xs if dk._apoio_de_dentro(x) is not None), None)
    if x is None:
        return None
    a = dk._apoio_de_dentro(x)

    def fazer(c: _Corte) -> None:
        peca = a.peca(c.o.edificio)[0]
        meia = _viga(c.f, peca, a.nome, 0.0)
        _ao_longo(c.f, c.produto, -MEIO, MEIO)
        _apoiado(c, a, peca, meia, MEIO)
        c.concreto(-MEIO, MEIO)
        y = c.tela([(-MEIO + 15, MEIO - 15)], -MEIO + 60, chamar=MEIO)
        barra = next((b for b in x.apoios if b.nome == a.nome), None)
        if barra is not None:
            c.barra(barra, max(-MEIO + 15, -barra.antes * 1000), min(MEIO - 15, barra.depois * 1000), y, 14.0)
        c.altura(-MEIO)
        c.forma(-MEIO + 60, meia)
    return "CORTE A - APOIO INTERNO", x, fazer, MEIO


def _apoiado(c: _Corte, a, peca, meia: float, direita: float, texto: float = -14.0) -> None:
    """Os pinos e os parafusos dos dois lados da alma."""
    pinos = c.pinos(a.id)
    u = min(meia - 14.0, _longe((meia - 14.0, meia / 2), pinos) if pinos else meia - 14.0)
    _prender(c.f, peca, (-u, u) if direita > u + 20 else (-u,))
    _nota(c.f, _na_mesa(peca), (-u - 1, -14.0), (texto if peca.perfil else min(texto, -meia / ESCALA - 4.0), -12.0), -1.0)


def _ponta(xs):
    x = max((x for x in xs if dk.ponta_livre(x) and x.face.donos), key=lambda x: round(dk._balanco(x, dk.ponta_livre(x)), 3), default=None)
    if x is None:
        return None
    fim, ls = dk.ponta_livre(x) == "fim", float(x.face.s[-1])
    a = (max if fim else min)(x.face.donos, key=lambda a: a.s)
    alem = (ls - a.s if fim else a.s) * 1000

    def fazer(c: _Corte) -> None:
        f, peca = c.f, a.peca(c.o.edificio)[0]
        borda = min(alem, BALANCO_INTEIRO)
        meio = (88.0, 100.0) if alem > BALANCO_INTEIRO else None
        meia = _viga(f, peca, a.nome, 0.0, borda + 8.0 if 10.0 < borda < 150.0 else 18.0)       # além da linha da cota
        for p, q in ([(-MEIO, meio[0]), (meio[1], borda)] if meio else [(-MEIO, borda)]):
            _ao_longo(f, c.produto, p, q)
            c.concreto(p, q, (True, q < borda))
        _apoiado(c, a, peca, meia, borda - ABA)
        y = c.tela([(-MEIO + 15, meio[0]), (meio[1], borda - 25)] if meio else [(-MEIO + 15, borda - 25)], -MEIO + 60)
        barra = next((b for b in x.apoios if b.nome == a.nome and b.balanco), None)
        if barra is not None:
            c.barra(barra, max(-MEIO + 15, -(barra.antes if fim else barra.depois) * 1000), min(borda - 25, (barra.depois if fim else barra.antes) * 1000) if not meio else borda - 25,
                    y, 8.0, meio)
        c.contencao(borda, max(6.0, (meia - borda) / ESCALA + 5.0), True, borda - ABA < meia, peca)
        if abs(alem) > 1:
            f.medida((0.0, 0.0), (borda, 0.0), (0.0, -1.0), 21.0, _mm(abs(alem)))
        c.altura(-MEIO)
        c.forma(-MEIO + 60, meia)
    return "CORTE B - BORDA NA PONTA DAS CHAPAS", x, fazer, MEIO


def _ao_lado(o, xs):
    livres = [x for x in xs if dk.lado_livre(x)]
    if not livres:
        return None
    x = next((x for x in livres if dk._na_onda_baixa(x, dk.lado_livre(x))), livres[0])
    esq = -1.5 * mistas.passo_da_nervura(x.produto) * 1000 - 60
    # no começo da área a borda é uma costura; no fim, a onda para onde a chapa foi cortada
    lt, no_fim = x.face.regiao.bounds[2], dk.lado_livre(x) == "fim"

    def fazer(c: _Corte) -> None:
        f = c.f
        v = dk._viga_da_borda(o, x)
        meia = _viga(f, v[0], v[0].nome, -v[1]) if v else 0.0
        linhas = ondas_no_corte(c.produto, [mistas.Onda(0.0, lt, 0.0)], lt, esq, 0.0) if no_fim else [onda(c.produto, esq, 0.0)]
        for linha in linhas:
            f.prim(N_CHAPA, "Polilinha", [f.p(q) for q in linha])
        presa = bool(v) and -v[1] - meia < -ABA / 2 and 8.0 - ABA / 2 < meia - v[1]     # a contenção cai na mesa da viga
        if v:
            lado = 1.0 if no_fim else -1.0
            pinos = [lado * (u + v[1]) for u in c.pinos(v[0].id, -v[1], lado)]
            fixar = sorted(lado * u - v[1] for u in _na_onda(c, x, v[0], [mistas.Onda(0.0, lt, 0.0)], lt - v[1] if no_fim else v[1], pinos))
            fixar = [u for u in fixar if esq < u < -ABA - 10.0]
            if fixar and not presa:
                _prender(f, v[0], fixar)
                _nota(f, _na_mesa(v[0]), (fixar[0] - 1, -14.0), (fixar[0] / ESCALA - 6.0, -12.0), -1.0)
        c.concreto(esq, 0.0, (True, False))
        c.tela([(esq + 15, -25.0)], esq + 40, True)
        c.contencao(0.0, max(10.0, (meia - v[1]) / ESCALA + 5.0) if v and not v[0].perfil else 10.0, False, presa, v[0] if v else None, pe_da_cinta(linhas, c.ht, c.hf))
        c.altura(esq)
        c.forma(esq + 60, ate=(-v[1] - meia) / ESCALA - 5.0 if v else 1e9, y=c.hf)
    return "CORTE C - BORDA AO LONGO DAS CHAPAS", x, fazer, -esq


def _paralela(o, xs):
    def dos_lados(viga, chapas) -> list[float]:
        """A laje de cada lado da viga; na borda comum a duas áreas, ela segue na vizinha, se for igual."""
        return [min(MEIO, d * 1000) for d in (viga.s - min(c.de for c in chapas), max(c.ate for c in chapas) - viga.s)]
    achadas = []
    for x in xs:
        for barra in (a for a in x.apoios if a.paralela):
            viga = next(a for a in x.face.paralelas if a.nome == barra.nome)
            chapas = mistas.ondas_na_viga(o.edificio, x.macro, x.numero, viga)
            if min(dos_lados(viga, chapas)) > ABA:                            # com laje de outro tipo de um lado, este corte não a mostraria
                achadas.append((x, barra, viga, chapas))
    if not achadas:
        return None
    x, barra, viga, chapas = max(achadas, key=lambda v: min(dos_lados(*v[2:])))

    def fazer(c: _Corte) -> None:
        f, peca = c.f, viga.peca(c.o.edificio)[0]
        esq, direita = dos_lados(viga, chapas)
        _viga(f, peca, viga.nome, 0.0)
        for linha in ondas_no_corte(c.produto, chapas, viga.s, -esq, direita):
            f.prim(N_CHAPA, "Polilinha", [f.p(q) for q in linha])
        fixar = _na_onda(c, x, peca, chapas, viga.s, c.pinos(viga.id))
        if fixar:
            _prender(f, peca, fixar)
            _nota(f, _na_mesa(peca), (fixar[0] - 1, -14.0), (min(-14.0, fixar[0] / ESCALA - 6.0), -12.0), -1.0)
        c.concreto(-esq, direita)
        y = c.tela([(-esq + 15, direita - 15)], -esq + (60 if esq == MEIO else 20), True, direita)
        c.barra(barra, max(-esq + 15, -barra.antes * 1000), min(direita - 15, barra.depois * 1000), y, 14.0)
        c.altura(-esq)
        c.forma(-esq + 60, ate=-4.0)
    return "CORTE D - VIGA AO LONGO DAS CHAPAS", x, fazer, MEIO


def _na_onda(c: _Corte, x: al.DaArea, peca, chapas, t: float, pinos) -> list[float]:
    """Onde a chapa prende na mesa da viga ao longo dela: na parte plana da onda baixa, longe da costura e dos pinos. Uma de cada lado, se couberem."""
    meia = (pf.perfil(peca.perfil).b if peca.perfil else peca.b * 1000) / 2 - 10.0
    meio, plana = _baixa_perto(x, chapas, t), mistas.baixa(x.produto) * 500 - 10.0
    livres = [meio + k for k in (-plana, plana, -32.0, 32.0, -24.0, 24.0) if abs(meio + k) <= meia and all(abs(meio + k - p) >= 22.0 for p in pinos)]
    return sorted({q[0] for lado in (-1, 1) if (q := [k for k in livres if lado * (k - meio) > 0])})


def emenda(o, x: al.DaArea):
    """(o apoio, mm da chapa de cá além do eixo dele, mm da chapa de lá aquém) da primeira emenda das chapas, ou None."""
    chapas = [c for c in fc.paginar(o.edificio, x.macro).chapas if c.face == x.numero]
    for c in chapas:
        fim = max(q[1] for q in c.contorno)
        d = next((d for d in chapas if d.fiada == c.fiada + 1 and abs(d.t0 - c.t0) < 1e-6), None)
        if d is not None and x.face.donos:
            comeca = min(q[1] for q in d.contorno)
            a = min(x.face.donos, key=lambda a: abs(a.s - (fim + comeca) / 2))
            if comeca - 1e-6 <= a.s <= fim + 1e-6:
                return a, (fim - a.s) * 1000, (a.s - comeca) * 1000
    return None


def _emenda(o, xs):
    achada = next(((x, e) for x in xs if (e := emenda(o, x))), None)
    if achada is None:
        return None
    x, (a, de_ca, de_la) = achada

    def fazer(c: _Corte) -> None:
        f, peca = c.f, a.peca(c.o.edificio)[0]
        de_topo = de_ca + de_la < 1.0
        meia = _viga(f, peca, a.nome, 0.0, (CAPA / 2 if de_topo else de_ca) + 12.0)
        _ao_longo(f, c.produto, -MEIO, de_ca)
        _ao_longo(f, c.produto, -de_la, MEIO, 0.0 if de_topo else 2.0)
        if de_topo:
            for v in (0.0, c.hf):
                _grossa(f, [(-CAPA / 2, v + 2.5), (CAPA / 2, v + 2.5)], 0.8)
        for u, s in ((-CAPA / 2, 2.5), (CAPA / 2, 2.5), (0.0, 0.0)) if de_topo else ((de_ca, 0.0), (-de_la, 2.0)):
            _grossa(f, [(u, s), (u, c.hf + s)], 0.6)
        _apoiado(c, a, peca, meia, MEIO, -max(de_la, CAPA / 2) / ESCALA - 4.0)
        c.concreto(-MEIO, MEIO)
        y = c.tela([(-MEIO + 15, MEIO - 15)], -MEIO + 60, chamar=MEIO)
        if (barra := next((b for b in x.apoios if b.nome == a.nome), None)) is not None:
            c.barra(barra, max(-MEIO + 15, -barra.antes * 1000), min(MEIO - 15, barra.depois * 1000), y, 14.0)
        f.cadeia([-CAPA / 2, CAPA / 2] if de_topo else [-de_la, 0.0, de_ca], lambda v: (v, 0.0), (0.0, -1.0), 21.0)
        alem = CAPA / 2 if de_topo else de_ca
        _nota(f, [f"CAPA DE {_mm(CAPA)} mm", "DA CHAPA DA FÔRMA"] if de_topo else ["TRANSPASSE DAS CHAPAS"], (alem, 0.25 * c.hf), (alem / ESCALA + 8.0, -8.0), 1.0)
        c.altura(-MEIO)
        c.forma(-MEIO + 60, meia)
    return "CORTE E - EMENDA DE TOPO DAS CHAPAS" if de_ca + de_la < 1.0 else "CORTE E - TRANSPASSE DAS CHAPAS", x, fazer, MEIO


# --- a seção da chapa, no quadro da planta ---------------------------------------------------------------------------
def secao_da_chapa(f: _Folha, x: al.DaArea, x0: float, y: float, escala: int = 10) -> float:
    """A chapa inteira de través, com as medidas. `y`: o alto do título, em m. Devolve o fundo."""
    produto, mm = x.produto, f.mm
    util, hf, p = produto.util * 1000, produto.altura * 1000, mistas.passo_da_nervura(produto) * 1000
    k = f.escala / escala
    f.texto(N_SUBTITULO, f"FÔRMA {produto.nome.upper()}", (x0, y), altura_mm=vm.SUBTITULO_MM, alinhar="esquerda")
    f.em(x0 + 4.0 * mm, y - 18.0 * mm - hf * k / 1000, k)
    f.prim(N_CHAPA, "Polilinha", [f.p(q) for q in onda(produto, 0.0, util)])
    n = round(util / p)
    f.medida((0.0, hf), (util, hf), (0.0, 1.0), 5.0)
    f.cadeia([0.0, *(p * (i + 0.5) for i in range(n)), util], lambda v: (v, hf), (0.0, 1.0), 2.5)
    pe = p - produto.crista * 1000 - 2 * produto.rampa * 1000                # a nervura, em cima da viga
    f.cadeia([pe / 2, p - pe / 2, p + pe / 2], lambda v: (v, 0.0), (0.0, -1.0), 2.5)
    f.medida((util, 0.0), (util, hf), (1.0, 0.0), 2.5)
    f.texto(N_MARCA, f"GALVANIZADA, {x.valores['espessura']}", (f.p((util, 0))[0] + 9.0 * mm, f.p((0, hf / 2))[1]), alinhar="esquerda")
    fundo = f.p((0, 0))[1] - 14.0 * mm
    f.em(0.0, 0.0)
    return fundo


# --- detalhes típicos -----------------------------------------------------------------------------------------------
def tipicos(o, todas):
    """A perspectiva da viga mista, a solda do pino, a costura das chapas e o recorte no pilar, com os perfis da obra."""
    f = _Folha(ESCALA)
    f.sublinhado("DETALHES TÍPICOS DA LAJE DE STEEL DECK", (0.0, 0.0), "", vm.TITULO_DETALHE_MM, vm.N_TITULO)
    x0 = 0.0
    for _titulo, fazer in _tipicos(o, todas):
        fazer(f, x0, -16.0 * f.mm)
        x0 = f.caixa()[2] + 16.0 * f.mm
    f.em(0.0, 0.0)
    f.texto(N_QUADRO, NOTA, (0.0, f.caixa()[1] - 8.0 * f.mm), alinhar="esquerda")
    return _documento(f, dk.TIPICOS, LIGACOES, 996)


def _tipicos(o, todas) -> list[tuple]:
    """[(título, desenho(folha, x0, y))] dos que a obra tem."""
    x = next((x for x in todas if x.valores["viga_mista"] and dk._apoio_de_dentro(x) is not None), todas[0])
    de_aco = [a for a in x.face.donos if a.peca(o.edificio)[0].perfil]
    a = next((a for a in (dk._apoio_de_dentro(x), *de_aco) if a in de_aco), None)
    saida = []
    if a is not None:
        peca = a.peca(o.edificio)[0]
        saida.append(("VIGA MISTA" if x.valores["viga_mista"] else "LAJE MISTA", lambda f, x0, y: _perspectiva(f, x, peca, x0, y)))
        if x.valores["viga_mista"]:
            saida.append(("FIXAÇÃO DO PINO", lambda f, x0, y: _solda_do_pino(f, o, x, a, x0, y)))
        com_ponta, com_lado = (next((k for k in todas if livre(k)), None) for livre in (dk.ponta_livre, dk.lado_livre))
        if (da_borda := com_ponta or com_lado) is not None:
            saida.append(("BORDA DA LAJE", lambda f, x0, y: _bordas(f, da_borda, peca, x0, y, com_ponta is not None, com_lado is not None)))
    saida.append(("COSTURA DAS CHAPAS", lambda f, x0, y: _costura(f, x, x0, y)))
    pilar = next((k for p in o.edificio.pilares for k in p.lances if k.perfil), None)
    if pilar is not None:
        saida.append(("FÔRMA NO PILAR", lambda f, x0, y: _no_pilar(f, x, pilar, x0, y)))
    return saida


def _cilindro(cx: float, cy: float, d: float, z0: float, z1: float) -> vs.Corpo:
    return vs.prisma([(cx + d / 2 * math.cos(math.pi * k / 8), cy + d / 2 * math.sin(math.pi * k / 8)) for k in range(16)], z0, z1, tipo="pino")


def _solidos(x: al.DaArea, perfil) -> tuple[list, dict]:
    """A viga ao longo de X, as chapas ao longo de Y, o concreto recuado para a tela, a fôrma e os pinos aparecerem; e os pontos das chamadas."""
    produto, ht = x.produto, x.valores["laje"] * 1000
    hf, p = produto.altura * 1000, mistas.passo_da_nervura(produto) * 1000
    compr, frente, fundo, corte = 3.5 * p, -perfil.b / 2 - 40, 700.0, 330.0
    em_x = np.array([[0.0, 0.0, 1.0], [1.0, 0.0, 0.0], [0.0, 1.0, 0.0]])                      # o contorno (y, z) levado ao longo de x
    em_y = np.array([[1.0, 0.0, 0.0], [0.0, 0.0, 1.0], [0.0, 1.0, 0.0]])                      # o contorno (x, z) levado ao longo de y
    zero = np.zeros(3)
    corpos = [vs.prisma([(u * 1000, v * 1000 - perfil.h / 2) for u, v in pf.contorno(perfil)], -60.0, compr + 60, em_x, zero, tipo="viga")]
    linha = [(u + p / 2, v) for u, v in onda(produto, -p / 2, compr - p / 2)]
    chapa = [*linha, *[(u, v + 2.0) for u, v in linha[::-1]]]
    corpos.append(vs.prisma(chapa, frente, fundo, em_y, zero, tipo="chapa"))
    corpos.append(vs.prisma([*[(u, v + 2.5) for u, v in linha], (compr, ht), (0.0, ht)], corte, fundo, em_y, zero, tipo="concreto"))
    z, fio = ht - x.cobrimento * 1000 - 4, 5.0
    malha = al.TELAS_Q[x.tela][1] * 10
    for k in range(int((compr - 40) / malha) + 1):
        corpos.append(vs.prisma([(20 + k * malha, z), (20 + k * malha + fio, z), (20 + k * malha + fio, z + fio), (20 + k * malha, z + fio)], frente + 40, corte + 60, em_y, zero, tipo="tela"))
    for k in range(int((corte - frente - 60) / malha) + 1):
        c = frente + 60 + k * malha
        corpos.append(vs.prisma([(c, z - fio), (c + fio, z - fio), (c + fio, z), (c, z)], -20.0, compr + 20, em_x, zero, tipo="tela"))
    d, h = _pino(x)
    centros = [k * p + p / 2 for k in range(4) if k * p + p / 2 < compr] if x.valores["viga_mista"] else []
    for u in centros:
        cabeca, alta = (v * 1000 for v in mistas.CABECAS[d])
        corpos += [_cilindro(u, 0.0, d * 1000, 0.0, h * 1000 - alta), _cilindro(u, 0.0, cabeca, h * 1000 - alta, h * 1000)]
    return corpos, {"concreto": (0.55 * compr, (corte + fundo) / 2, ht), "tela": (20 + malha / 2, frente + 60, z), "viga": (0.75 * compr, -perfil.b / 2, -perfil.h + 5),
                    "chapa": (compr - p / 2, frente, hf), "pino": (centros[-1] if centros else 0.0, 0.0, h * 1000)}


def _pino(x: al.DaArea) -> tuple[float, float]:
    from estructo.modelo import conjuntos_metalicos as cj
    return cj.PINOS[x.valores["conector_d"]], x.valores["conector_h"]


def _vista(f: _Folha, corpos, pontos: dict, x0: float, y: float, de_onde) -> tuple:
    """Os corpos em 1:10, com o alto em `y`. Devolve (os pontos das chamadas na vista, o mesmo em mm de papel, esquerda, direita e topo em mm de papel)."""
    az, el = (math.radians(v) for v in de_onde)
    para = np.array([math.cos(el) * math.cos(az), math.cos(el) * math.sin(az), math.sin(el)])
    direita = np.array([-math.sin(az), math.cos(az), 0.0])
    cima = np.cross(para, direita)
    ls = vs.perspectiva(corpos, direita, cima)
    k = 0.5                                                                  # 1:10
    xs, ys = [q[0] for v in ls for q in (v.a, v.b)], [q[1] for v in ls for q in (v.a, v.b)]
    f.em(x0 + 44.0 * f.mm - min(xs) * k / 1000, y - 22.0 * f.mm - max(ys) * k / 1000, k)
    nivel = {"viga": N_PERFIL, "chapa": N_CHAPA, "borda": N_PERFIL, "concreto": N_CONCRETO, "tela": N_FURO, "parafuso": N_FURO, "pino": mv.N_CHUMBADOR}
    for v in ls:
        f.reta(nivel[v.corpo.tipo], v.a, v.b)
    na_vista = {n: (float(np.array(q) @ direita), float(np.array(q) @ cima)) for n, q in pontos.items()}
    em = {n: (q[0] * k / ESCALA, q[1] * k / ESCALA) for n, q in na_vista.items()}
    return na_vista, em, min(xs) * k / ESCALA, max(xs) * k / ESCALA, max(ys) * k / ESCALA


def _perspectiva(f: _Folha, x: al.DaArea, peca, x0: float, y: float) -> float:
    corpos, pontos = _solidos(x, pf.perfil(peca.perfil))
    na_vista, em, esq, dire, topo = _vista(f, corpos, pontos, x0, y, (-62.0, 32.0))
    f.sublinhado("LAJE MISTA" if not x.valores["viga_mista"] else "VIGA MISTA", (x0, y), "1:10")

    def nota(nome, textos, onde, lado):
        _nota(f, textos, na_vista[nome], onde, lado)
    pf_nome = pf.perfil(peca.perfil).nome
    nota("concreto", [f"CONCRETO C{x.valores['fck']:g}", f"H={_mm(x.valores['laje'] * 1000)}"], (em["concreto"][0] - 20.0, topo + 6.0), -1.0)
    nota("tela", [f"TELA {x.tela}"], (min(em["tela"][0] - 14.0, esq - 2.0), em["tela"][1] + 8.0), -1.0)
    nota("viga", [f"VIGA {pf_nome}"], (em["viga"][0] - 14.0, em["viga"][1] - 9.0), -1.0)
    nota("chapa", [f"FÔRMA {x.produto.nome.upper()}", x.valores["espessura"]], (dire + 6.0, em["chapa"][1] - 4.0), 1.0)
    if x.valores["viga_mista"]:
        d, h = _pino(x)
        nota("pino", ["PINO COM CABEÇA", f"ø{x.valores['conector_d']} × {_mm(h * 1000)}"], (dire + 6.0, em["pino"][1] + 14.0), 1.0)
    return f.caixa()[2]


def _solidos_da_borda(x: al.DaArea, perfil, ponta: bool, lado: bool) -> tuple[list, dict]:
    """O canto da laje antes da concretagem: as chapas ao longo de Y, com a ponta delas em y = 0 e a borda ao longo delas em x = 0."""
    produto, ht = x.produto, x.valores["laje"] * 1000
    hf, p = produto.altura * 1000, mistas.passo_da_nervura(produto) * 1000
    compr, fundo, b, g, zero = 3.0 * p, 760.0, perfil.b, LABIO / math.sqrt(2), np.zeros(3)
    em_x = np.array([[0.0, 0.0, 1.0], [1.0, 0.0, 0.0], [0.0, 1.0, 0.0]])                      # o contorno (y, z) levado ao longo de x
    em_y = np.array([[1.0, 0.0, 0.0], [0.0, 0.0, 1.0], [0.0, 1.0, 0.0]])                      # o contorno (x, z) levado ao longo de y

    def dobrada(pontos, a, c, R, tipo):
        return vs.prisma(list(LineString(pontos).buffer(0.9, cap_style="flat", join_style="mitre").exterior.coords)[:-1], a, c, R, zero, tipo=tipo)
    contorno = [(b / 2 + u * 1000, v * 1000 - perfil.h / 2 - 2.5) for u, v in pf.contorno(perfil)]
    linha = onda(produto, 0.0, compr)
    corpos = [vs.prisma([*linha, *[(u, v + 2.0) for u, v in linha[::-1]]], 6.0 if ponta else 0.0, fundo, em_y, zero, tipo="chapa")]
    contencao = [(ABA, -1.2), (0.0, -1.2), (0.0, ht), (g, ht - g)]
    pe = {True: ht - hf, False: pe_da_cinta([[(-u, v) for u, v in linha[::-1]]], ht, hf)}
    pontos, altas = {"chapa": (2.5 * p, fundo, hf)}, [(k + 0.5) * p for k in range(3)]

    def cinta(c: float, R, na_ponta: bool) -> None:
        d = pe[na_ponta]
        corpos.append(dobrada([(2.5, ht + 0.5), (d, hf + 4.0), (d + PE_DA_CINTA, hf + 4.0)], c - CINTA / 2, c + CINTA / 2, R, "borda"))
        for (u, v), n in (((d + PE_DA_CINTA / 2, hf + 5.0), (0.0, 1.0)), ((g / 2 + 2.5, ht - g / 2 + 2.5), (0.7071, 0.7071))):
            eixo = R @ np.array([n[0], n[1], 0.0])
            ao_longo = R @ np.array([0.0, 0.0, 1.0])
            giro = np.column_stack([ao_longo, np.cross(eixo, ao_longo), eixo])
            corpos.append(vs.prisma([(7 * math.cos(math.pi * k / 4), 7 * math.sin(math.pi * k / 4)) for k in range(8)], 0.0, 6.0, giro, R @ np.array([u, v, c]), tipo="parafuso"))
    if ponta:
        corpos += [vs.prisma(contorno, b + 2.0 if lado else -60.0, compr + 60.0, em_x, zero, tipo="viga"), dobrada(contencao, 0.0, compr, em_x, "borda"),
                   dobrada([(3.5, 2.0), (3.5, hf + 3.2), (3.5 + TAMPA, hf + 3.2)], 4.0, compr, em_x, "chapa")]
        for c in altas[1 if lado else 0::2]:
            cinta(c, em_x, True)
        pontos |= {"tampa": (2.0 * p - 35.0, 5.0, 0.6 * hf), "cinta": (altas[1 if lado else 0], 0.5 * (ht - hf), (ht + hf) / 2), "contencao": (compr, 0.0, 0.85 * ht), "viga": (compr + 60.0, b / 2, -0.6 * perfil.h)}
    if lado:
        corpos += [vs.prisma(contorno, -0.0 if ponta else -60.0, fundo + 60.0, em_y, zero, tipo="viga"), dobrada(contencao, 2.0 if ponta else 0.0, fundo, em_y, "borda")]
        for c in (200.0, 200.0 + 500.0):
            cinta(c, em_y, False)
        if not ponta:
            pontos |= {"cinta": (0.5 * pe[False], 200.0, (ht + hf) / 2), "contencao": (0.0, fundo, 0.85 * ht), "viga": (b / 2, fundo + 60.0, -0.6 * perfil.h)}
    z, fio, malha = ht - x.cobrimento * 1000 - 4, 5.0, al.TELAS_Q[x.tela][1] * 10
    de = 30.0
    for k in range(int((compr - de) / malha) + 1):
        c = de + k * malha
        corpos.append(vs.prisma([(c, z), (c + fio, z), (c + fio, z + fio), (c, z + fio)], de, fundo + 40.0, em_y, zero, tipo="tela"))
    for k in range(int((fundo - de) / malha) + 1):
        c = de + k * malha
        corpos.append(vs.prisma([(c, z - fio), (c + fio, z - fio), (c + fio, z), (c, z)], de, compr + 40.0, em_x, zero, tipo="tela"))
    pontos["tela"] = (compr + 20.0, de + malha * int((fundo - de) / malha), z)
    if x.valores["viga_mista"]:
        d, h = _pino(x)
        cabeca, alta = (v * 1000 for v in mistas.CABECAS[d])
        dentro = min(b / 2, mistas.baixa(produto) * 500 - 15.0)
        onde = ([(k * p + 30.0, max(b / 2, 40.0)) for k in range(1, 3)] if ponta else []) + ([(dentro, v) for v in (b + 60.0, b + 60.0 + 400.0) if v < fundo - 40.0] if lado else [])
        for u, v in onde:
            corpos += [_cilindro(u, v, d * 1000, 0.0, h * 1000 - alta), _cilindro(u, v, cabeca, h * 1000 - alta, h * 1000)]
    return corpos, pontos


def _bordas(f: _Folha, x: al.DaArea, peca, x0: float, y: float, ponta: bool, lado: bool) -> float:
    """AS.2z6: a contenção, a cinta e a tampa da onda vistas de dentro da laje, antes da concretagem."""
    perfil = pf.perfil(peca.perfil)
    corpos, pontos = _solidos_da_borda(x, perfil, ponta, lado)
    na_vista, em, esq, dire, topo = _vista(f, corpos, pontos, x0, y, (38.0, 36.0))
    f.sublinhado("CANTO DA LAJE, ANTES DA CONCRETAGEM" if ponta and lado else "BORDA DA LAJE, ANTES DA CONCRETAGEM", (x0, y), "1:10")
    textos = {"cinta": [f"CINTA METÁLICA {_mm(CINTA)} mm", "01x A CADA 550 mm"], "contencao": ["CONTENÇÃO DE CONCRETO"], "tampa": ["TAMPA DA ONDA", "NA PONTA DAS CHAPAS"],
              "viga": [f"VIGA {perfil.nome}"], "chapa": [f"FÔRMA {x.produto.nome.upper()}", x.valores["espessura"]], "tela": [f"TELA {x.tela}"]}
    for lado_, xs in ((-1.0, [n for n in pontos if em[n][0] < (esq + dire) / 2]), (1.0, [n for n in pontos if em[n][0] >= (esq + dire) / 2])):
        xs.sort(key=lambda n: -em[n][1])
        antes = None
        for n in xs:                                         # em coluna, sem um texto em cima do outro
            alto = em[n][1] + 4.0 if antes is None else min(em[n][1] + 4.0, antes - 10.0)
            _nota(f, textos[n], na_vista[n], (esq - 4.0 if lado_ < 0 else dire + 6.0, alto), lado_)
            antes = alto
    return f.caixa()[2]


def _solda_do_pino(f: _Folha, o, x: al.DaArea, a, x0: float, y: float) -> float:
    """O pino soldado à mesa através da fôrma, com o anel cerâmico."""
    c = _Corte(f, o, x)
    f.em(x0 + 34.0 * f.mm, y - (c.alto + 27.0) * f.mm)
    peca, m = a.peca(o.edificio)[0], 150.0
    _viga(f, peca, a.nome, 0.0)
    _ao_longo(f, c.produto, -m, m)
    c.concreto(-m, m)
    xs = c.pinos(a.id) or [0.0]
    d = _pino(x)[0] * 1000
    alvo = f.p((xs[-1] + d / 2, 2.0))
    f.solda(N_SOLDA, alvo, (f.x0 + 36.0 * f.mm, f.y0 - 9.0 * f.mm),
            sm.solda(sm.lado("Pino", tamanho=f"ø{x.valores['conector_d']}"), obra=True, cauda="SOLDA DE PINO,\nAWS D1.1"))
    f.sublinhado("FIXAÇÃO DO PINO", (x0, y), f"1:{ESCALA}")
    return f.caixa()[2]


def _costura(f: _Folha, x: al.DaArea, x0: float, y: float) -> float:
    """O encontro de duas chapas ao longo da nervura."""
    m = 0.62 * mistas.passo_da_nervura(x.produto) * 1000
    f.em(x0 + (m / ESCALA + 6.0) * f.mm, y - 44.0 * f.mm)
    pontos = onda(x.produto, -m, m)
    f.prim(N_CHAPA, "Polilinha", [f.p(q) for q in pontos])
    f.prim(N_CHAPA, "Polilinha", [f.p((u, v + 1.8)) for u, v in onda(x.produto, -9.0, 9.0)])
    hf = x.produto.altura * 1000
    for u in (-m, m):
        _quebra(f, u, 0.0, hf)
    _pfs(f, 4.5, 8.0, 19.0, 4.2, -50.0)
    _nota(f, ["PARAFUSO AUTOPERFURANTE", "4,2x19 mm, 01x CADA 300 mm"], (9.0, 13.0), (8.0, hf / ESCALA + 10.0), 1.0)
    _nota(f, [f"FÔRMA {x.produto.nome.upper()}"], (-0.42 * m, 0.0), (-14.0, -7.0), -1.0)
    f.sublinhado("COSTURA DAS CHAPAS", (x0, y), f"1:{ESCALA}")
    return f.caixa()[2]


def _no_pilar(f: _Folha, x: al.DaArea, pilar, x0: float, y: float) -> None:
    """A planta da fôrma recortada em volta do pilar, com o isopor entre o aço e o concreto."""
    perfil = pf.perfil(pilar.perfil)
    contorno = Polygon([(u * 1000, v * 1000) for u, v in pf.contorno(perfil)])
    isopor = contorno.buffer(20.0, join_style="mitre")
    if isopor.geom_type != "Polygon":
        return
    m = max(perfil.b, perfil.h) / 2 + 90
    k = min(1.0, 170.0 / m)
    f.em(x0 + m * k / 1000, y - 22.0 * f.mm - m * k / 1000, k)
    mv.hachura(f, list(isopor.exterior.coords)[:-1], "Diagonal", 0.6, [list(contorno.exterior.coords)[:-1]], N_QUADRO)
    f.anel(N_PERFIL, list(contorno.exterior.coords)[:-1])
    p, alta, rampa = (v * 1000 for v in (mistas.passo_da_nervura(x.produto), x.produto.crista, x.produto.rampa))
    for n in range(-math.ceil(m / p) - 1, math.ceil(m / p) + 2):
        for d in (alta / 2, alta / 2 + rampa, p - alta / 2 - rampa, p - alta / 2):
            u = n * p + d
            if abs(u) < m:
                resto = LineString([(u, -m), (u, m)]).difference(isopor)
                for g in getattr(resto, "geoms", [resto]):
                    f.reta(N_CHAPA, *g.coords)
    f.anel(N_CHAPA, [(-m, -m), (m, -m), (m, m), (-m, m)])
    fora = m * k / ESCALA + 8.0
    _nota(f, ["ISOPOR 20 mm", "EM VOLTA DO PILAR"], (perfil.b / 2 + 10, perfil.h / 2 - 5), (fora, 0.55 * m * k / ESCALA), 1.0)
    _nota(f, [f"PILAR {perfil.nome}"], (perfil.b / 2 - 6, -perfil.h / 2 + perfil.tf / 2), (fora, -0.25 * m * k / ESCALA), 1.0)
    _nota(f, ["FÔRMA RECORTADA"], (0.9 * m, -0.9 * m), (fora, -0.75 * m * k / ESCALA), 1.0)
    f.sublinhado("FÔRMA NO PILAR", (x0, y), f"1:{ESCALA if k == 1 else round(ESCALA / k)}")
