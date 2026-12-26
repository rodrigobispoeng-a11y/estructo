"""P.12e1a (pedido do Eng. Rodrigo, 23/12/2026: «detalhe de armadura igual ao TQS»): o detalhe do consolo no padrão da
referência comercial: elevação no pilar com as marcas dos cortes, o tirante e a costura em perspectiva, os cortes A-A
(armaduras) e B-B (almofada), as formas do estribo e da barra construtiva, a solda do tirante e a tabela de ferros.

A posição das peças e os comprimentos foram conferidos com desenhos gerados na versão atual da referência e com os exemplos
publicados no manual (D-2252). Unidades: m na entrada, cm de papel no desenho (`pilar_detalhe._Det`)."""
from __future__ import annotations

import math
from dataclasses import dataclass

from estructo.aplicacoes import pilar_detalhe as pd
from estructo.aplicacoes import viga_desenho as vd
from estructo.concreto.consolo import lb_detalhe, texto
from estructo.concreto.pino_consolo import PERNA
from estructo.desenho import documento as dd
from estructo.desenho import estilos_cota as ec
from estructo.desenho import ferros, tabela_aco
from estructo.desenho.ferros import texto_bitola
from estructo.desenho.fonte_romans import largura_do_texto
from estructo.modelo.elementos import DesenhoPlanta

ESCALA = 25                            # cortes e formas
ESCALA_ELEVACAO = 35                   # elevação, tirante e costura
PHI_CONSTRUTIVA = 6.3                  # mm: as duas barras do canto de baixo, da mísula à ponta
# os dois ganchos do estribo e os da costura (que também se sobrepõe num lado inteiro), cm, por bitola (D-2252)
GANCHOS = {6.3: 16, 8.0: 18, 10.0: 23, 12.5: 29}
VERDE = "#00C000"                      # bandeira do corte cheia
T_ELASTOMERO = 0.25                    # cm
VAO_DAS_FORMAS = 0.6                   # cm de papel entre as formas das duas construtivas dos consolos opostos
PASSO = 0.4                            # cm de papel entre as linhas de chamada


@dataclass(frozen=True)
class Item:
    """Uma posição do consolo: a peça, a bitola, a quantidade, o comprimento e as medidas da forma (cm)."""
    peca: str
    phi: float
    n: int
    comprimento: int
    medidas: tuple[int, ...]


def _cm(m: float) -> int:
    return int(round(100.0 * m + 1e-9))


def _agrupar(peca: str, phi: float, formas) -> list[Item]:
    """Peças de mesmas medidas numa posição só, na ordem em que aparecem."""
    vistos: dict[tuple, int] = {}
    for f in formas:
        vistos[f] = vistos.get(f, 0) + 1
    return [Item(peca, phi, n, f[0], f[1:]) for f, n in vistos.items()]


def itens(r) -> list[Item]:
    """As posições na ordem da referência: tirante, barra soldada, costura (de cima para baixo), estribos (da face para a
    ponta) e barra construtiva."""
    d = r.dados
    c, larg = d.cobrimento, _cm(d.b - 2 * d.cobrimento)
    lados = 2 if d.oposto else 1
    if d.oposto:                                           # D-3702: reto, de ponta a ponta, com a barra soldada nas duas
        reto = _cm(d.pilar + 2 * d.comprimento - 2 * c)
        lista = [Item("tirante", r.phi, r.n, reto, (reto,))]
    else:
        reto = math.ceil(100 * (d.pilar + d.comprimento - 2 * c) - r.phi / 10.0 - 1e-6)
        dobra = math.ceil(100 * r.lb_tir - 1e-6)
        lista = [Item("tirante", r.phi, r.n, reto + dobra, (reto, dobra))]
    lista.append(Item("solda", r.phi, lados, larg, (larg,)))
    lacos = []
    for y in r.y_costura:
        x = _comprimento_do_laco(r, y)
        lacos.append((2 * x + 3 * larg + GANCHOS[r.phi_cost], x, larg))
    lista += _agrupar("costura", r.phi_cost, lacos)
    dentro = _cm(d.b - 2 * c - 2 * r.phi_cost / 1000.0)
    estribos = []
    for x in r.x_estribos:
        alt = _cm(r.altura_estribo(x))
        estribos += [(2 * (dentro + alt) + GANCHOS[r.phi_transv], dentro, alt)] * lados
    lista += _agrupar("estribo", r.phi_transv, estribos)
    (_x0, _y0), (_x1, y1), (_x2, y2) = construtiva(r)
    incl, frente = _cm(math.dist((_x0, _y0), (_x1, y1))), _cm(y2 - y1)
    lista.append(Item("construtiva", PHI_CONSTRUTIVA, 2 * lados, incl + frente, (incl, frente)))
    if d.pino is not None:                                 # sempre por último, para as outras não mudarem de número
        reta, perna = _cm(embutimento(r) + d.pino.altura), _cm(PERNA)
        lista.append(Item("pino", d.pino.phi, lados, reta + perna, (reta, perna)))
    return lista


