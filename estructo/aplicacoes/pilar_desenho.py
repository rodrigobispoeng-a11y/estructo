"""U.13c: documento de desenho da armação do pilar, no modelo da prancha de pilares do escritório (enviada pelo
Eng. Rodrigo em 15/11/2026, PDF e DXF guardados só na pasta privada do projeto, nunca no repositório). Sem Qt.

Arranjo do modelo (uma coluna por pilar, os lances empilhados de baixo para cima):
- título "Pn Lances i - j" no alto, à esquerda (4 mm de papel);
- em cada lance, à esquerda, a SEÇÃO em 1:25 (contorno, estribo, barras cortadas, cotas das duas medidas e o texto
  "n Nk ø φ" das longitudinais embaixo) e o ESTRIBO rebatido em 1:25 embaixo dela (ou ao lado, quando o lance é baixo),
  com as medidas internas; no meio, a linha de cada nível com o nome (3 mm) e o pé-direito com setas (2,5 mm); à
  direita, a ELEVAÇÃO em 1:50: as barras de cada lance em pé, do nível de baixo até o topo mais o traspasse (as de
  lances vizinhos afastadas 2 mm de papel para a emenda aparecer), o arranque abaixo do primeiro nível, e as faixas
  dos estribos ao lado (a do trecho do traspasse, adensada pela 9.5.2.4, separada da do resto do lance, com o estribo
  dela rebatido embaixo do outro);
- "1:25" embaixo das seções e "1:50" em pé embaixo da elevação; moldura em volta do pilar.

O documento fica em 1:50 (a elevação); as seções e os estribos rebatidos são desenhados com as medidas multiplicadas
por 2, para saírem em 1:25 no papel, com as cotas escritas pela medida real. Cada posição é um `Ferro` (a tabela geral da
folha sai deles, como em todo documento da Fase P): as longitudinais e o arranque em pé na elevação, com o comprimento
declarado pela armação (U.13a); os estribos com a faixa na elevação e o desenho no estribo rebatido (o resto do
lance) e num segundo estribo rebatido embaixo dele, ou ao lado (o trecho do traspasse), com o comprimento declarado. Textos no formato do escritório
(`ferro_desenho.FORMATO_ESCRITORIO`). Coordenadas em m: x da coluna do pilar (0 no canto esquerdo das seções), y na
cota do edifício.

Camadas: os nomes dos níveis dão a categoria do escritório na folha (`saida_folha.categoria_do_nivel`): Armaduras →
FERRO, Barras cortadas → barras cortadas, Título → TITULOS, o resto em TEXTARM. Os nomes dos níveis do edifício vão em
INDICACAO na prancha-modelo: a ligação fica com o Emitir.
"""
from __future__ import annotations

from estructo.desenho.titulos import TITULO_DETALHE_MM
import math

from estructo.aplicacoes import sapata_desenho as sd
from estructo.desenho import documento as dd
from estructo.desenho import ferro_desenho as fd
from estructo.desenho import tipos_ferro as tf
from estructo.desenho.ferro_desenho import FORMATO_ESCRITORIO, Ferro
from estructo.desenho.ferros import texto_bitola
from estructo.desenho.fonte_romans import largura_do_texto
from contextvars import ContextVar

# critério `detalhamento_nome_nivel` (pedido de 26/11/2026): o nome do nível escrito no detalhe; o nome completo continua
# sendo a chave dos lances (`LanceArmacao.nivel`), só o texto muda
NOME_COMPLETO, INICIAIS = "Nome completo", "Iniciais (FUN, TER, TIP, COB)"
# EO.5 (07/12/2026, entrega real da OBRA-3: «TERREO», «SUPERIOR» no lance, sem o «01-» do TQS): o padrão
NOME_CURTO = "Nome sem a numeração (01-TERREO → TERREO)"
NOME_DO_NIVEL: ContextVar[str] = ContextVar("nome_do_nivel", default=NOME_CURTO)


def rotulo_do_nivel(nome: str) -> str:
    """O texto do nível no detalhe pelo critério em vigor (`NOME_DO_NIVEL`)."""
    from estructo.modelo import iniciais_do_nivel, nome_curto
    if NOME_DO_NIVEL.get() == INICIAIS:
        return iniciais_do_nivel(nome_curto(nome))
    if NOME_DO_NIVEL.get() == NOME_CURTO:
        return nome_curto(nome)
    return nome

N_FORMA, N_FERRO, N_COTA, N_TITULO = 216, 220, 221, 222
N_BARRA_CORTE, N_NIVEL, N_PILAR, N_VISTAS = 224, 227, 228, 235
NIVEIS = ((N_FORMA, "Forma"), (N_FERRO, "Armaduras"), (N_COTA, "Cotas"), (N_TITULO, "Título"),
          (N_BARRA_CORTE, "Barras cortadas"), (N_NIVEL, "Níveis do edifício"), (N_PILAR, "Pilar (seção)"),
          (N_VISTAS, "Textos e escalas"))
ESCALA = 50
K_SECAO = 2.0                          # 1:25 dentro do documento em 1:50
TITULO_MM, NIVEL_MM, PE_DIREITO_MM, ESCALA_MM, TEXTO_MM = TITULO_DETALHE_MM, 3.0, 2.5, 3.0, 2.0
# posições na coluna, em mm de papel a partir do canto esquerdo das seções (prancha-modelo, D-311)
X_NIVEL_MM = 66.8                      # setas do pé-direito e marca do nível
X_BARRA_MM = 85.0                      # barras da elevação (mais perto da cota do pé-direito, pedido de 15/11/2026 14h16)
AFASTA_LANCE_MM = 2.0                  # barras de lances vizinhos, para a emenda aparecer
X_FAIXA_MM = 90.0                      # faixas dos estribos (5 mm à direita das barras)
MARGEM_MM = 8.0                        # moldura
GANCHO_CROQUI_M = 0.0825               # segunda perna do gancho no croqui do estribo (0,33 cm de papel em 1:25, 011)
GRAMPO_CROQUI_M = (0.025, 0.05)       # afastamento dos ganchos e perna no croqui do grampo (prancha 011)
FOLGA_PONTA_M = 0.0075                # a outra ponta para antes do canto (prancha 011)
RAIO_BARRA_MM = 0.5                    # barra em corte (1 mm de diâmetro no papel)
ACO_FERRO = {"CA-50": "50A", "CA-60": "60A"}


def _croqui_estribo(larg: float, alt: float) -> tuple[list, tuple]:
    """Pontos do croqui do estribo (m, canto de baixo à esquerda na origem) e a cota do lado curto (meio da primeira
    perna do gancho, normal para fora, ângulo de leitura), como na prancha 011 (D-355).

    No referencial da 011 (lado comprido W deitado, lado curto H à esquerda): ponta, vértice, (0,0), (W,0), (W,H),
    (0,H), (0, folga); o vértice a H do canto (0,0) na direção de 120° e a ponta a 8,25 cm do vértice a 30°. O
    estribo em pé gira de −90°: (u, v) → (v, W − u)."""
    W, H = max(larg, alt), min(larg, alt)
    a1, a2 = math.radians(120.0), math.radians(30.0)
    v = (H * math.cos(a1), H * math.sin(a1))
    ponta = (v[0] + GANCHO_CROQUI_M * math.cos(a2), v[1] + GANCHO_CROQUI_M * math.sin(a2))
    ref = [ponta, v, (0.0, 0.0), (W, 0.0), (W, H), (0.0, H), (0.0, FOLGA_PONTA_M)]
    meio, normal, ang = (v[0] / 2, v[1] / 2), (-math.cos(a2), -math.sin(a2)), a1   # normal: para fora do retângulo
    if larg < alt:
        gira = lambda p: (p[1], W - p[0])               # noqa: E731
        ref = [gira(p) for p in ref]
        meio, normal, ang = gira(meio), (normal[1], -normal[0]), ang - math.pi / 2
    while ang > math.pi / 2 + 1e-9:                    # o texto sempre legível
        ang -= math.pi
    while ang <= -math.pi / 2 + 1e-9:
        ang += math.pi
    return ref, (meio, normal, ang)


