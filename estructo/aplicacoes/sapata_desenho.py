"""P.6a2a: documento de desenho da armadura da sapata, no arranjo do SapataCalc (docs/desenho/REFERENCIA-SAPATACALC.md
3 a 7; o código do app não foi copiado, o arranjo foi reescrito). Sem Qt.

Hipótese D-153 (como a aplicação põe a sapata no editor):
- cada posição (N1, N2...) é um `Ferro` só: o eixo é o croqui em U fora da planta, montado pelas medidas externas (a
  convenção "externas" da D-139 dá, no U, a soma dos trechos externos do SapataCalc: eixo + ø·tan 45° por dobra), e a
  faixa é a linha de distribuição da planta, com a quantidade e o espaçamento escrito do dimensionamento
  ([início, fim, s, n], `distribuicao.Faixa.quantidade_fixa`). Assim a tabela, o resumo e os textos saem dos ferros
  como em qualquer documento, e editar o ferro no editor muda a tabela;
- o resto é desenho refeito pela aplicação: forma, pilares, a barra representativa na planta com a linha até a faixa
  e o ponto, as medidas dos trechos no croqui, título, notas; as tabelas são os objetos da P.3g2, com perdas de 0 %
  (o SapataCalc não tem perdas; o campo continua no objeto);
- formato pelo padrão do Estructo (Romans, alturas do catálogo, ponto decimal nos textos de ferro); a opção "formato
  da família" (vírgula, φ, cabeçalho de 3 linhas) espera a resposta da D-149.

Coordenadas em m, origem no centro da base em planta, x para a direita e y para cima; `t` = 2 mm de papel (a unidade
do arranjo do SapataCalc), 0,05 m em 1:25 e 0,10 m em 1:50.

P.6a2b: cortes A-A (ao longo de x) e B-B (ao longo de y, girado 90° com a base à direita) pelo centro do primeiro
pilar (com vários pilares, o A-A passa na média dos centros em y), com o perfil, o lastro de concreto magro
hachurado (só no desenho, 5 cm por padrão), o toco do pilar com a linha de interrupção e os arranques ocultos,
as barras paralelas ao corte em U e as perpendiculares em ponto, e a cadeia de alturas; cotas da planta (totais,
pilares por dentro ou plataforma, cadeia da posição dos pilares quando não centrados) e as marcas dos cortes.
Os valores das cotas saem escritos em cm.
"""
from __future__ import annotations

from estructo.desenho.titulos import TITULO_DETALHE_MM
import copy
import math
from contextlib import contextmanager

from estructo.aplicacoes import pilar_de_aco_desenho as pda
from estructo.aplicacoes import sapata as sp
from estructo.colisao import chumbadores
from estructo.desenho import documento as dd
from estructo.desenho import relacao_ferros as rf
from estructo.desenho.detalhes_tipicos import Primitiva
from estructo.desenho.ferro_desenho import AFASTAMENTO_TEXTO_MM, FONTE_FERRO, Ferro
from estructo.modelo.elementos import DesenhoPlanta

# níveis do desenho de elemento, pelas categorias de PADRAO-DESENHO-ARMACAO 3.2 (números observados no TQS)
N_FORMA, N_PILAR, N_BARRA, N_BARRA_SUP = 253, 254, 239, 211
N_FERRO, N_COTA, N_TITULO, N_TABELA, N_NOTAS = 220, 221, 222, 219, 1
N_SECAO, N_BARRA_CORTE, N_CORTE, N_MAGRO = 225, 224, 226, 227
N_ARRANQUE = 212
# o pilar nos cortes, branco na tela como a forma (Eng. Rodrigo, 24/11/2026); a planta segue laranja. A palavra «pilar»
# mantém a camada do pilar no DXF
N_PILAR_CORTE = 250
NIVEIS = ((N_FORMA, "Forma"), (N_PILAR, "Pilares"), (N_BARRA, "Barras na planta e no corte"),
          (N_BARRA_SUP, "Barras superiores e arranques (ocultas)"), (N_FERRO, "Ferros"),
          (N_COTA, "Distribuição e cotas"), (N_TITULO, "Título"), (N_TABELA, "Tabela de ferros"), (N_NOTAS, "Notas"),
          (N_SECAO, "Forma no corte"), (N_BARRA_CORTE, "Barras cortadas da sapata"), (N_CORTE, "Marcas e títulos de corte"),
          (N_MAGRO, "Lastro de concreto magro"),
          # pedido do Eng. Rodrigo (20/11/2026): arranques tracejados como na prancha 006 do escritório (traço de
          # 7 mm e vão de 3 mm no papel, o ESTILO_TQS_0001; camada FERROLONG pela palavra «arranque»)
          (N_ARRANQUE, "Arranques dos pilares (tracejada longa TQS)"),
          (N_PILAR_CORTE, "Pilar no corte"))
COR_PILAR = "#808080"           # cinza do pilar em planta (ACI 8 no DXF do SapataCalc)
PASSO_MAGRO_MM = 1.2             # linhas do magro a cada 1,2 mm de papel (6 cm em 1:50 no DXF do SapataCalc)
MAGRO_PADRAO = 0.05               # m, lastro sob a sapata, só no desenho (SapataCalc)
ESCALA_25_ATE = 2.0               # m: maior lado até 2,00 m em 1:25, acima em 1:50 (SapataCalc, pedido de 01/11/2026)
T_MM = 2.0                        # unidade do arranjo, mm de papel
TEXTO_MM = 2.0                    # corpo (PADRAO-DESENHO-ARMACAO 4.1)
TITULO_MM = 2.5
# formato da família (DXF de referência do SapataCalc, 12/11/2026, D-149): nome da sapata 4,8 mm, títulos dos cortes
# 2,8 mm, letras das marcas 2,4 mm (24, 14 e 12 em 1:50)
NOME_MM = TITULO_DETALHE_MM       # título do detalhe, 4 mm (Eng. Rodrigo, 27/11/2026; antes 4,8)
TITULO_CORTE_MM = 2.8
LETRA_CORTE_MM = 2.4
FORMATO = "familia"
LARGURA_LETRA = 0.8               # largura média da letra Romans / altura, só para centrar e afastar textos
VAO = 4.0                         # t, entre blocos do arranjo
NOTA_MAX = 60                     # caracteres por linha das notas


def escala_padrao(d: sp.SapataDados) -> int:
    """1:25 de preferência (Eng. Rodrigo, 21/11/2026); no modo SapataCalc, a regra do app (1:25 até 2,00 m)."""
    if not d.compativel_sapatacalc:
        return 25
    return 25 if max(d.B, d.L) <= ESCALA_25_ATE + 1e-9 else 50


def quebrar(texto: str, n: int = NOTA_MAX) -> list[str]:
    """Linhas de até n caracteres, quebrando entre palavras (uma palavra maior que n fica inteira)."""
    linhas, atual = [], ""
    for palavra in texto.split():
        if atual and len(atual) + 1 + len(palavra) > n:
            linhas.append(atual)
            atual = palavra
        else:
            atual = f"{atual} {palavra}" if atual else palavra
    return linhas + ([atual] if atual else [])


class _Objetos(list):
    """A lista de objetos da folha: o objeto novo sem conjunto entra no conjunto corrente da folha (o ferro como
    conjunto, pedido do Eng. Rodrigo de 23/11/2026: a barra, o croqui, os círculos do corte e os textos saem juntos)."""

    def __init__(self, itens=(), folha=None):
        super().__init__(itens)                     # como list(itens): `dataclasses.asdict` refaz a lista assim
        self.folha = folha

    def append(self, o):
        if self.folha is not None and self.folha.conjunto and isinstance(o, dd.ObjetoDesenho) and not o.conjunto:
            o.conjunto = self.folha.conjunto
        super().append(o)

    # o documento fica com esta lista (objetos acrescentados depois de criado o documento, como a tabela, entram nele):
    # copiada ou serializada, vira uma lista comum, sem a folha
    def __deepcopy__(self, memo):
        import copy
        return [copy.deepcopy(o, memo) for o in self]

    def __copy__(self):
        return list(self)

    def __reduce__(self):
        return (list, (list(self),))


class _Folha:
    """Os objetos do documento em montagem e a caixa ocupada (m)."""

    def __init__(self, escala: int):
        self.escala = escala
        self.mm = escala / 1000.0
        self.t = T_MM * self.mm
        self.conjunto = ""
        self.objetos: list = _Objetos(folha=self)

    @contextmanager
    def no_conjunto(self, *chaves):
        """Os objetos criados dentro do bloco são do conjunto das posições dadas («N1»); sem chave, soltos."""
        from estructo.desenho.comandos_documento import chave_conjunto
        antes, self.conjunto = self.conjunto, chave_conjunto(*chaves)
        try:
            yield
        finally:
            self.conjunto = antes

    def prim(self, nivel, tipo, pontos, fechada=False, raio=0.0):
        self.objetos.append(dd.ObjetoDesenho(nivel=nivel, primitiva=Primitiva(tipo, [tuple(p) for p in pontos],
                                                                              fechada=fechada, raio=raio)))

    def texto(self, nivel, texto, centro, altura_mm=TEXTO_MM, angulo=0.0, alinhar="centro"):
        """Texto pelo centro (ou pela esquerda, `alinhar="esquerda"`, no meio da altura); a anotação guarda o canto de
        baixo à esquerda, então a largura é estimada pela letra média."""
        w = len(texto) * LARGURA_LETRA * altura_mm * self.mm
        h = altura_mm * self.mm
        dx = -w / 2 if alinhar == "centro" else (-w if alinhar == "direita" else 0.0)
        c, s = math.cos(angulo), math.sin(angulo)
        x = centro[0] + c * dx - s * (-h / 2)
        y = centro[1] + s * dx + c * (-h / 2)
        self.objetos.append(dd.ObjetoDesenho(nivel=nivel, anotacao=DesenhoPlanta(
            tipo="Texto", pontos=[(x, y)], texto=texto, altura_texto=altura_mm, angulo=angulo, fonte=FONTE_FERRO)))

    def cota(self, p1, p2, lado, afastamento, valor_m, texto=None):
        """Cota alinhada de p1 a p2, com a linha afastada para o `lado` (vetor unitário), valor escrito em cm (ou o
        `texto` dado, como «ø50» no pilar circular)."""
        meio = ((p1[0] + p2[0]) / 2 + lado[0] * afastamento, (p1[1] + p2[1]) / 2 + lado[1] * afastamento)
        self.objetos.append(dd.ObjetoDesenho(nivel=N_COTA, anotacao=DesenhoPlanta(
            tipo="Cota alinhada", pontos=_cota_legivel([tuple(p1), tuple(p2), meio]),
            texto=texto if texto is not None else texto_cm(valor_m), altura_texto=TEXTO_MM)))

    def caixa(self, objetos=None) -> tuple:
        cxs = []
        for o in (self.objetos if objetos is None else objetos):
            if o.anotacao is not None and o.anotacao.tipo == "Texto":
                a = o.anotacao
                (x, y), w, h = a.pontos[0], len(a.texto) * LARGURA_LETRA * a.altura_texto * self.mm, \
                    a.altura_texto * self.mm
                c, s = math.cos(a.angulo), math.sin(a.angulo)
                pts = [(x + c * u - s * v, y + s * u + c * v) for u, v in ((0, 0), (w, 0), (w, h), (0, h))]
                cxs.append((min(p[0] for p in pts), min(p[1] for p in pts), max(p[0] for p in pts),
                            max(p[1] for p in pts)))
            elif o.ferro is not None:
                xs, ys = zip(*o.ferro.pontos)
                cxs.append((min(xs), min(ys), max(xs), max(ys)))
            else:
                c = dd.caixa_objeto(o)
                if c is not None:
                    cxs.append(c)
        return (min(c[0] for c in cxs), min(c[1] for c in cxs), max(c[2] for c in cxs), max(c[3] for c in cxs))