def _comprimento_do_laco(r, y: float) -> int:
    """cm, do laço da costura na altura `y`: da face de trás do pilar à ponta ou, no passante, de uma ponta à outra."""
    d = r.dados
    return _cm(d.pilar + 2 * r.fim_costura(y) if d.oposto else d.pilar - d.cobrimento + r.fim_costura(y))


def _antes(d) -> float:
    """m, do canto do desenho à face esquerda do pilar: o consolo da face oposta."""
    return d.comprimento if d.oposto else 0.0


def embutimento(r) -> float:
    """Do topo do consolo à dobra do pino (m), por cima do estribo, em centímetros inteiros (D-2976)."""
    d = r.dados
    base = d.h_misula * d.pino.x / d.comprimento
    return math.floor(100 * (d.h - base - d.cobrimento - r.phi_transv / 1000.0) + 1e-6) / 100.0


def construtiva(r) -> tuple[tuple[float, float], ...]:
    """O eixo da barra construtiva na elevação (m, da face e da base): da ponta para o pilar ao longo da mísula, com o
    comprimento da mísula mais 0,7·lb, e em pé na ponta."""
    d = r.dados
    tang = d.h_misula / d.comprimento
    incl = math.hypot(1.0, tang)
    eixo = d.cobrimento + PHI_CONSTRUTIVA / 2000.0
    x1 = d.comprimento - eixo
    comp = _cm(d.comprimento * incl + 0.7 * lb_detalhe(d.fck, PHI_CONSTRUTIVA)) / 100.0
    x0 = x1 - comp / incl
    return (x0, tang * x0 + eixo * incl), (x1, tang * x1 + eixo * incl), (x1, d.h - d.cobrimento)


class _Folha(pd._Det):
    """O detalhe com as peças que se repetem no consolo."""

    def cota_em(self, a, b, lado, valor: str, afastamento: float, fora: str = "b") -> None:
        self.cota(a, b, lado, valor, fora=fora, nivel=ec.NIVEL_COTAS, afastamento=afastamento)

    def cheia(self, pontos, nivel=vd.N_TEXTOS, cor: str = "") -> None:
        self._add(nivel, anotacao=DesenhoPlanta(tipo="Hachura", pontos=[self.pt(q) for q in pontos], cor=cor,
                                                padrao_hachura="Sólida", opacidade=1.0))

    def tracos(self, nivel, a, b, traco: float = 0.12, vao: float = 0.12) -> None:
        comp = math.dist(a, b)
        u = ((b[0] - a[0]) / comp, (b[1] - a[1]) / comp)
        t = 0.0
        while t < comp - 1e-9:
            f = min(t + traco, comp)
            self.linha(nivel, (a[0] + u[0] * t, a[1] + u[1] * t), (a[0] + u[0] * f, a[1] + u[1] * f))
            t += traco + vao

    def ao_centro(self, nivel, texto: str, c, h: float = pd.T, graus: float = 0.0) -> None:
        """Texto com o meio da base em `c`."""
        meia = largura_do_texto(texto, h * 10.0) / 20.0
        g = math.radians(graus)
        self.texto(nivel, texto, (c[0] - meia * math.cos(g), c[1] - meia * math.sin(g)), h, graus)

    def chamadas(self, numerados, x: float, y: float, quantidade: str = "") -> float:
        """Uma linha por posição; devolve a base da última. `quantidade`: como escrever a da peça, quando não é só o número."""
        for marca, item in numerados:
            with self.no_conjunto(f"N{marca}"):
                self.palavras(vd.N_TEXTOS_ARMACAO, [quantidade or str(item.n), f"N{marca}", f"ø {texto_bitola(item.phi)}",
                                                    f"C={item.comprimento}"], (x, y), pd.T)
            y -= PASSO
        return y + PASSO

    def marca_do_corte(self, x: float, y: float, letra: str, para_cima: bool) -> None:
        """Corte A: traço em pé com a bandeira cheia para o lado da vista, acima e abaixo do consolo."""
        s = 1.0 if para_cima else -1.0
        self.linha(vd.N_TEXTOS, (x, y), (x, y + s * 0.95))
        topo = y + s * 0.95
        ponta = [(x, topo), (x, topo - s * 0.4), (x + 0.38, topo - s * 0.2)]
        self.poli(vd.N_TEXTOS, ponta, fechada=True)
        self.cheia(ponta, cor=VERDE)
        self.texto(vd.N_TEXTOS, letra, (x + 0.27, y + (0.05 if para_cima else -0.25)), pd.T, 90.0)

    def marca_deitada(self, x: float, y: float, letra: str, para_a_direita: bool) -> None:
        """Corte B: traço deitado com a bandeira cheia para baixo na ponta de fora."""
        s = 1.0 if para_a_direita else -1.0
        self.linha(vd.N_TEXTOS, (x, y), (x + s * 0.95, y))
        fora = x + s * 0.95
        ponta = [(fora, y), (fora - s * 0.4, y), (fora - s * 0.2, y - 0.38)]
        self.poli(vd.N_TEXTOS, ponta, fechada=True)
        self.cheia(ponta, cor=VERDE)
        self.ao_centro(vd.N_TEXTOS, letra, (x + s * 0.2, y - 0.3))