def _laco_grampo(a: float, b: float, rw: float, perna: float, lados: int = 8) -> list:
    """Laço do estribo suplementar na seção (011): das barras em a e b sobre o eixo (deslocamento 0), o lado inteiro
    em +rw, meia volta de raio rw em cada barra e as pontas em −rw voltando `perna` (sem passar do meio)."""
    perna = min(perna, (b - a) / 2.0 * 0.8)
    meia = lambda cx, de, ate: [(cx + rw * math.cos(t), rw * math.sin(t))          # noqa: E731
                                for t in (de + (ate - de) * i / lados for i in range(lados + 1))]
    return ([(a + perna, -rw)] + meia(a, -math.pi / 2, -3 * math.pi / 2) + meia(b, math.pi / 2, -math.pi / 2)
            + [(b - perna, -rw)])

class _Pilar:
    def __init__(self, escala: int):
        self.f = sd._Folha(escala)
        self.mm = escala / 1000.0

    def x(self, v_mm: float) -> float:
        return v_mm * self.mm

    # ------------------------------------------------------------------ seção e estribo (1:25)
    def secao(self, la, posicoes, x0: float, y0: float, cobrimento: float, nx: int, ny: int,
              grampos: bool = False) -> tuple:
        """Seção com o canto de baixo à esquerda em (x0, y0); devolve a caixa. `posicoes`: [(posição, quantidade)] das
        barras do lance, uma chamada cada (bitola de canto, U.13e3d: a dos cantos primeiro)."""
        if la.forma == "circular":
            return self._secao_circular(la, posicoes[0][0], x0, y0, cobrimento)
        if la.forma in ("L", "U", "T"):
            return self._secao_composta(la, posicoes, x0, y0, cobrimento)
        f, k = self.f, K_SECAO
        b, h = la.b * k, la.h * k
        # a seção com a hachura sólida do pilar, como na prancha 011 do escritório (SOLID na HACHURA, cor 9; pedido
        # de 15/11/2026): no nível do pilar, a folha leva a hachura para a camada HACHURA e o contorno para TEXTARM
        from estructo.aplicacoes.sapata_desenho import COR_PILAR
        from estructo.modelo.elementos import DesenhoPlanta
        contorno = [(x0, y0), (x0 + b, y0), (x0 + b, y0 + h), (x0, y0 + h)]
        f.objetos.append(dd.ObjetoDesenho(nivel=N_PILAR, anotacao=DesenhoPlanta(
            tipo="Hachura", pontos=list(contorno), padrao_hachura="Sólida", cor=COR_PILAR, opacidade=1.0)))
        f.prim(N_PILAR, "Polilinha", contorno, fechada=True)
        c = cobrimento * k
        f.prim(N_FORMA, "Polilinha", [(x0 + c, y0 + c), (x0 + b - c, y0 + c), (x0 + b - c, y0 + h - c),
                                      (x0 + c, y0 + h - c)], fechada=True)
        # cada barra encostada no estribo com o seu φ (como o `ArranjoRetangular.barras`): os cantos com a bitola de
        # canto, as intermediárias igualmente espaçadas entre os eixos dos cantos
        phi_c = la.bitola_canto_mm if getattr(la, "mista", False) else la.bitola_mm
        d = (cobrimento + la.estribo_mm / 1000.0 + phi_c / 2000.0) * k
        di = (cobrimento + la.estribo_mm / 1000.0 + la.bitola_mm / 2000.0) * k
        xs = [x0 + d + i * (b - 2 * d) / (nx - 1) for i in range(nx)]
        ys = [y0 + d + j * (h - 2 * d) / (ny - 1) for j in range(ny)]
        cantos = [(x, y) for y in (ys[0], ys[-1]) for x in (xs[0], xs[-1])]
        meios = [(x, y) for y in (y0 + di, y0 + h - di) for x in xs[1:-1]] + \
                [(x, y) for x in (x0 + di, x0 + b - di) for y in ys[1:-1]]
        pontos = cantos + meios
        for p, phi in [(p, phi_c) for p in cantos] + [(p, la.bitola_mm) for p in meios]:
            f.prim(N_BARRA_CORTE, "Círculo", [p], raio=max(phi / 2000.0 * k, self.x(RAIO_BARRA_MM)))
        n_grampos = 0
        if grampos:
            # grampos (18.2.4): as barras sem a proteção do estribo, ligadas à da face oposta (só o traço, sem posição;
            # o ferro é o grampo rebatido)
            from types import SimpleNamespace as _B

            from estructo.pilares.transversal import barras_sem_protecao
            sem = barras_sem_protecao([_B(x=px / k, y=py / k) for px, py in pontos], phi_t_mm=la.estribo_mm)
            # na seção, como o estribo suplementar da 011 (pedido de 15/11/2026): abraça as duas barras com meia volta
            # e volta 5 cm do outro lado (o lado inteiro em cima ou à esquerda, as pontas embaixo ou à direita); preto,
            # no nível do contorno do estribo na seção, como o estribo (pedido de 15/11/2026 13h10 Cuiabá)
            rw = max(la.bitola_mm / 2000.0 * k, self.x(RAIO_BARRA_MM)) + la.estribo_mm / 2000.0 * k
            perna = GRAMPO_CROQUI_M[1] * k
            for v in sorted({round(pontos[i][0], 9) for i in sem if xs[0] < pontos[i][0] < xs[-1]}):
                laco = _laco_grampo(y0 + di, y0 + h - di, rw, perna)   # no referencial do grampo deitado
                f.prim(N_FORMA, "Polilinha", [(v - q, p) for p, q in laco])
                n_grampos += 1
            for v in sorted({round(pontos[i][1], 9) for i in sem if ys[0] < pontos[i][1] < ys[-1]}):
                f.prim(N_FORMA, "Polilinha", [(p, v + q) for p, q in _laco_grampo(x0 + di, x0 + b - di, rw, perna)])
                n_grampos += 1
        f.cota((x0, y0 + h), (x0 + b, y0 + h), (0.0, 1.0), self.x(2.0), la.b)
        f.cota((x0, y0), (x0, y0 + h), (-1.0, 0.0), self.x(2.0), la.h)
        for j, (pos, q) in enumerate(posicoes):
            f.texto(N_COTA, f"{q} N{pos.numero} ø {texto_bitola(pos.bitola_mm)}",
                    (x0, y0 - self.x(3.0) * (j + 1)), alinhar="esquerda")
        return f.caixa(f.objetos[-(len(pontos) + n_grampos + 5 + len(posicoes)):])

    def _secao_circular(self, la, posicao, x0: float, y0: float, cobrimento: float) -> tuple:
        """Seção circular (U.13e3c1) na caixa com o canto de baixo à esquerda em (x0, y0): contorno, cobrimento e as
        barras igualmente espaçadas no círculo de raio D/2 − (c + φt + φℓ/2), a primeira em +x (como o
        `ArranjoCircular`); a cota do diâmetro em cima."""
        f, k = self.f, K_SECAO
        r_ext = la.b / 2.0 * k
        centro = (x0 + r_ext, y0 + r_ext)
        # a hachura sólida do pilar, como na seção retangular (prancha 011; polígono de 72 lados por baixo do círculo)
        from estructo.aplicacoes.sapata_desenho import COR_PILAR
        from estructo.modelo.elementos import DesenhoPlanta
        f.objetos.append(dd.ObjetoDesenho(nivel=N_PILAR, anotacao=DesenhoPlanta(
            tipo="Hachura", pontos=[(centro[0] + r_ext * math.cos(2 * math.pi * i / 72),
                                     centro[1] + r_ext * math.sin(2 * math.pi * i / 72)) for i in range(72)],
            padrao_hachura="Sólida", cor=COR_PILAR, opacidade=1.0)))
        f.prim(N_PILAR, "Círculo", [centro], raio=r_ext)
        f.prim(N_FORMA, "Círculo", [centro], raio=r_ext - cobrimento * k)
        r = (la.b / 2.0 - cobrimento - la.estribo_mm / 1000.0 - la.bitola_mm / 2000.0) * k
        rb = max(la.bitola_mm / 2000.0 * k, self.x(RAIO_BARRA_MM))
        for i in range(la.n_barras):
            a = 2.0 * math.pi * i / la.n_barras
            f.prim(N_BARRA_CORTE, "Círculo", [(centro[0] + r * math.cos(a), centro[1] + r * math.sin(a))], raio=rb)
        f.cota((x0, y0 + 2 * r_ext), (x0 + 2 * r_ext, y0 + 2 * r_ext), (0.0, 1.0), self.x(2.0), la.b)
        f.texto(N_COTA, f"{la.n_barras} N{posicao.numero} ø {texto_bitola(la.bitola_mm)}",
                (x0, y0 - self.x(3.0)), alinhar="esquerda")
        return f.caixa(f.objetos[-(la.n_barras + 5):])

    def _secao_composta(self, la, posicoes, x0: float, y0: float, cobrimento: float) -> tuple:
        """Seção em L ou em U (U.13e3e2) com o canto de baixo à esquerda da caixa envolvente em (x0, y0): o contorno
        (a união dos retângulos de `la.caixas`, com a hachura do pilar), o estribo de cada retângulo (a c das faces
        dele), as barras de `la.barras_xy`, o traço de cada grampo atravessando o seu retângulo
        (`armacao.grampos_das_caixas`), as cotas da caixa e a chamada das longitudinais."""
        from estructo.aplicacoes.sapata_desenho import COR_PILAR
        from estructo.modelo.elementos import DesenhoPlanta
        from estructo.pilares.armacao import grampos_das_caixas
        f, k = self.f, K_SECAO
        n0 = len(f.objetos)
        contorno = [(x0 + k * px, y0 + k * py) for px, py in contorno_das_caixas(la.caixas)]
        f.objetos.append(dd.ObjetoDesenho(nivel=N_PILAR, anotacao=DesenhoPlanta(
            tipo="Hachura", pontos=list(contorno), padrao_hachura="Sólida", cor=COR_PILAR, opacidade=1.0)))
        f.prim(N_PILAR, "Polilinha", contorno, fechada=True)
        c = cobrimento
        for cx0, cy0, cx1, cy1 in la.caixas:
            f.prim(N_FORMA, "Polilinha", [(x0 + k * (cx0 + c), y0 + k * (cy0 + c)), (x0 + k * (cx1 - c), y0 + k * (cy0 + c)),
                                          (x0 + k * (cx1 - c), y0 + k * (cy1 - c)), (x0 + k * (cx0 + c), y0 + k * (cy1 - c))],
                   fechada=True)
        for px, py in la.barras_xy:
            f.prim(N_BARRA_CORTE, "Círculo", [(x0 + k * px, y0 + k * py)],
                   raio=max(la.bitola_mm / 2000.0 * k, self.x(RAIO_BARRA_MM)))
        for i, o, u, _m in grampos_das_caixas(la, cobrimento):
            cx0, cy0, cx1, cy1 = la.caixas[i]
            if o == "h":           # em pé, na abscissa da barra, de face a face do retângulo
                f.prim(N_FERRO, "Linha", [(x0 + k * u, y0 + k * (cy0 + c)), (x0 + k * u, y0 + k * (cy1 - c))])
            else:
                f.prim(N_FERRO, "Linha", [(x0 + k * (cx0 + c), y0 + k * u), (x0 + k * (cx1 - c), y0 + k * u)])
        f.cota((x0, y0 + k * la.h), (x0 + k * la.b, y0 + k * la.h), (0.0, 1.0), self.x(2.0), la.b)
        f.cota((x0, y0), (x0, y0 + k * la.h), (-1.0, 0.0), self.x(2.0), la.h)
        for j, (pos, q) in enumerate(posicoes):
            f.texto(N_COTA, f"{q} N{pos.numero} ø {texto_bitola(pos.bitola_mm)}",
                    (x0, y0 - self.x(3.0) * (j + 1)), alinhar="esquerda")
        return f.caixa(f.objetos[n0:])

    def estribo(self, la, posicao, x0: float, y0: float, cobrimento: float, faixa, quantidade: int,
                aco: str, cotas: bool = True, grupos: int = 1, faixa_desenhada: bool = True) -> None:
        """Estribo rebatido (ou dentro da seção, `cotas=False`) com o canto de baixo à esquerda em (x0, y0). L e U
        (U.13e3e2): as medidas externas da posição (um estribo por retângulo da seção), `grupos` estribos iguais por
        camada e `faixa_desenhada=False` nos que contam pela faixa do primeiro."""
        f, k = self.f, K_SECAO
        larg, alt = la.b - 2 * cobrimento, la.h - 2 * cobrimento
        if la.forma in ("L", "U", "T"):
            larg, alt = posicao.medidas_cm[0] / 100.0, posicao.medidas_cm[1] / 100.0
        if la.forma == "circular":     # U.13e3c1: polígono de 36 lados no eixo, fechando em cima com os ganchos
            re = (larg - la.estribo_mm / 1000.0) / 2.0
            eixo = [(larg / 2 + re * math.cos(math.pi / 2 - 2 * math.pi * i / 36),
                     alt / 2 + re * math.sin(math.pi / 2 - 2 * math.pi * i / 36)) for i in range(36)]
            barra = tf.estribo_generico(eixo, la.estribo_mm, ACO_FERRO[aco], 135)
        else:
            barra = tf.estribo_retangular(larg, alt, la.estribo_mm, ACO_FERRO[aco], 135)
        if cotas and la.forma != "circular":
            # croqui do estribo como na prancha 011 do escritório (pedidos de 15/11/2026), medido no DXF: o gancho sai
            # do canto onde o lado comprido começa e corre ao longo do lado CURTO, por fora, girado 30° (a primeira
            # perna tem o comprimento do lado curto e leva a cota dele); a segunda perna dobra a 90° da primeira, com
            # 8,25 cm, e passa sobre o canto oposto; o lado curto fecha parando 0,75 cm antes do canto do gancho. Na
            # 011 o estribo é deitado (lado curto à esquerda); o estribo em pé é o mesmo desenho girado de 90°. Só
            # desenho: o comprimento é o da armação (135°, 9.4.6.1)
            locais, cota_curta = _croqui_estribo(larg, alt)
            pontos = [(x0 + k * px, y0 + k * py) for px, py in locais]
            fechada, no_eixo, pontas, esquematico = False, False, [0, 0], True
            # a chamada embaixo do croqui, em duas linhas, como na P40 (pedido de 15/11/2026, D-355)
            chamada = [x0 + k * larg / 2, y0 - self.x(1.5)]
        else:
            pontos = [(x0 + k * px, y0 + k * py) for px, py in barra.pontos]
            fechada, no_eixo, pontas, esquematico = barra.fechada, True, [1, 1], False
            # o croqui do estribo circular com a chamada embaixo, em duas linhas, como o retangular: ao longo do maior
            # lado do polígono ela saía inclinada, por cima do croqui e do «ø» (07/12/2026, regra dos textos afastados)
            chamada = [x0 + k * larg / 2, y0 - self.x(1.5)] if cotas and la.forma == "circular" else None
        f.objetos.append(dd.ObjetoDesenho(nivel=N_FERRO, ferro=Ferro(chamada=chamada,
            pontos=pontos, bitola=la.estribo_mm, aco=ACO_FERRO[aco], uso="estribo", fechada=fechada,
            pino=barra.pino, marca=posicao.numero, quantidade=quantidade, tipo="estribo", ganchos_no_eixo=no_eixo,
            pontas_gancho=pontas, comprimento_cm=posicao.comprimento_cm, faixa=faixa, grupos=grupos,
            faixa_desenhada=faixa_desenhada, ampliacao=k, esquematico=esquematico)))
        if cotas and la.forma == "circular":
            f.texto(N_COTA, f"ø{larg * 100:g}", (x0 + k * larg / 2, y0 + k * alt + self.x(1.8)))
        elif cotas:
            (mx, my), (nx_, ny_), ang = cota_curta
            f.texto(N_COTA, f"{min(larg, alt) * 100:g}", (x0 + k * mx + self.x(1.8) * nx_,
                                                             y0 + k * my + self.x(1.8) * ny_), angulo=ang)
            if larg >= alt:     # o lado comprido com a cota de sempre: em cima (deitado) ou à esquerda (em pé)
                f.texto(N_COTA, f"{larg * 100:g}", (x0 + k * larg / 2, y0 + k * alt + self.x(1.8)))
            else:
                f.texto(N_COTA, f"{alt * 100:g}", (x0 - self.x(1.8), y0 + k * alt / 2), angulo=math.pi / 2)

    def grampo(self, posicao, x0: float, y0: float, faixa, grupos: int, aco: str) -> None:
        """Grampo rebatido em 1:25, deitado, de (x0, y0), ganchos para baixo; `grupos` grampos por camada.

        Desenhado como o estribo suplementar da prancha 011 do escritório (pedido de 15/11/2026, D-355): a barra reta
        com os dois ganchos dobrados de volta para o mesmo lado (180°), afastados 2,5 cm e com 5 cm de perna (medidos na 011). Só
        desenho: o comprimento continua o da armação (`pilares.armacao`, ganchos de 135°)."""
        k = K_SECAO
        barra = tf.grampo(posicao.medidas_cm[0] / 100.0, posicao.bitola_mm, ACO_FERRO[aco], 135)
        L = posicao.medidas_cm[0] / 100.0 - posicao.bitola_mm / 1000.0
        a, perna = GRAMPO_CROQUI_M
        # como na 011: o lado inteiro em cima, as pontas voltando embaixo, a medida em cima e a chamada embaixo, em
        # duas linhas (pedido de 15/11/2026)
        locais = [(perna, 0.0), (0.0, 0.0), (0.0, a), (L, a), (L, 0.0), (L - perna, 0.0)]
        pontos = [(x0 + k * px, y0 + k * py) for px, py in locais]
        self.f.texto(N_COTA, f"{posicao.medidas_cm[0]:g}", (x0 + k * L / 2, y0 + k * a + self.x(1.8)))
        self.f.objetos.append(dd.ObjetoDesenho(nivel=N_FERRO, ferro=Ferro(
            chamada=[x0 + k * L / 2, y0 - self.x(1.5)], pontos=pontos, bitola=posicao.bitola_mm, aco=ACO_FERRO[aco], uso="estribo", pino=barra.pino,
            marca=posicao.numero, quantidade=grupos, grupos=grupos, tipo="grampo", ganchos_no_eixo=False,
            faixa_desenhada=False, comprimento_cm=posicao.comprimento_cm, faixa=faixa, ampliacao=k, esquematico=True)))

    def caixa_estribo(self, n_objetos: int) -> tuple:
        """Caixa dos `n_objetos` últimos objetos (o estribo rebatido e as medidas dele) com a chamada que o ferro
        ganha ao ser desenhado (`ferro_desenho.representacao`): no estribo alto ela vai em pé, do lado de fora."""
        return self.caixa_croqui(self.f.objetos[-n_objetos:])

    def caixa_croqui(self, grupo) -> tuple:
        """Caixa dos objetos `grupo` com as chamadas que os ferros ganham ao ser desenhados (ver `caixa_estribo`)."""
        from estructo.desenho.ferro_desenho import representacao, texto_chamada
        x0, y0, x1, y1 = self.f.caixa(grupo)
        for o in grupo:
            if o.ferro is None:
                continue
            cham = texto_chamada(o.ferro, formato=FORMATO_ESCRITORIO)
            for t in representacao(o.ferro, self.mm * 1000.0, formato=FORMATO_ESCRITORIO).textos:
                if t.texto != cham and not (o.ferro.chamada is not None and t.texto in cham):
                    continue
                w = len(t.texto) * sd.LARGURA_LETRA * t.altura_texto * self.mm
                h = t.altura_texto * self.mm
                c, sn = math.cos(t.angulo), math.sin(t.angulo)
                px, py = t.pontos[0]
                for u in (-w / 2, w / 2):
                    for v in (0.0, h):
                        qx, qy = px + c * u - sn * v, py + sn * u + c * v
                        x0, y0, x1, y1 = min(x0, qx), min(y0, qy), max(x1, qx), max(y1, qy)
        return x0, y0, x1, y1

    def mover(self, n_objetos: int, dx: float, dy: float) -> None:
        for o in self.f.objetos[-n_objetos:]:
            if o.ferro is not None:
                o.ferro.pontos = [(px + dx, py + dy) for px, py in o.ferro.pontos]
                if o.ferro.chamada is not None:
                    o.ferro.chamada = [o.ferro.chamada[0] + dx, o.ferro.chamada[1] + dy]
            elif o.anotacao is not None:
                o.anotacao.pontos = [(px + dx, py + dy) for px, py in o.anotacao.pontos]

    def caixas_com_chamadas(self, objetos) -> list:
        """Caixa de cada objeto, com a chamada que o ferro ganha ao ser desenhado (ver `caixa_croqui`)."""
        return [self.caixa_croqui([o]) for o in objetos]

    def afastar_elevacao(self, esquerda, folga: float) -> float:
        """Leva para a direita tudo o que não é da coluna `esquerda` (seção e croquis): os níveis, a cota do
        pé-direito, as barras e a faixa dos estribos (que é do ferro do croqui), até nenhuma caixa da elevação ficar a
        menos de `folga` de uma da coluna na mesma altura. Devolve o deslocamento (0 quando já não se tocam)."""
        ids = {id(o) for o in esquerda}
        elev = [o for o in self.f.objetos if id(o) not in ids]
        ce = [c for c in self.caixas_com_chamadas(esquerda) if c[0] < c[2] or c[1] < c[3]]
        dx = 0.0
        for cv in self.caixas_com_chamadas(elev):
            for cl in ce:
                if cl[1] < cv[3] + folga and cv[1] < cl[3] + folga:
                    dx = max(dx, cl[2] + folga - cv[0])
        if dx <= 1e-12:
            return 0.0
        for o in elev:
            if o.ferro is not None:
                o.ferro.pontos = [(px + dx, py) for px, py in o.ferro.pontos]
                if o.ferro.chamada is not None:
                    o.ferro.chamada = [o.ferro.chamada[0] + dx, o.ferro.chamada[1]]
                if o.ferro.meio_chamada is not None:
                    o.ferro.meio_chamada = [o.ferro.meio_chamada[0] + dx, o.ferro.meio_chamada[1]]
            elif o.anotacao is not None:
                o.anotacao.pontos = [(px + dx, py) for px, py in o.anotacao.pontos]
            elif o.primitiva is not None:
                o.primitiva.pontos = [(px + dx, py) for px, py in o.primitiva.pontos]
        for o in esquerda:        # a faixa dos estribos e dos grampos fica na elevação
            if o.ferro is not None and o.ferro.faixa:
                fx = list(o.ferro.faixa)
                fx[0], fx[1] = (fx[0][0] + dx, fx[0][1]), (fx[1][0] + dx, fx[1][1])
                o.ferro.faixa = fx
        return dx

    def chamadas_fora_dos_niveis(self, niveis, folga: float) -> None:
        """A chamada em pé de cada barra da elevação sai do meio do trecho (`ferro_desenho.representacao`) e, quando ali
        cruza a linha de um nível (a barra do último lance passa do topo com o prolongamento: «4 N4 ø 10 C=270» × COB2,
        pendência do P.12d6c, 07/12/2026; regra dos textos afastados das linhas, 22/11), escorrega ao longo da barra até
        o ponto mais perto do meio em que fica a `folga` de toda linha de nível; sem lugar que caiba, fica no meio."""
        alt = fd._altura("texto.corrente")
        for o in self.f.objetos:
            fe = o.ferro
            if fe is None or fe.esquematico or fe.faixa or fe.chamada is not None or len(fe.pontos) < 2:
                continue
            pts = [tuple(map(float, q)) for q in fe.pontos]
            comp = [math.dist(a, b) for a, b in zip(pts, pts[1:])]
            i = max(range(len(comp)), key=lambda k: comp[k])
            (xa, ya), (xb, yb) = pts[i], pts[i + 1]
            if abs(xa - xb) > 1e-9 or comp[i] < 1e-9:
                continue
            y0, y1 = min(ya, yb), max(ya, yb)
            meio = (y0 + y1) / 2.0
            cham = fd.texto_chamada(fe, formato=FORMATO_ESCRITORIO)
            # a largura real da Romans (os algarismos passam da letra média de 0,8 da altura)
            meia = max(largura_do_texto(cham, alt), len(cham) * sd.LARGURA_LETRA * alt) * self.mm / 2.0
            if not any(abs(yn - meio) < meia + folga for yn in niveis):
                continue
            # trechos da barra entre os níveis que a cortam; a ponta que é nível guarda a folga, a ponta livre não
            cortes = sorted({y0, y1} | {yn for yn in niveis if y0 < yn < y1})
            melhor = None
            for lo, hi in zip(cortes, cortes[1:]):
                lo_e = lo + (folga if any(abs(lo - yn) < 1e-9 for yn in niveis) else 0.0) + meia
                hi_e = hi - (folga if any(abs(hi - yn) < 1e-9 for yn in niveis) else 0.0) - meia
                if hi_e < lo_e:
                    continue
                c = min(max(meio, lo_e), hi_e)
                if melhor is None or abs(c - meio) < abs(melhor - meio):
                    melhor = c
            if melhor is not None:
                fe.meio_chamada = [xa, melhor]

    # ------------------------------------------------------------------ níveis e elevação (1:50)
    def nivel(self, nome: str, y: float, x1: float) -> None:
        f, xn = self.f, self.x(X_NIVEL_MM)
        f.prim(N_NIVEL, "Linha", [(xn - self.x(4.0), y), (x1, y)])
        # sem a marca em V no nível: as setas do pé-direito já chegam na linha e a marca ficava sobreposta a elas
        # (pedido de 15/11/2026 13h56 Cuiabá: «setas sobrepostas e setas sobrando»)
        f.texto(N_NIVEL, rotulo_do_nivel(nome), (xn - self.x(4.0), y + self.x(2.4)), altura_mm=NIVEL_MM,
                alinhar="direita")

    def pe_direito(self, y0: float, y1: float, valor_cm: int) -> None:
        f, xn, s = self.f, self.x(X_NIVEL_MM), self.x(1.0)
        meio = (y0 + y1) / 2
        vao = self.x(6.0)
        for a, b in ((meio + vao, y1 - s), (meio - vao, y0 + s)):
            f.prim(N_COTA, "Linha", [(xn, a), (xn, b)])
            d = 1.0 if b > a else -1.0
            f.prim(N_COTA, "Polilinha", [(xn - s, b - d * 3 * s), (xn, b), (xn + s, b - d * 3 * s)])
        f.texto(N_COTA, str(valor_cm), (xn + self.x(1.3), meio), altura_mm=PE_DIREITO_MM, angulo=math.pi / 2)

    def barra(self, x: float, y0: float, posicao, quantidade: int, aco: str, dobra=None, gancho_topo_cm: int = 0) -> None:
        """Barra em pé de `y0`; `dobra` = (cota do fim da dobra, altura e desvio do trecho inclinado, m): engarrafamento
        (U.13e3b), o resto da barra segue deslocada do desvio. `gancho_topo_cm`: a dobra do tirante no topo (fatia 7)."""
        gt = gancho_topo_cm / 100.0
        y1 = y0 + (posicao.comprimento_cm - gancho_topo_cm) / 100.0
        pontos = _com_dobra([(x, y0), (x, y1)], dobra) + ([(x + gt, y1)] if gt else [])
        self.f.objetos.append(dd.ObjetoDesenho(nivel=N_FERRO, ferro=Ferro(
            pontos=pontos, bitola=posicao.bitola_mm, aco=ACO_FERRO[aco], marca=posicao.numero, quantidade=quantidade,
            tipo="reto" if len(pontos) == 2 else "generico", comprimento_cm=posicao.comprimento_cm)))
        if gt:
            self.f.texto(N_COTA, f"{gancho_topo_cm}", (x + gt / 2, y1 + self.x(1.5)))

    def arranque(self, x: float, cota_base: float, embutimento: float, posicao, quantidade: int, aco: str,
                 gancho_cm: int, dobra=None, cotas: bool = True, gancho_topo_cm: int = 0) -> None:
        """Arranque em pé: do fundo do embutimento (gancho de `gancho_cm` para a direita no pé) até o fim do traspasse
        com o 2º lance; as medidas do gancho e do embutimento escritas ao lado, como na prancha. `gancho_topo_cm`: a
        dobra do tirante no topo da viga de cima, para o mesmo lado (fatia 7)."""
        y0, g, gt = cota_base - embutimento, gancho_cm / 100.0, gancho_topo_cm / 100.0
        y1 = y0 + (posicao.comprimento_cm - gancho_cm - gancho_topo_cm) / 100.0
        self.f.objetos.append(dd.ObjetoDesenho(nivel=N_FERRO, ferro=Ferro(
            pontos=([(x + g, y0)] if g else []) + _com_dobra([(x, y0), (x, y1)], dobra) + ([(x + gt, y1)] if gt else []),
            bitola=posicao.bitola_mm, aco=ACO_FERRO[aco],
            marca=posicao.numero, quantidade=quantidade, comprimento_cm=posicao.comprimento_cm)))
        if gt and cotas:
            self.f.texto(N_COTA, f"{gancho_topo_cm}", (x + gt / 2, y1 + self.x(1.5)))
        if cotas and gancho_cm:
            self.f.texto(N_COTA, f"{gancho_cm}", (x + g / 2, y0 - self.x(2.5)))
        if cotas:
            self.f.texto(N_COTA, f"{round(embutimento * 100)}", (x - self.x(1.5), y0 + embutimento / 2),
                         angulo=math.pi / 2)