def texto_cm(v_m: float) -> str:
    """Medida em cm, uma casa no máximo, sem zeros à direita (60; 12.5)."""
    v = round(v_m * 100, 1)
    return f"{v:g}"


def _cota_legivel(pontos: list) -> list:
    """p1 → p2 da esquerda para a direita (ou de baixo para cima na vertical), para o texto da cota não sair de cabeça
    para baixo no DXF (o ezdxf escreve o texto no sentido p1 → p2); a linha de cota não muda de lugar."""
    (x1, y1), (x2, y2), pos = pontos
    if x2 < x1 - 1e-12 or (abs(x2 - x1) <= 1e-12 and y2 < y1):
        return [(x2, y2), (x1, y1), pos]
    return pontos


def _mover(objetos: list, func, girar: float = 0.0) -> None:
    """Leva primitivas e anotações por `func` (ponto → ponto, translação ou rotação de `girar` rad)."""
    for o in objetos:
        if o.primitiva is not None:
            o.primitiva.pontos = [tuple(func(p)) for p in o.primitiva.pontos]
        elif o.anotacao is not None:
            o.anotacao.pontos = [tuple(func(p)) for p in o.anotacao.pontos]
            if o.anotacao.tipo == "Cota alinhada":
                o.anotacao.pontos = _cota_legivel(o.anotacao.pontos)
            else:
                o.anotacao.angulo += girar


def _transladar(objetos: list, dx: float, dy: float) -> None:
    _mover(objetos, lambda p: (p[0] + dx, p[1] + dy))


def _girar_90(objetos: list) -> None:
    """90° no sentido anti-horário em torno da origem: (u, z) → (−z, u)."""
    _mover(objetos, lambda p: (-p[1], p[0]), math.pi / 2)


def _ponto(pos: sp.Posicao, a: float, d: float) -> tuple:
    """(ao longo da barra, ao longo da distribuição) → (x, y)."""
    return (a, d) if pos.direcao == "x" else (d, a)


def _faixas_pilares(d: sp.SapataDados, eixo_distribuicao: str) -> list:
    k = 0 if eixo_distribuicao == "x" else 1
    return [(min(q[k] for q in c) * 100, max(q[k] for q in c) * 100) for _, c in d.pilares]


def representativa(pos: sp.Posicao, d: sp.SapataDados, folga_cota: float = 0.0, folga_nome: float = 0.0) -> int:
    """Índice da barra desenhada na planta: a mais perto de meio balanço do lado negativo (positivo na malha superior),
    fora dos pilares com 1 cm de folga (SapataCalc). `folga_cota` (cm): fora também da faixa da cota do pilar (à
    esquerda dele nas barras paralelas a y, acima nas paralelas a x), para a barra não cair sobre a linha de cota
    (regras de desenho técnico, Eng. Rodrigo, 20/11/2026). `folga_nome` (cm): fora também do nome do pilar, escrito
    abaixo dele na associada (barras paralelas a x; sapatas especiais, fatia 1, 27/11/2026: texto nunca sobre linha)."""
    meia = (d.L if pos.direcao == "x" else d.B) * 50
    alvo = (-0.5 if pos.face == "inferior" else 0.5) * meia
    if pos.pilar is not None:                      # faixa sob pilar: a última barra (SapataCalc)
        alvo = max(pos.coordenadas)
    faixas = _faixas_pilares(d, "y" if pos.direcao == "x" else "x")
    ordem = sorted(range(len(pos.coordenadas)), key=lambda i: abs(pos.coordenadas[i] - alvo))
    antes, depois = (folga_cota, 0.0) if pos.direcao == "y" else (folga_nome, folga_cota)
    return next((i for i in ordem if not any(a - 1.0 - antes < pos.coordenadas[i] < b + 1.0 + depois
                                             for a, b in faixas)), ordem[0])


def plataforma(d: sp.SapataDados) -> tuple:
    """(x0, x1, y0, y1) m: `sapata.plataforma`."""
    return sp.plataforma(d)


def _espacamento_escrito(pos: sp.Posicao) -> float:
    """m: o do rótulo do SapataCalc, para baixo em 0,5 cm."""
    return math.floor(2 * pos.espacamento + 1e-6) / 2 / 100


def e_porta_estribos(pos: sp.Posicao) -> bool:
    """A posição é o porta-estribos construtivo (D-427), marcado na origem por `aplicacoes.sapata.detalhar`."""
    return pos.origem.startswith("Porta-estribos")


def _planta(f: _Folha, arm: sp.ArmacaoSapata) -> dict:
    """Forma, pilares e, por posição, a barra representativa e a linha até a faixa. Devolve a faixa de cada posição."""
    d, t = arm.dados, f.t
    bx, ly = d.B / 2, d.L / 2
    f.prim(N_FORMA, "Polilinha", [(-bx, -ly), (bx, -ly), (bx, ly), (-bx, ly)], fechada=True)
    if d.h0 is not None:
        x0, x1, y0, y1 = plataforma(d)
        f.prim(N_FORMA, "Polilinha", [(x0, y0), (x1, y0), (x1, y1), (x0, y1)], fechada=True)
        for a, b in (((-bx, -ly), (x0, y0)), ((bx, -ly), (x1, y0)), ((bx, ly), (x1, y1)), ((-bx, ly), (x0, y1))):
            f.prim(N_FORMA, "Linha", [a, b])
    for nome, contorno in d.pilares:
        # a hachura antes do contorno: fica por baixo da linha (pedido do Eng. Rodrigo, 20/11/2026)
        circ = None if arm.compativel_sapatacalc or nome in d.perfis else circulo_de(contorno)
        if nome in d.perfis:                        # pilar metálico: a seção real dos perfis
            pda.na_planta(f, N_PILAR, d.perfis[nome])
            pda.placas_na_planta(f, N_PILAR, d.placas.get(nome, ()))
        elif circ is not None:                       # pilar circular: o círculo de verdade, com o diâmetro do modelo
            hachura_pilar(f, contorno_desenhado(contorno))
            f.prim(N_PILAR, "Círculo", [circ[:2]], raio=circ[2] / 2)
        else:
            hachura_pilar(f, [tuple(p) for p in contorno])
            f.prim(N_PILAR, "Polilinha", contorno, fechada=True)
        if len(d.pilares) > 1:
            xs, ys = zip(*contorno)
            yt = min(ys) - 1.0 * t
            if d.h0 is not None:
                # o nome não fica sobre a face da plataforma logo abaixo do pilar: passa para baixo dela (regra do Eng.
                # Rodrigo de 22/11/2026; achado pelo teste de colisão de textos em 07/12/2026, S3 do edifício-modelo,
                # «P10» e «P11» sobre a linha da plataforma a 5 cm do pilar)
                y_plat = plataforma(d)[2]
                h = TEXTO_MM * f.mm
                if yt - h / 2 - AFASTAMENTO_TEXTO_MM * f.mm < y_plat < min(ys):
                    yt = y_plat - 1.0 * t
            f.texto(N_PILAR, nome, ((min(xs) + max(xs)) / 2, yt))
    faixas, pilha = {}, {"x": 0, "y": 0}
    for pos in arm.posicoes:
        f.conjunto = pos.nome                      # a barra na planta e a linha até a faixa (23/11/2026)
        i = representativa(pos, d, 0.0 if arm.compativel_sapatacalc else 1.8 * t * 100,
                           0.0 if arm.compativel_sapatacalc or len(d.pilares) < 2 else 2.2 * t * 100)
        dd_ = pos.coordenadas[i] / 100
        meia_reta, cb = pos.reta / 200, pos.centro / 100
        if e_porta_estribos(pos):
            # pedido do Eng. Rodrigo (21/11/2026): o porta-estribos só nos cortes; na planta, nem barra nem faixa (a
            # faixa fica no ferro, sem desenho, para a chamada contar as barras e dar o C/)
            c0, c1 = min(pos.coordenadas) / 100, max(pos.coordenadas) / 100
            faixas[pos.nome] = [_ponto(pos, 0.0, c0), _ponto(pos, 0.0, c1), _espacamento_escrito(pos), pos.quantidade]
            continue
        nivel = N_BARRA_SUP if pos.face == "superior" else N_BARRA
        f.prim(nivel, "Linha", [_ponto(pos, cb - meia_reta, dd_), _ponto(pos, cb + meia_reta, dd_)])
        sg = 1.0 if pos.direcao == "x" else -1.0            # paralelas a x: à direita; paralelas a y: embaixo
        meia = bx if pos.direcao == "x" else ly
        e = sg * (meia + (2.0 + 2.8 * pilha[pos.direcao]) * t)
        pilha[pos.direcao] += 1
        f.prim(N_COTA, "Linha", [_ponto(pos, cb + sg * meia_reta, dd_), _ponto(pos, e + sg * 0.4 * t, dd_)])
        _ponto_cheio(f, _ponto(pos, e, dd_), 0.15 * t)
        c0, c1 = min(pos.coordenadas) / 100, max(pos.coordenadas) / 100
        faixas[pos.nome] = [_ponto(pos, e, c0), _ponto(pos, e, c1), _espacamento_escrito(pos), pos.quantidade]
    f.conjunto = ""
    _estribos_planta(f, arm)
    return faixas