def documento(r, vezes: int = 1) -> dd.DocumentoDesenho:
    """O desenho completo do consolo calculado (`concreto.consolo.ResultadoConsolo`). `vezes`: consolos iguais, que a tabela
    de ferros soma."""
    f = _Folha(ESCALA, ESCALA, pd.ESTILOS[pd.MODELO_LANCE])
    pos = list(enumerate(itens(r), 1))
    base = _elevacao(f, r)
    base = _tirante(f, r, pos, base - 0.9)
    base = _costura(f, pos, base - 0.9)
    if pos[-1][1].peca == "pino":
        base = _pino(f, pos[-1:], r.n % 2 == 1, base - 0.9)
    d = r.dados
    # as colunas da referência (6,0 e 10,6 cm da face esquerda do pilar); a peça grande empurra a coluna seguinte
    ponta_n2 = 0.6 + _e(pos[0][1].medidas[0] / 100.0) + 0.3 + 2.6
    coluna = max(6.0, _e(_antes(d) + d.pilar + d.comprimento) + 1.9, ponta_n2)
    _corte_a(f, r, pos, coluna)
    forma = f.sec(construtiva(r)[1][0] - construtiva(r)[0][0]) * 2 + VAO_DAS_FORMAS + 1.0 if d.oposto else 0.0
    coluna += max(4.6, f.sec(d.b) + 3.0, forma)
    if d.almofada is not None:
        _corte_b(f, r, coluna)
        coluna += max(4.0, f.sec(d.pilar + d.comprimento)) + 1.8
    _solda(f, r, (0.0, base - 0.9))
    _tabela(f, d.nome if vezes == 1 else f"{d.nome} (x{vezes})", pos, (coluna, _topo(r)), vezes)
    f.texto(vd.N_TITULO, r.dados.nome, (0.0, _topo(r) + 1.1), vd.T_TITULO)
    doc = dd.DocumentoDesenho(tipo="armadura_viga", nome=r.dados.nome, escala=ESCALA,
                              niveis=[dd.NivelDesenho(n, t) for n, t in vd.NIVEIS], objetos=f.objetos)
    doc.aplicacao = {"tipo": "armadura_viga", "formato": vd.FORMATO_TQS, "escala": ESCALA}
    return doc


PILAR_LIVRE = 100 / ESCALA_ELEVACAO     # cm de papel: 1 m de pilar acima e abaixo do consolo


def _e(v_m: float) -> float:
    return v_m * 100.0 / ESCALA_ELEVACAO


def _topo(r) -> float:
    return _e(r.dados.h) + PILAR_LIVRE