def _entrada_do_arranque(posicao, embutimento: float, gancho_cm: int) -> tuple[float, int]:
    """(embutimento m, gancho cm) da posição do arranque: o grupo curto da fundação alta (FR.2c2, D-1162) entra só a
    entrada curta, reto; as outras, o embutimento até o fundo com o gancho."""
    if getattr(posicao, "curto", False) and posicao.medidas_cm:
        return posicao.medidas_cm[0] / 100.0, 0
    return embutimento, gancho_cm


def contorno_das_caixas(caixas) -> list:
    """Contorno (anti-horário, sem vértices alinhados) da união dos retângulos (x0, y0, x1, y1) de eixos paralelos
    a x e y, que se tocam formando uma figura só (L e U, U.13e3e2): as células da grade das abscissas e ordenadas dos
    retângulos, as cheias pelos centros, e as arestas entre uma cheia e uma vazia encadeadas."""
    xs = sorted({round(v, 9) for c in caixas for v in (c[0], c[2])})
    ys = sorted({round(v, 9) for c in caixas for v in (c[1], c[3])})

    def cheia(i, j):
        if not (0 <= i < len(xs) - 1 and 0 <= j < len(ys) - 1):
            return False
        cx, cy = (xs[i] + xs[i + 1]) / 2, (ys[j] + ys[j + 1]) / 2
        return any(c[0] < cx < c[2] and c[1] < cy < c[3] for c in caixas)

    prox = {}
    for i in range(len(xs) - 1):
        for j in range(len(ys) - 1):
            if not cheia(i, j):
                continue
            a, b, cc, d = (i, j), (i + 1, j), (i + 1, j + 1), (i, j + 1)
            for viz, (p, q) in (((i, j - 1), (a, b)), ((i + 1, j), (b, cc)), ((i, j + 1), (cc, d)),
                                ((i - 1, j), (d, a))):
                if not cheia(*viz):
                    if p in prox:
                        raise ValueError("retângulos que não formam um contorno simples")
                    prox[p] = q
    inicio = min(prox)
    anel, p = [inicio], prox[inicio]
    while p != inicio:
        anel.append(p)
        p = prox[p]
    if len(anel) != len(prox):
        raise ValueError("retângulos que não formam uma figura só")
    pts = [(xs[i], ys[j]) for i, j in anel]
    n = len(pts)
    return [pts[m] for m in range(n)
            if abs((pts[m][0] - pts[m - 1][0]) * (pts[(m + 1) % n][1] - pts[m][1])
                   - (pts[m][1] - pts[m - 1][1]) * (pts[(m + 1) % n][0] - pts[m][0])) > 1e-12]