def _ponto_cheio(f: _Folha, centro: tuple, raio: float) -> None:
    """Ponto cheio da chamada (SapataCalc `Circulo(..., cheio=True)`): o círculo e a hachura sólida dele."""
    f.prim(N_COTA, "Círculo", [centro], raio=raio)
    pts = [(centro[0] + raio * math.cos(2 * math.pi * k / 16), centro[1] + raio * math.sin(2 * math.pi * k / 16))
           for k in range(16)]
    f.objetos.append(dd.ObjetoDesenho(nivel=N_COTA, anotacao=DesenhoPlanta(
        tipo="Hachura", pontos=pts, padrao_hachura="Sólida")))


def _estribos_planta(f: _Folha, arm: sp.ArmacaoSapata) -> None:
    """P.6a4d1 (SapataCalc _estribos_planta): cada estribo como o traço entre os dois ramos, com um ponto em cada ramo,
    e a chamada curta "3 N5" junto ao estribo mais afastado do centro, no quadrante +x +y quando houver."""
    t = f.t
    for est in arm.estribos:
        f.conjunto = est.nome                      # o traço, os pontos e a chamada do estribo (23/11/2026)
        r = max(est.phi / 2000, 0.1 * t)
        tracos = [tuple(v / 100 for v in q) for q in est.tracos]
        for x0, y0, x1, y1 in tracos:
            f.prim(N_BARRA, "Linha", [(x0, y0), (x1, y1)])
            f.prim(N_BARRA_CORTE, "Círculo", [(x0, y0)], raio=r)
            f.prim(N_BARRA_CORTE, "Círculo", [(x1, y1)], raio=r)
        x0, y0, x1, y1 = max(tracos, key=lambda q: sum(q))
        if arm.compativel_sapatacalc:
            f.texto(N_COTA, f"{est.quantidade} {est.nome}", (max(x0, x1) + 0.4 * t, max(y0, y1) + 0.3 * t),
                    alinhar="esquerda")
            continue
        # pedido do Eng. Rodrigo (20/11/2026, regras de desenho técnico): a chamada sai da planta, acima da borda, com
        # uma linha de chamada até o estribo, para não ficar sobre o contorno nem sobre a linha de distribuição
        ytopo = arm.dados.L / 2
        xm, ym = (x0 + x1) / 2, max(y0, y1)
        rot = f"{est.quantidade} {est.nome}"
        w = 1.3 * len(rot) * LARGURA_LETRA * TEXTO_MM * f.mm      # a estimativa da letra média, com folga
        # o texto não cruza as linhas de chamada das cotas de cima (bordas da base e faces dos pilares): anda para a
        # esquerda até caber entre elas
        linhas = sorted({-arm.dados.B / 2, arm.dados.B / 2,
                         *[v for _n, c in arm.dados.pilares for v in _caixa(c)[0:2]]})
        xc = min(xm, arm.dados.B / 2 - 0.5 * t - w / 2)
        while xc - w / 2 > -arm.dados.B / 2 and any(xc - w / 2 - 0.3 * t < v < xc + w / 2 + 0.3 * t for v in linhas):
            xc -= 0.25 * t
        f.prim(N_COTA, "Linha", [(xm, ym + r), (xc, ytopo + 0.5 * t)])
        f.texto(N_COTA, rot, (xc, ytopo + 1.1 * t))
    f.conjunto = ""


def _u_local(pos: sp.Posicao) -> list:
    """Eixo do U pelas medidas externas (m), base no 0 e pernas para cima (para baixo na malha superior)."""
    P, R, r = pos.perna / 100, pos.reta / 100, pos.phi / 2000
    s = 1.0 if pos.face == "inferior" else -1.0
    return [(r, s * P), (r, s * r), (R - r, s * r), (R - r, s * P)]


def _croqui(f: _Folha, pos: sp.Posicao, aco: str, faixa: list, origem: tuple, girado: bool) -> None:
    """O ferro da posição com o U em `origem` (canto da base) e as medidas dos trechos: a da reta por dentro do U, a de
    cada perna ao lado. Girado (paralelas a y): 90° no sentido anti-horário, pernas para a esquerda."""
    t = f.t
    s = 1.0 if pos.face == "inferior" else -1.0
    X, Y = origem

    def g(u, v):
        return (X - v, Y + u) if girado else (X + u, Y + v)

    ang = math.pi / 2 if girado else 0.0
    f.objetos.append(dd.ObjetoDesenho(nivel=N_FERRO, ferro=Ferro(
        pontos=[g(u, v) for u, v in _u_local(pos)], bitola=pos.phi, aco=aco, marca=int(pos.nome[1:]),
        faixa=faixa, tipo="generico", faixa_desenhada=not e_porta_estribos(pos),
        ponta_faixa="seta")))   # seta aberta nas pontas da faixa (Eng. Rodrigo, 21/11/2026: blocos e sapatas)
    R, P = pos.reta / 100, pos.perna / 100
    f.texto(N_COTA, str(pos.reta), g(R / 2, s * 1.2 * t), angulo=ang)
    # pedido do Eng. Rodrigo (20/11/2026): o texto da perna não encosta na linha do ferro (afastamento = meia largura
    # do texto em Romans + 0,6 da altura)
    afasta = len(str(pos.perna)) * LARGURA_LETRA * TEXTO_MM * f.mm / 2 + 0.6 * t
    for u in (-afasta, R + afasta):
        f.texto(N_COTA, str(pos.perna), g(u, s * P / 2), angulo=ang)


def _croqui_estribo(f: _Folha, est: sp.PosicaoEstribo, aco: str, compativel: bool = False) -> None:
    """O estribo fechado b × h (medidas externas, a maior altura). Fora do modo SapataCalc, exatamente a forma do
    estribo de viga (pedido do Eng. Rodrigo, 20/11/2026; `viga_desenho._pontos_forma`, exemplo 028 do escritório):
    gancho em cima à esquerda com o lado de cima inclinado, a altura em pé à esquerda, a largura paralela ao lado
    inclinado e a chamada embaixo, sem a linha dos ganchos (também pedido dele). O ferro guarda a geometria real (os
    ganchos a 135° de `tipos_ferro`) para o comprimento e a tabela; só a forma esquemática se desenha."""
    from estructo.desenho import tipos_ferro as tf
    t = f.t
    B, H = est.b / 100, est.h / 100
    barra = tf.estribo_retangular(B, H, est.phi, aco, 135)
    alturas = f"{min(est.alturas)} a {est.h}" if est.variavel else str(est.h)
    if compativel:
        f.objetos.append(dd.ObjetoDesenho(nivel=N_FERRO, ferro=Ferro(
            pontos=list(barra.pontos), bitola=est.phi, aco=aco, uso="estribo", fechada=barra.fechada,
            pino=barra.pino, marca=int(est.nome[1:]), quantidade=est.quantidade, tipo="estribo",
            ganchos_no_eixo=True, pontas_gancho=[1, 1], chamada=[B / 2, -0.8 * t])))
        f.texto(N_COTA, alturas, (-1.0 * t - len(alturas) * LARGURA_LETRA * TEXTO_MM * f.mm / 2, H / 2))
        f.texto(N_COTA, str(est.b), (B / 2, H + 1.2 * t))
        f.texto(N_COTA, f"ganchos 135° de {est.gancho} cm", (B / 2, -4.6 * t))
        return
    f.objetos.append(dd.ObjetoDesenho(nivel=N_FERRO, ferro=Ferro(
        pontos=list(barra.pontos), bitola=est.phi, aco=aco, uso="estribo", fechada=barra.fechada, pino=barra.pino,
        marca=int(est.nome[1:]), quantidade=est.quantidade, tipo="estribo", ganchos_no_eixo=True,
        pontas_gancho=[1, 1], chamada=[B / 2, -0.8 * t], forma_desenhada=False)))
    wg = min(B, 0.4)
    g = min(0.35 * wg, 0.14)
    forma = [(g, H), (0.0, H), (0.0, 0.0), (B, 0.0), (B, H), (0.065 * wg, H + 0.35 * wg), (-0.06 * wg, H + 0.02)]
    f.prim(N_FERRO, "Polilinha", forma)
    f.texto(N_COTA, alturas, (-0.9 * t, H / 2), angulo=math.pi / 2)
    xa, ya, xb, yb = B, H, 0.065 * wg, H + 0.35 * wg      # a largura paralela ao lado inclinado, por cima dele
    ang = math.atan2(ya - yb, xa - xb)
    nx, ny = -math.sin(ang), math.cos(ang)
    f.texto(N_COTA, str(est.b), ((xa + xb) / 2 + 1.1 * t * nx, (ya + yb) / 2 + 1.1 * t * ny), angulo=ang)


def _por_direcao(arm: sp.ArmacaoSapata, direcao: str) -> list:
    """Posições paralelas a `direcao`: a armadura superior antes da inferior (SapataCalc)."""
    return sorted([p for p in arm.posicoes if p.direcao == direcao], key=lambda p: p.face != "superior")


def _caixa(contorno) -> tuple:
    xs, ys = zip(*contorno)
    return (min(xs), max(xs), min(ys), max(ys))