def _elevacao(f: _Folha, r) -> float:
    """O pilar com o consolo; a origem do papel é a face esquerda do pilar na base do consolo ou, com o consolo da face oposta, a ponta dele."""
    d = r.dados
    esq = _e(_antes(d))
    p = esq + _e(d.pilar)

    def P(x: float, y: float):
        return p + _e(x), _e(y)
    pe, topo = -PILAR_LIVRE, _topo(r)
    meio, q = (esq + p) / 2, 0.1

    def nos_dois(pontos) -> list:
        """Os pontos (m, da face) neste consolo e, se houver, no da face oposta."""
        return [pontos] + ([[(-d.pilar - x, y) for x, y in pontos]] if d.oposto else [])
    de_la = [P(-d.pilar, 0), P(-d.pilar - d.comprimento, d.h_misula), P(-d.pilar - d.comprimento, d.h), P(-d.pilar, d.h)] if d.oposto else []
    f.poli(vd.N_TEXTOS, [(meio - q, pe), (esq, pe), *de_la, (esq, topo), (p, topo), P(0, d.h), P(d.comprimento, d.h),
                         P(d.comprimento, d.h_misula), P(0, 0), (p, pe), (meio + q, pe)])
    f.poli(vd.N_TEXTOS, [(meio - q, pe), (meio - q / 3, pe + 0.18), (meio + q / 3, pe - 0.18), (meio + q, pe)])
    c = d.cobrimento
    y_tir = r.d
    numeros = {}
    for n, i in enumerate(itens(r), 1):
        numeros.setdefault((i.peca, i.medidas), n)

    def marca(peca: str, *medidas) -> str:
        return f"N{next(n for (p_, m), n in numeros.items() if p_ == peca and (not medidas or m == medidas))}"
    with f.no_conjunto("N1"):
        if d.oposto:
            f.linha(vd.N_ELEVACAO, P(c - d.pilar - d.comprimento, y_tir), P(d.comprimento - c, y_tir))
        else:
            x, dobra = c + (r.phi_transv + r.phi / 2) / 1000.0 - d.pilar, itens(r)[0].medidas[1] / 100.0
            f.poli(vd.N_ELEVACAO, [P(x, y_tir - dobra), P(x, y_tir), P(d.comprimento - c, y_tir)])
    larg = _cm(d.b - 2 * c)
    for y in r.y_costura:
        with f.no_conjunto(marca("costura", _comprimento_do_laco(r, y), larg)):
            f.linha(vd.N_ELEVACAO, P(-d.pilar - r.fim_costura(y) if d.oposto else c - d.pilar, y), P(r.fim_costura(y), y))
    dentro = _cm(d.b - 2 * c - 2 * r.phi_cost / 1000.0)
    for x in r.x_estribos:
        alt = r.altura_estribo(x)
        with f.no_conjunto(marca("estribo", dentro, _cm(alt))):
            for a, b in nos_dois([(x, d.h - c), (x, d.h - c - alt)]):
                f.linha(vd.N_ELEVACAO, P(*a), P(*b))
    with f.no_conjunto(marca("construtiva")):
        for pontos in nos_dois(construtiva(r)):
            f.poli(vd.N_ELEVACAO, [P(*q) for q in pontos])
    acima = 0.0
    if d.pino is not None:
        q, xp = d.pino, d.pino.x
        acima, fundo = _e(q.altura), d.h - embutimento(r)
        with f.no_conjunto(marca("pino")):
            for pontos in nos_dois([(xp, d.h + q.altura), (xp, fundo), (xp - PERNA, fundo)]):
                f.poli(vd.N_ELEVACAO, [P(*v) for v in pontos])
        f.cota_em(P(xp, d.h), P(xp, d.h + q.altura), (1.0, 0.0), texto_bitola(100 * q.altura), _e(d.comprimento - xp) + 0.75)
        f.cota_em(P(0.0, d.h + q.altura), P(xp, d.h + q.altura), (0.0, 1.0), texto_bitola(100 * xp), 0.45, "a")
    if d.almofada is not None:
        a, esp = d.almofada.a / 2, max(_e(d.almofada.altura), 0.06)
        x0, y0 = P(d.a - a, d.h)
        f.poli(vd.N_TEXTOS, [(x0, y0), (x0 + _e(2 * a), y0), (x0 + _e(2 * a), y0 + esp), (x0, y0 + esp)], fechada=True)
        f.marca_deitada(esq + (p - esq) * 0.35, _e(d.h) + 1.35, "B", False)
        f.marca_deitada(p + 0.75, _e(d.h) + 1.35, "B", True)
    f.marca_do_corte(p + 0.15, _e(d.h) + 0.3 + (acima + 0.9 if acima else 0.0), "A", True)
    f.marca_do_corte(p + 0.15, -0.3, "A", False)
    # cotas: alturas à direita, pilar e comprimento encadeados embaixo
    x = p + _e(d.comprimento)
    hm = _e(d.h_misula)
    f.cota_em((x, hm), (x, _e(d.h)), (1.0, 0.0), texto_bitola(100 * d.h_ponta), 0.75)
    if hm > 0:
        f.cota_em((x, 0.0), (x, hm), (1.0, 0.0), texto_bitola(100 * d.h_misula), 0.75)
    f.cota_em((esq, 0.0), (p, 0.0), (0.0, -1.0), texto_bitola(100 * d.pilar), PILAR_LIVRE - 0.6)
    f.cota_em((p, 0.0), (x, 0.0), (0.0, -1.0), texto_bitola(100 * d.comprimento), PILAR_LIVRE - 0.6)
    return pe