def _com_dobra(pontos, dobra):
    """Trecho reto vertical `pontos` (2 pontos, de baixo para cima) com a dobra do engarrafamento: sobe até o início
    do trecho inclinado, desvia `dx` até `y_fim` e segue o resto do comprimento deslocado. Como o inclinado é mais
    comprido que a altura que vence, o topo desce o que a dobra consome (o comprimento de corte já conta isso)."""
    if dobra is None:
        return pontos
    (x, y0), (_, y1) = pontos
    y_fim, lv, dx = dobra
    return [(x, y0), (x, y_fim - lv), (x + dx, y_fim), (x + dx, y1 - (math.hypot(lv, dx) - lv))]


def _das_posicoes(arm, tipo: str, nivel: str) -> list:
    """[(posição, quantidade no lance)] de `tipo` no lance `nivel`, na ordem da armação (bitola de canto primeiro)."""
    return [(p, p.quantidades[p.lances.index(nivel)]) for p in arm.posicoes if p.tipo == tipo and nivel in p.lances]


def documento(nome: str, lances, arm, *, nivel_base: str, cobrimento: float, aco: str = "CA-50",
              aco_estribo: str = "CA-60", embutimento_arranque: float | None = None, arranjos=None,
              escala: int = ESCALA) -> dd.DocumentoDesenho:
    """Documento "armadura_pilar" do pilar `nome` com os `lances` (`armacao.LanceArmacao`, de baixo para cima) e a
    armação `arm` (`armacao.armar_pilar`). `arranjos`: [(nx, ny)] de cada lance (barras por face em x e em y, cantos
    incluídos); None = 2 × 2 (só aceita 4 barras)."""
    lances = list(lances)
    if arranjos is None and all(la.arranjo is not None or la.forma in ("circular", "L", "U", "T") for la in lances):
        arranjos = [la.arranjo or (0, 0) for la in lances]   # circular, L e U: sem arranjo por face
    if arranjos is None:
        if any(la.n_barras != 4 for la in lances):
            raise ValueError("informe o arranjo (nx, ny) dos lances com mais de 4 barras")
        arranjos = [(2, 2)] * len(lances)
    for la, (nx, ny) in zip(lances, arranjos, strict=True):
        if la.forma in ("circular", "L", "U", "T"):
            continue
        if nx < 2 or ny < 2 or 2 * nx + 2 * (ny - 2) != la.n_barras:
            raise ValueError(f"o arranjo ({nx}, {ny}) não dá as {la.n_barras} barras do lance {la.nivel}")
    d = _Pilar(escala)
    f, x = d.f, d.x
    x_dir = x(X_BARRA_MM + 2 * AFASTA_LANCE_MM + MARGEM_MM + 2.0)
    emendas = {e.nivel: e for e in arm.emendas}
    engarrafa = {g.nivel: g for g in arm.engarrafamentos}
    # níveis e pés-direitos
    d.nivel(nivel_base, lances[0].cota_base, x_dir)
    for la in lances:
        d.nivel(la.nivel, la.cota_topo, x_dir)
        d.pe_direito(la.cota_base, la.cota_topo, round(la.altura * 100))
    # arranque: as barras do primeiro lance, do fundo do embutimento com o gancho de 20 cm no pé (D-311, prancha)
    p_arrs = [(p, p.quantidades[0]) for p in arm.posicoes if p.tipo == "arranque"]
    p_arr = p_arrs[0][0] if p_arrs else None
    if embutimento_arranque is None:
        embutimento_arranque = arm.embutimento_arranque
    elif arm.embutimento_arranque is None or abs(embutimento_arranque - arm.embutimento_arranque) > 1e-9:
        raise ValueError("o embutimento do desenho difere do da armação")
    y_croquis = math.inf                  # o pé dos croquis com as chamadas (a escala 1:25 vai abaixo dele)
    esquerda: list = []                   # a coluna da seção e dos croquis (1:25), à esquerda da elevação
    faixa_dir_mm = 0.0                    # até onde vão, à direita da faixa no pé do pilar, os textos dela (mm de papel)
    for i, (la, (nx, ny)) in enumerate(zip(lances, arranjos, strict=True)):
        aco_t = la.aco_estribo or aco_estribo
        # elevação: barras do lance (afastadas das do lance de baixo) e a faixa dos estribos
        xb = x(X_BARRA_MM - (AFASTA_LANCE_MM if i % 2 == 0 else 0.0))
        # engarrafamento (U.13e3b): a dobra no topo do lance, desviando para o lado das barras do lance de cima
        eng = engarrafa.get(lances[i + 1].nivel) if i + 1 < len(lances) else None
        dobra = None if eng is None else (la.cota_topo, eng.altura_cm / 100.0,
                                          (1.0 if i % 2 == 0 else -1.0) * eng.desvio_cm / 100.0)
        # bitola de canto (U.13e3d): uma barra por posição, as das intermediárias 3 mm à esquerda das de canto (a
        # chamada de cada uma ao lado dela, sem sobrepor)
        separado = i == 0 and p_arr is not None and bool(_das_posicoes(arm, "longitudinal", la.nivel))
        if separado:
            # arranque separado (U.13e3f, D-317): o arranque curto afastado das barras do lance, como as de um lance
            # vizinho, com a emenda no pé do primeiro lance
            for j, (p_a, q_a) in enumerate(p_arrs):
                emb_j, g_j = _entrada_do_arranque(p_a, embutimento_arranque, arm.gancho_arranque_cm)   # FR.2c2
                d.arranque(x(X_BARRA_MM) - x(3.0) * j, la.cota_base, emb_j, p_a, q_a, aco,
                           g_j, None, cotas=j == 0 or getattr(p_a, "curto", False))
        if i == 0 and p_arr is not None and not separado:
            longs = p_arrs
            gt = getattr(arm, "gancho_topo_cm", 0) if i == len(lances) - 1 else 0     # tirante (fatia 7)
            for j, (p_a, q_a) in enumerate(longs):
                emb_j, g_j = _entrada_do_arranque(p_a, embutimento_arranque, arm.gancho_arranque_cm)   # FR.2c2
                d.arranque(xb - x(3.0) * j, la.cota_base, emb_j, p_a, q_a, aco, g_j,
                           dobra, cotas=j == 0 or getattr(p_a, "curto", False), gancho_topo_cm=gt)
            fim = la.cota_base - embutimento_arranque + (p_arr.comprimento_cm - arm.gancho_arranque_cm - gt) / 100.0
        else:
            longs = _das_posicoes(arm, "longitudinal", la.nivel)
            if not longs:
                raise ValueError(f"sem posição longitudinal no lance {la.nivel}")
            # seção que diminui (U.13e2a, D-312): as barras do lance descem como esperas no lance de baixo
            e_pe = emendas.get(la.nivel)
            pe = la.cota_base - (e_pe.descida_cm / 100.0 if e_pe is not None and e_pe.no_lance_de_baixo else 0.0)
            gt = getattr(arm, "gancho_topo_cm", 0) if i == len(lances) - 1 else 0     # tirante (fatia 7)
            for j, (p_l, q_l) in enumerate(longs):
                d.barra(xb - x(3.0) * j, pe, p_l, q_l, aco, dobra,
                        gancho_topo_cm=0 if getattr(p_l, "morre", False) else gt)
            fim = pe + (longs[0][0].comprimento_cm - gt) / 100.0
        estribos = _das_posicoes(arm, "estribo", la.nivel)
        if not estribos:
            raise ValueError(f"sem posição estribo no lance {la.nivel}")
        p_est, q_est = estribos[0]
        xf = x(X_FAIXA_MM)
        topo = la.cota_topo if i < len(lances) - 1 else fim
        # seção (1:25) no alto do lance e o estribo rebatido embaixo, ou ao lado se o lance é baixo
        k = K_SECAO
        y_sec = la.cota_topo - x(8.0) - la.h * k
        tem_grampo = any(p.tipo == "grampo" and la.nivel in p.lances for p in arm.posicoes)
        n_sec = len(f.objetos)
        caixa = d.secao(la, longs, 0.0, y_sec, cobrimento, nx, ny, grampos=tem_grampo)
        # uma faixa por lance, como na prancha (D-311): a quantidade inclui os estribos adensados do traspasse
        # (9.5.2.4), escritos ao lado da faixa, no pé do lance
        s_faixa = p_est.espacamento_cm / 100.0 if p_est.espacamento_cm else la.s_estribo   # D-356: o da armação
        faixa = [(xf, la.cota_base), (xf, topo), s_faixa, q_est]
        n0 = len(f.objetos)
        d.estribo(la, p_est, 0.0, 0.0, cobrimento, faixa, q_est, aco_t)
        y_g = -x(12.0)                  # abaixo da chamada do estribo, que fica embaixo do croqui (D-355)
        n_grampo, textos_grampo = 0, []
        # L e U (U.13e3e2): os outros estribos da camada (um por retângulo) rebatidos à direita do primeiro, na mesma
        # linha, contando pela faixa dele sem desenhar a linha; o texto de cada um ao lado da faixa, como o dos grampos
        for p_o, q_o in estribos[1:]:
            if q_o % q_est:
                raise ValueError(f"estribos do lance {la.nivel} fora das camadas")
            # afastado pela caixa dos dois com as chamadas: a do novo, centrada embaixo dele, passa da perna esquerda
            # e encostava na do anterior («C=153C/12», pendência do P.12d6b, 07/12/2026)
            x_o = d.caixa_estribo(len(f.objetos) - n0)[2] + x(4.0)
            i_o = len(f.objetos)
            d.estribo(la, p_o, x_o, 0.0, cobrimento, faixa, q_o, aco_t, grupos=q_o // q_est, faixa_desenhada=False)
            d.mover(len(f.objetos) - i_o, x_o - d.caixa_estribo(len(f.objetos) - i_o)[0], 0.0)
            lado = d.mm * (fd.AFASTAMENTO_TEXTO_MM + fd._altura("texto.faixa") / 2 + 4.0 * n_grampo)
            textos_grampo.append((fd.texto_faixa_escritorio(f.objetos[i_o].ferro),
                                  (xf + lado, (la.cota_base + topo) / 2)))
            n_grampo += 1
        n_g0 = len(f.objetos)            # daqui em diante, os grampos rebatidos (embaixo dos estribos)
        # grampos (18.2.4, U.13e1): rebatidos embaixo do estribo, com a faixa 4 mm à direita da dele e "n×q" na
        # chamada (n grampos em cada camada de estribo)
        for p_g in (p for p in arm.posicoes if p.tipo == "grampo" and la.nivel in p.lances):
            q_g = p_g.quantidades[p_g.lances.index(la.nivel)]
            if q_g % q_est:
                raise ValueError(f"grampos do lance {la.nivel} fora das camadas de estribo")
            # uma única faixa para o estribo e os grampos, como na prancha 011 (pedido de 15/11/2026): o grampo conta
            # pela faixa do estribo, sem desenhar a linha (`faixa_desenhada`), e o texto dele vai do outro lado dela
            d.grampo(p_g, 0.0, y_g, faixa, q_g // q_est, aco_t)
            lado = d.mm * (fd.AFASTAMENTO_TEXTO_MM + fd._altura("texto.faixa") / 2 + 4.0 * n_grampo)
            textos_grampo.append((fd.texto_faixa_escritorio(f.objetos[-1].ferro),
                                  (xf + lado, (la.cota_base + topo) / 2)))
            n_grampo += 1
            y_g -= x(13.0)                  # a medida em cima e a chamada em duas linhas embaixo
        n_est = len(f.objetos) - n0
        # o estribo rebatido embaixo da seção, com a chamada; se não cabe no lance, ao lado dela
        ex0, ey0, _ex1, ey1 = d.caixa_estribo(n_est)
        dy = caixa[1] - x(2.0) - ey1
        if ey0 + dy >= la.cota_base + x(2.0):
            d.mover(n_est, -ex0, dy)
        else:
            d.mover(n_est, caixa[2] + x(4.0) - ex0, caixa[3] - ey1)
            n_g = len(f.objetos) - n_g0
            if i > 0 and n_g and ey0 + caixa[3] - ey1 < la.cota_base + x(2.0):
                # lance baixo com lance embaixo: os grampos também não cabem embaixo do estribo, vão à direita dele,
                # alinhados pelo topo (a chamada deles invadia o lance de baixo, pedido de 15/11/2026 14h16); no
                # primeiro lance ficam embaixo, onde não há outro lance (à direita encostariam no nome do nível)
                _a, _b, ex1_e, ey1_e = d.caixa_croqui(f.objetos[-n_est:-n_g])
                gx0, _gy0, _gx1, gy1 = d.caixa_estribo(n_g)
                d.mover(n_g, ex1_e + x(4.0) - gx0, ey1_e - gy1)
        y_croquis = min(y_croquis, d.caixa_estribo(n_est)[1])
        esquerda.extend(f.objetos[n_sec:])          # a seção e os croquis, com as chamadas (sem os textos da faixa)
        if textos_grampo:
            faixa_dir_mm = max(faixa_dir_mm, fd.AFASTAMENTO_TEXTO_MM + fd._altura("texto.faixa")
                               + 4.0 * (len(textos_grampo) - 1))
        for texto, ponto in textos_grampo:          # depois de mover o croqui: o texto é da faixa, na elevação
            f.texto(N_COTA, texto, ponto, altura_mm=fd._altura("texto.faixa"), angulo=math.pi / 2)
        e = emendas.get(la.nivel)
        if e is not None and e.estribos:     # 0: faixa constante no lance, sem trecho próprio (D-356)
            # com o critério «Mais estribos no traspasse»: o trecho do traspasse marcado na faixa com os tiques e o
            # texto ao longo da linha, em duas linhas (pedido de 15/11/2026 13h10 Cuiabá)
            if e.no_lance_de_baixo:          # no meio da sobreposição, no topo do lance de baixo
                y_e = la.cota_base - (e.descida_cm - e.comprimento_cm / 2.0) / 100.0
            else:
                y_e = la.cota_base + e.comprimento_cm / 200.0
            for y_t in (y_e - e.comprimento_cm / 200.0, y_e + e.comprimento_cm / 200.0):
                f.prim(N_COTA, "Linha", list(fd.tique((xf, y_t), (0.0, 1.0), d.mm)))
            h_t = fd._altura("texto.faixa")
            if i == 0:
                faixa_dir_mm = max(faixa_dir_mm, fd.AFASTAMENTO_TEXTO_MM + h_t * 2.9)
            linhas_e = (f"{e.estribos} c/{texto_bitola(e.s_emenda_cm)}", "no traspasse")
            # o texto centrado no traspasse cruzava a linha do nível quando ele encosta no nível (L e U do modelo,
            # 07/12/2026): escorrega para o lado do traspasse até ficar 1 mm de papel antes da linha
            meia = max(len(t) for t in linhas_e) * sd.LARGURA_LETRA * h_t * d.mm / 2.0
            folga_n = x(1.0)
            for y_n in sorted({c for l_ in lances for c in (l_.cota_base, l_.cota_topo)}):
                if y_e - meia - folga_n < y_n < y_e + meia + folga_n:
                    y_e = y_n - folga_n - meia if e.no_lance_de_baixo else y_n + folga_n + meia
                    break
            for j, linha in enumerate(linhas_e):
                # do lado direito da faixa, longe das barras (o texto em pé tem o topo para a esquerda)
                f.texto(N_COTA, linha, (xf + d.mm * (fd.AFASTAMENTO_TEXTO_MM + h_t * (1.0 + 1.4 * j)), y_e),
                        altura_mm=h_t, angulo=math.pi / 2)
        if eng is not None and eng.estribos_extra:   # estribos a mais na dobra (ACI 318-19, 10.7.4; U.13e3b)
            f.texto(N_COTA, f"+{eng.estribos_extra} na dobra", (xf + x(6.0 if tem_grampo else 2.0),
                                                                 la.cota_topo - eng.altura_cm / 100.0),
                    alinhar="esquerda")
    # croquis largos (L e U, um estribo por retângulo) passavam por cima da cota do pé-direito, das barras e da faixa
    # (pendência do P.12d6b, 07/12/2026; regra dos textos afastados das linhas, 22/11): a elevação inteira vai para a
    # direita até ficar a 3 mm de papel da coluna dos croquis, só onde as duas se encontram na altura
    d.chamadas_fora_dos_niveis(sorted({c for l_ in lances for c in (l_.cota_base, l_.cota_topo)}), x(1.0))
    dx = d.afastar_elevacao(esquerda, x(3.0))
    # escalas, título e moldura
    y_min = min(f.caixa()[1], lances[0].cota_base - x(4.0), y_croquis)   # com as chamadas dos croquis
    f.texto(N_VISTAS, "1:25", (x(15.0), y_min - x(7.0)), altura_mm=ESCALA_MM)
    # o «1:50» em pé à direita da faixa, começando 1,5 mm acima do nível da base, como o «1:35» do P5 do DXF modelo
    # DET-PILARES (antes cruzava a linha do nível) e depois dos textos da faixa no pé do pilar (grampos, 2º estribo)
    w_esc = len("1:50") * sd.LARGURA_LETRA * ESCALA_MM
    x_esc = x(X_FAIXA_MM + max(6.0, faixa_dir_mm + 1.0 + ESCALA_MM / 2)) + dx
    f.texto(N_VISTAS, "1:50", (x_esc, lances[0].cota_base + x(1.5 + w_esc / 2)), altura_mm=ESCALA_MM,
            angulo=math.pi / 2)
    cx = f.caixa()
    from estructo.aplicacoes.pilar_detalhe import texto_lances
    f.texto(N_TITULO, f"{nome} {texto_lances(lances, 0, len(lances), sempre_intervalo=True)}",
            (x(4.0), cx[3] + x(6.0)), altura_mm=TITULO_MM,
            alinhar="esquerda")
    cx = f.caixa()
    m = x(MARGEM_MM / 2)
    f.prim(N_VISTAS, "Polilinha", [(cx[0] - m, cx[1] - m), (cx[2] + m, cx[1] - m), (cx[2] + m, cx[3] + m),
                                   (cx[0] - m, cx[3] + m)], fechada=True)
    doc = dd.DocumentoDesenho(tipo="armadura_pilar", nome=nome, escala=escala,
                              niveis=[dd.NivelDesenho(n, t) for n, t in NIVEIS], objetos=f.objetos)
    doc.aplicacao = {"tipo": "pilar", "formato": FORMATO_ESCRITORIO, "escala": escala,
                     "objetos": [o.id for o in doc.objetos],
                     "dados": dados_da_aplicacao(nome, lances, arm, arranjos, nivel_base=nivel_base,
                                                 cobrimento=cobrimento, aco=aco, aco_estribo=aco_estribo,
                                                 embutimento_arranque=embutimento_arranque)}
    return doc


# ---------------------------------------------------------------------------------------------- dados da aplicação
def dados_da_aplicacao(nome: str, lances, arm, arranjos, *, nivel_base: str, cobrimento: float, aco: str,
                       aco_estribo: str, embutimento_arranque: float | None) -> dict:
    """P.4e3d: o que o documento guarda para refazer a armação fora do desenho (a colocação 3D, `colisao.colocacao`):
    os lances, a armação e o arranjo de cada lance, em tipos simples (JSON)."""
    from dataclasses import asdict
    return {"nome": nome, "nivel_base": nivel_base, "cobrimento": cobrimento, "aco": aco, "aco_estribo": aco_estribo,
            "embutimento_arranque": embutimento_arranque,
            "arranjos": [list(a) for a in arranjos],
            "lances": [{**asdict(la), "arranjo": list(la.arranjo) if la.arranjo is not None else None}
                       for la in lances],
            "armacao": {"posicoes": [{**asdict(p), "medidas_cm": list(p.medidas_cm)} for p in arm.posicoes],
                        "traspasses_cm": [[phi, trac, v] for (phi, trac), v in arm.traspasses_cm.items()],
                        "emendas": [asdict(e) for e in arm.emendas], "pendencias": list(arm.pendencias),
                        "embutimento_arranque": arm.embutimento_arranque,
                        "gancho_arranque_cm": arm.gancho_arranque_cm,
                        # fatia 7 (tirante): a dobra no topo da viga de cima
                        "gancho_topo_cm": getattr(arm, "gancho_topo_cm", 0),
                        "tirante": bool(getattr(arm, "tirante", False)),
                        # D-420: os estribos (e, do TQS, os grampos) dentro da fundação, somados no 1º lance; sem eles
                        # o 3D punha os estribos todos no lance e recusava os grampos (Eng. Rodrigo, 24/11/2026)
                        "estribos_fundacao": int(getattr(arm, "estribos_fundacao", 0) or 0),
                        "grampos_fundacao": bool(getattr(arm, "grampos_fundacao", False)),
                        **({"numeracao_fixa": True} if getattr(arm, "numeracao_fixa", False) else {}),
                        # FR.2a (procedimento França 9300): acréscimo da sapata e barras acima do fundo do reservatório
                        "acrescimo_sapata_cm": int(getattr(arm, "acrescimo_sapata_cm", 0) or 0),
                        "topo_reservatorio_cm": int(getattr(arm, "topo_reservatorio_cm", 0) or 0),
                        # FR.2c2 (D-1162): a entrada do grupo curto do arranque na fundação alta
                        "arranque_curto_cm": int(getattr(arm, "arranque_curto_cm", 0) or 0),
                        # U.13e3b (frente Pilares): engarrafamento na seção que diminui, quando a armação o tiver
                        "engarrafamentos": [asdict(e) for e in getattr(arm, "engarrafamentos", ())]}}


def _estribos_fundacao(a: dict, lances) -> int:
    """Os estribos dentro da fundação (D-420). Documento gravado antes de 24/11/2026 não os tem: o modelo sempre os
    põe com arranque (`pilares_do_modelo`, estribos_fundacao=True), menos no tirante; refaz pela mesma conta."""
    if "estribos_fundacao" in a:
        return int(a["estribos_fundacao"])
    from estructo.pilares import armacao as ar
    if a.get("embutimento_arranque") is None or a.get("tirante") or not lances:
        return 0
    la = lances[0]
    s_cm = la.s_estribo * 100.0
    n = ar.estribos_na_fundacao(a["embutimento_arranque"], s_cm)
    # documento anterior à D-420 (19/11/2026): a quantidade do 1º lance ainda não tinha os da fundação; ela cobre só o
    # lance (⌈altura/s⌉ camadas, o mínimo da faixa única do lance). Tirar n dela deixava o lance com camadas a menos e o
    # 3D recusava os grampos («grampos do lance Térreo diferentes da armação», D-930)
    p_est = next((p for p in a.get("posicoes", ()) if p.get("tipo") == "estribo" and la.nivel in p.get("lances", ())),
                 None)
    if p_est is not None and n:
        q = int(p_est["quantidades"][list(p_est["lances"]).index(la.nivel)])
        if p_est.get("aberto"):
            q //= 2                         # pilar-parede (fatia 6): 2 estribos em U por camada
        q //= p_est.get("por_camada") or 1       # T.7c: estribos lado a lado
        if q - n < math.ceil(la.altura * 100.0 / s_cm - 1e-9):
            return 0
    return n


def de_dados(dados: dict) -> dict:
    """O inverso de `dados_da_aplicacao`: os lances (`LanceArmacao`) e a armação (`ArmacaoPilar`) de volta, com o resto
    dos dados como estão."""
    from estructo.pilares import armacao as ar
    lances = [ar.LanceArmacao(**{**la, "arranjo": tuple(la["arranjo"]) if la["arranjo"] is not None else None,
                                 **({"caixas": tuple(tuple(c) for c in la["caixas"])} if "caixas" in la else {}),
                                 **({"barras_xy": tuple(tuple(p) for p in la["barras_xy"])} if "barras_xy" in la
                                    else {}),
                                 **({"origem": tuple(la["origem"])} if "origem" in la else {})})
              for la in dados["lances"]]
    a = dados["armacao"]
    arm = ar.ArmacaoPilar(
        tuple(ar.PosicaoPilar(**{**p, "medidas_cm": tuple(p["medidas_cm"]), "lances": list(p["lances"]),
                                 "quantidades": list(p["quantidades"]), "passa": tuple(p.get("passa", ()))})
              for p in a["posicoes"]),
        {(phi, trac): v for phi, trac, v in a["traspasses_cm"]},
        tuple(ar.EmendaPilar(**e) for e in a["emendas"]), tuple(a["pendencias"]), a["embutimento_arranque"],
        a["gancho_arranque_cm"],
        gancho_topo_cm=int(a.get("gancho_topo_cm", 0)), tirante=bool(a.get("tirante", False)),
        estribos_fundacao=_estribos_fundacao(a, lances), grampos_fundacao=bool(a.get("grampos_fundacao", False)),
        numeracao_fixa=bool(a.get("numeracao_fixa", False)),
        acrescimo_sapata_cm=int(a.get("acrescimo_sapata_cm", 0)), topo_reservatorio_cm=int(a.get("topo_reservatorio_cm", 0)),
        arranque_curto_cm=int(a.get("arranque_curto_cm", 0)),
        **({"engarrafamentos": tuple(ar.Engarrafamento(**e) for e in a["engarrafamentos"])}
           if a.get("engarrafamentos") else {}))
    return {**dados, "lances": lances, "armacao": arm, "arranjos": [tuple(x) for x in dados["arranjos"]]}