def circulo_de(contorno) -> tuple | None:
    """(cx, cy, diâmetro) m do pilar circular: o contorno é o polígono regular de mesma área do círculo
    (`geometria.solidos.circulo_pilar`, D-81), raio r·√(π / (n/2·sen(2π/n))); None se o contorno não é esse polígono."""
    n = len(contorno)
    if n < 16:
        return None
    cx, cy = sum(p[0] for p in contorno) / n, sum(p[1] for p in contorno) / n
    rs = [math.hypot(p[0] - cx, p[1] - cy) for p in contorno]
    lados = [math.dist(a, b) for a, b in zip(contorno, list(contorno[1:]) + [contorno[0]])]
    if max(rs) - min(rs) > 1e-6 or max(lados) - min(lados) > 1e-6:
        return None
    raio = sum(rs) / n / math.sqrt(math.pi / (n / 2 * math.sin(2 * math.pi / n)))
    return (cx, cy, round(2 * raio, 4))


def retangulo_girado(contorno) -> bool:
    """Retângulo com os lados fora dos eixos (pilar girado): as cotas vão nos lados, não na caixa."""
    if len(contorno) != 4:
        return False
    pts = [tuple(p) for p in contorno]
    lados = [(b[0] - a[0], b[1] - a[1]) for a, b in zip(pts, pts[1:] + pts[:1])]
    retos = all(abs(u[0] * v[0] + u[1] * v[1]) < 1e-9 for u, v in zip(lados, lados[1:] + lados[:1]))
    alinhado = all(abs(u[0]) < 1e-9 or abs(u[1]) < 1e-9 for u in lados)
    return retos and not alinhado


def contorno_desenhado(contorno) -> list:
    """O contorno do pilar na planta: o círculo de verdade (64 lados, raio do diâmetro) no pilar circular, para a
    hachura acompanhar o círculo desenhado; os outros, como estão."""
    c = circulo_de(contorno)
    if c is None:
        return [tuple(p) for p in contorno]
    cx, cy, dm = c
    return [(cx + dm / 2 * math.cos(2 * math.pi * k / 64), cy + dm / 2 * math.sin(2 * math.pi * k / 64))
            for k in range(64)]


def hachura_pilar(f: _Folha, contorno) -> None:
    """Pilar em planta cheio de cinza (pedido do Eng. Rodrigo, 12/11/2026; no DXF do SapataCalc, hachura sólida na
    cor 8)."""
    f.objetos.append(dd.ObjetoDesenho(nivel=N_PILAR, anotacao=DesenhoPlanta(
        tipo="Hachura", pontos=list(contorno), padrao_hachura="Sólida", cor=COR_PILAR, opacidade=1.0)))


def hachura_magro(f: _Folha, x0: float, y0: float, x1: float, y1: float) -> None:
    """Concreto magro em linhas a 45° (pedido do Eng. Rodrigo, 12/11/2026): linhas de verdade, como no DXF do
    SapataCalc (traços a 45° a cada 1,2 mm de papel, recortados no retângulo), para sair igual na tela e no CAD."""
    passo = PASSO_MAGRO_MM * f.mm
    altura = y1 - y0
    k = 0
    while True:
        a = x0 - altura + (k + 1) * passo          # a reta y - y0 = x - a
        if a >= x1 - 1e-9:
            break
        xa, xb = max(a, x0), min(a + altura, x1)
        f.prim(N_MAGRO, "Linha", [(xa, y0 + xa - a), (xb, y0 + xb - a)])
        k += 1


def corte_xy(d: sp.SapataDados) -> tuple:
    """(y do corte A-A, x do corte B-B), m: pelo centro do primeiro pilar; com vários, o A-A na média dos centros em y
    (SapataCalc). Sem pilar, pelo centro da base."""
    if not d.pilares:
        return (0.0, 0.0)
    x0, x1, y0, y1 = _caixa(d.pilares[0][1])
    if len(d.pilares) > 1:
        ys = [(_caixa(c)[2] + _caixa(c)[3]) / 2 for _, c in d.pilares]
        return (sum(ys) / len(ys), (x0 + x1) / 2)
    return ((y0 + y1) / 2, (x0 + x1) / 2)


def corte_no_meio(d: sp.SapataDados) -> float | None:
    """x (m) do corte transversal no meio do vão da associada (pedido do Eng. Rodrigo, 27/11/2026: «dois cortes: um
    no pilar e outro no meio»): o meio do vão livre entre as faces dos dois primeiros pilares em x. None com um pilar
    só ou sem vão livre entre eles."""
    if len(d.pilares) < 2:
        return None
    caixas = sorted((_caixa(c) for _, c in d.pilares), key=lambda q: (q[0] + q[1]) / 2)
    a, b = caixas[0][1], caixas[1][0]
    return (a + b) / 2 if b - a > 1e-6 else None


def intervalo_corte(contorno, eixo: str, v: float) -> tuple | None:
    """Trecho (u0, u1) do pilar cortado pela reta do corte: eixo "x" corta em y = v (u = x); "y", em x = v (u = y)."""
    us = []
    pts = [tuple(p) for p in contorno]
    for (xa, ya), (xb, yb) in zip(pts, pts[1:] + pts[:1]):
        a, b = (ya, yb) if eixo == "x" else (xa, xb)
        ua, ub = (xa, xb) if eixo == "x" else (ya, yb)
        if abs(b - a) > 1e-12 and (a - v) * (b - v) <= 0:
            us.append(ua + (v - a) / (b - a) * (ub - ua))
        elif abs(a - v) < 1e-9:
            us.append(ua)
    return (min(us), max(us)) if len(us) >= 2 and max(us) - min(us) > 1e-6 else None


def trechos_corte(contorno, eixo: str, v: float) -> list:
    """Trechos [(u0, u1)] do pilar cortado pela reta do corte, um por parte cortada (o pilar em U cortado nas abas dá
    dois): os pontos em que o contorno cruza a reta, aos pares, e os lados sobre a reta. Mesmo sistema do
    `intervalo_corte`."""
    pts = [tuple(p) for p in contorno]
    us = []
    for (xa, ya), (xb, yb) in zip(pts, pts[1:] + pts[:1]):
        a, b = (ya, yb) if eixo == "x" else (xa, xb)
        ua, ub = (xa, xb) if eixo == "x" else (ya, yb)
        if abs(a - v) < 1e-9 and abs(b - v) < 1e-9:
            continue
        if (a - v) * (b - v) < 0:
            us.append(ua + (v - a) / (b - a) * (ub - ua))
        elif abs(a - v) < 1e-9:
            # vértice sobre a reta: conta se os lados vizinhos ficam em lados opostos (cruza) — o do lado de antes
            i = pts.index((xa, ya))
            xp, yp = pts[i - 1]
            ap = yp if eixo == "x" else xp
            j = i - 1
            while abs(ap - v) < 1e-9 and j > i - len(pts):
                j -= 1
                xp, yp = pts[j]
                ap = yp if eixo == "x" else xp
            if (ap - v) * (b - v) < 0:
                us.append(ua)
    us.sort()
    saida = [(us[k], us[k + 1]) for k in range(0, len(us) - 1, 2) if us[k + 1] - us[k] > 1e-6]
    if not saida:
        tr = intervalo_corte(contorno, eixo, v)
        return [tr] if tr else []
    return saida


def vista_alem(contorno, eixo: str, v: float) -> tuple:
    """(trechos, us) do pilar ALÉM do plano de corte, em vista: o A-A (eixo "x") é visto de baixo e vê o que fica em
    y > v; o B-B (eixo "y") é visto da direita e vê o que fica em x < v (as marcas de `_marcas_corte`). `trechos`: a
    projeção dessa parte em u, unida; `us`: as arestas verticais dela (vértices projetados)."""
    pts = [tuple(p) for p in contorno]
    def lado(p):                                     # > 0 além do plano
        return (p[1] - v) if eixo == "x" else (v - p[0])
    rec = []
    for a, b in zip(pts, pts[1:] + pts[:1]):
        la, lb = lado(a), lado(b)
        if la >= -1e-12:
            rec.append(a)
        if la * lb < 0:
            k = la / (la - lb)
            rec.append((a[0] + k * (b[0] - a[0]), a[1] + k * (b[1] - a[1])))
    if len(rec) < 3 or max(lado(p) for p in rec) < 1e-6:
        return [], []
    us = sorted({round(p[0] if eixo == "x" else p[1], 9) for p in rec if lado(p) > 1e-6})
    proj = [p[0] if eixo == "x" else p[1] for p in rec]
    return [(min(proj), max(proj))], us


def _menos(intervalos, cortes) -> list:
    """`intervalos` sem os trechos `cortes`."""
    saida = []
    for a, b in intervalos:
        x = a
        for u0, u1 in sorted(cortes):
            if u1 <= x + 1e-9 or u0 >= b - 1e-9:
                continue
            if u0 > x + 1e-9:
                saida.append((x, u0))
            x = max(x, u1)
        if b > x + 1e-9:
            saida.append((x, b))
    return saida


def _cotas_pilar(f: _Folha, contorno) -> bool:
    """Cotas do pilar circular (o diâmetro, «ø50», em cima) e do retângulo girado (os dois lados, alinhadas a eles e
    para fora). True se cotou; False deixa a caixa (pilares retangular, L, U, T nos eixos)."""
    t = f.t
    circ = circulo_de(contorno)
    if circ is not None:
        cx, cy, dm = circ
        f.cota((cx - dm / 2, cy), (cx + dm / 2, cy), (0.0, 1.0), dm / 2 + 1.0 * t, dm,
               texto=f"ø{texto_cm(dm)}")
        return True
    if retangulo_girado(contorno):
        pts = [tuple(p) for p in contorno]
        cx, cy = sum(p[0] for p in pts) / 4, sum(p[1] for p in pts) / 4
        arestas = list(zip(pts, pts[1:] + pts[:1]))
        for k in (0, 1):
            # dos dois lados paralelos, o que tem o texto da cota (à esquerda do sentido legível, `_cota_legivel`)
            # para fora do pilar: o texto não cai sobre o contorno
            for a, b in (arestas[k], arestas[k + 2]):
                (a, b), = [_cota_legivel([a, b, (0.0, 0.0)])[:2]]
                ux, uy = b[0] - a[0], b[1] - a[1]
                comp = math.hypot(ux, uy)
                nx, ny = -uy / comp, ux / comp
                if (a[0] + b[0]) / 2 * nx + (a[1] + b[1]) / 2 * ny > cx * nx + cy * ny:
                    f.cota(a, b, (nx, ny), 1.0 * t, comp)
                    break
        return True
    return False