def _borda(r) -> float:
    """Da face do consolo ao eixo da barra de fora do tirante (m): cobrimento, costura e estribo."""
    return r.dados.cobrimento + (r.phi_cost + r.phi_transv + r.phi / 2) / 1000.0


def _tirante(f: _Folha, r, pos, y_topo: float) -> float:
    """N1 em perspectiva (o da frente cheio, os de trás tracejados) e a barra N2 soldada na ponta, a 45°; no passante, nas duas pontas."""
    (_, tir), (_, sol) = pos[0], pos[1]
    reto, dobra = (_e(v / 100.0) for v in (*tir.medidas, 0)[:2])
    fundo = _e(sol.medidas[0] / 100.0) * math.sqrt(0.5)
    x0, y = 0.6, y_topo - fundo
    passo = _e((r.dados.b - 2 * _borda(r)) / (r.n - 1)) * math.sqrt(0.5)
    with f.no_conjunto("N1"):
        for k in range(r.n - 1, 0, -1):
            s = passo * k
            f.tracos(vd.N_ELEVACAO, (x0 + s, y + s), (x0 + s + reto, y + s))
            if dobra:
                f.tracos(vd.N_ELEVACAO, (x0 + s, y + s), (x0 + s, y + s - dobra))
        f.poli(vd.N_ELEVACAO, [*([(x0, y - dobra)] if dobra else []), (x0, y), (x0 + reto, y)])
        if dobra:                                          # a reta tem a medida no C=
            f.ao_centro(vd.N_TEXTOS_ARMACAO, str(tir.medidas[0]), (x0 + reto / 2, y + 0.06))
            f.ao_centro(vd.N_TEXTOS_ARMACAO, str(tir.medidas[1]), (x0 - 0.1, y - dobra / 2), graus=90.0)
    with f.no_conjunto("N2"):
        f.linha(vd.N_ELEVACAO, (x0 + reto, y), (x0 + reto + fundo, y + fundo))
        if not dobra:
            f.tracos(vd.N_ELEVACAO, (x0, y), (x0 + fundo, y + fundo))
        f.palavras(vd.N_TEXTOS_ARMACAO, [str(sol.n), "N2", f"ø {texto_bitola(sol.phi)}", f"C={sol.comprimento}"],
                   (x0 + reto + 0.3, y - 0.1), pd.T, 45.0)
        f.texto(vd.N_TEXTOS_ARMACAO, "(soldado)", (x0 + reto + 0.3 + PASSO * 0.7, y - 0.1 - PASSO * 0.7), pd.T, 45.0)
    base = f.chamadas(pos[:1], 0.0, y - dobra - 0.5)
    d = r.dados
    if d.desce > 0:                                        # D-3627: o lugar dele não é o do cobrimento
        with f.no_conjunto("N1"):
            for linha in (f"(eixo a {texto(100 * (d.h - r.d))} cm do topo,", "sob o tirante do consolo vizinho)"):
                base -= PASSO
                f.texto(vd.N_TEXTOS_ARMACAO, linha, (0.0, base), pd.T)
    return base


def _costura(f: _Folha, pos, y_topo: float) -> float:
    """O laço fechado da costura em perspectiva, com o lado de trás sobreposto."""
    lacos = [(n, i) for n, i in pos if i.peca == "costura"]
    comp, larg = lacos[0][1].medidas
    x, fundo = _e(comp / 100.0), _e(larg / 100.0) * math.sqrt(0.5)
    y, u = y_topo - fundo, 0.12
    with f.no_conjunto(*(f"N{n}" for n, _ in lacos)):
        f.poli(vd.N_ELEVACAO, [(u + 0.25, y - u), (u, y - u), (u + fundo + u, y + fundo), (fundo + u + x, y + fundo), (u + x, y),
                               (0.0, y), (fundo + u, y + fundo + u), (fundo + u + 0.25, y + fundo + u)])
        medida = "VAR" if len({i.medidas for _, i in lacos}) > 1 else str(comp)
        f.ao_centro(vd.N_TEXTOS, medida, (u + x * 0.45, y + 0.1))
        f.ao_centro(vd.N_TEXTOS, str(larg), (u + x + fundo / 2 - 0.12, y + fundo / 2 + 0.12), graus=45.0)
    return f.chamadas(lacos, 0.0, y - u - 0.4)