def _cotas_planta(f: _Folha, d: sp.SapataDados, compativel: bool = True) -> None:
    """Totais em cima (B) e à esquerda (L); por dentro, a plataforma (trapezoidal) ou cada pilar; a cadeia da posição
    dos pilares quando não há um pilar só e centrado."""
    t = f.t
    bx, ly = d.B / 2, d.L / 2
    caixas = ([plataforma(d)] if d.h0 is not None else [_caixa(c) for _, c in d.pilares])
    for k, (x0, x1, y0, y1) in enumerate(caixas):
        # pilar circular e retângulo girado: as cotas de verdade, não a caixa (regras de desenho técnico, Eng. Rodrigo,
        # 20/11/2026: sapata sob pilares especiais na posição real)
        if not compativel and d.h0 is None and _cotas_pilar(f, d.pilares[k][1]):
            continue
        f.cota((x0, y1), (x1, y1), (0.0, 1.0), 1.0 * t, x1 - x0)
        if not d.parede:          # corrida: a parede corre a base inteira, o comprimento já está na cota total
            f.cota((x0, y0), (x0, y1), (-1.0, 0.0), 1.0 * t, y1 - y0)
    for eixo, meia, lado in (("x", bx, (0.0, 1.0)), ("y", ly, (-1.0, 0.0))):
        k0, k1 = (0, 1) if eixo == "x" else (2, 3)
        # faces iguais a menos do arredondamento (os dois pilares da S3 alinhados) são uma só: sem trecho «0» na
        # cadeia (visto pelo teste de colisão de textos, 07/12/2026)
        vs = sorted({round(v, 6) for v in (-meia, meia, *[v for _, c in d.pilares for v in _caixa(c)[k0:k1 + 1]])})
        vs = [v for v in vs if -meia - 1e-9 <= v <= meia + 1e-9]
        centrado = len(d.pilares) == 1 and abs(sum(_caixa(d.pilares[0][1])[k0:k1 + 1])) < 1e-9

        def ponto(v):
            return (v, ly) if eixo == "x" else (-bx, v)
        extra = 0.0
        if not centrado and len(vs) > 2:
            for a, b in zip(vs, vs[1:]):
                f.cota(ponto(a), ponto(b), lado, 2.5 * t, b - a)
            extra = 2.4 * t
            # o texto de um trecho que não cabe vai para fora: a total afasta mais 1,8 t (SapataCalc)
            if any(len(texto_cm(b - a)) * LARGURA_LETRA * TEXTO_MM * f.mm + 0.4 * t > b - a
                   for a, b in zip(vs, vs[1:])):
                extra += 1.8 * t
        f.cota(ponto(-meia), ponto(meia), lado, 2.5 * t + extra, 2 * meia)


# símbolo de corte do BE25 da prancha 007 (mm de papel), o mesmo dos blocos (pedido do Eng. Rodrigo, 21/11/2026):
# traço, lado do triângulo, centro da letra ao longo do traço e afastado dele
SIMB_TRACO_MM, SIMB_TRI_MM, SIMB_LETRA_U_MM, SIMB_LETRA_N_MM = 9.0, 3.0, 3.1, 2.3


def simbolo_corte(f, p, u, n, letra: str, nivel: int = N_CORTE) -> None:
    """Símbolo de corte do BE25: traço de 9 mm de papel saindo de `p` para fora (`u`), triângulo vazado de 3 × 3 mm na
    ponta de fora voltado para o lado visto (`n`) e a letra do mesmo lado, na parte de dentro do traço (vertical no
    traço vertical)."""
    mm = f.mm
    q = (p[0] + u[0] * SIMB_TRACO_MM * mm, p[1] + u[1] * SIMB_TRACO_MM * mm)
    f.prim(nivel, "Linha", [p, q])
    b0 = (q[0] - u[0] * SIMB_TRI_MM * mm, q[1] - u[1] * SIMB_TRI_MM * mm)
    topo = (q[0] - u[0] * SIMB_TRI_MM / 2 * mm + n[0] * SIMB_TRI_MM * mm,
            q[1] - u[1] * SIMB_TRI_MM / 2 * mm + n[1] * SIMB_TRI_MM * mm)
    f.prim(nivel, "Polilinha", [b0, topo, q], fechada=True)
    c = (p[0] + u[0] * SIMB_LETRA_U_MM * mm + n[0] * SIMB_LETRA_N_MM * mm,
         p[1] + u[1] * SIMB_LETRA_U_MM * mm + n[1] * SIMB_LETRA_N_MM * mm)
    f.texto(nivel, letra, c, altura_mm=TITULO_MM, angulo=0.0 if abs(u[1]) < 1e-9 else math.pi / 2)


def _marcas_corte(f: _Folha, d: sp.SapataDados, caixa: tuple, letras: tuple = ("A", "B")) -> None:
    """Fora da planta: A-A ao longo de x (visto de baixo) e B-B ao longo de y (visto da direita). Fora do modo
    SapataCalc, o símbolo do BE25 (`simbolo_corte`); no modo SapataCalc, o traço, o traço do sentido de vista e a
    letra."""
    t = f.t
    yc, xc = corte_xy(d)
    m = 1.5 * t                              # o texto da cota passa da linha dela
    x0, y0, x1, y1 = caixa[0] - m, caixa[1] - m, caixa[2] + m, caixa[3] + m
    if not d.compativel_sapatacalc:
        for p, u in (((x0, yc), (-1.0, 0.0)), ((x1, yc), (1.0, 0.0))):
            simbolo_corte(f, p, u, (0.0, 1.0), letras[0])           # A-A: olha para +y
        transversais = [(xc, letras[1])] + ([(corte_no_meio(d), letras[2])] if len(letras) > 2 else [])
        for xv, letra in transversais:
            for p, u in (((xv, y0), (0.0, -1.0)), ((xv, y1), (0.0, 1.0))):
                simbolo_corte(f, p, u, (-1.0, 0.0), letra)          # B-B (e C-C no meio): olha para −x
        return
    L, k = 1.6 * t, 0.8 * t
    for xa, xb, xe in ((x0 - L, x0, x0 - L), (x1, x1 + L, x1 + L)):
        f.prim(N_CORTE, "Linha", [(xa, yc), (xb, yc)])
        f.prim(N_CORTE, "Linha", [(xe, yc), (xe, yc - k)])
        f.texto(N_CORTE, letras[0], (xe, yc - k - 1.0 * t), altura_mm=LETRA_CORTE_MM)
    for ya, yb, ye in ((y0 - L, y0, y0 - L), (y1, y1 + L, y1 + L)):
        f.prim(N_CORTE, "Linha", [(xc, ya), (xc, yb)])
        f.prim(N_CORTE, "Linha", [(xc, ye), (xc + k, ye)])
        f.texto(N_CORTE, letras[1], (xc + k + 0.3 * t, ye), altura_mm=LETRA_CORTE_MM, alinhar="esquerda")


def _corte(f: _Folha, arm: sp.ArmacaoSapata, eixo: str, magro: float, plano: float | None = None) -> list:
    """O corte em coordenadas locais (u ao longo do corte, z para cima, base da sapata em z = 0). Devolve os objetos
    criados, para o arranjo levá-los ao lugar. `plano`: a posição do corte (m; padrão, pelo pilar, `corte_xy`)."""
    d, t = arm.dados, f.t
    n0 = len(f.objetos)
    yc, xc = corte_xy(d)
    v = (yc if eixo == "x" else xc) if plano is None else plano
    S = d.B if eixo == "x" else d.L
    x0, x1, y0, y1 = plataforma(d) if d.h0 is not None else (-d.B / 2, d.B / 2, -d.L / 2, d.L / 2)
    p0, p1 = (x0, x1) if eixo == "x" else (y0, y1)
    h, c = d.h, d.cobrimento
    hb = d.h0 if d.h0 is not None else d.h
    de_concreto = [cn for nome, cn in d.pilares if nome not in d.perfis]      # o metálico não é cortado: vai em vista, sem arranques
    perfil = [(-S / 2, 0.0), (S / 2, 0.0), (S / 2, hb)] + ([(p1, h), (p0, h)] if d.h0 is not None else []) \
        + [(-S / 2, hb)]
    if getattr(arm, "compativel_sapatacalc", True):
        f.prim(N_SECAO, "Polilinha", perfil, fechada=True)
    else:
        # pedido do Eng. Rodrigo (20/11/2026): o corte passa pelo pilar, então o topo da sapata não tem linha no trecho
        # em que o pilar nasce (pilar e sapata são um bloco só no corte, como na prancha 006)
        a, b = (p0, p1) if d.h0 is not None else (-S / 2, S / 2)
        aberto = [(-S / 2, hb), (-S / 2, 0.0), (S / 2, 0.0), (S / 2, hb)]
        if d.h0 is not None:
            aberto = [(p0, h)] + aberto + [(p1, h)]
        f.prim(N_SECAO, "Polilinha", aberto)
        livres, ini = [], a
        for u0, u1 in sorted(tr for cn in de_concreto for tr in trechos_corte(cn, eixo, v)):
            u0, u1 = max(u0, a), min(u1, b)
            if u0 - ini > 1e-9:
                livres.append((ini, u0))
            ini = max(ini, u1)
        if b - ini > 1e-9:
            livres.append((ini, b))
        if d.parede:          # parede de alvenaria: outro material, a junta com o topo da sapata aparece
            livres = [(a, b)]
        for u0, u1 in livres:
            f.prim(N_SECAO, "Linha", [(u0, h), (u1, h)])
    if magro > 1e-9:
        caixa_magro = [(-S / 2, -magro), (S / 2, -magro), (S / 2, 0.0), (-S / 2, 0.0)]
        f.prim(N_MAGRO, "Polilinha", caixa_magro, fechada=True)
        hachura_magro(f, -S / 2, -magro, S / 2, 0.0)

    phi = {p.chave: p.phi / 1000 for p in arm.posicoes}
    # D-382 (regras adotadas): com estribos, as malhas ficam por dentro deles (um ø do estribo acima de c)
    novo = not getattr(arm, "compativel_sapatacalc", True)
    ce = c + (d.estribos.phi / 1000 if (novo and d.estribos is not None) else 0.0)
    ext, inter = sp.primeira_e_segunda(d)          # D-423: a camada de maior momento por baixo
    nivel_z = {("inferior", ext): ce, ("inferior", inter): ce + phi.get(f"inferior_{ext}", 0.0),
               ("superior", ext): h - ce, ("superior", inter): h - ce - phi.get(f"superior_{ext}", 0.0)}
    z_malha = ce + phi.get("inferior_x", 0.0) + phi.get("inferior_y", 0.0) + max(
        [p.phi / 1000 for p in arm.posicoes if p.pilar is not None] or [0.0])

    if novo:     # cada parte cortada do pilar (U cortado nas abas: duas)
        trechos = sorted(tr for cn in de_concreto for tr in trechos_corte(cn, eixo, v))
    else:
        trechos = [tr for tr in (intervalo_corte(cn, eixo, v) for cn in de_concreto) if tr]
    toco = max(0.8 * h, 6.0 * t, pda.ponta_dos_chumbadores([p for nome in d.perfis for p in d.placas.get(nome, ())], 0.0, t))
    vistas = []                 # trechos do pilar em vista (além do plano), para a chamada dos arranques
    if novo:
        # pedido do Eng. Rodrigo (21/11/2026): conforme a direção do corte, a parte do pilar além do plano aparece em
        # vista — as arestas dela, do topo da sapata ao toco, e o topo do toco continuando a linha de interrupção
        topo = h + toco
        for cn in de_concreto:
            vistos, us = vista_alem(cn, eixo, v)
            for u0, u1 in _menos(vistos, trechos):
                vistas.append((u0, u1))
                if not trechos:
                    # pilar só em vista (corte C-C no meio do vão, 27/11/2026): o toco com a linha de interrupção
                    m = u1 - u0
                    f.prim(N_PILAR_CORTE, "Polilinha", [
                        (u0 - 0.15 * m, topo), (u0 + 0.4 * m, topo), (u0 + 0.47 * m, topo + 0.6 * t),
                        (u0 + 0.53 * m, topo - 0.6 * t), (u0 + 0.6 * m, topo), (u1 + 0.15 * m, topo)])
                else:
                    f.prim(N_PILAR_CORTE, "Linha", [(u0, topo), (u1, topo)])
                for u in us:
                    if u0 - 1e-9 <= u <= u1 + 1e-9 and not any(abs(u - a) < 1e-9 or abs(u - b) < 1e-9
                                                                for a, b in trechos):
                        f.prim(N_PILAR_CORTE, "Linha", [(u, h), (u, topo)])
    for nome, cs in d.perfis.items():
        placas = d.placas.get(nome, ())
        pda.no_corte(f, N_PILAR_CORTE, cs, eixo, pda.pe_do_perfil(placas, h), h + toco, 0.6 * t)
        pda.placas_no_corte(f, N_PILAR_CORTE, placas, eixo, h)
    if eixo == "x":
        todas = [p for nome in d.perfis for p in d.placas.get(nome, ())]
        pda.chamar_placas(f, N_COTA, todas, eixo, h, t, chumbadores.na_sapata(arm, todas))
    for k, (u0, u1) in enumerate(trechos):
        topo = h + toco
        m = u1 - u0
        f.prim(N_PILAR_CORTE, "Linha", [(u0, h), (u0, topo)])
        f.prim(N_PILAR_CORTE, "Linha", [(u1, h), (u1, topo)])
        ex = min(0.15 * m, 2.0 * t)              # a linha de interrupção passa pouco das faces (parede longa)
        mz = min(m / 2, 0.40)                    # o zigue-zague no meio, com largura limitada
        um = (u0 + u1) / 2
        if m <= 0.80 + 1e-9:
            zz = [(u0 + 0.4 * m, topo), (u0 + 0.47 * m, topo + 0.6 * t), (u0 + 0.53 * m, topo - 0.6 * t),
                  (u0 + 0.6 * m, topo)]
        else:
            zz = [(um - 0.2 * mz, topo), (um - 0.06 * mz, topo + 0.6 * t), (um + 0.06 * mz, topo - 0.6 * t),
                  (um + 0.2 * mz, topo)]
        f.prim(N_PILAR_CORTE, "Polilinha", [(u0 - ex, topo)] + zz + [(u1 + ex, topo)])
        if d.parede:                             # parede de alvenaria: sem arranques nem chamada
            continue
        o = min(0.04, 0.25 * m)                 # arranques ocultos: do toco até sobre a malha, gancho para fora
        # o gancho do arranque passa acima do círculo das barras cortadas (maior que o ø fora do modo SapataCalc),
        # com ~0,6 mm de vão no papel para as linhas não se tocarem
        folga_circ = 0.0 if not novo else max([0.225 * t - p.phi / 2000 for p in arm.posicoes] + [0.0]) + 0.3 * t
        zb = z_malha + 0.01 + folga_circ
        gancho = min(0.4 * m, 0.30)
        for ub, sg in ((u0 + o, -1.0), (u1 - o, 1.0)):
            if novo and abs(ub + sg * gancho) > S / 2 - c:
                sg = -sg                        # pilar rente à borda (divisa): o gancho vira para dentro da sapata
            f.prim(N_ARRANQUE, "Polilinha", [(ub, topo - 0.9 * t), (ub, zb), (ub + sg * gancho, zb)])
        if k == len(trechos) - 1:
            texto = "PREVER ARRANQUES"
            largura = len(texto) * LARGURA_LETRA * TEXTO_MM * f.mm       # largura da Romans (D-157 a)
            # com o pilar em vista à direita do último trecho e livre à esquerda do primeiro, a chamada vai para a
            # esquerda (texto nunca sobre linha — regras de desenho técnico)
            esq = (any(a >= u1 - 1e-9 for a, _b in vistas) and not any(b <= trechos[0][0] + 1e-9 for _a, b in vistas))
            ua = trechos[0][0] + min(0.04, 0.25 * (trechos[0][1] - trechos[0][0])) if esq else u1 - o
            zt = topo - 1.6 * t
            # à esquerda, além da ponta da linha de interrupção (0,15 da largura do trecho)
            xt = (trechos[0][0] - 0.15 * (trechos[0][1] - trechos[0][0]) - 3.0 * t - largura) if esq else u1 + 1.2 * t
            # texto com a base em zt e sublinhado 0,4 t abaixo dela, que chega ao arranque com a seta aberta na ponta
            # (SapataCalc armacao.py e cad.seta: traços de 0,6 t a ±155°; conferido no DXF do app, P.6a5)
            f.texto(N_COTA, texto, (xt, zt + TEXTO_MM * f.mm / 2), alinhar="esquerda")   # anotação, não nota (P.7f)
            zl = zt - 0.4 * t
            fim = xt if esq else xt + largura
            f.prim(N_COTA, "Linha", [(ua, zl), (fim, zl)])
            for ang in ((25.0, -25.0) if esq else (155.0, -155.0)):
                a = math.radians(ang)
                f.prim(N_COTA, "Linha", [(ua, zl), (ua - 0.6 * t * math.cos(a), zl - 0.6 * t * math.sin(a))])

    # pedido do Eng. Rodrigo (21/11/2026): o círculo das barras cortadas (maior que o ø no papel) não sobrepõe a linha
    # da barra da outra direção. Círculo do lado de dentro da linha: sobe (desce, na face de cima) até tangenciar; do
    # lado de fora (contra o cobrimento): a linha é que se afasta, para o círculo não sair da peça
    def _r_corte(q):
        return max(q.phi / 2000, (0.13 if getattr(arm, "compativel_sapatacalc", True) else 0.225) * t)
    def _zc_corte(q):
        """Centro do círculo da barra cortada: no eixo da barra; com estribos, a camada de baixo fica tangente por
        cima do ramo de baixo deles (o círculo é maior que o ø e passaria por cima da linha do estribo)."""
        sg = 1.0 if q.face == "inferior" else -1.0
        zc0 = nivel_z[(q.face, q.direcao)] + sg * q.phi / 2000
        if novo and arm.estribos and q.face == "inferior":
            zc0 = max(zc0, c + _r_corte(q) + 0.12 * t)
        return zc0
    z_linha = {}
    if novo:
        for face, sg in (("inferior", 1.0), ("superior", -1.0)):
            linhas = [q for q in arm.posicoes if q.face == face and q.direcao == eixo]
            circs = [q for q in arm.posicoes if q.face == face and q.direcao != eixo and not e_porta_estribos(q)]
            if not linhas or not circs:
                continue
            zl = nivel_z[(face, eixo)]
            for q in circs:
                zc0 = _zc_corte(q)
                if sg * (nivel_z[(face, q.direcao)] - nivel_z[(face, eixo)]) < 0:   # camada do círculo por fora
                    zl = zl + sg * max(0.0, _r_corte(q) + 0.12 * t - sg * (zl - zc0))
            z_linha[face] = zl
    # caixas dos estribos inteiros no plano do corte (u0, u1, topo), para o porta-estribos no canto de dentro
    caixas_est = []
    for est in arm.estribos:
        for (x0, y0, x1, y1), hh in zip(est.tracos, est.alturas):
            pa, pb, ua, ub = ((y0, y1, x0, x1) if eixo == "x" else (x0, x1, y0, y1))
            if abs(pa / 100 - v) < 0.02 and abs(pb / 100 - v) < 0.02 and abs(ub - ua) / 100 > 0.01:
                caixas_est.append((min(ua, ub) / 100 - est.phi / 2000, max(ua, ub) / 100 + est.phi / 2000,
                                   c + hh / 100, min(ua, ub) / 100, max(ua, ub) / 100))
    # ramos verticais dos estribos no corte (u, z0, z1): o círculo da barra cortada não os sobrepõe (pedido do
    # Eng. Rodrigo, 21/11/2026) — fica tangente a eles, do lado em que a barra está
    ramos_est = []
    for est in arm.estribos:
        for (x0, y0, x1, y1), hh in zip(est.tracos, est.alturas):
            pa, pb, ua, ub = ((y0, y1, x0, x1) if eixo == "x" else (x0, x1, y0, y1))
            pa, pb, ua, ub = pa / 100, pb / 100, ua / 100, ub / 100
            if abs(pa - v) < 0.02 and abs(pb - v) < 0.02 and abs(ub - ua) > 0.01:
                ramos_est += [(min(ua, ub) - est.phi / 2000, c, c + hh / 100),
                              (max(ua, ub) + est.phi / 2000, c, c + hh / 100)]
            elif min(pa, pb) - 1e-6 <= v <= max(pa, pb) + 1e-6 and abs(ub - ua) <= 0.01:
                ramos_est.append((ua, c, c + hh / 100))

    # pernas das barras no plano do corte (verticais nas pontas da reta): o círculo da outra direção fica por dentro do
    # canto, tangente a elas (no modo novo)
    if novo:
        for q in arm.posicoes:
            if q.direcao != eixo:
                continue
            if q.pilar is not None and not (min(q.coordenadas) / 100 - 1e-9 <= (xc if eixo == "y" else yc)
                                            <= max(q.coordenadas) / 100 + 1e-9):
                continue
            ze = nivel_z[(q.face, q.direcao)]
            z0, z1 = (ze, ze + q.perna / 100) if q.face == "inferior" else (ze - q.perna / 100, ze)
            for ue in ((q.centro - q.reta / 2) / 100, (q.centro + q.reta / 2) / 100):
                ramos_est.append((ue, z0, z1))

    def _u_livre(uc, zc, r):
        folga = r + 0.12 * t
        lim = S / 2 - c - r
        for ue, z0, z1 in ramos_est:
            if z0 - r <= zc <= z1 + r and abs(uc - ue) < folga:
                un = ue + (folga if uc >= ue else -folga)
                if abs(un) > lim:                       # não sai da peça: passa para o outro lado do ramo
                    un = ue - (folga if uc >= ue else -folga)
                uc = un
        return uc

    def _zc_final(q, zc, r):
        """pedido do Eng. Rodrigo (21/11/2026): o círculo (maior que o ø) não sobrepõe a linha da barra da outra
        direção — fica tangente a ela, do lado da camada dele, com a meia espessura das linhas de vão"""
        zl = z_linha.get(q.face, nivel_z.get((q.face, eixo)))
        if zl is None or not any(o.face == q.face and o.direcao == eixo for o in arm.posicoes):
            return zc
        folga = r + 0.12 * t
        return max(zc, zl + folga) if zc > zl else min(zc, zl - folga)

    # círculos da camada de baixo (u, topo): a perna da superior que desce sobre um deles para tangente por cima
    # (a ponta se apoia na barra de baixo; no papel o círculo é maior que o ø)
    topos_inf = []
    if novo:
        for q in arm.posicoes:
            if q.face == "inferior" and q.direcao != eixo:
                rq = _r_corte(q)
                zq = _zc_final(q, _zc_corte(q), rq)
                topos_inf += [(u / 100, zq + rq + 0.12 * t, rq) for u in q.coordenadas]

    for pos in arm.posicoes:
        f.conjunto = pos.nome                      # a barra no corte e os círculos dela (23/11/2026)
        z = z_eixo = nivel_z[(pos.face, pos.direcao)]
        if pos.direcao == eixo and pos.face in z_linha:
            z = z_linha[pos.face]           # a ponta das pernas não muda (o comprimento é o da barra)
        if pos.direcao == eixo:
            # faixa sob pilar: só se o corte passa por ela
            if pos.pilar is not None and not (min(pos.coordenadas) / 100 - 1e-9 <= (xc if eixo == "y" else yc)
                                              <= max(pos.coordenadas) / 100 + 1e-9):
                continue
            a, b = (pos.centro - pos.reta / 2) / 100, (pos.centro + pos.reta / 2) / 100
            m = d.malhas.get(pos.chave)
            topo = h if m is not None and m.vao is not None else hb        # barra da plataforma: perna pela altura h
            if novo:                                   # D-382: a ponta pela perna (arredondada para baixo)
                ponta = z_eixo + pos.perna / 100 if pos.face == "inferior" else z_eixo - pos.perna / 100
            else:
                ponta = topo - c if pos.face == "inferior" else h - c - pos.perna / 100
            # no corte a barra superior está no plano e é vista: linha cheia de ferro, como a inferior (regras de
            # desenho técnico, Eng. Rodrigo, 20/11/2026); no modo SapataCalc fica a camada das ocultas do app
            pa = pb = ponta
            if novo and pos.face == "superior":
                for uq, zt, rq in topos_inf:
                    if abs(uq - a) < rq + 0.12 * t:
                        pa = max(pa, zt)
                    if abs(uq - b) < rq + 0.12 * t:
                        pb = max(pb, zt)
            f.prim(N_BARRA if (pos.face == "inferior" or novo) else N_BARRA_SUP, "Polilinha",
                   [(a, pa), (a, z), (b, z), (b, pb)])
        else:
            # pedido do Eng. Rodrigo (20/11/2026): círculo maior, ~0,9 mm de diâmetro no papel, como na prancha 006
            # (no modo SapataCalc fica o 0,13·t do app, D-149)
            r = max(pos.phi / 2000, (0.13 if getattr(arm, "compativel_sapatacalc", True) else 0.225) * t)
            zc = _zc_corte(pos) if novo else (z + pos.phi / 2000 if pos.face == "inferior" else z - pos.phi / 2000)
            zl = z_linha.get(pos.face, nivel_z.get((pos.face, eixo)))
            if novo and e_porta_estribos(pos) and caixas_est:
                # porta-estribos no canto de cima, por dentro do estribo e tangente aos dois lados dele
                folga = r + 0.12 * t
                for u in pos.coordenadas:
                    uc = u / 100
                    for a, b, topo_e, ea, eb in caixas_est:
                        if abs(uc - ea) < 1e-3 or abs(uc - eb) < 1e-3:
                            x = a + folga if abs(uc - ea) < 1e-3 else b - folga
                            f.prim(N_BARRA_CORTE, "Círculo", [(x, topo_e - folga)], raio=r)
                            break
                    else:
                        f.prim(N_BARRA_CORTE, "Círculo", [(_u_livre(uc, zc, r), zc)], raio=r)
                continue
            if novo:
                zc = _zc_final(pos, zc, r)
            for u in pos.coordenadas:
                if -S / 2 < u / 100 < S / 2:
                    f.prim(N_BARRA_CORTE, "Círculo", [(_u_livre(u / 100, zc, r) if novo else u / 100, zc)], raio=r)

    # estribos (SapataCalc): no plano do corte (os dois ramos a menos de 2 cm dele), o estribo inteiro; atravessados
    # pelo corte, um ramo vertical
    for est in arm.estribos:
        f.conjunto = est.nome
        for (x0, y0, x1, y1), hh in zip(est.tracos, est.alturas):
            pa, pb, ua, ub = ((y0, y1, x0, x1) if eixo == "x" else (x0, x1, y0, y1))
            pa, pb, ua, ub, hh = pa / 100, pb / 100, ua / 100, ub / 100, hh / 100
            if abs(pa - v) < 0.02 and abs(pb - v) < 0.02 and abs(ub - ua) > 0.01:
                a, b = min(ua, ub) - est.phi / 2000, max(ua, ub) + est.phi / 2000
                f.prim(N_BARRA, "Polilinha", [(a, c), (b, c), (b, c + hh), (a, c + hh)], fechada=True)
            elif min(pa, pb) - 1e-6 <= v <= max(pa, pb) + 1e-6 and abs(ub - ua) <= 0.01:
                f.prim(N_BARRA, "Linha", [(ua, c), (ua, c + hh)])
    f.conjunto = ""

    zs = ([-magro] if magro > 1e-9 else []) + [0.0, hb] + ([h] if d.h0 is not None else [])
    for a, b in zip(zs, zs[1:]):
        f.cota((-S / 2, a), (-S / 2, b), (-1.0, 0.0), 2.5 * t, b - a)
    if d.h0 is not None:
        f.cota((S / 2, 0.0), (S / 2, h), (1.0, 0.0), 2.5 * t, h)
    return f.objetos[n0:]