def _pino(f: _Folha, pos, no_meio: bool, y_topo: float) -> float:
    """A barra em L do pino, com a dobra embaixo, para dentro do pilar. `no_meio`: há uma barra do tirante no caminho dele."""
    (n, item), = pos
    reta, perna = (_e(v / 100.0) for v in item.medidas)
    y = y_topo - reta
    with f.no_conjunto(f"N{n}"):
        f.poli(vd.N_ELEVACAO, [(0.6 + perna, y_topo), (0.6 + perna, y), (0.6, y)])
        f.ao_centro(vd.N_TEXTOS_ARMACAO, str(item.medidas[0]), (0.5 + perna, y + reta / 2), graus=90.0)
        f.ao_centro(vd.N_TEXTOS_ARMACAO, str(item.medidas[1]), (0.6 + perna / 2, y + 0.06))
        f.texto(vd.N_TEXTOS_ARMACAO, "(pino)", (0.6 + perna + 0.2, y_topo - 0.3), pd.T)
        if no_meio:
            f.texto(vd.N_TEXTOS_ARMACAO, "afastar o N1 do meio", (0.6 + perna + 0.2, y_topo - 0.3 - PASSO), pd.T)
    return f.chamadas(pos, 0.0, y - 0.5)


def _titulo_corte(f: _Folha, letra: str, x: float, topo: float) -> None:
    f.texto(vd.N_TEXTOS, f"Corte {letra}-{letra}", (x, topo + 0.75), vd.T_CORTE)
    f.texto(vd.N_TEXTOS, f"Esc. 1:{ESCALA}", (x, topo + 0.35), pd.T)


def _corte_a(f: _Folha, r, pos, x0: float) -> None:
    """A seção na face do pilar com as posições chamadas à direita; embaixo, as formas do estribo e da construtiva."""
    d = r.dados
    topo = _topo(r)
    b, h, c = f.sec(d.b), f.sec(d.h), f.sec(d.cobrimento)
    _titulo_corte(f, "A", x0, topo)

    def P(x: float, y: float):
        return x0 + f.sec(x), topo - h + f.sec(y)
    f.poli(vd.N_TEXTOS, [P(0, 0), P(d.b, 0), P(d.b, d.h), P(0, d.h)], fechada=True)
    folga = d.cobrimento + r.phi_cost / 1000.0
    estribo = next(i for _, i in pos if i.peca == "estribo")
    baixo = d.h - d.cobrimento - estribo.medidas[1] / 100.0
    f.poli(vd.N_NA_SECAO, [P(folga, baixo), P(d.b - folga, baixo), P(d.b - folga, d.h - d.cobrimento),
                           P(folga, d.h - d.cobrimento)], fechada=True)
    raio = vd.R_PONTO
    pontos: list[tuple[int, float]] = []                   # (marca, altura) à direita, para a chamada

    def barra(marca: int, xs, y: float) -> None:
        with f.no_conjunto(f"N{marca}"):
            for x in xs:
                q = P(x, y)
                f.circulo(vd.N_PONTOS, q, raio)
                f.cheia([(q[0] + raio * math.cos(math.radians(a)), q[1] + raio * math.sin(math.radians(a)))
                         for a in range(0, 360, 30)], vd.N_PONTOS)
        pontos.append((marca, P(0, y)[1]))
    lado = _borda(r)
    barra(1, [lado + k * (d.b - 2 * lado) / (r.n - 1) for k in range(r.n)], r.d)
    y_sol = r.d - r.phi / 1000.0
    with f.no_conjunto("N2"):
        f.linha(vd.N_NA_SECAO, P(d.cobrimento, y_sol), P(d.b - d.cobrimento, y_sol))
    pontos.append((2, P(0, y_sol)[1]))
    lacos = {i.medidas: n for n, i in pos if i.peca == "costura"}
    chamado = set()
    for y in r.y_costura:
        n = lacos[(_comprimento_do_laco(r, y), _cm(d.b - 2 * d.cobrimento))]
        barra(n, [d.cobrimento + r.phi_cost / 2000.0, d.b - d.cobrimento - r.phi_cost / 2000.0], y)
        if n in chamado:
            pontos.pop()
        chamado.add(n)
    construtivas = [(n, i) for n, i in pos if i.peca == "construtiva"]
    (ultimo, item), = construtivas
    lado = folga + r.phi_transv / 1000.0 + PHI_CONSTRUTIVA / 2000.0
    barra(ultimo, [lado, d.b - lado], baixo + r.phi_transv / 1000.0 + PHI_CONSTRUTIVA / 2000.0)
    y_txt = math.inf
    for marca, y in pontos:
        y_txt = min(y_txt - 0.32, y + (0.2 if marca == 1 else 0.0))
        with f.no_conjunto(f"N{marca}"):
            f.linha(vd.N_CHAMADAS_CORTE, (x0 + b - c, y), (x0 + b + 0.25, y_txt))
            f.texto(vd.N_TEXTOS_ARMACAO, f"N{marca}", (x0 + b + 0.35, y_txt - pd.T / 2), pd.T)
    base = topo - h
    f.cota_em((x0, base), (x0 + b, base), (0.0, -1.0), texto_bitola(100 * d.b), 0.6)
    # forma do estribo
    estribos = [(n, i) for n, i in pos if i.peca == "estribo"]
    w, alt = (f.sec(v / 100.0) for v in estribo.medidas)
    x, y1 = x0 + c, base - 1.5
    y = y1 - alt
    with f.no_conjunto(*(f"N{n}" for n, _ in estribos)):
        f.poli(vd.N_ELEVACAO, [(x, y), (x + w, y), (x + w, y1), (x, y1)], fechada=True)
        g = 0.35
        f.linha(vd.N_ELEVACAO, (x + 0.3, y1), (x + 0.3 + g * 0.7, y1 - g * 0.7))
        f.linha(vd.N_ELEVACAO, (x, y1 - 0.3), (x + g * 0.7, y1 - 0.3 - g * 0.7))
        f.ao_centro(vd.N_TEXTOS, str(estribo.medidas[0]), (x + w / 2, y + 0.1))
        medida = "VAR" if len(estribos) > 1 else str(estribo.medidas[1])
        f.ao_centro(vd.N_TEXTOS, medida, (x + w - 0.1, y + alt / 2), graus=90.0)
    y = f.chamadas(estribos, x, y - 0.45)
    # forma da barra construtiva
    eixo = construtiva(r)
    (xa, ya), (xb, yb), (xc, yc) = [(f.sec(q[0] - eixo[0][0]), f.sec(q[1] - eixo[0][1])) for q in eixo]
    y_pe = y - 0.7 - yc
    giro = math.degrees(math.atan2(yb - ya, xb - xa))
    inicio = x
    with f.no_conjunto(f"N{ultimo}"):
        if d.oposto:                                       # as do consolo da face oposta, tracejadas, ao lado
            for a, b in zip(((xa, ya), (xb, yb)), ((xb, yb), (xc, yc))):
                f.tracos(vd.N_ELEVACAO, (x + xb - a[0], y_pe + a[1]), (x + xb - b[0], y_pe + b[1]))
            x += xb + VAO_DAS_FORMAS
        f.poli(vd.N_ELEVACAO, [(x + xa, y_pe + ya), (x + xb, y_pe + yb), (x + xc, y_pe + yc)])
        g = math.radians(giro)
        f.ao_centro(vd.N_TEXTOS_ARMACAO, str(item.medidas[0]),
                    (x + xb / 2 - 0.1 * math.sin(g), y_pe + yb / 2 + 0.1 * math.cos(g)), graus=giro)
        f.ao_centro(vd.N_TEXTOS_ARMACAO, str(item.medidas[1]), (x + xb + 0.3, y_pe + (yb + yc) / 2), graus=90.0)
    f.chamadas(construtivas, inicio, y_pe - 0.5, "2x2" if d.oposto else "")