def notas(arm: sp.ArmacaoSapata, magro: float = MAGRO_PADRAO) -> list[str]:
    d = arm.dados
    lin = [f"Cobrimento c = {sp.br_num(d.cobrimento * 100, 1)} cm. Medidas em cm.",
           f"Aço CA {d.aco.rstrip('AB')}" + (f"; concreto fck = {sp.br_num(d.fck, 0)} MPa." if d.fck else ".")]
    if magro > 1e-9:
        lin.append(f"Lastro de concreto magro com {sp.br_num(magro * 100, 1)} cm sob a sapata.")
    if not d.pilares or any(nome not in d.perfis for nome, _c in d.pilares):          # o metálico não tem arranques
        lin.append("Arranques dos pilares não detalhados.")
    return lin + list(arm.avisos)


def _titulo_corte(f: _Folha, objetos: list, nome: str) -> None:
    x0, y0, x1, _ = f.caixa(objetos)
    f.texto(N_CORTE, nome, ((x0 + x1) / 2, y0 - 2.5 * f.t), altura_mm=TITULO_CORTE_MM)   # abaixo do texto das cotas


def documento(arm: sp.ArmacaoSapata, escala: int | None = None, magro: float = MAGRO_PADRAO,
              letras: tuple = ("A", "B"), titulos_corte: bool = True) -> dd.DocumentoDesenho:
    """Documento "armadura_fundacao" da sapata no arranjo do SapataCalc (REFERENCIA-SAPATACALC 3): título e escala em
    cima; planta com as marcas dos cortes; à direita, o CORTE B-B girado e os croquis das paralelas a y (girados,
    superior antes da inferior); abaixo da planta, o CORTE A-A e os croquis das paralelas a x; tabela de ferros,
    resumo de aço sem perdas e notas à direita, embaixo. `magro`: lastro de concreto magro (m), só no desenho.
    `letras`: as dos cortes (P.6a4d2b: a sapata do P2 na prancha da viga alavanca usa C e D)."""
    d = arm.dados
    escala_pedida = escala
    escala = escala or escala_padrao(d)
    magro = max(0.0, float(magro or 0.0))
    f = _Folha(escala)
    t = f.t
    vao = VAO * t
    faixas = _planta(f, arm)
    _cotas_planta(f, d, arm.compativel_sapatacalc)
    meio = None if arm.compativel_sapatacalc else corte_no_meio(d)
    if meio is not None and len(letras) < 3:
        letras = (*letras, chr(ord(letras[1]) + 1))
    _marcas_corte(f, d, f.caixa(), letras if meio is not None else letras[:2])
    planta = f.caixa()

    # CORTE B-B girado à direita da planta; u = y fica alinhado com a planta. Na associada, o C-C no meio do vão ao
    # lado (pedido do Eng. Rodrigo, 27/11/2026)
    direita = planta[2]
    for plano, letra in [(None, letras[1])] + ([(meio, letras[2])] if meio is not None else []):
        bb = _corte(f, arm, "y", magro, plano)
        _girar_90(bb)
        cx = f.caixa(bb)
        _transladar(bb, direita + vao - cx[0], 0.0)
        if titulos_corte:
            _titulo_corte(f, bb, f"CORTE {letra}-{letra}")
        direita = f.caixa()[2]
    for pos in _por_direcao(arm, "y"):
        n0 = len(f.objetos)
        with f.no_conjunto(pos.nome):
            _croqui(f, pos, d.aco, faixas[pos.nome], (0.0, 0.0), girado=True)
        novos = f.objetos[n0:]
        cx = f.caixa(novos)
        _mover_croqui(novos, direita + vao - cx[0], -(cx[1] + cx[3]) / 2)
        direita = f.caixa()[2]
    linha1 = f.caixa()

    # CORTE A-A abaixo da planta e, abaixo dele, os croquis das paralelas a x
    n_baixo = len(f.objetos)
    aa = _corte(f, arm, "x", magro)
    cx = f.caixa(aa)
    _transladar(aa, 0.0, planta[1] - vao - cx[3])
    if titulos_corte:      # 08/12/2026: sem eles por critério (`titulos_corte_sapatas`), como a entrega
        _titulo_corte(f, aa, f"CORTE {letras[0]}-{letras[0]}")
    baixo = f.caixa(f.objetos[n_baixo:])[1]
    for pos in _por_direcao(arm, "x"):
        n0 = len(f.objetos)
        with f.no_conjunto(pos.nome):
            _croqui(f, pos, d.aco, faixas[pos.nome], (0.0, 0.0), girado=False)
        novos = f.objetos[n0:]
        cx = f.caixa(novos)
        _mover_croqui(novos, -(cx[0] + cx[2]) / 2, baixo - vao - cx[3])
        baixo = f.caixa(f.objetos[n_baixo:])[1]

    # croquis dos estribos lado a lado, abaixo (SapataCalc)
    xe = f.caixa(f.objetos[n_baixo:])[0]
    for est in arm.estribos:
        n0 = len(f.objetos)
        with f.no_conjunto(est.nome):
            _croqui_estribo(f, est, d.aco, arm.compativel_sapatacalc)
        novos = f.objetos[n0:]
        cx = f.caixa(novos)
        _mover_croqui(novos, xe - cx[0], baixo - vao - cx[3])
        xe = f.caixa(novos)[2] + vao
    baixo = f.caixa(f.objetos[n_baixo:])[1]

    # tabela e resumo à direita do corte A-A e dos croquis de baixo, abaixo da linha da planta; notas embaixo
    xt = max(planta[2], f.caixa(f.objetos[n_baixo:])[2]) + vao
    yt = linha1[1] - vao
    tabela = rf.TabelaFerros(tipo="ferros", origem=(xt, yt), elemento=d.nome, perdas=0.0, formato=FORMATO)
    f.objetos.append(dd.ObjetoDesenho(nivel=N_TABELA, tabela=tabela))
    doc = dd.DocumentoDesenho(tipo="armadura_fundacao", nome=d.nome, escala=escala,
                              niveis=[dd.NivelDesenho(n, nome) for n, nome in NIVEIS], objetos=f.objetos)
    cx = rf.caixa_do_objeto(tabela, doc, escala)
    resumo = rf.TabelaFerros(tipo="resumo", origem=(xt, cx[1] - 2.5 * t), elemento=d.nome, perdas=0.0,
                             formato=FORMATO)
    f.objetos.append(dd.ObjetoDesenho(nivel=N_TABELA, tabela=resumo))
    yn = rf.caixa_do_objeto(resumo, doc, escala)[1] - 2.0 * t
    linhas = ["NOTAS:"] + [l for n in notas(arm, magro) for l in quebrar(n)]
    for i, linha in enumerate(linhas):
        f.texto(N_NOTAS, linha, (xt, yn - i * 1.6 * t), alinhar="esquerda")

    # título em cima, à esquerda da planta
    y1 = f.caixa()[3]
    f.texto(N_CORTE, f"(ESCALA 1:{escala})", (planta[0], y1 + 1.5 * t), alinhar="esquerda")    # TEXTARM, como a 004
    f.texto(N_TITULO, d.nome, (planta[0], y1 + 3.3 * t + (NOME_MM - TEXTO_MM) * f.mm / 2), altura_mm=NOME_MM,
            alinhar="esquerda")
    doc.aplicacao = {"tipo": "sapata", "dados": sp.para_dict(d), "magro": magro, "escala": escala_pedida,
                     "formato": FORMATO, "objetos": [o.id for o in doc.objetos]}
    if not titulos_corte:
        doc.aplicacao["titulos_corte"] = False      # o refazer do formulário mantém a escolha
    return doc


ESCALAS_ACEITAS = (None, 20, 25, 50)
MAGRO_MAX = 0.50                  # m, o mesmo limite do campo da janela


def validar_aplicacao(app: dict) -> list[str]:
    """Erros dos dados de sapata gravados num documento (P.6a3, revisão): dados que `sapata.validar` aceita, lastro
    numérico e não negativo, escala automática ou uma das da janela."""
    if not isinstance(app, dict) or app.get("tipo") != "sapata":
        return ["o desenho não é de sapata"]
    erros = []
    try:
        sp.de_dict(app.get("dados"))
    except (ValueError, TypeError) as erro:
        erros.append(f"dados da sapata: {erro}")
    magro = app.get("magro", MAGRO_PADRAO)
    if not (isinstance(magro, (int, float)) and not isinstance(magro, bool) and math.isfinite(magro)
            and 0 <= magro <= MAGRO_MAX):
        erros.append(f"lastro de concreto magro deve ser número de 0 a {MAGRO_MAX * 100:g} cm")
    if app.get("escala") not in ESCALAS_ACEITAS:
        erros.append(f"escala da sapata deve ser automática ou 1:{', 1:'.join(str(e) for e in ESCALAS_ACEITAS[1:])}")
    return erros


def novo(d: sp.SapataDados, escala: int | None = None, magro: float = MAGRO_PADRAO,
         titulos_corte: bool = True) -> dd.DocumentoDesenho:
    """Documento novo da sapata (P.6a3a): detalha e desenha."""
    return documento(sp.detalhar(d), escala, magro, titulos_corte=titulos_corte)


def refazer(doc: dd.DocumentoDesenho, d: sp.SapataDados, escala: int | None = None,
            magro: float = MAGRO_PADRAO):
    """Comando do formulário (P.6a3a), com desfazer: troca os objetos que a aplicação gerou pelos da sapata com os
    dados novos; o que foi desenhado à mão no documento fica. A escala, os níveis da aplicação e os dados mudam junto.
    Mudança feita à mão num objeto gerado (mover um texto, editar o ferro) se perde ao refazer (D-153: é desenho da
    aplicação)."""
    from estructo.desenho import comandos_documento as cd
    try:
        novo_doc = novo(d, escala, magro, titulos_corte=doc.aplicacao.get("titulos_corte", True) is not False)
    except ValueError as erro:
        raise cd.ComandoRecusado(str(erro)) from erro
    gerados = set(doc.aplicacao.get("objetos", [])) if doc.aplicacao.get("tipo") == "sapata" else set()
    apagados = tuple(cd.EntradaDocumento(o.id, k, o) for k, o in enumerate(doc.objetos) if o.id in gerados)
    restam = len(doc.objetos) - len(apagados)
    criados = tuple(cd.EntradaDocumento(o.id, restam + i, o) for i, o in enumerate(novo_doc.objetos))
    if doc.aplicacao.get("exigido"):        # conferência (22/11/2026): a exigência do cálculo fica com o detalhe
        novo_doc.aplicacao["exigido"] = copy.deepcopy(doc.aplicacao["exigido"])
    numeros = {n.numero for n in doc.niveis}
    niveis = copy.deepcopy(doc.niveis) + [n for n in novo_doc.niveis if n.numero not in numeros]
    props = (("niveis", copy.deepcopy(doc.niveis), niveis), ("escala", doc.escala, novo_doc.escala),
             ("aplicacao", copy.deepcopy(doc.aplicacao), novo_doc.aplicacao))
    return cd.DiferencaDocumento(f"Sapata {d.nome}", doc.id, criados=criados, apagados=apagados, propriedades=props)


def _mover_croqui(objetos: list, dx: float, dy: float) -> None:
    """Translada o croqui: o eixo do ferro (a faixa fica na planta) e os textos das medidas."""
    for o in objetos:
        if o.ferro is not None:
            o.ferro.pontos = [(x + dx, y + dy) for x, y in o.ferro.pontos]
            if o.ferro.chamada is not None:
                o.ferro.chamada = [o.ferro.chamada[0] + dx, o.ferro.chamada[1] + dy]
    _transladar(objetos, dx, dy)