def _corte_b(f: _Folha, r, x0: float) -> None:
    """A planta do consolo com a almofada cotada e, embaixo, a almofada só."""
    d, a = r.dados, r.dados.almofada
    topo = _topo(r)
    _titulo_corte(f, "B", x0, topo)
    p, comp, b = f.sec(d.pilar), f.sec(d.comprimento), f.sec(d.b)
    f.poli(vd.N_TEXTOS, [(x0, topo - b), (x0 + p + comp, topo - b), (x0 + p + comp, topo), (x0, topo)], fechada=True)
    f.linha(vd.N_TEXTOS, (x0 + p, topo - b), (x0 + p, topo))

    def almofada(x: float, y: float) -> tuple[float, float]:
        la, lb = f.sec(a.a), f.sec(a.b)
        cantos = [(x, y), (x + la, y), (x + la, y + lb), (x, y + lb)]
        f.poli(vd.N_TEXTOS, cantos, fechada=True)
        for k in range(1, int((la + lb) / 0.2)):           # hachura a 45°
            s = 0.2 * k
            ini = (x, y + s) if s <= lb else (x + s - lb, y + lb)
            fim = (x + s, y) if s <= la else (x + la, y + s - la)
            f.linha(vd.N_HACHURA_SECAO, ini, fim)
        return la, lb
    xa, ya = x0 + p + f.sec(d.a - a.a / 2), topo - b / 2 - f.sec(a.b / 2)
    la, lb = almofada(xa, ya)

    def cadeia(marcos, ponto, lado) -> None:
        for u, v in zip(marcos, marcos[1:]):
            if v - u > 1e-6:                               # a primeira cota curta escreve para fora da cadeia
                f.cota_em(ponto(u), ponto(v), lado, texto_bitola(round((v - u) * ESCALA, 1)), 0.6,
                          "a" if u == marcos[0] else "b")
    cadeia([x0 + p, xa, xa + la, x0 + p + comp], lambda v: (v, topo - b), (0.0, -1.0))
    cadeia([topo - b, ya, ya + lb, topo], lambda v: (x0 + p + comp, v), (1.0, 0.0))
    xs, ys = x0 + 1.2, topo - b - 2.4 - lb
    almofada(xs, ys)
    f.cota_em((xs, ys + lb), (xs + la, ys + lb), (0.0, 1.0), texto_bitola(100 * a.a), 0.5)
    f.cota_em((xs, ys), (xs, ys + lb), (-1.0, 0.0), texto_bitola(100 * a.b), 0.5)
    linhas = ["1xElastômero", f"{100 * a.a:.1f}x{100 * a.b:.1f} (cm)", f"Espessura: {100 * a.altura:.1f} (cm)",
              f"Dureza Shore: {a.dureza}"]
    if a.fretada:
        linhas[0] += " fretado"
        linhas += [f"Camadas: {a.camadas}x{texto_bitola(1000 * a.h)} (mm)",
                   f"Chapas: {a.camadas + 1}x{texto_bitola(1000 * a.chapa)} (mm)"]
    for k, t in enumerate(linhas):
        f.texto(vd.N_TEXTOS, t, (xs, ys - 0.55 - 0.375 * k), T_ELASTOMERO)


def _solda(f: _Folha, r, canto) -> None:
    """A solda da barra N2 embaixo da ponta do tirante, no quadro da referência."""
    x, y = canto
    larg, alt = 4.6, 2.4
    f.poli(vd.N_TEXTOS, [(x, y), (x + larg, y), (x + larg, y - alt), (x, y - alt)], fechada=True)
    x0, x1, y0, esp = x + 1.4, x + 3.6, y - 1.0, 0.24
    f.poli(vd.N_ELEVACAO, [(x0, y0), (x1, y0), (x1, y0 + esp), (x0, y0 + esp)], fechada=True)
    for k in range(1, 6):
        q = x0 + k * (x1 - x0) / 6
        f.linha(vd.N_ELEVACAO, (q - esp / 2, y0), (q + esp / 2, y0 + esp))
    centro = (x1 - 0.35, y0 - esp / 2)
    f.circulo(vd.N_ELEVACAO, centro, esp / 2)
    for s in (-1.0, 1.0):                                  # os dois cordões
        f.cheia([(centro[0] + s * 0.04, y0), (centro[0] + s * 0.22, y0), (centro[0] + s * 0.12, y0 - 0.13)])
    f.texto(vd.N_TEXTOS_ARMACAO, "N1", (x0 - 0.5, y0 + 0.02), pd.T)
    f.texto(vd.N_TEXTOS_ARMACAO, "N2", (centro[0] + 0.3, y0 - esp - 0.12), pd.T)
    f.poli(vd.N_TEXTOS, [(centro[0] - 0.14, y0 - 0.1), (centro[0] - 0.5, y0 - 0.75), (x + 0.5, y0 - 0.75)])
    f.texto(vd.N_TEXTOS, "E7018", (x + 0.8, y0 - 0.75 - 0.3), pd.T)


def _tabela(f: _Folha, nome: str, pos, canto, vezes: int = 1) -> None:
    """A tabela de ferros e o resumo pelo módulo único (`tabela_aco`)."""
    posicoes = [ferros.Posicao(nome, n, getattr(i, "aco", "50A"), i.phi, i.n * vezes, i.comprimento) for n, i in pos]
    t = tabela_aco.desenho([(nome, ferros.tabela_ferros(posicoes))], ferros.resumo_aco(posicoes), f.pt(canto), ESCALA)
    for linha in t.linhas:
        f._add(vd.N_TEXTOS, primitiva=linha)
    for texto in t.textos:                                 # o módulo guarda o meio da base; aqui, o canto esquerdo
        (x, y), = texto.pontos
        meia = largura_do_texto(texto.texto, texto.altura_texto) / 2.0 * ESCALA / 1000.0
        texto.pontos = [(x - meia, y)]
        f._add(vd.N_TEXTOS, anotacao=texto)
