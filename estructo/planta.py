"""Planta de lançamento (J.1, ADR-0006): o que se desenha na planta de um pavimento. Sem Qt.

A planta é uma vista do modelo (PLANEJAMENTO 5.1), não um desenho paralelo: cada figura nasce de um elemento e leva o
ID dele. A geometria em planta é a mesma dos sólidos do 3D (`geometria.solidos`), então planta e 3D não divergem.

O que entra (hipóteses DUVIDAS D-30, até o Eng. Rodrigo confirmar):
- pilares que tocam o nível da planta, na ocorrência 1, com a legenda enviada pelo Eng. Rodrigo em 09/11/2026 (a do
  TQS), todos com contorno grosso e um ponto no centro:
  - "passa" (continua): tem lance na planta e no pavimento de baixo; hachura em diagonal a 45°;
  - "nasce": tem lance na planta e nenhum no de baixo; sem preenchimento, com um traço saindo de cada canto na
    direção da diagonal;
  - "morre": tem lance só no pavimento de baixo (chega e para); preenchimento cinza cheio;
  a seção mostrada é a do lance que sobe, ou a do lance que chega quando o pilar morre; com variação de seção
  (exemplo do Eng. Rodrigo, 09/11/2026), o pilar que passa mostra a seção de baixo em cinza (a parte que acaba) e a
  de cima hachurada por cima, e o rótulo traz "19/100" (a de baixo) e "19/30 (sup)";
- rótulos como no TQS (exemplo do Eng. Rodrigo, 09/11/2026): título e seção b/h em cm ("V304 19/60" acima da viga e
  paralelo a ela; "P1" com "25/100" na linha de baixo, abaixo e à direita do pilar, do lado da laje; laje "L1" com "h=20" embaixo e o símbolo de nível com o
  nível do topo em relação ao +0,00, cota da planta menos o rebaixo, na ocorrência 1); desnível de viga ou laje num
  círculo depois da seção, em cm, positivo quando o topo fica acima do nível da planta (DFS ou rebaixo negativo);
- vigas da planta: a faixa de cada trecho (largura, alinhamento e excentricidade) e o eixo, que é o que o snap pega;
- lajes da planta com os furos, e as aberturas hospedadas nelas (marcadas com as diagonais, como o furo);
- vizinhos esmaecidos: vigas, lajes e aberturas do pavimento de baixo (padrão) ou de cima, como referência; não se
  selecionam nem dão snap.
"""
from __future__ import annotations

import functools
import operator
import copy
import math

import numpy as np
from dataclasses import dataclass, replace
from typing import Iterable, Sequence

from estructo.geometria import poligonos as pg
from estructo.geometria import snaps
from estructo.modelo.elementos import recebe_no_x  # noqa: F401  (D-991, reexportada para a planta)
from estructo.modelo.elementos import excentricidade_do_trecho, viga_protendida
from estructo.modelo.elementos import nome_exibido
from estructo.geometria.solidos import (_anti_horario, contorno_do_pilar, faixa_viga, faixas_da_polilinha,
                                        eixo_no_centroide)

Ponto = tuple[float, float]

CAMADAS = ("ativo", "abaixo", "acima")
VIZINHOS = ("Nenhum", "Abaixo", "Acima", "Abaixo e acima")
VIZINHOS_PADRAO = "Abaixo"


@dataclass(frozen=True)
class Figura:
    elemento_id: str
    tipo: str                               # "Pilar", "Viga", "Laje", "Abertura", "Bordo", "Escada", "Muro", "Cubeta"
    nome: str
    contornos: tuple[tuple[Ponto, ...], ...]   # anti-horários; viga = o desenho com o acabamento dos encontros
    furos: tuple[tuple[Ponto, ...], ...] = ()
    camada: str = "ativo"
    situacao: str = ""                      # pilar: passa, nasce ou morre
    eixo: tuple[Ponto, ...] = ()            # viga: polilinha do eixo; pilar: ponto de inserção
    titulo: str = ""                        # nome (P1, V304, L1)
    dimensao: str = ""                      # seção como no TQS: 25/100, 19/60, h=12
    posicao_rotulo: Ponto = (0.0, 0.0)
    angulo_rotulo: float = 0.0              # graus, de −90 a 90 (o texto nunca fica de cabeça para baixo)
    ancora_rotulo: str = "centro"           # "inicio": o texto começa no ponto; "fim": termina nele
    contorno_abaixo: tuple[Ponto, ...] = ()   # pilar que passa com variação de seção: a seção do lance de baixo
    dimensao_superior: str = ""             # e a do lance de cima, "19/30 (sup)"
    apoios: tuple[tuple[str, Ponto, float], ...] = ()   # viga: ("pilar" ou "viga", ponto no eixo, ângulo em graus
    #                                                     do eixo da viga que recebe; 0 no pilar)
    marcas_apoio: tuple[tuple[str, Ponto], ...] = ()    # viga (J.15b): ("livre" ou "indefinido", ponto) só desenho
    # AT.1 (D-2290): viga, articulações em trecho («Articular um trecho» do TQS): (ponto do símbolo, ângulo do trecho em
    # graus, texto dos fatores) na ponta do trecho, ao lado do apoio
    articulacoes: tuple[tuple[Ponto, float, str], ...] = ()
    desnivel: float | None = None           # m, topo em relação ao nível da planta: positivo para cima (−dfs, −rebaixo)
    nivel: float | None = None              # laje: nível do topo em relação ao +0,00 (m), cota da planta − rebaixo
    marcas_nivel: tuple[Ponto, ...] | None = None   # laje: onde ficam as marcas de nível (m); None = abaixo do título
    titulo_movido: bool = False             # título levado pelo grip (PLA-37): pode pedir linha de chamada
    protendida: bool = False                # viga: «Viga protendida» ou «Viga faixa protendida» (hachura própria)
    campo_titulo: str = "deslocamento_titulo"   # campo do modelo que o grip do título grava (21/11/2026 23h37)
    # m, o deslocamento gravado do título (em 1:50, já somado em `posicao_rotulo`); a vista 1:N corrige para N/50 dele
    # (`figura_na_escala`, fila CD de 05/12/2026); None = título no lugar automático
    deslocamento_titulo: Ponto | None = None
    deslocamento_dimensao: Ponto | None = None   # m, dimensão levada pelo grip dela (10/11/2026); None = junto do título
    sem_contorno: bool = False              # J.3c: laje sem contorno fechado: só o título, em vermelho
    titulo_sobre_vazio: bool = False        # J.15p (C-08): título da laje sobre abertura ou furo, em vermelho
    ponto_fixo: Ponto | None = None         # pilar com canto de inserção (PLA-42): o canto que fica parado
    eixo_centroide: tuple[Ponto, ...] = ()  # viga: polilinha no centroide da seção, para o desenho (J.15a); vazio = eixo
    # P.11a: laje com fôrma unidirecional (treliçada, nervurada em uma direção): símbolo da direção das vigotas, os
    # segmentos da linha com uma seta em cada ponta (m, planta)
    direcao: tuple[tuple[Ponto, Ponto], ...] = ()
    arestas: tuple[tuple[Ponto, Ponto], ...] | None = None   # viga: linhas desenhadas (sem as do encontro com outra
    #                                                          viga de mesmo fundo, PLA-49); None = o contorno todo;
    #                                                          escada (K.9b3): degraus e seta, além do contorno
    # T.10f (Eng. Rodrigo 06/12/2026, OBRA-3 V301): face da viga rente ao fundo da laje (viga invertida), tracejada
    # como no nível 201 da fôrma do TQS; fora de `arestas`
    arestas_ocultas: tuple[tuple[Ponto, Ponto], ...] = ()
    arestas_continuas: bool = False         # P.6i3b: arestas com a caneta do contorno (o chanfro da sapata), não a das
    #                                         estacas do bloco
    linhas_calice: tuple[tuple[Ponto, Ponto], ...] = ()     # PRE.14b: o colarinho e o furo do pilar, com a caneta do contorno
    # 21/11/2026 (Eng. Rodrigo): sapata no modo de plotagem: faces com tom ("clara" ou "escura", luz de cima e da
    # esquerda) e hachura de concreto. Chanfrada: os quatro planos inclinados e a plataforma; reta: o contorno todo
    faces: tuple[tuple[tuple[Ponto, ...], str], ...] = ()
    # T.1b (D-411, D-523): viga de seção variável: a seção de cada trecho diferente da viga, como o TQS desenha
    # («14/35» sobre o trecho, sem o nome): (posição, ângulo em graus, âncora, texto), como o título
    # D-411/D-798: (posição, ângulo, âncora, «b/h», desnível do trecho ou None, sob a face de baixo) por trecho
    dimensoes_trecho: tuple[tuple[Ponto, float, str, str, float | None, bool], ...] = ()
    # 13/12/2026 (Eng. Rodrigo, estilo de plotagem): laje de rampa (entre vigas inclinadas): a metade do lado da planta
    # hachurada em laranja e a linha de interrupção à meia altura (polilinha com o zigue-zague no meio)
    rampa: tuple[Ponto, ...] = ()
    interrupcao: tuple[Ponto, ...] = ()
    # VI.10e4: laje de rampa de escada (D-2910): o meio e o nível (m) do pé e do topo, e a seta no sentido da descida
    pontas_rampa: tuple[tuple[Ponto, float], ...] = ()
    descida: tuple[tuple[Ponto, Ponto], ...] = ()
    # m: do lugar de sempre do título ao automático da figura (rampa: ao lado da seta); o 1º arrasto do grip soma isto
    titulo_automatico: tuple[float, float] = (0.0, 0.0)
    # SE.5b: laje de radier estaqueado: (nome, centro, raio em m) de cada estaca; os símbolos delas vão em `arestas`
    nomes_estacas: tuple[tuple[str, Ponto, float], ...] = ()

    @property
    def rotulo(self) -> str:
        return f"{self.titulo} {self.dimensao}".strip()

    def nivel_em(self, ponto: Ponto, largura: float = 0.0) -> float | None:
        """O nível (m) do topo da laje no ponto; na rampa, o do plano dela, e o da ponta quando a marca, que vai do ponto
        até `largura` m adiante no sentido de leitura da rampa, chega a menos de `JUNTO_DA_PONTA` da ponta."""
        if not self.pontas_rampa:
            return self.nivel
        (a, za), (b, zb) = self.pontas_rampa
        comp = math.dist(a, b)
        ux, uy = (b[0] - a[0]) / comp, (b[1] - a[1]) / comp
        s = (ponto[0] - a[0]) * ux + (ponto[1] - a[1]) * uy
        rx, ry = _sentido_de_leitura(ux, uy)
        fim = s + (rx * ux + ry * uy) * largura
        junto = min(JUNTO_DA_PONTA, comp / 4)
        return za if min(s, fim) <= junto else zb if max(s, fim) >= comp - junto else za + (zb - za) * s / comp

    def marcas_da_rampa(self, largura: float) -> tuple[Ponto, ...]:
        """Onde começam as marcas de nível automáticas da rampa (`largura` m cada, no sentido de leitura): uma no pé e outra
        no topo, embaixo da seta, aos lados do título (os títulos dos pilares da borda caem em cima); na rampa curta, em
        cima da seta; se não cabem na meia largura, fora da rampa, junto da borda."""
        (a, _za), (b, _zb) = self.pontas_rampa
        comp = math.dist(a, b)
        rx, ry = _sentido_de_leitura((b[0] - a[0]) / comp, (b[1] - a[1]) / comp)
        deitada = (b[0] - a[0]) * rx + (b[1] - a[1]) * ry > 0          # o pé no começo da leitura
        o = a if deitada else b
        v = [(x - o[0]) * -ry + (y - o[1]) * rx for x, y in self.contornos[0]]
        meio, meia = (max(v) + min(v)) / 2, (max(v) - min(v)) / 2
        alto = ALTURA_MARCA_RAMPA * largura
        s0 = min(FOLGA_MARCA_RAMPA, comp / 10)
        if alto > 0.8 * meia:
            lado = meio + meia + FOLGA_MARCA_RAMPA / 2 + alto / 2
        else:
            lado = meio + (-0.6 if comp - 2 * (s0 + largura) >= TEXTOS_RAMPA * largura else 0.4) * meia
        inicios = (s0, max(comp - s0 - largura, comp / 2))
        pontos = tuple((o[0] + rx * s - ry * lado, o[1] + ry * s + rx * lado) for s in inicios)
        return pontos if deitada else pontos[::-1]

    @property
    def preenchimento(self) -> str:
        """"cheio", "hachura" ou "vazio" (pilar, pela legenda); "" para os outros tipos (cor do tipo)."""
        return {"morre": "cheio", "passa": "hachura", "nasce": "vazio"}.get(self.situacao, "")

    @property
    def diagonais(self) -> bool:
        """X inteiro dentro do contorno: abertura (o furo da laje também leva o X)."""
        return self.tipo == "Abertura"

    @property
    def tracos_nos_cantos(self) -> bool:
        return self.situacao == "nasce"

    @property
    def hachura_clara(self) -> bool:
        """Hachura cinza-claro (pedido de 09/11/2026, como a hachura de desnível do TQS): viga com desnível e pilar
        com variação de seção (na seção de baixo). Liga e desliga pelo modelo de vista. Desde 11/11/2026 09h10 a laje
        com rebaixo (ou desnível) também; a cor, a opacidade e o padrão do desnível vêm do esquema de plotagem."""
        return ((self.tipo in ("Viga", "Laje") and self.desnivel is not None)
                or (self.tipo == "Pilar" and bool(self.contorno_abaixo)))

    @property
    def parte_do_desnivel(self) -> str:
        """Parte do esquema da hachura de desnível: "desnivel_negativo" (rebaixo) ou "desnivel_positivo"; "" sem."""
        if self.tipo not in ("Viga", "Laje") or self.desnivel is None:
            return ""
        return "desnivel_negativo" if self.desnivel < 0 else "desnivel_positivo"


def _cm(valor: float) -> str:
    return f"{valor * 100:.4g}"


def _ordenados(edificio):
    return sorted(edificio.pavimentos, key=lambda p: p.cota)


def vizinhos_do_pavimento(edificio, pavimento_id: str, vizinhos: str = VIZINHOS_PADRAO) -> list[tuple[str, object]]:
    """(camada, pavimento) dos vizinhos pedidos."""
    if vizinhos not in VIZINHOS:
        raise ValueError(f"vizinhos desconhecido: {vizinhos}")
    ordem = _ordenados(edificio)
    ids = [p.id for p in ordem]
    if pavimento_id not in ids:
        return []
    i = ids.index(pavimento_id)
    saida = []
    if vizinhos in ("Abaixo", "Abaixo e acima") and i > 0:
        saida.append(("abaixo", ordem[i - 1]))
    if vizinhos in ("Acima", "Abaixo e acima") and i + 1 < len(ordem):
        saida.append(("acima", ordem[i + 1]))
    return saida


def situacao_do_pilar(edificio, pilar, pavimento_id: str) -> tuple[str, object, int] | None:
    """(situação, planta dona do lance mostrado, ocorrência dele) do pilar na planta (na ocorrência 1); None se ele não
    toca o nível dela. Como no TQS (D-590, 26/11/2026), o lance mostrado é o que CHEGA à planta (guardado nela); no
    pilar que nasce no nível, o que sobe."""
    from estructo.modelo.elementos import lances_no_nivel
    por_id = {p.id: p for p in edificio.pavimentos}
    if pavimento_id not in por_id:
        return None
    chega, sobe = lances_no_nivel(edificio, pilar, pavimento_id)
    if chega is not None:
        return ("passa" if sobe is not None else "morre"), por_id[pavimento_id], chega.topo.indice
    if sobe is not None:
        return "nasce", por_id[sobe.topo.pavimento_id], sobe.topo.indice
    return None


def _lance_resolvido(pilar, trecho):
    from estructo.modelo import pavimento_tipo as pt
    if trecho is None:
        return None
    p = pt.ler(pilar, trecho.topo.pavimento_id, trecho.topo.indice)
    lance = p.lance(trecho.topo.pavimento_id)
    return None if lance is None else (p, lance)


def _lance_que_chega(edificio, pilar, pavimento_id: str):
    """(pilar resolvido, lance) do lance que chega à planta (o dela, D-590); None se não houver."""
    from estructo.modelo.elementos import lances_no_nivel
    return _lance_resolvido(pilar, lances_no_nivel(edificio, pilar, pavimento_id)[0])


def _lance_que_sobe(edificio, pilar, pavimento_id: str):
    """(pilar resolvido, lance) do lance que sobe da planta (o da planta de cima, D-590); None se não houver."""
    from estructo.modelo.elementos import lances_no_nivel
    return _lance_resolvido(pilar, lances_no_nivel(edificio, pilar, pavimento_id)[1])


def _dimensao_pilar(pilar, lance) -> str:
    """Texto da seção no título: b/h, Ø do circular (K.2e1), a área do poligonal em cm² ou o nome do perfil de aço."""
    if getattr(lance, "perfil", ""):          # MET.20b
        return lance.perfil
    if lance.poligono:
        # T.10f (OBRA-1 P18, pilar poligonal por ter lances de formas diferentes): o lance retangular em esquadro sai
        # como b/h, o menor lado primeiro (como o «14/30 (sup)» da fôrma do TQS), não como área
        poli = lance.poligono
        xs, ys = sorted({round(x, 6) for x, _y in poli}), sorted({round(y, 6) for _x, y in poli})
        if len(poli) == 4 and len(xs) == 2 and len(ys) == 2:
            lados = sorted((xs[1] - xs[0], ys[1] - ys[0]))
            return f"{_cm(lados[0])}/{_cm(lados[1])}"
        return f"A={abs(pg.area_assinada(lance.poligono)) * 1e4:.0f} cm²"
    if getattr(pilar, "forma", "") == "Circular":
        return f"Ø{_cm(lance.b)}"
    if getattr(lance, "abas", None) and getattr(pilar, "forma", "") in ("Em L", "Em U", "Em T"):     # K.2e3: L60/40, U80/50, T60/50
        return f"{pilar.forma[-1]}{_cm(lance.b)}/{_cm(lance.h)}"
    return f"{_cm(lance.b)}/{_cm(lance.h)}"


SUFIXO_INCLINADO = " (INC)"


def titulo_do_pilar_na_planta(pilar) -> str:
    """O título do pilar na planta; o inclinado leva « (INC)» depois do nome (Eng. Rodrigo, 10/12/2026, OBRA-3 R02
    folha 023: «pilares inclinados sempre tem após o título: (INC)»)."""
    nome = nome_exibido(pilar)
    if getattr(pilar, "inclinado", False) and getattr(pilar, "estiramento", None):
        return nome + SUFIXO_INCLINADO
    return nome


def _contorno_do_pilar_na_planta(p, lance, topo: bool):
    """A seção do pilar desenhada na planta. O inclinado sai com a seção transversal (b × h, sem o esticamento do
    corte horizontal da D-576), no lugar do ponto de inserção naquele nível, como o TQS: na OBRA-3 R02 (folha 023, Eng.
    Rodrigo, 10/12/2026: «o pilar P801 está com o topo avançando o limite do P108») o P801 14/40 chega sobre o P108
    14/40 e o corte esticado (58 cm) passava das faces dele."""
    if not (getattr(p, "inclinado", False) and getattr(p, "estiramento", None)):
        return contorno_do_pilar(p, lance, topo=topo)
    from estructo.geometria.solidos import _contorno_vertical
    dx, dy = (lance.dx_topo, lance.dy_topo) if topo else (lance.dx, lance.dy)
    return tuple((x + dx, y + dy) for x, y in _contorno_vertical(p, lance))


# MS.5b (12/12/2026, modelador sem travar): a figura de cada pilar numa planta só lê o próprio pilar e os campos simples
# das plantas (cotas, pés-direitos e repetições fazem as ocorrências e os lances, `Edificio.instancias`); fica guardada
# por esses valores (`assinaturas`) e mover um pilar refaz só a figura dele, em cada planta por onde ele passa (a
# validação das RPUs e a planta pediam as 143 figuras do OBRA-7 a cada comando). Lugar: (planta, pilar).
_MEMO_FIGURA_PILAR = None


def _figuras_pilares(edificio, pavimento) -> list[Figura]:
    global _MEMO_FIGURA_PILAR
    from estructo.modelo.assinaturas import MemoPeloValor, assinatura, escalares_das_plantas
    if _MEMO_FIGURA_PILAR is None:
        _MEMO_FIGURA_PILAR = MemoPeloValor()
    memo = _MEMO_FIGURA_PILAR
    plantas = escalares_das_plantas(edificio)
    saida = []
    for pilar in edificio.pilares:
        lugar, chave = (pavimento.id, pilar.id), (assinatura(pilar), plantas)
        achou, figura = memo.achar(lugar, chave)
        if not achou:
            figura = _figura_do_pilar(edificio, pavimento, pilar)
            memo.guardar(lugar, chave, figura)
        if figura is not None:
            saida.append(figura)
    return saida + _figuras_dos_trelicados(edificio, pavimento)


def _figuras_dos_trelicados(edificio, pavimento) -> list[Figura]:
    """Os pilares metálicos feitos de barras nas plantas por onde passam, com a seção real e o nome: o pilar treliçado (MET.20f2), pelo id do
    primeiro banzo, e o prumo (D-3430), pelo da barra que está na planta."""
    from estructo.modelo.conjuntos_metalicos import contornos_do_prumo, contornos_dos_banzos, pilares_da_fundacao, pilares_trelicados, prumos_da_fundacao
    if not getattr(edificio, "barras_metalicas", None):
        return []
    feitos = {q.id: q for q in (*pilares_trelicados(edificio)[0], *prumos_da_fundacao(edificio))}
    cota = next((i.cota for i in edificio.instancias() if i.pavimento_id == pavimento.id), 0.0) if feitos else 0.0
    saida = []
    for pilar in pilares_da_fundacao(edificio) if feitos else ():
        f = _figura_do_pilar(edificio, pavimento, pilar) if pilar.id in feitos else None
        if f is None:
            continue
        q = feitos[pilar.id]
        banzos = getattr(q, "banzos", None)
        if banzos is None:
            b = q.barra_em(cota)
            saida.append(replace(f, elemento_id=b.id, contornos=tuple(_anti_horario(c) for c in contornos_do_prumo(q, cota)), dimensao=b.perfil))
            continue
        perfis = list(dict.fromkeys(b.perfil for b in banzos))
        saida.append(replace(f, elemento_id=banzos[0].id, contornos=tuple(_anti_horario(c) for c in contornos_dos_banzos(q)),
                             dimensao=f"{len(banzos)} × {perfis[0]}" if len(perfis) == 1 else " + ".join(perfis)))
    return saida


def _figura_do_pilar(edificio, pavimento, pilar) -> Figura | None:
    from estructo.modelo import pavimento_tipo as pt
    sit = situacao_do_pilar(edificio, pilar, pavimento.id)
    if sit is None:
        return None
    situacao, planta, indice = sit
    p = pt.ler(pilar, planta.id, indice)
    lance = p.lance(planta.id)
    if lance is None:
        return None
    # D-576/D-590: o lance mostrado chega à planta (corte no topo dele); no que nasce, o que sobe (corte na base)
    topo = situacao != "nasce"
    base = _anti_horario(_contorno_do_pilar_na_planta(p, lance, topo))
    ix, iy = (p.x + lance.dx_topo, p.y + lance.dy_topo) if topo else (p.x + lance.dx, p.y + lance.dy)
    dimensao = _dimensao_pilar(pilar, lance)
    abaixo, superior = (), ""
    if situacao == "passa":           # variação de seção: a do lance que chega e a do que sobe "(sup)"
        de_cima = _lance_que_sobe(edificio, pilar, pavimento.id)
        if de_cima is not None:
            pc, lc_ = de_cima
            outra = _anti_horario(contorno_do_pilar(pc, lc_))           # a base do de cima, no nível da planta
            if any(math.dist(a, b) > pg.TOL for a, b in zip(sorted(outra), sorted(base))):
                # o de cima hachurado por cima, o que chega (o da planta) cinza embaixo
                abaixo, base, p = base, outra, pc
                superior = f"{_dimensao_pilar(pc, lc_)} (sup)"
    pontos = base + abaixo
    posicao = (max(q[0] for q in pontos), min(q[1] for q in pontos))       # baixo à direita
    if situacao == "nasce" and getattr(p, "inclinado", False) and getattr(p, "estiramento", None):
        # D-576: o inclinado nasce sobre outro pilar (seções sobrepostas): o título vai ao lado, no alto à direita,
        # para não cair sobre o título do pilar de baixo
        posicao = (max(q[0] for q in pontos), max(q[1] for q in pontos))
    desl = pilar.deslocamento_titulo
    campo = "deslocamento_titulo"
    if situacao == "nasce" and pilar.deslocamento_titulo_nascimento is not None:   # 21/11/2026 23h37
        desl, campo = pilar.deslocamento_titulo_nascimento, "deslocamento_titulo_nascimento"
    if desl is not None:                       # título movido pelo grip (PLA-37)
        posicao = (posicao[0] + desl[0], posicao[1] + desl[1])
    return Figura(pilar.id, "Pilar", pilar.nome, (base,), situacao=situacao, eixo=((ix, iy),),
                    titulo=titulo_do_pilar_na_planta(pilar), dimensao=dimensao, contorno_abaixo=abaixo, dimensao_superior=superior,
                    # alinhado ao rótulo da fundação (23h37): sem linha de chamada
                    posicao_rotulo=posicao, titulo_movido=desl is not None and campo == "deslocamento_titulo",
                    campo_titulo=campo, deslocamento_titulo=_vetor_ou_none(desl),
                    deslocamento_dimensao=_vetor_ou_none(pilar.deslocamento_dimensao),
                    ponto_fixo=(ix, iy) if p.insercao != "Centro" else None)


def _rebaixo_total(pavimento, r) -> float:
    """K.9a (D-112): desnível do topo em relação à planta (m, positivo para baixo): o do nível auxiliar mais o DFS da
    viga ou o rebaixo da laje."""
    from estructo.modelo import desnivel_do_nivel
    proprio = getattr(r, "dfs", None)
    proprio = r.rebaixo if proprio is None else proprio
    return desnivel_do_nivel(pavimento, getattr(r, "nivel_auxiliar", 0)) + proprio


def _vetor_ou_none(d) -> Ponto | None:
    return None if d is None else (float(d[0]), float(d[1]))


def _figuras_vigas(pavimento, camada: str, pilares: Sequence[Sequence[Ponto]] = (), alvos=None, so_contorno: bool = False) -> list[Figura]:
    """`so_contorno` (MT.2h): sem a posição do título, as faces vistas e as ocultas."""
    from estructo.modelo import pavimento_tipo as pt
    saida = []
    alturas: dict[str, tuple[float, float]] = {}
    apoios: dict[str, set[str]] = {}
    faixas_de = {}                     # as faixas de cada viga: a ponta da viga apoiada sai na face da que recebe
    trechos_de: dict[str, list] = {}    # T.10f: (a, b, largura, excentricidade, alinhamento) dos trechos válidos
    faixas_pl: dict[str, list] = {}
    for viga in pavimento.vigas:
        v = pt.ler(viga, pavimento.id, 1)
        pts = tuple((float(x), float(y)) for x, y in v.pontos)
        segs = [(a, b) for a, b in zip(pts, pts[1:]) if math.hypot(b[0] - a[0], b[1] - a[1]) > pg.TOL]
        if segs:
            fx = _faixas_guardadas(pts, v.b, v.alinhamento, v.excentricidade)
            faixas_pl[viga.id] = fx                       # MS.5c: as mesmas do segundo laço (mesma leitura)
            faixas_de[viga.id] = [(f, ((b[0] - a[0]) / math.hypot(b[0] - a[0], b[1] - a[1]),
                                       (b[1] - a[1]) / math.hypot(b[0] - a[0], b[1] - a[1])))
                                  for f, (a, b) in zip(fx, segs)]
    caixas_de = {vid: [_caixa_com_folga(f) for f, _d in fx] for vid, fx in faixas_de.items()}   # MS.5c
    # IU.F125: a caixa de todas as faixas de cada viga; a ponta fora dela fica fora da de cada faixa (sem o laço)
    caixa_toda = {vid: (min(c[0] for c in cs), min(c[1] for c in cs), max(c[2] for c in cs), max(c[3] for c in cs))
                  for vid, cs in caixas_de.items() if cs}
    caixas_pilares = [(c, _caixa_com_folga(c)) for c in pilares]
    ids_repetidos = len(faixas_pl) != sum(1 for vg in pavimento.vigas if vg.id in faixas_pl)
    for viga in pavimento.vigas:
        v = pt.ler(viga, pavimento.id, 1)
        pontos = tuple((float(x), float(y)) for x, y in v.pontos)
        trechos = [(a, b) for a, b in zip(pontos, pontos[1:]) if math.hypot(b[0] - a[0], b[1] - a[1]) > pg.TOL]
        if not trechos:
            continue
        faixas = faixas_pl.get(viga.id)
        if faixas is None or ids_repetidos:
            faixas = faixas_da_polilinha(pontos, v.b, v.alinhamento, v.excentricidade)   # 10/11/2026: esquadria
        # T.1b (D-411): trecho com seção própria desenhado com a largura dele e com a seção escrita sobre ele
        # D-798: o trecho com desnível do topo próprio leva o desnível dele no círculo depois da seção (5º elemento,
        # m, positivo para cima como `Figura.desnivel`; None sem círculo)
        por_trecho = {t["trecho"]: (float(t["b"]), float(t["h"]), float(t.get("dfs", v.dfs)))
                      for t in (getattr(v, "secoes_trecho", None) or []) if isinstance(t, dict) and "trecho" in t}
        dims_trecho = []
        inv = bool(getattr(v, "titulo_invertido", False))
        validos = [i for i, (a, b) in enumerate(zip(pontos, pontos[1:])) if math.hypot(b[0] - a[0], b[1] - a[1]) > pg.TOL]
        trecho_do_titulo = (validos[0] if ponta_do_titulo(pontos, inv) == 0 else validos[-1]) if validos else -1
        if por_trecho:
            faixas, k = list(faixas), 0
            for i, (a, b) in enumerate(zip(pontos, pontos[1:])):
                if math.hypot(b[0] - a[0], b[1] - a[1]) <= pg.TOL:
                    continue
                exc = excentricidade_do_trecho(v, i)                    # T.10f: «EXC» do trecho no TQS
                if i in por_trecho and abs(exc - float(v.excentricidade or 0.0)) > pg.TOL and k < len(faixas):
                    faixas[k] = faixa_viga(a, b, por_trecho[i][0], v.alinhamento, exc)
                if i in por_trecho and por_trecho[i] != (float(v.b), float(v.h), float(v.dfs)) and k < len(faixas):
                    bt, ht, dt = por_trecho[i]
                    faixas[k] = faixa_viga(a, b, bt, v.alinhamento, exc)
                    meio = ((a[0] + b[0]) / 2, (a[1] + b[1]) / 2)
                    pos, ang, anc = rotulo_da_viga((meio, b), faixa_viga(meio, b, bt, v.alinhamento, exc))
                    abaixo = i == trecho_do_titulo        # D-798: no trecho do título, a seção vai sob a face de baixo
                    if abaixo:
                        u = (math.cos(math.radians(ang)), math.sin(math.radians(ang)))
                        normal = (-u[1], u[0])
                        fx = faixa_viga(meio, b, bt, v.alinhamento, exc)
                        d = min((q[0] - pos[0]) * normal[0] + (q[1] - pos[1]) * normal[1] for q in fx)
                        pos = (pos[0] + normal[0] * d, pos[1] + normal[1] * d)
                    desn = None
                    if abs(dt - float(v.dfs)) > pg.TOL:
                        total = _rebaixo_total(pavimento, v) - float(v.dfs) + dt
                        desn = -total if abs(total) > pg.TOL else None
                    dims_trecho.append((pos, ang, anc, f"{_cm(bt)}/{_cm(ht)}", desn, abaixo))
                k += 1
            faixas = tuple(faixas)
        if not so_contorno:
            # apoios do título: os pilares e as outras vigas que cruzam a ponta (as quase paralelas, como a continuação
            # de um alinhamento, não são apoio)
            k_tit = ponta_do_titulo(pontos, inv)
            s0, s1 = (pontos[0], pontos[1]) if k_tit == 0 else (pontos[-1], pontos[-2])
            n0 = math.hypot(s1[0] - s0[0], s1[1] - s0[1]) or 1.0
            w0 = ((s1[0] - s0[0]) / n0, (s1[1] - s0[1]) / n0)
            # MS.5c: só os apoios cuja caixa pega a ponta do título entram (`recuo_ate_a_face` pula os outros, FORA)
            transversais = [f for vid, fx in faixas_de.items() if vid != viga.id and vid in caixa_toda
                            and _na_caixa(s0, caixa_toda[vid]) for (f, d), cx in zip(fx, caixas_de[vid])
                            if _na_caixa(s0, cx) and abs(d[0] * w0[1] - d[1] * w0[0]) > math.sin(math.radians(20.0))]
            posicao, angulo, ancora = rotulo_da_viga(pontos, faixas[0] if k_tit == 0 else faixas[-1], inv,
                                                     [*(c for c, cx in caixas_pilares if _na_caixa(s0, cx)),
                                                      *transversais])
            if v.deslocamento_titulo is not None:          # título movido pelo usuário (grip): fica onde ele pôs
                posicao = (posicao[0] + v.deslocamento_titulo[0], posicao[1] + v.deslocamento_titulo[1])
        dimensao = v.perfil or f"{_cm(v.b)}/{_cm(v.h)}"          # MET.20b: a de aço leva o nome do perfil
        dfs = _rebaixo_total(pavimento, v)              # K.9a: viga no nível auxiliar desce o desnível dele também
        # T.10f (OBRA-2 02-COBERTURA, V149 14/40 no trecho que chega à V119 14/45, 14/50 no resto): a faixa de altura de
        # cada trecho com a seção própria dele; o encontro compara os trechos que se tocam
        alt_trechos = []
        for i in validos:
            _bt, ht, dt = por_trecho.get(i, (float(v.b), float(v.h), float(v.dfs)))
            d_i = dfs - float(v.dfs) + dt
            alt_trechos.append((-d_i - ht, -d_i))
        alturas[viga.id] = tuple(alt_trechos) if len(set(alt_trechos)) > 1 else (-dfs - v.h, -dfs)
        if len(set(alt_trechos)) > 1:
            trechos_de[viga.id] = [(pontos[i], pontos[i + 1], float(por_trecho.get(i, (float(v.b),))[0]),
                                    excentricidade_do_trecho(v, i), v.alinhamento) for i in validos]
        apoios[viga.id] = set(v.apoios)
        if so_contorno:
            saida.append(Figura(viga.id, "Viga", viga.nome, faixas, camada=camada, eixo=pontos))
            continue
        saida.append(Figura(viga.id, "Viga", viga.nome, faixas, camada=camada, eixo=pontos, titulo=nome_exibido(viga),
                            dimensao=dimensao, desnivel=-dfs if abs(dfs) > pg.TOL else None,
                            posicao_rotulo=posicao, angulo_rotulo=angulo, ancora_rotulo=ancora,
                            titulo_movido=v.deslocamento_titulo is not None,
                            deslocamento_titulo=_vetor_ou_none(v.deslocamento_titulo),
                            deslocamento_dimensao=_vetor_ou_none(v.deslocamento_dimensao),
                            eixo_centroide=eixo_no_centroide(pontos, v.b, v.alinhamento, v.excentricidade),
                            dimensoes_trecho=tuple(dims_trecho), protendida=viga_protendida(v),
                            articulacoes=simbolos_de_articulacao(v.articulacoes, pontos, pilares) if v.articulacoes else ()))
    contornos = acabamento_dos_encontros([(f.elemento_id, f.eixo, f.contornos, alturas[f.elemento_id]) for f in saida],
                                         pilares, apoios)
    saida = [replace(f, contornos=contornos.get(f.elemento_id, f.contornos)) for f in saida]
    if camada != "ativo" or so_contorno:
        return saida
    fundos = {ident: (_fundo_no_ponto(alt, trechos_de[ident]) if ident in trechos_de else _faixa_de_altura(alt)[0])
              for ident, alt in alturas.items()}
    contornos_de = {f.elemento_id: f.contornos for f in saida}
    if alvos is None:
        arestas = arestas_visiveis(contornos_de, fundos, protegidas=_pontas_nos_pilares(saida, pilares))
        degraus = _degraus_internos(trechos_de, alturas, contornos_de, fundos)
    else:
        # IU.F125 (16/12/2026, mover viga): as faces vistas e os degraus de cada viga são contas dela (lidas das
        # outras), separadas: com `alvos` só saem os dos alvos e, sob demanda, os das vizinhas cuja oculta é preciso
        # conferir (abaixo). Antes, os de toda a roda (a volta de vizinhas, ~3× os alvos)
        figura_de = {f.elemento_id: f for f in saida}
        arestas = {}

        preparo: dict = {}        # os lados, as caixas e as seções dos pilares, uma vez para todas as chamadas daqui
        arestas.update(arestas_visiveis(contornos_de, fundos, so=alvos, preparo=preparo, protegidas=_pontas_nos_pilares(
            [f for f in saida if f.elemento_id in alvos], pilares, preparo=preparo)))
        degraus = _degraus_internos({i: t for i, t in trechos_de.items() if i in alvos}, alturas, contornos_de, fundos)
    lajes = _fundos_das_lajes(pavimento)
    caixas_lajes = [_caixa_com_folga(item[0]) for item in lajes]
    partes: dict = {}

    def partes_de(ident):
        achado = partes.get(ident)
        if achado is None:
            achado = partes[ident] = _faces_rentes_a_laje(arestas[ident], contornos_de[ident], fundos[ident], lajes,
                                                          caixas=caixas_lajes)
        return achado
    # IU.F100 (15/12/2026): com `alvos` (M3, só essas figuras saem), as faces vistas e ocultas das vizinhas só são
    # calculadas quando uma oculta de um alvo pode cair sobre elas (caixas que se tocam): a figura de uma vizinha sai
    # daqui sem as arestas, e quem a lê (apoios e marcas das refeitas) não lê as arestas
    caixas_contornos = ({ident: _caixa_dos_pontos(cs) for ident, cs in contornos_de.items()}
                        if alvos is not None else None)

    def vistas_perto(o, cx):
        """IU.F125: as faces vistas de `o` que chegam à caixa `cx` (folga 1e-2). Cada lado do contorno é conferido
        sozinho (faces vistas e faces rentes à laje): só os lados que chegam a `cx` são calculados (os pedaços vistos
        ficam sobre o lado)."""
        if o in arestas:
            segs = [seg for seg in arestas[o] if _caixas_cruzam(cx, _caixa_do_lado(seg), 1e-2)]
        else:
            segs = [seg for seg in arestas_visiveis(contornos_de, fundos, so={o}, perto=cx, preparo=preparo,
                                                    protegidas=_pontas_nos_pilares([figura_de[o]], pilares,
                                                                                   preparo=preparo)).get(o, ())
                    if _caixas_cruzam(cx, _caixa_do_lado(seg), 1e-2)]
        return _faces_rentes_a_laje(segs, contornos_de[o], fundos[o], lajes, caixas=caixas_lajes)[0] if segs else ()
    if alvos is None:
        for f in saida:
            partes_de(f.elemento_id)
    saida_final = []
    for f in saida:
        if alvos is not None and f.elemento_id not in alvos:
            saida_final.append(f)
            continue
        vistas, ocultas = partes_de(f.elemento_id)
        if ocultas:
            # T.10f (OBRA-2 V118 × VPROT102): o trecho da face tracejada sobre a face vista de outra viga fica só a
            # cheia (o TQS não desenha o tracejado por cima)
            if alvos is None:
                outras = [seg for o, (v, _o) in partes.items() if o != f.elemento_id for seg in v]
            else:           # a vista de outra que cobre a oculta tem a caixa a menos de 5e-4 da dela (`_fora_das_linhas`)
                cx = _caixa_dos_pontos([[q for seg in ocultas for q in seg]])
                # IU.F125: a vista que cobre a oculta fica a menos de 5e-4 dela: a caixa dela (e a do lado do contorno em
                # que ela está) chega a `cx`. Só as vizinhas cujo contorno chega a `cx`, e delas só esses lados, são
                # conferidas (antes, as faces de todas as vizinhas inteiras); a ordem das linhas não muda o recorte
                outras = [seg for o in contornos_de if o != f.elemento_id and caixas_contornos[o] is not None
                          and _caixas_cruzam(cx, caixas_contornos[o], 1e-2) for seg in vistas_perto(o, cx)]
            ocultas = tuple(q for seg in ocultas for q in _fora_das_linhas(seg, outras))
        saida_final.append(replace(f, arestas=vistas + degraus.get(f.elemento_id, ()), arestas_ocultas=ocultas))
    return saida_final


_FAIXAS_GUARDADAS: dict = {}


def _faixas_guardadas(pontos, largura, alinhamento, excentricidade):
    """IU.F125 (16/12/2026, mover viga): `faixas_da_polilinha` guardada pelo valor (só depende dos argumentos; tuplas,
    ninguém muda no lugar). A conta das vigas refaz as faixas de toda a roda a cada comando; só as da viga mexida mudam."""
    chave = (pontos, largura, alinhamento, excentricidade, type(largura), type(excentricidade))
    achado = _FAIXAS_GUARDADAS.get(chave)
    if achado is None:
        if len(_FAIXAS_GUARDADAS) > 20000:
            _FAIXAS_GUARDADAS.clear()
        achado = _FAIXAS_GUARDADAS[chave] = faixas_da_polilinha(pontos, largura, alinhamento, excentricidade)
    return achado


def _caixa_do_lado(seg) -> tuple[float, float, float, float]:
    (ax, ay), (bx, by) = seg[0], seg[1]
    return (min(ax, bx), min(ay, by), max(ax, bx), max(ay, by))


def _fora_das_linhas(seg, linhas, tol_colinear: float = 5e-4, tol: float = 1e-6) -> list:
    """Os trechos de `seg` que não ficam sobre nenhuma das `linhas` (colineares a até `tol_colinear` e sobrepostas)."""
    a, b = seg
    comp = math.dist(a, b)
    if comp <= tol:
        return []
    u = ((b[0] - a[0]) / comp, (b[1] - a[1]) / comp)
    cobertos = []
    for c, d in linhas:
        if abs((c[0] - a[0]) * u[1] - (c[1] - a[1]) * u[0]) > tol_colinear \
                or abs((d[0] - a[0]) * u[1] - (d[1] - a[1]) * u[0]) > tol_colinear:
            continue
        tc = (c[0] - a[0]) * u[0] + (c[1] - a[1]) * u[1]
        td = (d[0] - a[0]) * u[0] + (d[1] - a[1]) * u[1]
        t0, t1 = max(0.0, min(tc, td)), min(comp, max(tc, td))
        if t1 - t0 > tol:
            cobertos.append((t0, t1))
    saida, t = [], 0.0
    for t0, t1 in sorted(cobertos):
        if t0 - t > tol:
            saida.append(((a[0] + u[0] * t, a[1] + u[1] * t), (a[0] + u[0] * t0, a[1] + u[1] * t0)))
        t = max(t, t1)
    if comp - t > tol:
        saida.append(((a[0] + u[0] * t, a[1] + u[1] * t), tuple(b)))
    return saida


DISTANCIA_PONTA_PILAR = 0.10   # m: T.10f, nó da ponta perto do pilar (OBRA-1 V110 a 7 cm do P25)


def _na_borda(q: Ponto, c, tol: float) -> bool:
    return min(pg.distancia_ponto_segmento(q, c[j], c[(j + 1) % len(c)]) for j in range(len(c))) <= tol


def _pontas_nos_pilares(figs, pilares, raio: float = 0.6, tol: float = 2e-3, preparo: dict | None = None) -> dict[str, set]:
    """T.10f (OBRA-2 V40 no P3, OBRA-1 V110 no P25): a linha da ponta da viga apoiada num pilar (o nó da ponta dentro
    dele ou a até DISTANCIA_APOIO_PILAR da seção) fica desenhada mesmo encostada na face de outra viga de mesmo fundo;
    o TQS conserva a ponta com apoio «P» no eixo. Devolve id → arestas do contorno que são essa ponta (transversais ao
    eixo, a até `raio` do nó e não antes dele)."""
    saida: dict[str, set] = {}
    if preparo is not None and "secoes" in preparo:     # IU.F125: as seções e as caixas, uma vez por conta das vigas
        secoes, caixas = preparo["secoes"]
    else:
        secoes = [tuple(tuple(q) for q in c) for c in pilares if len(c) >= 3]
        # MS.2 (11/12/2026): a caixa de cada seção, para deixar de fora, sem a conta, as que não podem estar a menos de
        # DISTANCIA_PONTA_PILAR (ou de `tol`) do ponto: o resultado é o mesmo (folga de 1e-9 para o arredondamento)
        caixas = [(min(q[0] for q in c), min(q[1] for q in c), max(q[0] for q in c), max(q[1] for q in c))
                  for c in secoes]
        if preparo is not None:
            preparo["secoes"] = (secoes, caixas)

    def perto(q, folga):
        return [c for c, (x0, y0, x1, y1) in zip(secoes, caixas)
                if x0 - folga <= q[0] <= x1 + folga and y0 - folga <= q[1] <= y1 + folga]
    for f in figs:
        eixo = f.eixo or ()
        if len(eixo) < 2 or not secoes:
            continue
        for ponta, viz in ((eixo[0], eixo[1]), (eixo[-1], eixo[-2])):
            if not any(pg.ponto_no_poligono(ponta, c) != pg.FORA
                       or min(pg.distancia_ponto_segmento(ponta, c[j], c[(j + 1) % len(c)]) for j in range(len(c)))
                       <= DISTANCIA_PONTA_PILAR for c in perto(ponta, DISTANCIA_PONTA_PILAR + 1e-9)):
                continue
            u = _unitario(viz, ponta)
            for anel in f.contornos:
                for k in range(len(anel)):
                    a, b = tuple(anel[k]), tuple(anel[(k + 1) % len(anel)])
                    comp = math.dist(a, b)
                    if comp <= 1e-9 or abs((b[0] - a[0]) * u[0] + (b[1] - a[1]) * u[1]) / comp > 0.05:
                        continue
                    if not all(math.dist(q, ponta) <= raio for q in (a, b)):
                        continue
                    # a ponta além do nó, ou a ponta cortada pelo pilar (a aresta encosta nele: OBRA-2 V40, 7 cm antes
                    # do nó dentro do P3; OBRA-1 V110, nó a 7 cm do P25 e a aresta saindo do canto dele)
                    alem = all((q[0] - ponta[0]) * u[0] + (q[1] - ponta[1]) * u[1] >= -tol for q in (a, b))
                    if alem or any(_na_borda(q, c, tol) for q in (a, b) for c in perto(q, tol + 1e-9)):
                        saida.setdefault(f.elemento_id, set()).add((a, b))
    return saida


def _fundos_das_lajes(pavimento) -> list[tuple[tuple[Ponto, ...], float]]:
    """(contorno, fundo, com nervuras) de cada laje da planta, fundo em m a partir do nível da planta (como as alturas das vigas)."""
    return [item for item in (_leitura_da_laje(pavimento, laje) for laje in pavimento.lajes) if item is not None]


def _caixa_com_folga(contorno) -> tuple[float, float, float, float]:
    """A caixa do contorno com a folga de 2·TOL de `poligonos.ponto_no_poligono` (PG.23): o ponto fora dela sai FORA lá
    sem a conta. Sem vértices, uma caixa vazia (o ponto fica sempre fora, como lá)."""
    if not contorno:
        return (math.inf, math.inf, -math.inf, -math.inf)
    folga = 2.0 * pg.TOL
    xs = [q[0] for q in contorno]
    ys = [q[1] for q in contorno]
    return (min(xs) - folga, min(ys) - folga, max(xs) + folga, max(ys) + folga)


def _na_caixa(p, cx) -> bool:
    """O ponto não fica de fora da caixa de `_caixa_com_folga` (a mesma comparação de `ponto_no_poligono`)."""
    x, y = p
    return not (x < cx[0] or x > cx[2] or y < cx[1] or y > cx[3])


def _faces_rentes_a_laje(arestas, contornos, fundo, lajes, tol: float = 1e-3, folga: float = 0.01, caixas=None):
    """T.10f (OBRA-3 03-COBERTURA, FOR0005: platibanda V301 10/75 com o topo 59 cm acima da planta e o fundo no da
    laje): a face da viga encostada numa laje com o mesmo fundo não se vê por baixo (PLA-49 entre viga e laje); o TQS a
    desenha tracejada, no nível 201 (Eng. Rodrigo, 06/12/2026: «no TQS essas linhas saem pontilhadas (caso de vigas
    totalmente invertidas)»). A face é oculta quando os pontos a 1/4, 1/2 e 3/4 dela, 1 cm para fora da viga, caem numa
    laje de fundo igual ao da viga ali (nervurada: igual ou mais baixo). Devolve (vistas, ocultas). `caixas`: as de
    `_caixa_com_folga` de cada laje, já calculadas (MS.5c: a laje com o ponto fora dela sai sem a conta, a mesma
    resposta de `ponto_no_poligono`)."""
    if not lajes:
        return tuple(arestas), ()
    if caixas is None:
        caixas = [_caixa_com_folga(item[0]) for item in lajes]

    def f_viga(q):
        return fundo(q) if callable(fundo) else fundo
    # IU.F125: os contornos da viga preparados uma vez (as mesmas contas de `ponto_no_poligono`, sem refazer a caixa a
    # cada ponto); o contorno vazio fica FORA, como lá
    preparados = [pg.preparar_poligono(c) for c in contornos if c]
    saida, ocultas = [], []
    for a, b in arestas:
        comp = math.dist(a, b)
        if comp <= 1e-9:
            saida.append((a, b))
            continue
        u = ((b[0] - a[0]) / comp, (b[1] - a[1]) / comp)
        n = (-u[1], u[0])
        rente = True
        for t in (0.25, 0.5, 0.75):
            m = (a[0] + (b[0] - a[0]) * t, a[1] + (b[1] - a[1]) * t)
            fora = None
            for s_ in (1.0, -1.0):
                q = (m[0] + n[0] * folga * s_, m[1] + n[1] * folga * s_)
                if all(pg.ponto_no_poligono_preparado(q, c) == pg.FORA for c in preparados):
                    fora = q
                    break
            laje = next((item for item, cx in zip(lajes, caixas)
                         if fora is not None and _na_caixa(fora, cx)
                         and pg.ponto_no_poligono(fora, item[0]) != pg.FORA), None)
            if laje is None:
                rente = False
                break
            fl, nervurada = laje[1], (len(laje) > 2 and bool(laje[2]))
            # T.10f (OBRA-3 03-COBERTURA, VP201 invertida de fundo −0,16 ao lado da L309 de 20 cm, «NERV … ENCH» no
            # LDF, treliçada no Estructo): a laje com nervuras que desce além do fundo da viga também esconde a face (o TQS a tracejou no nível 201). A maciça
            # mais funda, não: o degrau entre o fundo dela e o da viga aparece (OBRA-2 02-COBERTURA, V118 14/30 junto à
            # L107 rebaixada 25 cm, linha contínua no nível 101 do TQS)
            if abs(fl - f_viga(m)) > tol and not (nervurada and fl < f_viga(m)):
                rente = False
                break
        (ocultas if rente else saida).append((a, b))
    return tuple(saida), tuple(ocultas)


def _sem_faces_rentes_a_laje(arestas, contornos, fundo, lajes, tol: float = 1e-3, folga: float = 0.01):
    """As faces vistas de `_faces_rentes_a_laje` (sem as ocultas)."""
    return _faces_rentes_a_laje(arestas, contornos, fundo, lajes, tol, folga)[0]


def _distancia_ao_trecho(t, q: Ponto) -> float:
    (a, b) = t[0], t[1]
    dx, dy = b[0] - a[0], b[1] - a[1]
    L2 = dx * dx + dy * dy or 1.0
    u = max(0.0, min(1.0, ((q[0] - a[0]) * dx + (q[1] - a[1]) * dy) / L2))
    return math.hypot(q[0] - a[0] - u * dx, q[1] - a[1] - u * dy)


def _fundo_no_ponto(alt, trechos):
    """T.10f (OBRA-2 02-COBERTURA, V109 14/30 no trecho que nasce na V149 14/50 e 14/50 no resto): o fundo da viga no
    ponto é o do trecho mais perto dele, não o menor da viga; a face da V149 que atravessa a V109 fica visível."""
    def fundo(q: Ponto) -> float:
        d = [_distancia_ao_trecho(t, q) for t in trechos]
        perto = min(d)
        # no nó entre dois trechos (a ponta da viga que chega ali), o mais fundo deles: a V137 que chega à V102 no nó do
        # degrau tem o fundo do trecho fundo e a linha entre as duas não aparece
        return min(alt[k][0] for k in range(len(trechos)) if d[k] <= perto + 1e-6)
    return fundo


def _degraus_internos(trechos_de, alturas, contornos, fundos, tol: float = 1e-3) -> dict:
    """T.10f (OBRA-2 02-COBERTURA, FOR0004: V102 19/50 → 19/98, V126 14/51 → 14/45): onde o fundo muda entre dois
    trechos da mesma viga, o TQS desenha a linha transversal do degrau na largura da viga. No nó; se outra viga
    atravessa o nó com o fundo do trecho mais fundo, a linha vai para a face dela do lado do trecho raso (a V102 tem o
    degrau na face da V137, x = 14,059; a V126 na face da V148, x = 35,724); com o fundo do raso, para a face do lado
    do fundo; mais funda que os dois, as faces dela já mostram os degraus."""
    saida: dict[str, tuple] = {}
    caixas: dict = {}        # IU.F125: a caixa de cada outra (com a folga de `ponto_no_poligono`): fora dela, FORA

    def caixa(o):
        if o not in caixas:
            cs = [_caixa_com_folga(c) for c in contornos[o] if c]
            caixas[o] = (min(c[0] for c in cs), min(c[1] for c in cs), max(c[2] for c in cs),
                         max(c[3] for c in cs)) if cs else None
        return caixas[o]
    for ident, trechos in trechos_de.items():
        alt = alturas[ident]
        linhas = []
        for k in range(len(trechos) - 1):
            f0, f1 = alt[k][0], alt[k + 1][0]
            if abs(f0 - f1) <= tol:
                continue
            a, no = trechos[k][0], trechos[k][1]
            u = _unitario(a, no)
            raso_antes = f0 > f1                            # o trecho k é o raso (fundo mais alto)
            fundo_raso, fundo_fundo = max(f0, f1), min(f0, f1)
            desloc = 0.0
            _a, _b, larg, exc, alinh = trechos[k] if not raso_antes else trechos[k + 1]
            transversal = [c for c in faixa_viga(no, (no[0] + u[0], no[1] + u[1]), larg, alinh, exc)
                           if abs((c[0] - no[0]) * u[0] + (c[1] - no[1]) * u[1]) < 1e-9]
            amostras = [no] + transversal + ([((transversal[0][0] + no[0]) / 2, (transversal[0][1] + no[1]) / 2),
                                               ((transversal[1][0] + no[0]) / 2, (transversal[1][1] + no[1]) / 2)]
                                              if len(transversal) == 2 else [])
            for o, cs in contornos.items():
                if o == ident:
                    continue
                # a outra viga no nó: contém um ponto da linha do degrau (a que chega pode parar na face de fora)
                cx = caixa(o)
                if cx is None or not any(_na_caixa(q, cx) for q in amostras):
                    continue
                if not any(pg.ponto_no_poligono(q, c) != "fora" for q in amostras for c in cs):
                    continue
                fo = fundos[o](no) if callable(fundos[o]) else fundos[o]
                # alcance da outra viga ao longo do eixo, para os dois lados do nó. IU.F119 (15/12/2026): só a parte dela
                # dentro da faixa desta viga e a até ALCANCE_DEGRAU do nó (antes, o contorno inteiro: a outra curva ou fora
                # de esquadro levava a linha do degrau para longe do nó — OBRA-7 LAZER, V805 × V802 curva: 2 m adiante)
                ts = _alcance_na_faixa(cs, no, u, transversal, -ALCANCE_DEGRAU, ALCANCE_DEGRAU)
                if not ts:
                    continue
                if abs(fo - fundo_fundo) <= tol:
                    desloc = min(ts) if raso_antes else max(ts)
                elif abs(fo - fundo_raso) <= tol:
                    desloc = max(ts) if raso_antes else min(ts)
                else:
                    desloc = None
                break
            if desloc is None:
                continue
            q = (no[0] + u[0] * desloc, no[1] + u[1] * desloc)
            fx = faixa_viga(q, (q[0] + u[0], q[1] + u[1]), larg, alinh, exc)
            # a aresta transversal da faixa no ponto q (os dois cantos com t ≈ 0)
            cantos = [c for c in fx if abs((c[0] - q[0]) * u[0] + (c[1] - q[1]) * u[1]) < 1e-9]
            if len(cantos) == 2:
                linhas.append((cantos[0], cantos[1]))
        if linhas:
            saida[ident] = tuple(linhas)
    return saida


ALCANCE_DEGRAU = 1.0      # m: IU.F119, a face da outra viga que leva a linha do degrau fica a menos disso do nó
FOLGA_FAIXA_DEGRAU = 0.01  # m: IU.F119, folga da faixa da viga no recorte da outra (a que encosta na face entra)


def _alcance_na_faixa(aneis, no, u, transversal, t_min: float, t_max: float) -> list[float]:
    """IU.F119: as abscissas ao longo de `u` (a partir do nó) dos pontos dos anéis recortados pela faixa da viga (entre
    as retas paralelas a `u` pelos dois cantos de `transversal`) e pelo trecho [t_min, t_max] do eixo (recorte de
    Sutherland–Hodgman por quatro semiplanos). Sem os dois cantos, só o recorte ao longo do eixo."""
    n = (-u[1], u[0])

    def t(p):
        return (p[0] - no[0]) * u[0] + (p[1] - no[1]) * u[1]

    def d(p):
        return (p[0] - no[0]) * n[0] + (p[1] - no[1]) * n[1]
    planos = [(t, t_min, 1.0), (t, t_max, -1.0)]          # (função, limite, sentido): sentido·(f(p) − limite) ≥ 0
    if len(transversal) == 2:
        d0, d1 = sorted(d(c) for c in transversal)
        # a outra viga que só encosta na face (a que chega e para nela) conta: a faixa com a folga de 1 cm
        planos += [(d, d0 - FOLGA_FAIXA_DEGRAU, 1.0), (d, d1 + FOLGA_FAIXA_DEGRAU, -1.0)]
    saida = []
    for anel in aneis:
        pts = [tuple(q) for q in anel]
        for f, lim, s in planos:
            if not pts:
                break
            novos = []
            for i, p in enumerate(pts):
                q = pts[i - 1]
                fp, fq = s * (f(p) - lim), s * (f(q) - lim)
                if fp >= 0.0:
                    if fq < 0.0:
                        r = fq / (fq - fp)
                        novos.append((q[0] + (p[0] - q[0]) * r, q[1] + (p[1] - q[1]) * r))
                    novos.append(p)
                elif fq >= 0.0:
                    r = fq / (fq - fp)
                    novos.append((q[0] + (p[0] - q[0]) * r, q[1] + (p[1] - q[1]) * r))
            pts = novos
        saida += [t(p) for p in pts]
    return saida


TOL_FUNDO = 1e-3        # m: fundos de viga a menos de 1 mm contam como alinhados (PLA-49)


TOL_COLINEAR = 5e-4     # m: T.4g, a ponta encostada na face de uma viga fora de esquadro (EST-ENC-CIRCULAR, 0,5 mm)


def arestas_visiveis(contornos: dict, fundos: dict, tol_fundo: float = TOL_FUNDO,
                     tol: float = 1e-6, tol_colinear: float = TOL_COLINEAR,
                     protegidas: dict | None = None, so=None, perto=None,
                     preparo: dict | None = None) -> dict[str, tuple[tuple[Ponto, Ponto], ...]]:
    """Linhas do contorno de cada viga que a planta desenha (pedido do Eng. Rodrigo de 09/11/2026, PLA-49): no encontro
    em L ou T, a linha entre duas vigas some quando as faces inferiores estão alinhadas (mesmo fundo, a menos de
    `tol_fundo`); com fundo diferente (altura ou desnível) a linha fica, mostrando o degrau. Uma aresta perde o
    trecho que coincide com uma aresta de outra viga de mesmo fundo (colinear a até `tol_colinear` e sobreposto). T.4g:
    a ponta de uma viga que encosta na face de outra fora de esquadro (V211/V212, 1,9 cm em 4,68 m) fica a até 0,5 mm
    da face nos 12 cm da ponta; o TQS não desenha essa linha. IU.F125: `so` = os ids cujas linhas saem (as das outras
    não são calculadas; elas entram como vizinhas, do mesmo jeito); `perto` = uma caixa: só os lados que chegam a ela
    (folga 1e-2) são conferidos (cada lado é uma conta à parte; os pedaços vistos ficam sobre ele). `preparo`: um
    dicionário para guardar os lados e as caixas entre chamadas com os mesmos `contornos`."""
    def lados(aneis):
        return [(r[k], r[(k + 1) % len(r)]) for r in aneis for k in range(len(r))]
    if preparo is not None and "lados" in preparo:
        todos, caixas = preparo["lados"]
    else:
        todos = {ident: lados(cs) for ident, cs in contornos.items()}
        caixas = {ident: _caixa_de(cs) for ident, cs in contornos.items()}
        if preparo is not None:
            preparo["lados"] = (todos, caixas)

    def fundo(ident, q):                 # T.10f: o fundo pode variar ao longo da viga (o do trecho mais perto de q)
        f = fundos.get(ident, 0.0)
        return f(q) if callable(f) else f
    saida = {}
    for ident, segs in todos.items():
        if so is not None and ident not in so:
            continue
        variavel = callable(fundos.get(ident))
        vizinhos = [o for o in todos if o != ident and _tocam(caixas[o], caixas[ident])
                    and (callable(fundos.get(o)) or variavel
                         or abs(fundos.get(o, 0.0) - fundos.get(ident, 0.0)) <= tol_fundo)]
        outros = [(o, seg) for o in vizinhos for seg in todos[o]]
        visiveis = []
        fixas = (protegidas or {}).get(ident, ())
        for a, b in segs:
            if perto is not None and not _caixas_cruzam(perto, _caixa_do_lado((a, b)), 1e-2):
                continue
            comp = math.dist(a, b)
            if comp <= tol:
                continue
            if (tuple(a), tuple(b)) in fixas:          # T.10f: ponta apoiada em pilar fica (`_pontas_nos_pilares`)
                visiveis.append((a, b))
                continue
            u = ((b[0] - a[0]) / comp, (b[1] - a[1]) / comp)
            cobertos = []
            for o, (c, d) in outros:
                dc = (c[0] - a[0]) * u[1] - (c[1] - a[1]) * u[0]
                dd = (d[0] - a[0]) * u[1] - (d[1] - a[1]) * u[0]
                if abs(dc) > tol_colinear or abs(dd) > tol_colinear:
                    continue                                   # não é colinear
                tc = (c[0] - a[0]) * u[0] + (c[1] - a[1]) * u[1]
                td = (d[0] - a[0]) * u[0] + (d[1] - a[1]) * u[1]
                t0, t1 = max(0.0, min(tc, td)), min(comp, max(tc, td))
                if t1 - t0 > tol:
                    m = (a[0] + u[0] * (t0 + t1) / 2, a[1] + u[1] * (t0 + t1) / 2)
                    if abs(fundo(o, m) - fundo(ident, m)) <= tol_fundo:
                        cobertos.append((t0, t1))
            t = 0.0
            for t0, t1 in sorted(cobertos):
                if t0 - t > tol:
                    visiveis.append(((a[0] + u[0] * t, a[1] + u[1] * t), (a[0] + u[0] * t0, a[1] + u[1] * t0)))
                t = max(t, t1)
            if comp - t > tol:
                visiveis.append(((a[0] + u[0] * t, a[1] + u[1] * t), b))
        saida[ident] = tuple(visiveis)
    return saida


def _prolongar(faixa: Sequence[Ponto], a: Ponto, b: Ponto, no_inicio: float, no_fim: float) -> tuple[Ponto, ...]:
    """A faixa do trecho a→b esticada `no_inicio` antes de a e `no_fim` depois de b, na direção do eixo."""
    dx, dy = b[0] - a[0], b[1] - a[1]
    comp = math.hypot(dx, dy)
    ux, uy = dx / comp, dy / comp
    saida = []
    for c in faixa:
        t = (c[0] - a[0]) * ux + (c[1] - a[1]) * uy
        d = -no_inicio if t < comp / 2 else no_fim
        saida.append((c[0] + ux * d, c[1] + uy * d))
    return tuple(saida)


def _alcance(faixa: Sequence[Ponto], p: Ponto, u: Ponto, direcao: Ponto) -> float:
    """Até onde, a partir de p e na direção u, vai a faixa do trecho que chega (a face de fora dele). Trecho quase
    paralelo (continuação em linha reta, menos de ~6°): nada a esticar."""
    if abs(u[0] * direcao[1] - u[1] * direcao[0]) < 0.1:
        return 0.0
    return max(0.0, max((c[0] - p[0]) * u[0] + (c[1] - p[1]) * u[1] for c in faixa))


def _alcance_faces(faixa: Sequence[Ponto], a2: Ponto, b2: Ponto, p: Ponto, u: Ponto, direcao: Ponto) -> float:
    """Até onde, a partir de p e na direção u, vai a face de fora do trecho a2→b2 da outra viga: a interseção do raio
    com as retas das faces longas da faixa dele (as paralelas ao trecho). EST-ENC-CANTOS (TQS V26, 29/11/2026): com a
    outra viga fora de esquadro (2,7 cm em 6,70 m), a ponta para na face dela no encontro; pelos cantos da faixa inteira
    (`_alcance`) a ponta ia até o canto do outro extremo da outra viga (2,7 cm além). Trecho quase paralelo: nada."""
    if abs(u[0] * direcao[1] - u[1] * direcao[0]) < 0.1:
        return 0.0
    d = _unitario(a2, b2)
    melhor = None
    n = len(faixa)
    for k in range(n):
        c, e = faixa[k], faixa[(k + 1) % n]
        comp = math.dist(c, e)
        if comp <= pg.TOL or abs((e[0] - c[0]) * d[1] - (e[1] - c[1]) * d[0]) / comp > 0.01:
            continue                                     # só as faces longas, paralelas ao trecho
        w = ((e[0] - c[0]) / comp, (e[1] - c[1]) / comp)
        det = u[0] * w[1] - u[1] * w[0]
        if abs(det) < 1e-12:
            continue
        t = ((c[0] - p[0]) * w[1] - (c[1] - p[1]) * w[0]) / det     # p + t·u na reta da face
        melhor = t if melhor is None else max(melhor, t)
    if melhor is None:
        return _alcance(faixa, p, u, direcao)
    return max(0.0, melhor)


ALCANCE_MAXIMO_APOIO = 1.0      # m: J.15e, até onde a ponta se estica para encostar no apoio (pilar ou viga)
DISTANCIA_APOIO_PILAR = 0.05    # m: ponta a até isso da seção do pilar conta como apoiada nele (como as faces)


def _cantos_da_ponta(faixa: Sequence[Ponto], ponta: Ponto, u: Ponto) -> list[Ponto]:
    """Os dois vértices da faixa na ponta (os mais avançados na direção u, para fora)."""
    return sorted(faixa, key=lambda c: -((c[0] - ponta[0]) * u[0] + (c[1] - ponta[1]) * u[1]))[:2]


def _raio_ate_poligono(c: Ponto, u: Ponto, poligono: Sequence[Ponto]) -> float | None:
    """Distância, de c na direção u, até a primeira aresta do polígono; 0 se c já está dentro ou na borda; None se o
    raio não o encontra."""
    if pg.ponto_no_poligono(c, poligono) != pg.FORA:
        return 0.0
    melhor = None
    n = len(poligono)
    for k in range(n):
        a, b = poligono[k], poligono[(k + 1) % n]
        e = (b[0] - a[0], b[1] - a[1])
        det = u[0] * (-e[1]) - u[1] * (-e[0])
        if abs(det) < 1e-12:
            continue
        w = (a[0] - c[0], a[1] - c[1])
        t = (w[0] * (-e[1]) - w[1] * (-e[0])) / det          # c + t·u = a + s·e
        s = (u[0] * w[1] - u[1] * w[0]) / det
        if t >= -1e-9 and -1e-9 <= s <= 1 + 1e-9:
            melhor = t if melhor is None else min(melhor, t)
    return melhor


def encostar_no_apoio(faixa: Sequence[Ponto], ponta: Ponto, u: Ponto, apoio: Sequence[Ponto]) -> tuple[Ponto, ...]:
    """J.15e (pedido de 11/11/2026 01h47): os cantos da ponta da viga avançam, cada um na direção u, até encostar no
    apoio (seção do pilar ou faixa da viga que recebe), sem o vazio triangular da viga inclinada ou excêntrica. Cada
    canto anda o seu tanto (a ponta passa a seguir a face do apoio, sem atravessá-lo); canto já dentro fica; canto
    cujo raio não encontra o apoio ou que andaria mais que ALCANCE_MAXIMO_APOIO fica.
    Viga mais larga que o apoio (algum canto da ponta passa ao lado dele): a face da ponta fica inteira no ponto que o
    usuário definiu, sem avançar canto nenhum (Eng. Rodrigo, 11/11/2026 19h00)."""
    cantos = _cantos_da_ponta(faixa, ponta, u)
    raios = {c: _raio_ate_poligono(c, u, apoio) for c in cantos}
    ao_lado = [c for c, r in raios.items() if r is None and _raio_ate_poligono(c, (-u[0], -u[1]), apoio) is None]
    if ao_lado:                                         # nem para a frente nem para trás encontra o apoio
        return tuple(faixa)
    saida = []
    for c in faixa:
        r = raios.get(c)
        if r is not None and 0.0 < r <= ALCANCE_MAXIMO_APOIO:
            c = (c[0] + u[0] * r, c[1] + u[1] * r)
        saida.append(c)
    return tuple(saida)


def _faixa_de_altura(alt, trechos=None) -> tuple[float, float]:
    """(fundo, topo) da viga, ou só dos `trechos` (índices) quando `alt` traz a faixa de cada trecho (T.10f)."""
    if not alt or not isinstance(alt[0], (tuple, list)):
        return alt
    escolhidos = [alt[k] for k in (range(len(alt)) if trechos is None else trechos) if 0 <= k < len(alt)] or list(alt)
    return min(f for f, _t in escolhidos), max(t for _f, t in escolhidos)


def _mais_alta(alt_x, alt_y) -> bool:
    """A faixa de altura (fundo, topo) de x contém a de y e é maior: x é a viga mais alta do encontro."""
    (fx, tx), (fy, ty) = alt_x, alt_y
    x_contem = fx <= fy + 1e-6 and tx >= ty - 1e-6
    y_contem = fy <= fx + 1e-6 and ty >= tx - 1e-6
    return x_contem and not y_contem


def acabamento_dos_encontros(vigas, pilares: Sequence[Sequence[Ponto]] = (),
                             apoios: dict[str, set[str]] | None = None) -> dict[str, tuple[tuple[Ponto, ...], ...]]:
    """Acabamento dos encontros de vigas sem pilar em planta (pedido do Eng. Rodrigo de 09/11/2026, com o recorte
    do 3D do J.1n). `vigas` = [(id, eixo, faixas por trecho, (fundo, topo))]. Devolve id → contornos desenhados:

    - canto em L (ponta com ponta) e vértice da própria polilinha: cada trecho se estica até a face de fora do outro,
      e o canto de fora fica fechado (sem o dente de b/2 × b/2);
    - os trechos da mesma viga viram um contorno só (sem linha interna nos vértices);
    - a viga de prioridade menor perde a parte coberta pela outra: em qualquer encontro ganha a que contém a outra em
      altura (a mais alta), como a fôrma do TQS (29/11/2026); com a mesma altura, em T a que chega para na face da
      que segue, no L e no X ganha a viga de apoio do J.2c e, sem escolha, a primeira na ordem dos IDs (como no 3D,
      `geometria.encontros`). Faixas de altura que não se contêm (viga invertida) seguem a mesma regra da altura igual;
    - a seção dos `pilares` (contornos em planta; a planta passa só os que passam ou morrem no nível) corta as
      vigas: pilar > viga, como no 3D. Viga toda coberta fica com o desenho de antes (o recorte vazio não apaga).

    Só desenho: os sólidos e o modelo analítico não mudam (ADR-0006). Diferença e união pelo Clipper (pyclipper,
    MIT), em micrômetros (`_recorte_da_viga`)."""
    pontas = {}                      # id → [(ponto, direção para fora)]
    for ident, eixo, _faixas, _alt in vigas:
        if len(eixo) >= 2:
            pontas[ident] = [(eixo[0], _unitario(eixo[0], eixo[1])), (eixo[-1], _unitario(eixo[-1], eixo[-2]))]
    esticadas: dict[str, list[tuple[Ponto, ...]]] = {}
    recebe: dict[str, set[str]] = {}            # id → vigas que chegam nela em T (ela ganha)
    for ident, ids in (apoios or {}).items():   # J.2c: a viga escolhida como apoio recebe (ganha) no L e no X (no T, a que segue)
        for outro in ids:
            recebe.setdefault(outro, set()).add(ident)
    originais = {ident: _caixa_de(faixas) for ident, _e, faixas, _alt in vigas}   # pré-filtro (desempenho)
    dp = DISTANCIA_APOIO_PILAR     # J.15e: caixas dos pilares, ampliadas, para descartar os longes antes da conta
    caixas_pilares = [(pil, (min(x for x, _ in pil) - dp, min(y for _, y in pil) - dp,
                             max(x for x, _ in pil) + dp, max(y for _, y in pil) + dp))
                      for pil in pilares if len(pil) >= 3]
    for ident, eixo, faixas, _alt in vigas:
        trechos = [(a, b) for a, b in zip(eixo, eixo[1:]) if math.hypot(b[0] - a[0], b[1] - a[1]) > pg.TOL]
        if len(trechos) != len(faixas):
            esticadas[ident] = list(faixas)
            continue
        novas = []
        encostar: dict[tuple[int, bool], list] = {}     # J.15e: (trecho, é o início) → faixas das vigas que recebem
        # IU.F125 (16/12/2026, mover viga): as outras que tocam esta e os pilares que pegam uma das pontas, filtrados
        # uma vez por viga (na mesma ordem) e não a cada trecho; o trecho do meio não olha as outras nem os pilares
        cx_viga = originais[ident]
        vizinhas = [w for w in vigas if w[0] != ident and _tocam(originais[w[0]], cx_viga)]
        if trechos:
            (x0, y0), (x1, y1) = trechos[0][0], trechos[-1][1]
            pilares_viga = [(pil, c) for pil, c in caixas_pilares if (c[0] <= x0 <= c[2] and c[1] <= y0 <= c[3])
                            or (c[0] <= x1 <= c[2] and c[1] <= y1 <= c[3])]
        else:
            pilares_viga = []
        for k, ((a, b), faixa) in enumerate(zip(trechos, faixas)):
            u_ini, u_fim = _unitario(b, a), _unitario(a, b)        # para fora, no início e no fim do trecho
            # vértice da própria polilinha: em esquadria (10/11/2026; lado comum com o vizinho) não estica;
            # faixas retangulares (sem esquadria) esticam até a face de fora do vizinho, como antes
            ini = (_alcance(faixas[k - 1], a, u_ini, _unitario(*trechos[k - 1]))
                   if k > 0 and not _lado_comum(faixas[k - 1], faixa) else 0.0)
            fim = (_alcance(faixas[k + 1], b, u_fim, _unitario(*trechos[k + 1]))
                   if k + 1 < len(faixas) and not _lado_comum(faixa, faixas[k + 1]) else 0.0)
            for outro, eixo2, faixas2, _a2 in (vizinhas if k == 0 or k + 1 == len(faixas) else ()):
                for ponta, u, primeiro in ((a, u_ini, True), (b, u_fim, False)):
                    if (primeiro and k > 0) or (not primeiro and k + 1 < len(faixas)):
                        continue
                    toca = [j for j, (q, _u) in enumerate(pontas.get(outro, ())) if math.dist(ponta, q) <= TOL_NO]
                    if toca:                                      # L: até a face de fora do trecho que chega
                        j = 0 if toca[0] == 0 else len(faixas2) - 1
                        trechos2 = [(c, d) for c, d in zip(eixo2, eixo2[1:]) if math.dist(c, d) > pg.TOL]
                        if len(trechos2) == len(faixas2):
                            alc = _alcance_faces(faixas2[j], *trechos2[j], ponta, u, pontas[outro][toca[0]][1])
                        else:
                            alc = _alcance(faixas2[j], ponta, u, pontas[outro][toca[0]][1])
                        if primeiro:
                            ini = max(ini, alc)
                        else:
                            fim = max(fim, alc)
                    elif _no_eixo(ponta, eixo2, TOL_NO) is not None:
                        # T como a fôrma do TQS (29/11/2026, edifícios de teste EST-ENC-T sem edição): a mais alta fica
                        # inteira. A que chega mais alta vai até a face de fora da que segue e a corta; senão, a que
                        # segue recebe e a que chega para na face dela, sem depender de quem apoia em quem (J.2c). O
                        # apoio escolhido continua valendo no cálculo (`apoios_da_viga`); só o desenho muda
                        trechos2 = list(zip(eixo2, eixo2[1:]))
                        js = [t for t, (c, d) in enumerate(trechos2)
                              if pg.distancia_ponto_segmento(ponta, c, d) <= TOL_NO]
                        j = js[0] if js else None
                        if _mais_alta(_faixa_de_altura(_alt, [k]), _faixa_de_altura(_a2, js)):
                            recebe.setdefault(ident, set()).add(outro)
                            recebe.get(outro, set()).discard(ident)
                            if j is not None and j < len(faixas2):
                                alc = _alcance_faces(faixas2[j], *trechos2[j], ponta, u, _unitario(*trechos2[j]))
                                if primeiro:
                                    ini = max(ini, alc)
                                else:
                                    fim = max(fim, alc)
                            continue
                        recebe.setdefault(outro, set()).add(ident)
                        recebe.get(ident, set()).discard(outro)
                        # J.15e: viga inclinada chegando em T: os cantos encostam na viga que recebe
                        if j is not None and j < len(faixas2):
                            encostar.setdefault((k, primeiro), []).append(faixas2[j])
            nova = _prolongar(faixa, a, b, max(ini, 0.0), max(fim, 0.0))
            # J.15e: ponta apoiada em pilar (dentro dele ou a até DISTANCIA_APOIO_PILAR da seção) ou chegando em T
            # numa viga: cada canto da ponta encosta no apoio
            for ponta, u, primeiro in ((a, u_ini, True), (b, u_fim, False)):
                if (primeiro and k > 0) or (not primeiro and k + 1 < len(faixas)):
                    continue
                for pil, (x0, y0, x1, y1) in pilares_viga:
                    if not (x0 <= ponta[0] <= x1 and y0 <= ponta[1] <= y1):
                        continue
                    if (pg.ponto_no_poligono(ponta, pil) != pg.FORA or min(
                            pg.distancia_ponto_segmento(ponta, pil[j], pil[(j + 1) % len(pil)])
                            for j in range(len(pil))) <= DISTANCIA_APOIO_PILAR):
                        nova = encostar_no_apoio(nova, ponta, u, pil)
                for apoio in encostar.get((k, primeiro), ()):
                    nova = encostar_no_apoio(nova, ponta, u, apoio)
            novas.append(nova)
        esticadas[ident] = novas
    alturas = {ident: alt for ident, _e, _f, alt in vigas}
    ordem = [ident for ident, *_ in vigas]
    posicao = {ident: k for k, ident in enumerate(ordem)}
    caixas = {ident: _caixa_de(cs) for ident, cs in esticadas.items()}

    caixas_trechos = {ident: [_caixa_de([c]) for c in cs] for ident, cs in esticadas.items()}

    def _alturas_no_encontro(x: str, y: str) -> tuple[float, float]:
        """A faixa de altura de x nos trechos dele que tocam y (T.10f: a seção própria do trecho)."""
        alt = alturas[x]
        if not alt or not isinstance(alt[0], (tuple, list)):
            return alt
        perto = [k for k, cx in enumerate(caixas_trechos.get(x, ())) if any(_tocam(cx, cy)
                                                                           for cy in caixas_trechos.get(y, ()))]
        return _faixa_de_altura(alt, perto)

    def ganha(x: str, y: str) -> bool:
        """x corta y no desenho. A viga que contém a outra em altura (a mais alta) fica inteira em qualquer encontro,
        T, L ou X, como a fôrma do TQS (edifícios de teste EST-ENC-T e EST-ENC-CANTOS processados no TQS V26 sem
        edição, 29/11/2026: no T em que a que chega é mais alta, o TQS a desenha inteira e corta a que segue; no L,
        o canto fica com a mais alta, sem depender de quem apoia em quem). Com a mesma altura (ou faixas que não se
        contêm), vale a regra de antes: no T a que segue, no L e no X o apoio do J.2c, depois a ordem dos IDs."""
        (fx, tx), (fy, ty) = _alturas_no_encontro(x, y), _alturas_no_encontro(y, x)
        x_contem = fx <= fy + 1e-6 and tx >= ty - 1e-6
        y_contem = fy <= fx + 1e-6 and ty >= tx - 1e-6
        if x_contem != y_contem:
            return x_contem
        if y in recebe.get(x, set()):
            return True
        if x in recebe.get(y, set()):
            return False
        if x_contem and y_contem:
            return posicao[x] < posicao[y]
        return False

    caixas_dos_pilares = [(c, _caixa_de([c])) for c in pilares if len(c) >= 3]   # MS.5c: uma vez, não por viga
    saida = {}
    for ident in ordem:
        cortes = [c for outro in ordem if outro != ident and _tocam(caixas[outro], caixas[ident])
                  and ganha(outro, ident) for c in esticadas[outro]]
        dos_pilares = [c for c, cx in caixas_dos_pilares if _tocam(cx, caixas[ident])]
        aneis = _recorte_da_viga(esticadas[ident], cortes + dos_pilares, bool(dos_pilares))
        if aneis:
            saida[ident] = aneis
    return saida


_MEMO_RECORTES: dict = {}     # MS.5c: (faixas, cortes, corta pilar) → anéis; só depende desses valores


def _recorte_da_viga(faixas, cortes, corta_pilar: bool):
    """O contorno desenhado de uma viga (`acabamento_dos_encontros`): as `faixas` esticadas menos os `cortes` (vigas que
    ganham e pilares), sem lascas, fendas e espinhos; None se o Clipper recusa ou não sobra nada. Guardado pelo valor
    (MS.5c, 12/12/2026: o comando refazia o recorte de todas as vigas da planta; só muda o das vigas perto dele)."""
    chave = (tuple(tuple(map(tuple, c)) for c in faixas), tuple(tuple(map(tuple, c)) for c in cortes), corta_pilar)
    if chave in _MEMO_RECORTES:
        return _MEMO_RECORTES[chave]
    import pyclipper
    from estructo.geometria.encontros import ESCALA

    def inteiro(c):
        return [(round(x * ESCALA), round(y * ESCALA)) for x, y in c]
    pc = pyclipper.Pyclipper()
    for c in faixas:
        pc.AddPath(inteiro(c), pyclipper.PT_SUBJECT, True)
    for c in cortes:
        pc.AddPath(inteiro(c), pyclipper.PT_CLIP, True)
    aneis = None
    try:
        tipo = pyclipper.CT_DIFFERENCE if cortes else pyclipper.CT_UNION
        resultado = pc.Execute(tipo, pyclipper.PFT_NONZERO, pyclipper.PFT_NONZERO)
    except pyclipper.ClipperException:
        resultado = None
    if resultado is not None:
        if cortes:
            # D-1210: com pilar no recorte, some a faixa de até LASCA_PILAR que sobra entre a viga e a face do pilar
            resultado = _sem_lascas(resultado, LASCA_PILAR if corta_pilar else LASCA_MAXIMA)
        lista = [tuple((x / ESCALA, y / ESCALA) for x, y in r) for f in resultado
                 for r in _sem_fendas(f) for r in (_sem_espinhos(r),)]
        lista = [r for r in lista if len(r) >= 3 and abs(pg.area_assinada(r)) > 1e-8]
        aneis = tuple(lista) or None
    if len(_MEMO_RECORTES) >= 20000:
        _MEMO_RECORTES.pop(next(iter(_MEMO_RECORTES)))
    _MEMO_RECORTES[chave] = aneis
    return aneis


LASCA_MAXIMA = 1e-3   # m: tira do recorte mais fina que isto (a tolerância de desenho do TQS, D-798) é descartada
# D-1210 (T.10f, hipótese até o ok do Eng. Rodrigo): no recorte pelo pilar, a faixa da viga encostada na face do pilar
# mais fina que isto some. Fôrmas do TQS das obras do aceite: a face da viga 1 a 3 mm fora da face do pilar (OBRA-2
# V31/V131 2,5 mm e VPROT102 3 mm; OBRA-3 V15/V113 1 e 2 mm) não aparece, o pilar corta a viga na largura toda; a
# menor ponta real vista ao lado de um pilar tem 7 mm (OBRA-2 V40), e fica
LASCA_PILAR = 5e-3
ESPINHO_MAXIMO = 5e-4   # m: vértice que volta pela mesma reta (desvio até isto) é um espinho do arredondamento


def _sem_espinhos(anel: Sequence) -> list:
    """T.10f (OBRA-2 V40, trecho 19 → 30 cm com EXC 5,5 no TQS): duas faixas com as bordas na mesma reta se juntam e o
    arredondamento em µm do Clipper deixa um vértice falso que vai e volta pela mesma reta (6,6 cm de linha que o TQS
    não desenha). Tira o vértice cujas arestas de chegada e de saída são opostas e quase colineares (o vértice a até
    ESPINHO_MAXIMO da reta dos vizinhos e fora do segmento entre eles), até não sobrar nenhum. Coordenadas inteiras."""
    from estructo.geometria.encontros import ESCALA
    tol = ESPINHO_MAXIMO * ESCALA
    r = [tuple(p) for p in anel]
    mudou = True
    while mudou and len(r) > 3:
        mudou = False
        for i in range(len(r)):
            a, v, b = r[i - 1], r[i], r[(i + 1) % len(r)]
            ab = (b[0] - a[0], b[1] - a[1])
            av = (v[0] - a[0], v[1] - a[1])
            vb = (b[0] - v[0], b[1] - v[1])
            if av[0] * vb[0] + av[1] * vb[1] >= 0:
                continue                         # segue em frente ou faz curva: não volta
            base = math.hypot(*ab)
            desvio = abs(ab[0] * av[1] - ab[1] * av[0]) / base if base else math.hypot(*av)
            if desvio <= tol:
                del r[i]
                mudou = True
                break
    return [list(p) for p in r]


def _sem_lascas(caminhos, largura: float = LASCA_MAXIMA):
    """T.4h (EST-ENC-CANTOS, célula A): a face fora de esquadro de uma viga cruza a ponta reta da outra e o recorte
    deixa lascas de décimos de milímetro (o triângulo entre x = −0,0596 e −0,0604 ao longo dos 19 cm da ponta) que viram
    traços que o TQS não desenha. Abertura morfológica (encolhe e cresce de LASCA_MAXIMA/2, cantos em esquadro): some o
    que é mais fino que LASCA_MAXIMA, o resto volta ao contorno de antes. Só quando houve recorte."""
    import pyclipper
    from estructo.geometria.encontros import ESCALA
    d = largura / 2 * ESCALA
    of = pyclipper.PyclipperOffset(miter_limit=50.0)
    of.AddPaths(caminhos, pyclipper.JT_MITER, pyclipper.ET_CLOSEDPOLYGON)
    menor = of.Execute(-d)
    if not menor:
        return []
    of = pyclipper.PyclipperOffset(miter_limit=50.0)
    of.AddPaths(menor, pyclipper.JT_MITER, pyclipper.ET_CLOSEDPOLYGON)
    aberto = of.Execute(d)
    # volta aos vértices de antes: cada vértice da abertura que fica a até 2 unidades de um vértice original vira ele
    originais = [q for c in caminhos for q in c]
    if not originais:
        return aberto

    # raio fixo (o da LASCA_MAXIMA): com a faixa maior do pilar (D-1210), 2·d puxava o vértice novo, já certo na face
    # da viga, para o canto do pilar a 3 mm e entortava a face inteira (OBRA-2 VPROT102, OBRA-3 V15)
    r2 = (LASCA_MAXIMA * ESCALA) ** 2

    exatos = {tuple(q) for q in originais}

    def encaixar(p):
        if tuple(p) in exatos:                    # MT.2i: já é um vértice original; nenhum outro está mais perto
            return p
        q = min(originais, key=lambda o: (o[0] - p[0]) ** 2 + (o[1] - p[1]) ** 2)
        return q if (q[0] - p[0]) ** 2 + (q[1] - p[1]) ** 2 <= r2 else p
    encaixados = [[encaixar(p) for p in c] for c in aberto]
    if {tuple(p) for c in encaixados for p in c} == {tuple(q) for q in originais}:
        return caminhos          # nada a tirar: mantém os anéis e a ordem do Clipper
    return encaixados


def _sem_fendas(anel: Sequence) -> list[list]:
    """Separa a fenda que o Clipper deixa quando o pilar fica dentro da viga, num vértice da polilinha (a ida e a volta
    pela mesma aresta, A→B … B→A, levando ao furo do pilar): o anel de fora sem a fenda e o furo à parte.
    EST-ENC-CIRCULAR (TQS V26, 29/11/2026): viga 45/30 sobre pilar 19 × 30 e circular Ø30; o TQS desenha a viga
    contínua, e a fenda aparecia como um traço atravessado na viga, do pilar até a face. Coordenadas inteiras do
    Clipper: a comparação é exata."""
    pilha, saida = [list(anel)], []
    while pilha:
        r = pilha.pop()
        n = len(r)
        achou = None
        arestas = {(tuple(r[i]), tuple(r[(i + 1) % n])): i for i in range(n)}
        for i in range(n):
            j = arestas.get((tuple(r[(i + 1) % n]), tuple(r[i])))
            if j is not None and j != i:
                achou = (min(i, j), max(i, j))
                break
        if achou is None:
            saida.append(r)
            continue
        i, j = achou                      # r[i]→r[i+1] e r[j]→r[j+1] = r[i+1]→r[i]
        r = r[i:] + r[:i]                 # a fenda começa no índice 0: r[0]=A, r[1]=B, r[j]=B, r[j+1]=A
        j -= i
        pilha.append([r[0]] + r[j + 2:])  # o anel de fora, sem A→B…B→A
        pilha.append(r[1:j])              # o furo, de B até antes de voltar a B
    return [r for r in saida if len(r) >= 3]


def _lado_comum(f1, f2) -> bool:
    """Duas faixas com dois vértices em comum (vértice da polilinha em esquadria)."""
    try:
        return _lado_comum_guardado(f1, f2)
    except TypeError:               # faixa em lista (sem hash): a conta direta
        return _lado_comum_conta(f1, f2)


def _lado_comum_conta(f1, f2) -> bool:
    return len({(round(x, 9), round(y, 9)) for x, y in f1} & {(round(x, 9), round(y, 9)) for x, y in f2}) >= 2


_lado_comum_guardado = functools.lru_cache(maxsize=8192)(_lado_comum_conta)   # IU.F125: só depende das faixas


def _caixa_de(contornos) -> tuple[float, float, float, float]:
    xs = [p[0] for c in contornos for p in c]
    ys = [p[1] for c in contornos for p in c]
    return (min(xs), min(ys), max(xs), max(ys)) if xs else (0.0, 0.0, 0.0, 0.0)


def _tocam(a, b, folga: float = 1e-3) -> bool:
    return a[0] - folga < b[2] and b[0] - folga < a[2] and a[1] - folga < b[3] and b[1] - folga < a[3]


def _unitario(de: Ponto, para: Ponto) -> Ponto:
    dx, dy = para[0] - de[0], para[1] - de[1]
    n = math.hypot(dx, dy) or 1.0
    return (dx / n, dy / n)


DISTANCIA_CHAMADA_MM = 5.0   # mm de papel: título movido mais longe que isso do elemento ganha linha de chamada
SETA_CHAMADA_MM = 1.5        # mm de papel: comprimento da seta na ponta do elemento


def canto_no_ponto(f: Figura, ponto: Ponto, raio: float) -> str:
    """Canto do pilar ("Canto 1" a "Canto 4", na ordem anti-horária de `retangulo_pilar`) a até `raio` do ponto;
    "" se nenhum. Serve ao Ponto fixo do menu do botão direito (PLA-42)."""
    if f.tipo != "Pilar" or not f.contornos:
        return ""
    cantos = f.contornos[0]
    k, d = min(((k, math.dist(c, ponto)) for k, c in enumerate(cantos)), key=lambda kd: kd[1])
    return f"Canto {k + 1}" if d <= raio and len(cantos) == 4 else ""


CAPTURAS_NO_PILAR = ("Vértice", "Meio da face", "Desligada")


def captura_no_pilar(figuras: Iterable[Figura], cursor: Ponto, raio: float, criterio: str = "Vértice"):
    """Captura magnética da viga no pilar (PLA-46, pedido de 09/11/2026): o ponto mais perto do cursor, a até
    `raio`, entre os vértices ("Vértice") ou os pontos médios das faces ("Meio da face") dos pilares do pavimento
    ativo. Devolve `snaps.Snap` com o tipo "Vértice do pilar" ou "Meio da face", ou None."""
    if criterio not in CAPTURAS_NO_PILAR[:2]:
        return None
    melhor, dmin = None, raio
    for f in figuras:
        if f.tipo != "Pilar" or f.camada != "ativo" or not f.contornos:
            continue
        c = f.contornos[0]
        pontos = c if criterio == "Vértice" else [((a[0] + b[0]) / 2, (a[1] + b[1]) / 2)
                                                   for a, b in zip(c, list(c[1:]) + [c[0]])]
        for q in pontos:
            d = math.dist(q, cursor)
            if d <= dmin:
                melhor, dmin = q, d
    if melhor is None:
        return None
    return snaps.Snap("Vértice do pilar" if criterio == "Vértice" else "Meio da face", (melhor[0], melhor[1]))


def linha_de_chamada(f: Figura, limite: float) -> tuple[Ponto, Ponto] | None:
    """Linha de chamada do título movido (PLA-37, pedido de 09/11/2026): do ponto do título até o ponto mais perto
    do contorno do elemento, onde fica a seta; só quando o título foi movido pelo grip, está fora do elemento e a
    distância passa de `limite` (m no modelo: DISTANCIA_CHAMADA_MM na escala da vista)."""
    if not f.titulo_movido or not f.contornos:
        return None
    p = f.posicao_rotulo
    if any(pg.ponto_no_poligono(p, c) != pg.FORA for c in f.contornos):
        return None
    alvo = ponto_mais_perto_do_contorno(f, p)
    return (p, alvo) if math.hypot(p[0] - alvo[0], p[1] - alvo[1]) > limite else None


def ponto_mais_perto_do_contorno(f: Figura, p: Ponto) -> Ponto:
    melhor, alvo = math.inf, p
    for c in f.contornos:
        for a, b in zip(c, c[1:] + c[:1]):
            dx, dy = b[0] - a[0], b[1] - a[1]
            comp2 = dx * dx + dy * dy
            t = 0.0 if comp2 == 0.0 else max(0.0, min(1.0, ((p[0] - a[0]) * dx + (p[1] - a[1]) * dy) / comp2))
            q = (a[0] + t * dx, a[1] + t * dy)
            d = math.hypot(p[0] - q[0], p[1] - q[1])
            if d < melhor:
                melhor, alvo = d, q
    return alvo


FOLGA_ROTULO_VIGA = 0.15     # m: o título começa um pouco depois do início do eixo (fora do apoio)


def inicio_da_viga(pontos: Sequence[Ponto]) -> int:
    """Índice da ponta onde a viga começa, pela convenção de lançamento do TQS (Eng. Rodrigo, 09/11/2026): da
    esquerda para a direita e de cima para baixo. Vale a direção geral, da primeira à última ponta."""
    p0, pn = pontos[0], pontos[-1]
    dx, dy = pn[0] - p0[0], pn[1] - p0[1]
    if abs(dx) >= abs(dy):
        return 0 if p0[0] <= pn[0] else len(pontos) - 1
    return 0 if p0[1] >= pn[1] else len(pontos) - 1


# OBRA-3 R02 folha 023 (Eng. Rodrigo, 10/12/2026: «a V320 está invertida em relação ao projeto original»): a última
# ponta da V320 importada sai 0,6 mm à esquerda das outras (2,05267 × 2,05328); a direção geral dava 90,005° e o título
# ia para a ponta de cima, lido de cima para baixo. Até 0,5° da vertical a viga é vertical (lida de baixo para cima).
TOLERANCIA_VERTICAL_GRAUS = 0.5
TRECHO_MINIMO_ROTULO = 0.05   # m: trecho da ponta mais curto que isso não dá o ângulo do título (usa o seguinte)


def ponta_do_titulo(pontos: Sequence[Ponto], invertido: bool = False) -> int:
    """Índice da ponta onde fica o título: o início no sentido de leitura (Eng. Rodrigo, 09/11/2026: "extremidade
    esquerda, do ponto de vista do observador"): na horizontal a da esquerda; na vertical, com o texto lido de baixo
    para cima, a de baixo. Vale a direção geral, da primeira à última ponta."""
    p0, pn = pontos[0], pontos[-1]
    geral = math.degrees(math.atan2(pn[1] - p0[1], pn[0] - p0[0]))
    if geral > 90.0 + TOLERANCIA_VERTICAL_GRAUS:
        geral -= 180.0
    elif geral <= -90.0 + TOLERANCIA_VERTICAL_GRAUS:
        geral += 180.0
    if invertido:                          # J.15h: lido do outro lado, o início de leitura é a outra ponta
        geral += 180.0
    leitura = (math.cos(math.radians(geral)), math.sin(math.radians(geral)))
    return 0 if (pn[0] - p0[0]) * leitura[0] + (pn[1] - p0[1]) * leitura[1] >= 0 else len(pontos) - 1


def recuo_ate_a_face(s: Ponto, w: Ponto, apoios: Sequence[Sequence[Ponto]]) -> float:
    """Distância (m) ao longo de `w` (unitário) do ponto `s` até a face por onde o eixo sai do apoio que contém `s`
    (pilar ou viga em que a viga se apoia); 0 se `s` não está dentro de nenhum. Interseção raio × segmento
    (Goldman, Graphics Gems, 1990, p. 304); a saída é o maior cruzamento do apoio que contém `s`."""
    melhor = 0.0
    for c in apoios:
        if len(c) < 3 or pg.ponto_no_poligono(s, c) == pg.FORA:
            continue
        saida = 0.0
        for a, b in zip(c, list(c[1:]) + [c[0]]):
            e = (b[0] - a[0], b[1] - a[1])
            den = w[0] * e[1] - w[1] * e[0]
            if abs(den) < 1e-12:
                continue
            d = (a[0] - s[0], a[1] - s[1])
            t = (d[0] * e[1] - d[1] * e[0]) / den
            u = (d[0] * w[1] - d[1] * w[0]) / den
            if t > 1e-9 and -1e-9 <= u <= 1.0 + 1e-9:       # de dentro, o 1º cruzamento é a saída
                saida = t if saida == 0.0 else min(saida, t)
        melhor = max(melhor, saida)
    return melhor


def rotulo_da_viga(pontos: Sequence[Ponto], faixa: Sequence[Ponto] | None = None,
                   invertido: bool = False, apoios: Sequence[Sequence[Ponto]] = ()) -> tuple[Ponto, float, str]:
    """Posição, ângulo (graus, de −90 a 90) e âncora do título da viga: no início de leitura, paralelo ao trecho.
    A âncora diz se o texto começa no ponto ("inicio") ou termina nele ("fim"), conforme o sentido de leitura. Com a
    `faixa` do primeiro trecho, o ponto vai para a face de cima no sentido de leitura (Eng. Rodrigo, 09/11/2026: o
    título fica sempre acima da face superior, em qualquer escala; a vista põe o texto acima desse ponto). J.15h:
    `invertido` gira o título 180° (ângulo de −180 a 180): começa na outra ponta e fica do lado da outra face."""
    k = ponta_do_titulo(pontos, invertido)          # a mesma ponta da faixa que `_figuras_vigas` passa (revisor M1)
    seq = list(pontos) if k == 0 else list(reversed(pontos))
    s = seq[0]
    q = next((p for p in seq[1:] if math.dist(p, s) >= TRECHO_MINIMO_ROTULO), seq[1])
    w = (q[0] - s[0], q[1] - s[1])
    n = math.hypot(*w)
    w = (w[0] / n, w[1] / n)
    angulo = math.degrees(math.atan2(w[1], w[0]))
    if angulo > 90.0 + 1e-9:
        angulo -= 180.0
    elif angulo <= -90.0 + 1e-9:
        angulo += 180.0
    if invertido:
        angulo = angulo - 180.0 if angulo > 0.0 else angulo + 180.0
    u = (math.cos(math.radians(angulo)), math.sin(math.radians(angulo)))
    # 05/12/2026 (Eng. Rodrigo): título e dimensão a partir da FACE do apoio, como se a viga começasse nela, e não
    # da ponta do eixo dentro do pilar
    recuo = min(recuo_ate_a_face(s, w, apoios), 0.75 * n) if apoios else 0.0
    folga = min(FOLGA_ROTULO_VIGA, (n - recuo) / 4)
    posicao = (s[0] + w[0] * (recuo + folga), s[1] + w[1] * (recuo + folga))
    if faixa:                                        # até a face do lado de cima do texto (normal à esquerda de u)
        normal = (-u[1], u[0])
        d = max(0.0, max((p[0] - posicao[0]) * normal[0] + (p[1] - posicao[1]) * normal[1] for p in faixa))
        posicao = (posicao[0] + normal[0] * d, posicao[1] + normal[1] * d)
    return posicao, angulo, "inicio" if u[0] * w[0] + u[1] * w[1] > 0 else "fim"


# Símbolo da direção das vigotas = o bloco _LAJPRE da fôrma do TQS (pedido do Eng. Rodrigo, 09/12/2026, folha 012 da
# OBRA-3 R02: «deixe o símbolo idêntico» ao da entrega): linha de comprimento L com meia seta em cada ponta, de lados
# opostos ((0,0)-(1,0), (0,0)-(0,3; −0,1), (1,0)-(0,7; 0,1), em L), inserido com L = 75 cm acima do título
DIRECAO_VIGOTAS_L = 0.75                                    # m (escala 75 do _LAJPRE na 012 da entrega, em cm)
DIRECAO_VIGOTAS_ACIMA = 0.32                                # m: da linha de base do título até o símbolo (entrega:
                                                            # 52 cm acima do «h=», o título 20 cm acima dele)
DIRECAO_VIGOTAS_MEIO_TITULO = 0.30                          # m: o título começa ~meia largura à esquerda do ponto


FOLGA_VIGA_RAMPA = 0.05          # m: o contorno da laje vai aos eixos; o eixo da viga inclinada encosta nele
DESNIVEL_MINIMO_RAMPA = 0.05     # m: abaixo disto as vigas «inclinadas» não fazem rampa
JUNTO_DA_PONTA = 0.50            # m: a marca de nível até esta distância da ponta da rampa mostra o nível da ponta
ALTURA_MARCA_RAMPA = 0.30        # altura da marca de nível (texto e símbolo) sobre a largura dela
TEXTOS_RAMPA = 1.9               # comprimento do título e do «CD» da rampa sobre a largura da marca de nível
TITULO_RAMPA = 0.19              # do meio da rampa à linha de base do título, sobre a largura dela
TITULO_RAMPA_MINIMO = 0.26       # m: o nome não encosta na seta em 1:50
FOLGA_MARCA_RAMPA = 0.25         # m: da ponta da rampa à marca de nível automática dela
SOBRA_INTERRUPCAO = 0.15         # m: a linha de interrupção passa do contorno de cada lado
ZIGUE_INTERRUPCAO = (0.36, 0.30)  # m: meia largura e altura do zigue-zague (3× a 1ª versão, Rodrigo 13/12)


def _vigas_da_rampa(pol, vigas_inclinadas) -> list:
    """As vigas inclinadas que correm na borda do polígono da laje (metade ou mais delas dentro da faixa de
    `FOLGA_VIGA_RAMPA`), como (LineString, dfs, dfs_fim); vazia se não forem duas ou mais com desnível de
    `DESNIVEL_MINIMO_RAMPA` ou mais (a laje não é rampa)."""
    from shapely.geometry import LineString
    faixa_borda = pol.boundary.buffer(FOLGA_VIGA_RAMPA)
    junto = []
    for pontos, d0, d1 in vigas_inclinadas:
        if len(pontos) < 2 or d1 is None:
            continue
        linha = LineString(pontos)
        if linha.length > pg.TOL and linha.intersection(faixa_borda).length >= 0.5 * linha.length:
            junto.append((linha, float(d0), float(d1)))
    if len(junto) < 2:
        return []
    dmin = min(min(d0, d1) for _l, d0, d1 in junto)
    dmax = max(max(d0, d1) for _l, d0, d1 in junto)
    return junto if dmax - dmin >= DESNIVEL_MINIMO_RAMPA else []


def _duas_vigas_perto(contorno: Sequence[Ponto], vigas_inclinadas) -> bool:
    """IU.F151 (20/12/2026, apagar viga ≤ 50 ms): pelo menos duas vigas inclinadas podem correr na borda da laje? A viga
    de `_vigas_da_rampa` tem parte do eixo na faixa de `FOLGA_VIGA_RAMPA` em volta da borda (o `buffer` do shapely fica
    por dentro da faixa exata), então a caixa do eixo cruza a caixa do contorno alargada pela folga; com menos de duas
    assim, `_vigas_da_rampa` devolve vazio (não é rampa). Só a conta das caixas: a planta refazia o polígono, a faixa da
    borda e as interseções de todas as lajes do pavimento a cada comando (OBRA-7 LAZER: ~14 % do redesenho)."""
    xs = [p[0] for p in contorno]
    ys = [p[1] for p in contorno]
    if not xs:
        return False
    folga = FOLGA_VIGA_RAMPA + 1e-6
    x0, x1, y0, y1 = min(xs) - folga, max(xs) + folga, min(ys) - folga, max(ys) + folga
    achadas = 0
    for pontos, _d0, d1 in vigas_inclinadas:
        if len(pontos) < 2 or d1 is None:
            continue
        vx = [p[0] for p in pontos]
        vy = [p[1] for p in pontos]
        if max(vx) >= x0 and min(vx) <= x1 and max(vy) >= y0 and min(vy) <= y1:
            achadas += 1
            if achadas >= 2:
                return True
    return False


@functools.lru_cache(maxsize=4096)
def _rampa_guardada_conta(contorno: tuple, inclinadas: tuple):
    return rampa_da_laje(contorno, inclinadas)


def _rampa_guardada(contorno, inclinadas):
    """IU.F151: `rampa_da_laje` guardada pelo contorno e pelas vigas inclinadas do pavimento (só depende deles; a
    resposta é de tuplas, não muda). A planta pedia a rampa de todas as lajes do ativo e dos vizinhos a cada comando."""
    try:
        return _rampa_guardada_conta(contorno, inclinadas)
    except TypeError:            # algo que não se guarda (lista no contorno): a conta direta
        return rampa_da_laje(contorno, inclinadas)


def laje_em_rampa(contorno: Sequence[Ponto], vigas_inclinadas) -> bool:
    """A laje é rampa pelo critério de `rampa_da_laje` (duas ou mais vigas inclinadas na borda, com desnível), sem
    depender da geometria da hachura (GR.9: os níveis da laje inclinada no desenho da grelha)."""
    try:
        from shapely.geometry import Polygon
    except ImportError:          # pragma: no cover
        return False
    try:
        pol = Polygon(contorno)
        if not pol.is_valid:
            pol = pol.buffer(0)
        return bool(_vigas_da_rampa(pol, vigas_inclinadas))
    except Exception:            # noqa: BLE001 (geometria que não fecha: não é rampa)
        return False


def rampa_da_laje(contorno: Sequence[Ponto], vigas_inclinadas) -> tuple[tuple[Ponto, ...], tuple[Ponto, ...]] | None:
    """13/12/2026 (Eng. Rodrigo, estilo de plotagem das rampas): a laje cujas bordas seguem pelo menos duas vigas
    inclinadas (`Viga.dfs_fim`, as VR do TQS; o mesmo critério da D-2019 no pórtico) é rampa. Devolve (região hachurada,
    linha de interrupção): a linha corta a laje à meia altura da rampa (onde as vigas passam pela média entre o desnível
    mais alto e o mais baixo) e a região é a metade do lado mais perto do nível da planta (|dfs| menor), a que a planta
    mostra; a outra metade é do pavimento vizinho. O zigue-zague fica sempre no meio da linha e a hachura acompanha o
    traçado da interrupção, zigue-zague incluído (Rodrigo, 13/12/2026 00h01 Cuiabá). `vigas_inclinadas`: (pontos do
    eixo, dfs, dfs_fim) em m. None: não é rampa (ou a geometria não dá a linha)."""
    try:
        from shapely.geometry import LineString, Point, Polygon
        from shapely.ops import split
    except ImportError:          # pragma: no cover
        return None
    if not _duas_vigas_perto(contorno, vigas_inclinadas):     # IU.F151: sem a geometria do shapely
        return None
    try:
        pol = Polygon(contorno)
        if not pol.is_valid:
            pol = pol.buffer(0)
        junto = _vigas_da_rampa(pol, vigas_inclinadas)
        if not junto:
            return None
        dmin = min(min(d0, d1) for _l, d0, d1 in junto)
        dmax = max(max(d0, d1) for _l, d0, d1 in junto)
        meio = (dmin + dmax) / 2.0
        marcas = [linha.interpolate((meio - d0) / (d1 - d0), normalized=True) for linha, d0, d1 in junto
                  if abs(d1 - d0) > pg.TOL and min(d0, d1) - pg.TOL <= meio <= max(d0, d1) + pg.TOL]
        pares = [(p, q) for i, p in enumerate(marcas) for q in marcas[i + 1:]]
        if not pares:
            return None
        a, b = max(pares, key=lambda pq: pq[0].distance(pq[1]))
        dist = a.distance(b)
        if dist < 0.10:
            return None
        ux, uy = (b.x - a.x) / dist, (b.y - a.y) / dist
        x0, y0, x1, y1 = pol.bounds
        grande = 2.0 * (math.hypot(x1 - x0, y1 - y0) + 1.0)
        corte = LineString([(a.x - ux * grande, a.y - uy * grande), (a.x + ux * grande, a.y + uy * grande)])
        dentro = corte.intersection(pol)
        if dentro.is_empty:
            return None
        proj = [(px - a.x) * ux + (py - a.y) * uy for g in getattr(dentro, "geoms", [dentro]) for px, py in g.coords]
        s0, s1 = min(proj) - SOBRA_INTERRUPCAO, max(proj) + SOBRA_INTERRUPCAO
        perto = min([(Point(l.coords[0]), abs(d0)) for l, d0, _d1 in junto]
                    + [(Point(l.coords[-1]), abs(d1)) for l, _d0, d1 in junto], key=lambda t: t[1])[0]
        # linha de interrupção com o zigue-zague no meio (símbolo de ruptura)
        sm = (s0 + s1) / 2.0
        w, h = ZIGUE_INTERRUPCAO
        nx, ny = -uy, ux
        pt_ = lambda s, n=0.0: (a.x + ux * s + nx * n, a.y + uy * s + ny * n)   # noqa: E731
        interrupcao = (pt_(s0), pt_(sm - w), pt_(sm - w / 3.0, h), pt_(sm + w / 3.0, -h), pt_(sm + w), pt_(s1))
        # a hachura contorna a linha de interrupção: a laje é cortada pelo próprio traçado (prolongado até fora dela)
        traco = LineString([pt_(-grande)] + list(interrupcao[1:-1]) + [pt_(grande)])
        pedacos = [g for g in split(pol, traco).geoms if g.area > pg.TOL_AREA]
        if len(pedacos) < 2:
            return None
        lado = min(pedacos, key=lambda g: g.distance(perto))
        regiao = _anti_horario([(float(x), float(y)) for x, y in list(lado.exterior.coords)[:-1]])
        return tuple(regiao), interrupcao
    except Exception:            # noqa: BLE001 (geometria que não fecha: a laje sai sem o estilo de rampa)
        return None


def simbolo_direcao_vigotas(laje, contorno, posicao) -> tuple[tuple[Ponto, Ponto], ...]:
    """P.11a: o símbolo da direção das vigotas (ângulo da fôrma) acima do título, como o _LAJPRE do TQS: na direção
    horizontal, sobre o título; na vertical, a partir do começo do título, subindo. Bidirecional ou sem fôrma: sem
    símbolo."""
    n = getattr(laje, "nervura", None)
    if n is None or n.forma.tipo == "bidirecional":
        return ()
    a = math.radians(n.angulo)
    u = (math.cos(a), math.sin(a))
    if u[1] < -1e-12 or (abs(u[1]) <= 1e-12 and u[0] < 0):   # o mesmo símbolo para θ e θ + 180°
        u = (-u[0], -u[1])
    v = (-u[1], u[0])                                         # a normal à esquerda (o +y do bloco)
    L = DIRECAO_VIGOTAS_L
    if abs(u[0]) >= abs(u[1]):                                # sobre o título, centrado nele
        p0 = (posicao[0] - u[0] * L / 2, posicao[1] + DIRECAO_VIGOTAS_ACIMA - u[1] * L / 2)
    else:                                                     # do começo do título para cima
        p0 = (posicao[0] - DIRECAO_VIGOTAS_MEIO_TITULO, posicao[1] + DIRECAO_VIGOTAS_ACIMA)
    p1 = (p0[0] + u[0] * L, p0[1] + u[1] * L)

    def em(x, y):
        return (p0[0] + (u[0] * x + v[0] * y) * L, p0[1] + (u[1] * x + v[1] * y) * L)
    return ((p0, p1), (p0, em(0.3, -0.1)), (p1, em(0.7, 0.1)))


FOLGA_MINIMA_TITULO_LAJE = 0.15   # m: centróide mais perto da borda que isto conta como fora da laje


_TITULOS_LAJE: dict = {}          # fluidez (11/12/2026): a conta é pura e a planta a repete a cada comando


def ponto_do_titulo_da_laje(contorno, divisoes: int = 24) -> Ponto:
    """O ponto de `_ponto_do_titulo_da_laje`, guardado pelo valor exato do contorno (bits dos floats: −0,0 ≠ 0,0)."""
    try:
        chave = (tuple((float(q[0]).hex(), float(q[1]).hex()) for q in contorno), divisoes)
    except (TypeError, ValueError, IndexError):
        return _ponto_do_titulo_da_laje(contorno, divisoes)
    ponto = _TITULOS_LAJE.get(chave)
    if ponto is None:
        if len(_TITULOS_LAJE) >= 20000:
            _TITULOS_LAJE.clear()
        ponto = _TITULOS_LAJE[chave] = _ponto_do_titulo_da_laje(contorno, divisoes)
    return ponto


def _ponto_do_titulo_da_laje(contorno, divisoes: int = 24) -> Ponto:
    """Onde vai o título da laje (m): o centróide do contorno; se ele cai fora da laje (contorno em «L» ou «U»), o
    ponto da laje mais longe das bordas (polo de inacessibilidade), achado por malha e refinado em volta do melhor.
    OBRA-3 R02 folha 023 (10/12/2026): o centróide da L314 (em «U») caía junto do P18 e o título saía sobre o pilar;
    a entrega 021 escreve o título no vão maior da laje."""
    c = pg.centroide(contorno)
    pts = [tuple(map(float, q)) for q in contorno]
    arestas = list(zip(pts, pts[1:] + pts[:1]))

    def folga(p):
        return min(pg.distancia_ponto_segmento(p, a, b) for a, b in arestas)
    if pg.ponto_no_poligono(c, pts) == pg.DENTRO and folga(c) >= FOLGA_MINIMA_TITULO_LAJE:
        return c
    x0, y0, x1, y1 = _caixa_de((pts,))
    melhor, dist = c, -1.0
    for _ in range(4):                                       # malha cada vez mais fina em volta do melhor
        dx, dy = (x1 - x0) / divisoes, (y1 - y0) / divisoes
        for i in range(divisoes + 1):
            for j in range(divisoes + 1):
                p = (x0 + i * dx, y0 + j * dy)
                if pg.ponto_no_poligono(p, pts) != pg.DENTRO:
                    continue
                d = folga(p)
                if d > dist + 1e-9:
                    melhor, dist = p, d
        x0, x1 = melhor[0] - 2 * dx, melhor[0] + 2 * dx
        y0, y1 = melhor[1] - 2 * dy, melhor[1] + 2 * dy
    return melhor if dist >= 0 else c


def _estacas_do_radier(laje) -> dict:
    """SE.5b: os campos da figura da laje com estacas: o símbolo de cada uma, o mesmo das dos blocos, e o nome ao lado dela."""
    if not laje.estacas:
        return {}
    diametros = tuple(sorted({round(float(e.diametro), 3) for e in laje.estacas}))
    return {"arestas": tuple(s for e in laje.estacas for s in simbolo_da_estaca(e.x, e.y, e.diametro / 2, variante_da_estaca(e.diametro, diametros))),
            "nomes_estacas": tuple((e.nome, (e.x, e.y), e.diametro / 2) for e in laje.estacas)}


def _sentido_de_leitura(ux: float, uy: float) -> tuple[float, float]:
    """O sentido da rampa em que o texto não fica de cabeça para baixo: da esquerda para a direita ou, na rampa em pé na
    planta, de baixo para cima."""
    return (ux, uy) if (uy > 0 if abs(ux) < 0.01 else ux > 0) else (-ux, -uy)


def _da_rampa_de_escada(pavimento, laje, contorno) -> dict:
    """VI.10e4: os campos da figura da laje de rampa: as pontas com o nível, a seta no meio da largura, de borda a borda e
    no sentido da descida (Eng. Rodrigo, 24/12/2026), com as pernas da seta do lance de escada (`escadas.linhas_da_planta`),
    e o título embaixo dela, no sentido da rampa."""
    from estructo.analitico import rampas
    extremos = rampas.extremos_no_desenho(pavimento, laje)
    if not extremos:
        return {}
    cota = pavimento.cota - _rebaixo_total(pavimento, laje)
    (p, dp), (q, dq) = extremos
    comp = math.dist(p, q)
    ux, uy = (p[0] - q[0]) / comp, (p[1] - q[1]) / comp          # do topo para o pé
    lados = [(x - q[0]) * -uy + (y - q[1]) * ux for x, y in contorno]
    largura, t = max(lados) - min(lados), (max(lados) + min(lados)) / 2
    a, b = ((q[0] - uy * t + ux * s, q[1] + ux * t + uy * s) for s in (0.0, comp))
    perna, c, s = min(largura, comp) / 6, math.cos(math.radians(30)), math.sin(math.radians(30))
    pernas = tuple((b, (b[0] - (ux * c - uy * k) * perna, b[1] - (uy * c + ux * k) * perna)) for k in (s, -s))
    rx, ry = _sentido_de_leitura(ux, uy)
    d = max(TITULO_RAMPA * largura, min(TITULO_RAMPA_MINIMO, 0.3 * largura))
    return {"pontas_rampa": ((p, cota - dp), (q, cota - dq)), "descida": ((a, b), *pernas),
            "angulo_rotulo": math.degrees(math.atan2(ry, rx)),
            "posicao_rotulo": ((a[0] + b[0]) / 2 + ry * d, (a[1] + b[1]) / 2 - rx * d)}


def _figuras_lajes(pavimento, camada: str) -> list[Figura]:
    from estructo.modelo import pavimento_tipo as pt
    from estructo.modelo.consistencia_planta import titulos_sobre_vazio
    saida = []
    try:
        sobre_vazio = {i for i, _p in titulos_sobre_vazio(pavimento)}
    except (TypeError, ValueError, ZeroDivisionError):
        sobre_vazio = set()
    inclinadas = None
    for laje in pavimento.lajes:
        lj = pt.ler(laje, pavimento.id, 1)
        if lj.sem_contorno:                         # J.3c: só o título, sem geometria (some do desenho e do 3D)
            saida.append(Figura(laje.id, "Laje", laje.nome, (), camada=camada, titulo=laje.nome,
                                dimensao=dimensao_da_laje(lj), nivel=pavimento.cota - _rebaixo_total(pavimento, lj),
                                desnivel=-_rebaixo_total(pavimento, lj) if abs(_rebaixo_total(pavimento, lj)) > pg.TOL
                                else None,
                                posicao_rotulo=tuple(lj.ponto_titulo), sem_contorno=True,
                                titulo_sobre_vazio=laje.id in sobre_vazio))
            continue
        if len(lj.contorno) < 3 or pg.area(lj.contorno) <= pg.TOL_AREA:
            continue
        contorno = _anti_horario(lj.contorno)
        furos = tuple(_anti_horario(f) for f in lj.furos if len(f) >= 3)
        da_rampa = _da_rampa_de_escada(pavimento, lj, contorno)
        ao_lado = da_rampa.pop("posicao_rotulo", None)
        desl = laje.deslocamento_titulo
        posicao = ponto_do_titulo_da_laje(contorno)
        if ao_lado and desl is None:               # o deslocamento gravado conta do ponto de sempre
            da_rampa["titulo_automatico"] = (ao_lado[0] - posicao[0], ao_lado[1] - posicao[1])
            posicao = ao_lado
        if desl is not None:                       # título movido pelo grip (PLA-37)
            posicao = (posicao[0] + desl[0], posicao[1] + desl[1])
        centro = pg.centroide(contorno)
        marcas = None if laje.marcas_nivel is None else tuple(
            (centro[0] + m[0], centro[1] + m[1]) for m in laje.marcas_nivel)
        if inclinadas is None:                     # as vigas inclinadas (rampa) do pavimento, lidas uma vez
            inclinadas = []
            for v in pavimento.vigas:
                if getattr(v, "dfs_fim", None) is not None:
                    rv = pt.ler(v, pavimento.id, 1)
                    inclinadas.append((tuple(map(tuple, rv.pontos)), rv.dfs, rv.dfs_fim))
            inclinadas = tuple(inclinadas)
        rampa = _rampa_guardada(contorno, inclinadas) if inclinadas else None
        saida.append(Figura(laje.id, "Laje", laje.nome, (contorno,), furos, camada=camada, titulo=laje.nome,
                            dimensao=dimensao_da_laje(lj), nivel=pavimento.cota - _rebaixo_total(pavimento, lj),
                            desnivel=-_rebaixo_total(pavimento, lj) if abs(_rebaixo_total(pavimento, lj)) > pg.TOL
                            else None,
                            posicao_rotulo=posicao, titulo_movido=desl is not None, marcas_nivel=marcas,
                            deslocamento_titulo=_vetor_ou_none(desl),
                            deslocamento_dimensao=_vetor_ou_none(laje.deslocamento_dimensao),
                            titulo_sobre_vazio=laje.id in sobre_vazio, **_estacas_do_radier(lj),
                            **da_rampa,
                            direcao=simbolo_direcao_vigotas(lj, contorno, posicao),
                            rampa=rampa[0] if rampa else (), interrupcao=rampa[1] if rampa else ()))
    for ab in pavimento.aberturas:
        a = pt.ler(ab, pavimento.id, 1)
        if len(a.contorno) < 3 or pg.area(a.contorno) <= pg.TOL_AREA:
            continue
        contorno = _anti_horario(a.contorno)
        saida.append(Figura(ab.id, "Abertura", ab.nome, (contorno,), camada=camada, titulo=ab.nome,
                            posicao_rotulo=pg.centroide(contorno)))
    return saida


LARGURA_BORDO = 0.02      # m: faixa de clique do fechamento de bordo (a linha é o eixo)


def _figuras_bordos(pavimento, camada: str) -> list[Figura]:
    """Fechamento de bordo (J.2f): o eixo é a linha; a faixa estreita em volta só serve ao clique e à seleção."""
    from estructo.modelo import pavimento_tipo as pt
    saida = []
    for bordo in getattr(pavimento, "bordos", []):
        b = pt.ler(bordo, pavimento.id, 1)
        pontos = tuple((float(x), float(y)) for x, y in b.pontos)
        trechos = tuple(_anti_horario(faixa_viga(p, q, LARGURA_BORDO)) for p, q in zip(pontos, pontos[1:])
                        if math.dist(p, q) > pg.TOL)
        if trechos:
            saida.append(Figura(bordo.id, "Bordo", bordo.nome, trechos, camada=camada, eixo=pontos))
    return saida


def _figuras_escadas(pavimento, camada: str) -> list[Figura]:
    """K.9b3: lance de escada em planta: o contorno (largura × linha de subida), as divisas dos degraus e a seta de
    subida (pé → topo); o título fica ao lado da seta. Lance com geometria inválida não desenha (a validação acusa)."""
    from estructo.modelo import escadas as esc
    from estructo.modelo import pavimento_tipo as pt
    saida = []
    for escada in getattr(pavimento, "escadas", []):
        e = pt.ler(escada, pavimento.id, 1)
        try:
            contorno = _anti_horario(tuple((float(x), float(y)) for x, y in esc.contorno(e)))
            linhas = tuple((tuple(a), tuple(b)) for a, b in esc.linhas_da_planta(e))
            (x0, y0), (x1, y1) = e.pontos
            ux, uy = esc.direcao(e)
        except (TypeError, ValueError, ZeroDivisionError, IndexError):
            continue
        if pg.area(contorno) <= pg.TOL_AREA:
            continue
        lado = float(e.largura) / 4                     # o título a um quarto da largura, fora da seta
        posicao = ((x0 + x1) / 2 - uy * lado, (y0 + y1) / 2 + ux * lado)
        if esc.muda_de_direcao(e):                      # K.9d4
            posicao = esc.eg.lugar_do_titulo(e)
        saida.append(Figura(escada.id, "Escada", escada.nome, (contorno,), camada=camada,
                            eixo=((float(x0), float(y0)), (float(x1), float(y1))), titulo=escada.nome,
                            posicao_rotulo=posicao, arestas=linhas))
    return saida


def _figuras_muros(pavimento, camada: str) -> list[Figura]:
    """P.6c2: muro de arrimo em planta (D-158, lançado como uma viga). O contorno é o topo do fuste (da face livre à
    face do aterro no topo); as arestas são a projeção da base (de x = 0 a x = B) e, no fuste trapezoidal, o pé da
    face do aterro, desenhadas com a parte "base" (tracejada no esquema padrão). Título e dimensão (espessura no
    topo/altura, em cm; "tt-tb/H" no trapezoidal) no início de leitura, como na viga. Muro com geometria inválida não
    desenha (a validação acusa)."""
    from estructo.modelo import muros as mu
    from estructo.modelo import pavimento_tipo as pt
    saida = []
    for muro in getattr(pavimento, "muros", []):
        m = pt.ler(muro, pavimento.id, 1)
        try:
            if mu.validar_muro(m, "muro"):
                continue
            livre, aterro = mu.faces_do_fuste(m)
            contorno = _anti_horario(tuple(livre) + tuple(aterro[::-1]))
            base = mu.contorno_da_base(m)
            arestas = [(tuple(base[i]), tuple(base[(i + 1) % len(base)])) for i in range(len(base))]
            if m.trapezoidal:
                pe = mu.paralela(m.pontos, mu.deslocamento_esquerda(m, float(m.ponta) + float(m.espessura_base)))
                arestas += list(zip(map(tuple, pe), map(tuple, pe[1:])))
            pontos = tuple((float(x), float(y)) for x, y in m.pontos)
        except (TypeError, ValueError, ZeroDivisionError, IndexError):
            continue
        if pg.area(contorno) <= pg.TOL_AREA:
            continue
        k = ponta_do_titulo(pontos)
        i, j = (0, 1) if k == 0 else (-1, -2)
        faixa = (livre[i], livre[j], aterro[j], aterro[i])
        posicao, angulo, ancora = rotulo_da_viga(pontos, faixa)
        espessura = _cm(m.espessura_topo) if not m.trapezoidal else f"{_cm(m.espessura_topo)}-{_cm(m.espessura_base)}"
        dfs = float(m.dfs)
        saida.append(Figura(muro.id, "Muro", muro.nome, (contorno,), camada=camada, eixo=pontos, titulo=muro.nome,
                            dimensao=f"{espessura}/{_cm(m.altura)}", desnivel=-dfs if abs(dfs) > pg.TOL else None,
                            posicao_rotulo=posicao, angulo_rotulo=angulo, ancora_rotulo=ancora,
                            arestas=tuple(arestas)))
    return saida


def _figuras_paredes(pavimento, camada: str) -> list[Figura]:
    """PS.3b: parede de concreto (piscina) em planta, como a viga: a projeção (união dos trechos ± t/2,
    `piscinas.planta_da_parede`; o anel fechado tem o vazio da piscina como furo), título e dimensão "t/H" (cm) no
    início de leitura e o desnível do topo (−dfs). Parede inválida não desenha (a validação acusa)."""
    from estructo.modelo import piscinas as ps
    saida = []
    for par in getattr(pavimento, "paredes", []):
        try:
            if ps.validar_parede(par, "parede"):
                continue
            contornos, furos = ps.planta_da_parede(par)
            pontos = tuple((float(x), float(y)) for x, y in par.pontos)
        except (TypeError, ValueError, ZeroDivisionError, IndexError):
            continue
        contornos = tuple(_anti_horario(c) for c in contornos if pg.area(c) > pg.TOL_AREA)
        if not contornos:
            continue
        k = ponta_do_titulo(pontos)
        a, b = (pontos[0], pontos[1]) if k == 0 else (pontos[-1], pontos[-2])
        L = math.dist(a, b)
        h = float(par.espessura) / 2
        nx, ny = -(b[1] - a[1]) / L * h, (b[0] - a[0]) / L * h
        faixa = ((a[0] + nx, a[1] + ny), (b[0] + nx, b[1] + ny), (b[0] - nx, b[1] - ny), (a[0] - nx, a[1] - ny))
        posicao, angulo, ancora = rotulo_da_viga(pontos, faixa)
        dfs = float(par.dfs)
        saida.append(Figura(par.id, "Parede", par.nome, contornos, furos=tuple(furos), camada=camada, eixo=pontos,
                            titulo=par.nome, dimensao=f"{_cm(par.espessura)}/{_cm(ps.altura_na_piscina(par, pavimento))}",
                            desnivel=-dfs if abs(dfs) > pg.TOL else None, posicao_rotulo=posicao,
                            angulo_rotulo=angulo, ancora_rotulo=ancora))
    return saida


SEGMENTOS_CIRCULO_ESTACA = 32


def _figuras_cortinas(pavimento, camada: str) -> list[Figura]:
    """P.6h1 (pedido do Eng. Rodrigo de 13/11/2026): a cortina de estacas em planta, como o muro. Contorno: a viga de
    coroamento (faixa de largura b centrada no eixo das estacas); arestas: os círculos das estacas embaixo dela, com a
    parte "estacas" (tracejada no esquema padrão). Título e dimensão "Ø60 c/100" (cm) no início de leitura, como na
    viga. Cortina com geometria inválida não desenha (a validação acusa)."""
    from estructo.modelo import cortinas as ct
    from estructo.modelo import pavimento_tipo as pt
    saida = []
    for cortina in getattr(pavimento, "cortinas", []):
        c = pt.ler(cortina, pavimento.id, 1)
        try:
            if ct.validar_cortina(c, "cortina"):
                continue
            meia = float(c.largura_viga) / 2
            eixo = ct.pontos_da_viga(c)                      # D-456: até a face da estaca da ponta + 0,10
            esq, dir_ = ct.paralela(eixo, meia), ct.paralela(eixo, -meia)
            contorno = _anti_horario(tuple(esq) + tuple(dir_[::-1]))
            arestas = []
            n = SEGMENTOS_CIRCULO_ESTACA
            for e in ct.estacas_em_planta(c):
                r = e["diametro"] / 2
                circ = [(e["x"] + r * math.cos(2 * math.pi * k / n), e["y"] + r * math.sin(2 * math.pi * k / n))
                        for k in range(n)]
                arestas += [(circ[k], circ[(k + 1) % n]) for k in range(n)]
            pontos = tuple((float(x), float(y)) for x, y in c.pontos)
        except (TypeError, ValueError, ZeroDivisionError, IndexError):
            continue
        if pg.area(contorno) <= pg.TOL_AREA:
            continue
        k = ponta_do_titulo(pontos)
        i, j = (0, 1) if k == 0 else (-1, -2)
        faixa = (dir_[i], dir_[j], esq[j], esq[i])
        posicao, angulo, ancora = rotulo_da_viga(pontos, faixa)
        d, dp = ct.diametros(c)
        texto_d = _cm(d) if dp == d else f"{_cm(d)}/{_cm(dp)}"
        dfs = float(c.dfs)
        saida.append(Figura(cortina.id, "Cortina", cortina.nome, (contorno,), camada=camada, eixo=pontos,
                            titulo=cortina.nome, dimensao=f"Ø{texto_d} c/{_cm(c.espacamento)}",
                            desnivel=-dfs if abs(dfs) > pg.TOL else None, posicao_rotulo=posicao,
                            angulo_rotulo=angulo, ancora_rotulo=ancora, arestas=tuple(arestas)))
    return saida


RAIO_SONDAGEM = 0.25          # m: o símbolo do furo em planta (círculo com a cruz; 5 mm de papel em 1:100)


def _figuras_sondagens(pavimento, camada: str) -> list[Figura]:
    """P.17f: a sondagem em planta: círculo de `RAIO_SONDAGEM` com a cruz (arestas); título (SP-01) e a profundidade
    do furo («12,45 m») à direita, como o rótulo do bloco. Sondagem inválida não desenha (a validação acusa)."""
    from estructo.modelo import sondagens as sg
    saida = []
    for s in getattr(pavimento, "sondagens", []):
        try:
            if sg.validar_sondagem(s, "sondagem"):
                continue
            cx, cy, r = float(s.x), float(s.y), RAIO_SONDAGEM
        except (TypeError, ValueError):
            continue
        n = 32
        contorno = tuple((cx + r * math.cos(2 * math.pi * k / n), cy + r * math.sin(2 * math.pi * k / n))
                         for k in range(n))
        arestas = (((cx - r, cy), (cx + r, cy)), ((cx, cy - r), (cx, cy + r)))
        prof = sg.profundidade(s)
        saida.append(Figura(s.id, "Sondagem", s.nome, (contorno,), camada=camada, eixo=((cx, cy),), titulo=s.nome,
                            dimensao=f"{prof:.2f} m".replace(".", ",") if prof > 0 else "",
                            posicao_rotulo=(cx + r, cy + r), ancora_rotulo="inicio", arestas=arestas,
                            arestas_continuas=True))
    return saida


def figuras_das_cubetas(edificio, pavimento_id: str) -> list[Figura]:
    """P.14: cubetas e blocos de enchimento das lajes do pavimento ativo, cada um como objeto da planta (seleção, brilho,
    arrasto, Delete), com o ID `<laje>#cubeta:<k>`. Contorno: a pegada (a maior das faces); arestas: a outra face.
    Ficam fora de `figuras_da_planta` (cotas, vigas e prévia da IA não as consideram)."""
    pavimento = next((p for p in edificio.pavimentos if p.id == pavimento_id), None) if edificio is not None else None
    saida = []
    for laje in getattr(pavimento, "lajes", ()):
        if laje.nervura is None or not (laje.nervura.vazios or laje.nervura.justapostas):       # MT.2g: a de painéis não tem cubeta
            continue
        # MS.2 (11/12/2026, I13 do ranking): as figuras de cada laje guardadas pelo valor do que as decide (a nervura,
        # o contorno, o nome e o tipo); a conta de ~5 mil contornos de cubeta (0,05 s na OBRA-7) só volta se mudarem
        # M3 (13/12/2026): o contorno da laje só entra nas vigotas justapostas (`justapostas_da_laje`); as cubetas
        # saem só da nervura: o grip que mexe no contorno da nervurada não refaz os ~3 mil contornos de cubeta
        # IU.F97 (14/12/2026): a chave guarda uma cópia da nervura e compara por igualdade (12× mais rápido que o repr
        # de antes, ~2 ms por laje nervurada da OBRA-7 a cada comando); a mudança no lugar continua percebida
        contorno = getattr(laje.nervura, "justapostas", None) and [tuple(q) for q in laje.contorno]
        guardada = _MEMO_CUBETAS.get(laje.id)
        if guardada is None or guardada[0] != (laje.nome, laje.tipo, laje.nervura, contorno or None):
            chave = (laje.nome, laje.tipo, copy.deepcopy(laje.nervura), contorno or None)
            guardada = (chave, tuple(_figuras_das_cubetas_da_laje(laje)))
            _MEMO_CUBETAS[laje.id] = guardada
        saida += guardada[1]
    return saida


_MEMO_CUBETAS: dict = {}       # id da laje → (chave, figuras); MS.2


def _figuras_das_cubetas_da_laje(laje) -> list[Figura]:
    from estructo.modelo import enchimentos as en
    from estructo.geometria.solidos import tipo_do_enchimento
    saida = []
    # P.14b2: o bloco de enchimento (EPS da treliçada) é "enchimento" na situação, para a parte própria do esquema
    # e a layer própria no DXF (BLOCOEPS no TQS); a cubeta recuperável fica sem situação
    situacao = "enchimento" if tipo_do_enchimento(laje) == "Enchimento" else ""
    if situacao and laje.tipo == "Treliçada":     # 05/12/2026: o EPS da treliçada tem parte própria no esquema
        situacao = "enchimento_trelicada"
    for c in en.cubetas_da_laje(laje):
        interno = c.interno
        arestas = tuple((interno[k], interno[(k + 1) % len(interno)]) for k in range(len(interno)))
        saida.append(Figura(c.ident, "Cubeta", c.nome, (_anti_horario(c.contorno),), camada="ativo",
                            situacao=situacao, posicao_rotulo=c.centro, arestas=arestas))
    for g in en.justapostas_da_laje(laje):         # P.14e: grupos de vigotas justapostas (divisas como arestas)
        d = g.interno
        arestas = tuple((d[i], d[i + 1]) for i in range(0, len(d) - 1, 2))
        saida.append(Figura(g.ident, "Cubeta", g.nome, (_anti_horario(g.contorno),), camada="ativo",
                            posicao_rotulo=g.centro, arestas=arestas))
    return saida


def capiteis_do_pavimento(edificio, pavimento_id: str) -> list[tuple[str, tuple[Ponto, ...], Ponto, str]]:
    """P.17g (pedido do Eng. Rodrigo, 21/11/2026, D-392 item 11): o capitel da laje nervurada aparece na planta com o
    contorno e a altura. Cada um: (ID `<laje>#capitel:<k>`, contorno anti-horário, centroide, texto "CAPITEL h=32").
    A altura é a da região maciça, a espessura da laje (capa + altura da fôrma, D-99): o capitel não tem altura própria
    no modelo (K.3d8c; hipótese conservadora da D-392)."""
    pavimento = next((p for p in edificio.pavimentos if p.id == pavimento_id), None) if edificio is not None else None
    saida = []
    for laje in getattr(pavimento, "lajes", ()):
        nervura = getattr(laje, "nervura", None)
        for k, capitel in enumerate(getattr(nervura, "capiteis", None) or ()):
            contorno = tuple((float(x), float(y)) for x, y in capitel)
            if len(contorno) < 3 or pg.area(_anti_horario(contorno)) <= pg.TOL_AREA:
                continue
            saida.append((f"{laje.id}#capitel:{k}", _anti_horario(contorno), _ponto_do_rotulo_do_capitel(contorno),
                          f"CAPITEL h={_cm(laje.espessura)}"))
    return saida


def paineis_do_pavimento(edificio, pavimento_id: str) -> list[tuple]:
    """PRE.8: os painéis pré-moldados de cada laje na planta: (id da laje, linhas visíveis, rótulos). As linhas vão até a ponta do
    painel, sobre a viga (PRE.8d), e param na face dos pilares; o rótulo é (posição «LA1», ponto, ângulo), a um quarto do painel, longe do título da laje."""
    from estructo.modelo import alveolares as al
    from estructo.modelo import pavimento_tipo as pt
    from estructo.modelo import pecas_alveolares as pa
    pavimento = next((p for p in edificio.pavimentos if p.id == pavimento_id), None) if edificio is not None else None
    lajes = [x for x in getattr(pavimento, "lajes", ()) if al.e_de_paineis(x)]
    if not lajes:
        return []
    nomes, saida, lida = pa.nomes(edificio, pavimento_id), [], al.PlantaLida(edificio, pavimento_id)
    for laje in lajes:
        n = pt.ler(laje, pavimento_id, 1).nervura
        pilares = lida.em_volta(laje)[1]
        linhas = _linhas_dos_paineis(tuple(tuple(map(tuple, c)) for q in n.paineis for c in (q.contorno, *q.furos)),
                                     tuple(tuple(map(tuple, c)) for c in pilares))
        rotulos = []
        giro = math.remainder(n.angulo, 180.0)              # de −90 a 90: o texto nunca fica de cabeça para baixo
        for q, nome in zip(n.paineis, nomes[laje.id]):
            a, b = _eixo_do_painel(tuple(map(tuple, q.contorno)), n.angulo)
            rotulos.append((nome, (a[0] + (b[0] - a[0]) / 4, a[1] + (b[1] - a[1]) / 4), giro if giro > -90.0 + 1e-9 else 90.0))
        saida.append((laje.id, linhas, tuple(rotulos)))
    return saida


@functools.lru_cache(maxsize=20000)
def _eixo_do_painel(contorno, angulo: float) -> tuple[Ponto, Ponto]:
    """Guardado: o eixo de `alveolares.medidas`, que só depende do contorno de fora."""
    from estructo.modelo import alveolares as al
    return al.eixo_do_painel(contorno, angulo)


@functools.lru_cache(maxsize=4096)
def _linhas_dos_paineis(contornos, apoios) -> tuple[tuple[Ponto, ...], ...]:
    """Guardada: a planta as pede a cada comando. O lado comum de dois painéis sai uma vez só."""
    from shapely.geometry import Polygon
    from shapely.ops import linemerge, unary_union
    linhas = unary_union([Polygon(c).exterior for c in contornos])
    if apoios:
        linhas = linhas.difference(unary_union([Polygon(c).buffer(0) for c in apoios]).buffer(1e-4))
    linhas = linemerge(linhas) if linhas.geom_type == "MultiLineString" else linhas
    return tuple(tuple(q.coords) for q in getattr(linhas, "geoms", [linhas]) if q.length > 1e-3)


def dimensao_da_laje(laje) -> str:
    """«h=12»; na laje de painéis, o painel mais a capa, se houver: «h=20+5»."""
    from estructo.modelo.elementos import LAJES_DE_PAINEIS
    n = getattr(laje, "nervura", None)
    if laje.tipo in LAJES_DE_PAINEIS and n is not None and n.painel is not None:
        return f"h={_cm(n.painel.altura)}" + (f"+{_cm(n.capa)}" if n.capa > 0.0 else "")
    return f"h={_cm(laje.espessura)}"


def _ponto_do_rotulo_do_capitel(contorno) -> Ponto:
    """L.10n6 (D-505): o centroide do capitel em L cai no canto de dentro (o texto ficava sobre o contorno); no capitel
    não retangular, o meio da maior faixa dele. Retangular ou de lado inclinado: o centroide."""
    from estructo.lajes import nervurada as nv
    try:
        faixas = nv.retangulos_do_capitel(contorno, "x")
    except nv.ErroNervurada:
        return pg.centroide(contorno)
    if len(faixas) <= 1:
        return pg.centroide(contorno)
    x0, y0, x1, y1 = max(faixas, key=lambda r: (r[2] - r[0]) * (r[3] - r[1]))
    return ((x0 + x1) / 2.0, (y0 + y1) / 2.0)


LADOS_ESTACA = 32          # Q.2b2: lados do polígono que desenha a estaca em planta (círculo inteiro)
CRUZ_ESTACA = 1.35         # 21/11/2026 23h10: a cruz passa do círculo até 1,35 r do centro
PASSO_LEQUE_ESTACA = 7.5   # graus entre os raios da hachura em leque (figura de 21/11/2026 23h26)
ARCO_TRACO_ESTACA, ARCO_FOLGA_ESTACA = 50.0, 20.0     # graus: traço e folga do arco fora do setor hachurado

# 21/11/2026 23h26 (figura do Eng. Rodrigo com as variações): cada diâmetro do edifício tem um setor hachurado em leque
# (raios do centro ao arco); o resto do círculo é um arco tracejado e os eixos dentro dele traço-ponto. Setores em
# graus (anti-horário a partir de +x), do menor diâmetro ao maior; depois do último, recomeça.
VARIANTES_ESTACA = ((0.0, 180.0),      # metade de cima
                    (180.0, 360.0),    # metade de baixo
                    (90.0, 270.0),     # metade da esquerda
                    (-90.0, 90.0),     # metade da direita
                    (0.0, 90.0),       # quadrante de cima à direita
                    (90.0, 180.0),     # de cima à esquerda
                    (180.0, 270.0),    # de baixo à esquerda
                    (270.0, 360.0))    # de baixo à direita


def diametros_das_estacas(edificio) -> tuple[float, ...]:
    """Os diâmetros das estacas de todos os blocos do edifício, do menor ao maior (arredondados ao mm)."""
    return tuple(sorted({round(float(e.diametro), 3) for p in edificio.pavimentos
                         for b in getattr(p, "blocos", []) for e in b.estacas}))


def variante_da_estaca(diametro: float, diametros: tuple[float, ...]) -> int:
    d = round(float(diametro), 3)
    return diametros.index(d) % len(VARIANTES_ESTACA) if d in diametros else 0


def simbolo_da_estaca(cx: float, cy: float, r: float, variante: int = 0) -> list[tuple[Ponto, Ponto]]:
    """Símbolo da estaca em planta (`_segmentos_da_estaca`, guardado: a planta com blocos o refazia a cada comando)."""
    return list(_segmentos_da_estaca(cx, cy, r, variante))


@functools.lru_cache(maxsize=4096)
def _segmentos_da_estaca(cx: float, cy: float, r: float, variante: int) -> list[tuple[Ponto, Ponto]]:
    """Símbolo da estaca em planta (figuras do Eng. Rodrigo de 21/11/2026 23h10 e 23h26), em segmentos:
    - setor da `variante` (`VARIANTES_ESTACA`): arco cheio, os dois raios das bordas e o leque de raios a cada
      `PASSO_LEQUE_ESTACA` graus;
    - fora do setor: arco tracejado (traços de `ARCO_TRACO_ESTACA`° com folgas de `ARCO_FOLGA_ESTACA`°) e os eixos
      que caem nele em traço-ponto (traço de 0,1 r a 0,45 r, ponto de 0,55 r a 0,6 r, traço de 0,7 r a 0,95 r);
    - a cruz passa do círculo, cheia, de r a `CRUZ_ESTACA`·r nas quatro direções."""
    a0, a1 = VARIANTES_ESTACA[variante % len(VARIANTES_ESTACA)]

    def no(ang, raio):
        return (cx + raio * math.cos(math.radians(ang)), cy + raio * math.sin(math.radians(ang)))

    def arco(ini, fim):
        n = max(2, math.ceil((fim - ini) / (360.0 / LADOS_ESTACA)))
        pts = [no(ini + (fim - ini) * k / n, r) for k in range(n + 1)]
        return list(zip(pts, pts[1:]))

    saida = arco(a0, a1)                                         # o setor: arco cheio
    n = round((a1 - a0) / PASSO_LEQUE_ESTACA)
    saida += [((cx, cy), no(a0 + (a1 - a0) * k / n, r)) for k in range(n + 1)]   # bordas e leque
    ang = a1                                                      # o resto: arco tracejado
    while ang < a0 + 360.0 - 1e-9:
        fim = min(ang + ARCO_FOLGA_ESTACA / 2 + ARCO_TRACO_ESTACA, a0 + 360.0 - ARCO_FOLGA_ESTACA / 2)
        if fim - (ang + ARCO_FOLGA_ESTACA / 2) > 1e-9:
            saida += arco(ang + ARCO_FOLGA_ESTACA / 2, fim)
        ang = fim + ARCO_FOLGA_ESTACA / 2
    for direcao in (0.0, 90.0, 180.0, 270.0):
        saida.append((no(direcao, r), no(direcao, CRUZ_ESTACA * r)))          # a cruz por fora
        dentro_do_setor = any(abs(((direcao - a + 180.0) % 360.0) - 180.0) < 1e-9 for a in (a0, a1)) or \
            0.0 < (direcao - a0) % 360.0 < (a1 - a0)
        if not dentro_do_setor:                                   # eixo no lado sem hachura: traço-ponto
            saida += [(no(direcao, 0.10 * r), no(direcao, 0.45 * r)), (no(direcao, 0.55 * r), no(direcao, 0.60 * r)),
                      (no(direcao, 0.70 * r), no(direcao, 0.95 * r))]
    return saida


def _calices(edificio, pavimento, fundacao) -> tuple:
    """PRE.14b: os cálices do bloco ou da sapata, como no 3D."""
    from estructo.geometria import solidos_pecas
    from estructo.modelo import calices
    return calices.da_fundacao(edificio, pavimento.id, fundacao, solidos_pecas.criterios_do_projeto)


def _linhas_do_calice(calices) -> tuple:
    """O contorno de fora do colarinho (o furo na fundação sem colarinho não o tem) e o do furo."""
    aneis = [a for c in calices for a in ((c.colarinho, c.furo) if c.dados.colarinho > 0 else (c.furo,))]
    return tuple((a[k], a[(k + 1) % len(a)]) for a in aneis for k in range(len(a)))


def _figuras_blocos(edificio, pavimento, camada: str, diametros: tuple[float, ...] = ()) -> list[Figura]:
    """Q.2b2: bloco sobre estacas em planta: o contorno do bloco e as estacas (círculos tracejados, abaixo do bloco) como
    arestas. Rótulo (pedido de 21/11/2026 23h) por fora, na face lateral direita: título, dimensão em planta "B/L" (cm, no
    sistema do bloco) e, embaixo, "HF=80" (altura) e "NE=4 Ø=40" (número e diâmetro das estacas, cm). Bloco com
    geometria inválida não desenha (a validação acusa)."""
    from estructo.modelo import blocos as bl
    saida = []
    for bloco in getattr(pavimento, "blocos", []):
        try:
            if any(p.severidade == "erro" for p in bl.validar_bloco(bloco, "bloco")):
                continue
            contorno = _anti_horario(tuple((float(x), float(y)) for x, y in bl.contorno_na_planta(bloco)))
            arestas = []
            for e, (cx, cy) in bl.estacas_na_planta(bloco):
                arestas += simbolo_da_estaca(cx, cy, float(e.diametro) / 2,
                                             variante_da_estaca(float(e.diametro), diametros))
        except (TypeError, ValueError, ZeroDivisionError, IndexError):
            continue
        if pg.area(contorno) <= pg.TOL_AREA:
            continue
        xs, ys = [p[0] for p in contorno], [p[1] for p in contorno]
        desnivel = float(bloco.desnivel_topo)
        local = [(float(x), float(y)) for x, y in bloco.contorno] or list(contorno)
        bx = max(q[0] for q in local) - min(q[0] for q in local)
        by = max(q[1] for q in local) - min(q[1] for q in local)
        textos_d = sorted({_cm(float(e.diametro)) for e in bloco.estacas}, key=float)
        estacas = f"NE={len(bloco.estacas)} Ø={'/'.join(textos_d)}" if textos_d else f"NE={len(bloco.estacas)}"
        arrasamento = cota_de_arrasamento(bloco, pavimento)
        if arrasamento:
            estacas += "\n" + arrasamento
        saida.append(Figura(bloco.id, "Bloco", bloco.nome, (contorno,), camada=camada, eixo=(tuple(bloco.origem),),
                            titulo=bloco.nome, dimensao=f"{_cm(bx)}/{_cm(by)}",
                            dimensao_superior=f"HF={_cm(bloco.altura)}\n{estacas}",
                            desnivel=-desnivel if abs(desnivel) > pg.TOL else None,
                            posicao_rotulo=(max(xs), max(ys)), ancora_rotulo="inicio", arestas=tuple(arestas),
                            # D-1621 (Eng. Rodrigo, 10/12/2026: «adicione hachura na planta como blocos de fundação,
                            # igual a hachura de sapata»): na plotagem, o topo do bloco cinza claro com a hachura de
                            # concreto, como a plataforma da sapata
                            faces=((contorno, "clara"),), linhas_calice=_linhas_do_calice(_calices(edificio, pavimento, bloco))))
    return saida


def cota_de_arrasamento(bloco, pavimento) -> str:
    """10/12/2026 (Eng. Rodrigo, 17h22 UTC; D-1603): «CA=-4.32m/-24.32m» do bloco, como a entrega do escritório (OBRA-7,
    planta dos blocos): a cota de arrasamento (cabeça das estacas) = cota da planta − desnível do topo − altura do bloco
    + embutimento das estacas, e depois da barra a da ponta (arrasamento − comprimento da estaca), quando as estacas do
    bloco têm um comprimento só. Oráculo da entrega: BE1 na planta −3,62, HF 0,80, embutimento 0,10, estaca 20 m →
    −4,32 / −24,32. "" sem estacas."""
    if not getattr(bloco, "estacas", None):
        return ""
    ca = float(pavimento.cota) - float(bloco.desnivel_topo) - float(bloco.altura) + float(bloco.embutimento or 0.0)
    texto = f"CA={ca:.2f}m"
    comprimentos = {round(float(e.comprimento), 3) for e in bloco.estacas if getattr(e, "comprimento", None)}
    if len(comprimentos) == 1 and all(getattr(e, "comprimento", None) for e in bloco.estacas):
        texto += f"/{ca - comprimentos.pop():.2f}m"
    return texto


LUZ_SAPATA = (-1.0, 1.0)      # 21/11/2026: luz de cima e da esquerda; a face voltada para ela fica clara


def _face_da_sapata(face) -> tuple[tuple[Ponto, ...], str]:
    """Plano inclinado (base0, base1, topo1, topo0): "clara" se a normal para fora (da aresta da base, para longe do
    centro) aponta para a luz, senão "escura"."""
    (ax, ay), (bx, by) = face[0], face[1]
    cx, cy = sum(p[0] for p in face) / 4, sum(p[1] for p in face) / 4
    mx, my = (ax + bx) / 2, (ay + by) / 2
    nx, ny = mx - cx, my - cy                      # do meio da face para a aresta da base: para fora
    tom = "clara" if nx * LUZ_SAPATA[0] + ny * LUZ_SAPATA[1] > 0 else "escura"
    return _anti_horario(tuple(face)), tom


def _figuras_sapatas(edificio, pavimento, camada: str) -> list[Figura]:
    """P.6i2: sapata em planta como o bloco (figura "Bloco", camada Fundações): o contorno da base; rótulo por fora, na
    face lateral direita (21/11/2026): título, "B/L" (cm) e "HF=60/H0=25" (H0 só na chanfrada); a viga alavanca como o retângulo de largura b no eixo do pilar da
    divisa ao equilíbrio (`sapatas.eixo_da_viga_alavanca`), com "25x60". Geometria inválida não desenha (a validação
    acusa). Cotas, hachura e o chanfro ficam para o P.6i3."""
    from estructo.modelo import sapatas as sp
    from estructo.modelo.calices import plataforma
    saida = []
    for s in getattr(pavimento, "sapatas", []):
        try:
            if any(p.severidade == "erro" for p in sp.validar_sapata(s, "sapata")):
                continue
            contorno = _anti_horario(tuple((float(x), float(y)) for x, y in sp.contorno_na_planta(s)))
        except (TypeError, ValueError, ZeroDivisionError, IndexError):
            continue
        if pg.area(contorno) <= pg.TOL_AREA:
            continue
        xs, ys = [p[0] for p in contorno], [p[1] for p in contorno]
        desnivel = float(s.desnivel_topo)
        arestas = []
        faces: tuple = ()
        calices = _calices(edificio, pavimento, s)
        try:                                       # P.6i3a: chanfrada: a plataforma e as quinas dos planos inclinados
            plat = plataforma(edificio, pavimento.id, s, calices)
        except (TypeError, ValueError, ZeroDivisionError, IndexError):
            plat = None
        if plat is not None:
            u0, u1, v0, v1 = plat
            b0, b1, c0, c1 = (min(q[0] for q in s.contorno), max(q[0] for q in s.contorno),
                              min(q[1] for q in s.contorno), max(q[1] for q in s.contorno))
            topo = [sp.para_planta(s, q) for q in ((u0, v0), (u1, v0), (u1, v1), (u0, v1))]
            base = [sp.para_planta(s, q) for q in ((b0, c0), (b1, c0), (b1, c1), (b0, c1))]
            arestas = [(topo[k], topo[(k + 1) % 4]) for k in range(4)] + [(base[k], topo[k]) for k in range(4)]
            faces = tuple(_face_da_sapata((base[k], base[(k + 1) % 4], topo[(k + 1) % 4], topo[k]))
                          for k in range(4)) + ((tuple(topo), "clara"),)
        else:
            faces = ((contorno, "clara"),)
            for u0, u1, v0, v1, _z0, _z1 in sp.caixas_das_vigas_de_rigidez(s):      # SE.3f2: as vigas de rigidez, com o cruzamento de uma só
                q = [sp.para_planta(s, c) for c in ((u0, v0), (u1, v0), (u1, v1), (u0, v1))]
                arestas += [(q[k], q[(k + 1) % 4]) for k in range(4)]
        # pedido de 21/11/2026 22h58: título; dimensão em planta "B/L"; "HF=altura/H0=borda" (H0 só na trapezoidal)
        lx = max(q[0] for q in s.contorno) - min(q[0] for q in s.contorno)
        ly = max(q[1] for q in s.contorno) - min(q[1] for q in s.contorno)
        if getattr(s, "eixo_parede", None):          # corrida em L (27/11/2026): largura/comprimento do eixo
            from estructo.fundacoes.sapatas.processamento import largura_da_corrida
            lx = largura_da_corrida(s)
            ly = sum(math.dist(a, b) for a, b in zip(s.eixo_parede, s.eixo_parede[1:]))
        # 16/12/2026: o H0 sai da sapata chanfrada (h0 ≠ h1), não da plataforma (sem ela, pilar fora da base)
        chanfrada = abs(float(s.altura) - float(s.altura_borda)) > 1e-9
        alturas = f"HF={_cm(s.altura)}" + (f"/H0={_cm(s.altura_borda)}" if chanfrada else "")
        saida.append(Figura(s.id, "Bloco", s.nome, (contorno,), camada=camada, eixo=(tuple(s.origem),), titulo=s.nome,
                            dimensao=f"{_cm(lx)}/{_cm(ly)}", dimensao_superior=alturas,
                            desnivel=-desnivel if abs(desnivel) > pg.TOL else None,
                            posicao_rotulo=(max(xs), max(ys)), ancora_rotulo="inicio", arestas=tuple(arestas),
                            arestas_continuas=True, faces=faces, linhas_calice=_linhas_do_calice(calices)))
    for va in getattr(pavimento, "vigas_alavanca", []):
        try:
            if any(p.severidade == "erro" for p in sp.validar_viga_alavanca(va, "va", edificio, pavimento)):
                continue
            eixo = sp.eixo_da_viga_alavanca(edificio, pavimento, va)
        except (TypeError, ValueError, ZeroDivisionError, IndexError):
            continue
        if eixo is None:
            continue
        (ax, ay), (bx, by) = eixo
        comp = math.hypot(bx - ax, by - ay)
        nx, ny = -(by - ay) / comp * va.b / 2, (bx - ax) / comp * va.b / 2
        contorno = _anti_horario(((ax + nx, ay + ny), (ax - nx, ay - ny), (bx - nx, by - ny), (bx + nx, by + ny)))
        saida.append(Figura(va.id, "Bloco", va.nome, (contorno,), camada=camada, eixo=eixo, titulo=va.nome,
                            dimensao=f"{_cm(va.b)}x{_cm(va.h)}", posicao_rotulo=((ax + bx) / 2, (ay + by) / 2)))
    return saida


def _circulo_tracejado(centro: Ponto, raio: float, tracos: int = 36) -> tuple[tuple[Ponto, Ponto], ...]:
    """Dois lados cheios e um vazio: o tracejado da caneta recomeçaria em cada lado curto e a linha sairia cheia."""
    pontos = [(centro[0] + raio * math.cos(2 * math.pi * k / (3 * tracos)), centro[1] + raio * math.sin(2 * math.pi * k / (3 * tracos)))
              for k in range(3 * tracos)]
    return tuple((pontos[k], pontos[k + 1]) for k in range(3 * tracos - 1) if k % 3 != 2)


def _figuras_tubuloes(pavimento, camada: str) -> list[Figura]:
    """SE.6b1: tubulão em planta (figura "Bloco", camada Fundações): o fuste em linha cheia e a base alargada tracejada, por baixo. Rótulo ao lado
    da base: título, "F=90 B=180" (diâmetros, cm), "HB=100" (altura da base) e "CA=−1.00m/−7.00m" (topo e fundo). Geometria inválida não desenha."""
    from estructo.modelo import tubuloes as mt
    saida = []
    for t in getattr(pavimento, "tubuloes", []):
        if any(p.severidade == "erro" for p in mt.validar_tubulao(t, "tubulao")):
            continue
        fuste = _anti_horario(mt.circulo(t))
        alargado = mt.geometria(t).alargado
        topo, desnivel = mt.cota_do_topo(t, float(pavimento.cota)), float(t.desnivel_topo)
        alturas = (f"HB={_cm(t.altura_base)}\n" if alargado else "") + f"CA={topo:.2f}m/{topo - float(t.comprimento):.2f}m"
        raio = float(t.base) / 2.0
        saida.append(Figura(t.id, "Bloco", t.nome, (fuste,), camada=camada, eixo=(tuple(t.origem),), titulo=t.nome,
                            dimensao=f"F={_cm(t.fuste)}" + (f" B={_cm(t.base)}" if alargado else ""), dimensao_superior=alturas,
                            desnivel=-desnivel if abs(desnivel) > pg.TOL else None,
                            posicao_rotulo=(t.origem[0] + raio, t.origem[1] + raio), ancora_rotulo="inicio",
                            arestas=_circulo_tracejado(tuple(t.origem), raio) if alargado else (), faces=((fuste, "clara"),)))
    return saida


def figuras_da_planta(edificio, pavimento_id: str, vizinhos: str = VIZINHOS_PADRAO) -> list[Figura]:
    """Figuras da planta do pavimento: as do ativo e as dos vizinhos esmaecidos. Ordem de desenho: vizinhos,
    lajes, aberturas, vigas, pilares."""
    pavimento = next((p for p in edificio.pavimentos if p.id == pavimento_id), None)
    if pavimento is None:
        return []
    saida: list[Figura] = []
    for camada, viz in vizinhos_do_pavimento(edificio, pavimento_id, vizinhos):
        saida += _figuras_lajes(viz, camada) + _figuras_vigas_pelo_valor(viz, camada)
    saida += _figuras_lajes(pavimento, "ativo") + _figuras_bordos(pavimento, "ativo") + _figuras_escadas(pavimento,
                                                                                                         "ativo")
    saida += _figuras_muros(pavimento, "ativo")         # P.6c2
    saida += _figuras_paredes(pavimento, "ativo")       # PS.3b
    saida += _figuras_cortinas(pavimento, "ativo")      # P.6h1
    saida += _figuras_sondagens(pavimento, "ativo")     # P.17f
    saida += _figuras_blocos(edificio, pavimento, "ativo", diametros_das_estacas(edificio))   # Q.2b2
    saida += _figuras_sapatas(edificio, pavimento, "ativo")   # P.6i2
    saida += _figuras_tubuloes(pavimento, "ativo")      # SE.6b1
    pilares = _figuras_pilares(edificio, pavimento)
    return saida + _vigas_da_planta_guardadas(pavimento, pilares) + pilares


def figuras_dos_obstaculos(edificio, pavimento) -> list[Figura]:
    """MT.2g: os muros, as vigas e os pilares de `figuras_da_planta`, na mesma ordem, sem desenhar o resto do pavimento."""
    pilares = _figuras_pilares(edificio, pavimento)
    return _figuras_muros(pavimento, "ativo") + _vigas_de_contorno_em_dia(pavimento, pilares) + pilares


def _vigas_de_contorno_em_dia(pavimento, pilares: Sequence[Figura]) -> list[Figura]:
    """As figuras das vigas, em que só o contorno vale: se de lá para cá só as lajes mudaram, as guardadas servem. A viga lê a laje só
    nas faces vistas (`_faces_rentes_a_laje`); o contorno sai do eixo, da seção, dos pilares e das outras vigas (IU.F153)."""
    import os
    from estructo.modelo.assinaturas import assinatura, assinaturas
    velho = _VIGAS_GUARDADAS.get(pavimento.id)
    if (velho is None or len(velho.vigas) != len(pavimento.vigas) or velho.niveis != assinaturas(pavimento.niveis_auxiliares)
            or len(velho.pilares) != len(pilares) or velho.pilares != {f.elemento_id: f for f in pilares} or velho.vigas != {v.id: assinatura(v) for v in pavimento.vigas}):
        return _contornos_das_vigas(pavimento, pilares, velho)
    figuras = [velho.figuras[v.id] for v in pavimento.vigas if v.id in velho.figuras]
    if os.environ.get("ESTRUCTO_CONFERIR_PLANTA") == "1":
        if [(f.elemento_id, f.contornos) for f in figuras] != [(f.elemento_id, f.contornos) for f in _vigas_da_planta(pavimento, pilares)]:
            raise AssertionError(f"MT.2g: o contorno das vigas da planta {pavimento.id} mudou com as lajes")
    return figuras


def _contornos_das_vigas(pavimento, pilares: Sequence[Figura], velho: _VigasGuardadas | None) -> list[Figura]:
    """MT.2h: as vigas com o contorno em dia, refeito perto do que mudou, sem as faces vistas, os apoios e as marcas: a planta os calcula quando
    se redesenha, depois do quadro. Sem nada guardado, a conta inteira, que fica guardada para o comando seguinte."""
    import os
    from estructo.modelo.assinaturas import assinatura, assinaturas
    sig_vigas, sig_pilares = {v.id: assinatura(v) for v in pavimento.vigas}, {f.elemento_id: f for f in pilares}
    caixas = {v.id: _caixa_da_viga(v) for v in pavimento.vigas}
    if (velho is None or len(sig_vigas) != len(pavimento.vigas) or len(sig_pilares) != len(pilares) or None in caixas.values()
            or velho.niveis != assinaturas(pavimento.niveis_auxiliares)):
        return _vigas_da_planta_guardadas(pavimento, pilares)
    figuras = _vigas_perto_do_que_mudou(pavimento, pilares, velho, sig_vigas, caixas, velho.lajes, sig_pilares, so_contorno=True)
    if figuras is None:
        figuras = _vigas_da_planta(pavimento, pilares, so_contorno=True)
    if os.environ.get("ESTRUCTO_CONFERIR_PLANTA") == "1":
        if [(f.elemento_id, f.contornos) for f in figuras] != [(f.elemento_id, f.contornos) for f in _vigas_da_planta(pavimento, pilares)]:
            raise AssertionError(f"MT.2h: o contorno das vigas da planta {pavimento.id} difere do da conta inteira")
    return figuras


def _vigas_da_planta(pavimento, pilares: Sequence[Figura], alvos: set | None = None, so_contorno: bool = False) -> list[Figura]:
    """As figuras das vigas do pavimento ativo, com os apoios e as marcas de apoio (todas as vigas de `pavimento`).

    IU.F96 (14/12/2026): com `alvos`, só as figuras dessas vigas saem (as outras de `pavimento` entram só como
    vizinhas). Os apoios e as marcas de uma viga leem só os contornos e os eixos das outras, não os apoios delas: os
    das vizinhas não são calculados (no M3 são a volta de vizinhas em torno das refeitas, descartadas depois)."""
    # só o pilar que chega ao nível (passa ou morre) cruza a viga; o que nasce começa em cima dela (como no 3D)
    # T.10f (OBRA-1 P18, seção em L que passa a retângulo em cima, «PSU» do LDF): a seção do lance de baixo também
    # corta a viga (o TQS desenha a parte que morre no PILMOR e a viga para nela)
    vigas = _figuras_vigas(pavimento, "ativo", [c for f in pilares if f.contornos and f.situacao in ("passa", "morre")
                                                 for c in (f.contornos[0], f.contorno_abaixo) if c], alvos, so_contorno)
    if so_contorno:                      # MT.2h: os apoios e as marcas não mudam o contorno
        return vigas
    escolhidos = {v.id: set(v.apoios) for v in pavimento.vigas}            # J.2c: apoios definidos pelo usuário
    _receber_no_x(pavimento.vigas, pilares, escolhidos)                     # D-991: X sem escolha, a mais alta recebe
    # pedido de 10/11/2026 09h17: a ponta que encosta na face do pilar também apoia (o eixo pode ficar fora dele)
    from estructo.modelo import consistencia_planta as cp
    secoes = [(f.contornos[0], cp._caixa(f.contornos[0])) for f in pilares if f.contornos and f.contornos[0]]
    faces: dict[str, list] = {}
    for v in pavimento.vigas:
        if len(v.pontos) < 2 or (alvos is not None and v.id not in alvos):
            continue
        faces[v.id] = []
        for fim in (0, -1):
            linha = cp.secao_da_ponta(v, fim)
            if linha is None:
                continue
            caixa_linha = cp._caixa(linha)          # J.7: os pilares longe saem antes da conta
            for s, caixa_s in secoes:
                if not cp._caixas_longe(caixa_linha, caixa_s):
                    q = cp.ponta_na_face(v, fim, s, linha)
                    if q is not None:
                        faces[v.id].append(q)
    caixas = _caixas_dos_pilares(pilares) if all(f.contornos for f in pilares) else None   # MS.5c: uma vez só
    if alvos is not None:
        minhas = [replace(f, apoios=apoios_da_viga(f, vigas, pilares, escolhidos, faces.get(f.elemento_id, ()), caixas))
                  for f in vigas if f.elemento_id in alvos]
        return [replace(f, marcas_apoio=marcas_de_apoio(f, vigas, pilares, escolhidos, caixas)) for f in minhas]
    vigas = [replace(f, apoios=apoios_da_viga(f, vigas, pilares, escolhidos, faces.get(f.elemento_id, ()), caixas))
             for f in vigas]
    return [replace(f, marcas_apoio=marcas_de_apoio(f, vigas, pilares, escolhidos, caixas)) for f in vigas]


# M3 (12/12/2026, Eng. Rodrigo: mover viga, pilar e laje abaixo de 100 ms): as vigas do pavimento ativo só são
# refeitas perto do que mudou. Tudo o que uma viga lê para virar figura (a própria viga, as vigas e os pilares que
# a tocam, as lajes de baixo dela, os níveis auxiliares da planta) está na vizinhança dela; e o que essas vizinhas
# leem para recortar a ponta (acabamento dos encontros, faces vistas, apoios, rótulo) está na vizinhança delas. Então:
# as vigas a até MARGEM_VIZINHANCA do que mudou (viga, pilar ou laje, no lugar antigo e no novo), e as que encostam
# nelas (faces vistas), são refeitas, rodando a mesma conta com só elas e mais DUAS voltas de vizinhas (as de fora
# não entram em nenhuma conta de quem é refeito); as outras ficam com a figura da vez anterior. Com ESTRUCTO_CONFERIR_PLANTA (testes) cada vez também
# refaz tudo e confere que deu igual.
MARGEM_VIZINHANCA = 1.0        # m: folga em volta das caixas (a maior distância lida é 0,6 m, `_pontas_nos_pilares`)
_VIGAS_GUARDADAS: dict = {}    # id do pavimento → _VigasGuardadas
_MAXIMO_PLANTAS_GUARDADAS = 64


@dataclass
class _VigasGuardadas:
    niveis: tuple
    vigas: dict          # id → assinatura
    caixas: dict         # id → caixa da viga (com a largura)
    lajes: dict          # id → (assinatura, caixa)
    pilares: dict        # id → figura do pilar
    figuras: dict        # id → figura da viga


def _caixa_da_viga(viga) -> tuple[float, float, float, float] | None:
    """A caixa do eixo crescida pela maior largura e pela excentricidade (a faixa desenhada cabe nela)."""
    pts = [(float(x), float(y)) for x, y in (viga.pontos or ())]
    if not pts:
        return None
    larguras = [float(viga.b or 0.0)] + [float(t.get("b", 0.0)) for t in (getattr(viga, "secoes_trecho", None) or [])
                                         if isinstance(t, dict)]
    exc = [abs(float(viga.excentricidade or 0.0))]
    for i in range(max(len(pts) - 1, 0)):
        try:
            exc.append(abs(float(excentricidade_do_trecho(viga, i))))
        except (TypeError, ValueError, IndexError, KeyError, AttributeError):
            pass
    r = max(larguras) + max(exc)
    xs, ys = [q[0] for q in pts], [q[1] for q in pts]
    return (min(xs) - r, min(ys) - r, max(xs) + r, max(ys) + r)


def _caixa_dos_pontos(aneis) -> tuple[float, float, float, float] | None:
    pts = [q for anel in aneis if anel for q in anel]
    if not pts:
        return None
    return (min(q[0] for q in pts), min(q[1] for q in pts), max(q[0] for q in pts), max(q[1] for q in pts))


def _caixa_da_figura_pilar(f: Figura):
    return _caixa_dos_pontos([*f.contornos, f.contorno_abaixo or (), f.eixo or ()])


def _caixas_cruzam(a, b, folga: float) -> bool:
    return not (a[0] - folga > b[2] or b[0] - folga > a[2] or a[1] - folga > b[3] or b[1] - folga > a[3])


def _vigas_da_planta_guardadas(pavimento, pilares: Sequence[Figura]) -> list[Figura]:
    import os
    from estructo.modelo import pavimento_tipo as pt
    from estructo.modelo.assinaturas import assinatura, assinaturas
    vigas = pavimento.vigas
    sig_vigas = {v.id: assinatura(v) for v in vigas}
    sig_pilares = {f.elemento_id: f for f in pilares}
    lajes = {}
    for laje in pavimento.lajes:
        lj = pt.ler(laje, pavimento.id, 1)
        lajes[laje.id] = (assinatura(laje), _caixa_dos_pontos([getattr(lj, "contorno", None) or ()]),
                          _leitura_da_laje(pavimento, laje))
    if (len(sig_vigas) != len(vigas) or len(sig_pilares) != len(pilares) or len(lajes) != len(pavimento.lajes)):
        _VIGAS_GUARDADAS.pop(pavimento.id, None)    # ids repetidos (a validação acusa): sem a conta por partes
        return _vigas_da_planta(pavimento, pilares)
    niveis = assinaturas(pavimento.niveis_auxiliares)
    caixas = {v.id: _caixa_da_viga(v) for v in vigas}
    velho = _VIGAS_GUARDADAS.get(pavimento.id)
    figuras = None
    if velho is not None and velho.niveis == niveis and all(c is not None for c in caixas.values()):
        figuras = _vigas_perto_do_que_mudou(pavimento, pilares, velho, sig_vigas, caixas, lajes, sig_pilares)
    conferir = os.environ.get("ESTRUCTO_CONFERIR_PLANTA") == "1"
    if figuras is None:
        figuras = _vigas_da_planta(pavimento, pilares)
    elif conferir:
        inteiro = _vigas_da_planta(pavimento, pilares)
        if inteiro != figuras:
            raise AssertionError(f"M3: vigas da planta {pavimento.id} refeitas por partes diferem da conta inteira")
    if len(_VIGAS_GUARDADAS) >= _MAXIMO_PLANTAS_GUARDADAS:
        _VIGAS_GUARDADAS.clear()
    _VIGAS_GUARDADAS[pavimento.id] = _VigasGuardadas(niveis, sig_vigas, caixas, lajes, sig_pilares,
                                                     {f.elemento_id: f for f in figuras})
    return figuras


def _vigas_perto_do_que_mudou(pavimento, pilares, velho: _VigasGuardadas, sig_vigas, caixas, lajes,
                              sig_pilares, so_contorno: bool = False) -> list[Figura] | None:
    """As figuras das vigas com só as perto do que mudou refeitas; None quando não vale (refazer tudo). `so_contorno` (MT.2h): as refeitas saem só
    com o contorno, que não lê as lajes, e numa passada, porque sem as faces vistas não dá para saber se a figura da vizinha mudou."""
    uma_passada = so_contorno
    mudou: list = []
    direto: set = set()         # IU.F153: as vigas cuja figura encosta numa laje mudada (a conta delas lê a laje)
    caixas_figuras: dict = {}   # MT.2g: as caixas das figuras guardadas, uma vez para todas as lajes mudadas
    locais: dict = {}           # IU.F118: id da viga que só teve pontos mexidos → caixas dos trechos que mudaram
    for vid in sig_vigas.keys() | velho.vigas.keys():
        if sig_vigas.get(vid) != velho.vigas.get(vid):
            if _so_apoios_de_vigas_que_nao_existem(velho.vigas.get(vid), sig_vigas.get(vid), sig_vigas):
                continue
            trechos = _trechos_mexidos(velho.vigas.get(vid), sig_vigas.get(vid))
            if trechos is not None:
                locais[vid] = trechos
                mudou += trechos
            else:
                mudou += [c for c in (caixas.get(vid), velho.caixas.get(vid)) if c is not None]
    for lid in lajes.keys() | velho.lajes.keys():
        novo, antigo = lajes.get(lid), velho.lajes.get(lid)
        if (novo and novo[0]) != (antigo and antigo[0]):
            # IU.F118: as vigas só leem da laje o item dela em `_fundos_das_lajes` (contorno, fundo, nervuras): laje que
            # mudou só noutra coisa (nervura, cargas, título) não mexe nas vigas; a que só mudou pontos do contorno
            # mexe só perto dos lados mudados (o ponto que muda de lado no teste das faces fica na faixa varrida)
            ln, la = (novo[2] if novo else None), (antigo[2] if antigo else None)
            if novo and antigo and ln == la:
                continue
            if ln is not None and la is not None and ln[1:] == la[1:]:
                pedacos = _pedacos_mexidos(la[0], ln[0], fechado=True)
                if pedacos:
                    mudou += [_caixa_crescida(p, 0.0) for p in pedacos]
                    continue
            # a laje sem contorno (menos de 3 vértices) não entra nos fundos das lajes: não mexe nas vigas
            # IU.F153 (20/12/2026): a figura de uma viga só lê a laje em `_faces_rentes_a_laje`, por pontos a `folga`
            # (1 cm) do contorno da própria figura, e esse contorno não depende das lajes. Então só a viga cuja figura
            # chega a 1 cm da caixa da laje (antes ou depois) pode mudar por ela; as outras mudam só pelo resto do que
            # mudou (as regras de cima e a 2ª passada). Antes a caixa inteira da laje entrava como mudada, com a margem
            # de 1 m: a nervurada L407 do LAZER da OBRA-7 (34 × 24 m) aberta pelo apagar da V423 punha 31 das 45 vigas
            # na conta, que desistia e refazia a planta inteira (~22 ms) para 4 figuras mudadas
            for c in (novo, antigo):
                if c is not None and c[1] is not None:
                    direto |= _vigas_que_tocam(velho.figuras, caixas, c[1], caixas_figuras)
    pilar_mudou = False
    for pid in sig_pilares.keys() | velho.pilares.keys():
        novo, antigo = sig_pilares.get(pid), velho.pilares.get(pid)
        if novo != antigo:
            pilar_mudou = uma_passada = True
            for f in (novo, antigo):
                c = None if f is None else _caixa_da_figura_pilar(f)
                if c is not None:                 # sem contorno nem eixo o pilar não toca viga nenhuma
                    mudou.append(c)
    if not mudou and not direto:
        return [velho.figuras[v.id] for v in pavimento.vigas if v.id in velho.figuras]
    folga = MARGEM_VIZINHANCA
    refazer = {vid for vid, c in caixas.items() if any(_caixas_cruzam(c, m, folga) for m in mudou)} | direto
    # as faces vistas (`arestas_visiveis`) de uma viga leem os contornos das que tocam a caixa dela: a viga que
    # encosta numa refeita (cujo contorno pode ter mudado) também é refeita, mesmo longe do que mudou
    refazer |= locais.keys() & caixas.keys()     # a própria viga mexida (encurtada, o pedaço perdido pode ficar longe)
    perto = set(refazer)
    # IU.F118: da viga com só pontos mexidos, a figura muda só perto dos trechos mexidos (o resto do contorno lê o
    # mesmo eixo, a mesma seção do trecho e as mesmas vizinhas): as que encostam no resto dela não precisam ser refeitas
    # MT.2h: numa passada só não há a conferência dos cantos (IU.F155, abaixo): entram as que encostam em qualquer parte dela
    caixas_perto = [c for v in perto for c in ((caixas[v],) if so_contorno else locais.get(v, (caixas[v],)))]
    encostam = {vid for vid, c in caixas.items() if vid not in perto
                and any(_caixas_cruzam(c, b, folga) for b in caixas_perto)}
    refazer |= encostam
    # mudou meia planta: a conta inteira sai igual e mais simples. IU.F118: sem pilar mexido, as que só encostam vão
    # para a 2ª passada (só as que encostam numa figura mudada são refeitas): contam só as de perto
    # IU.F153 (20/12/2026): o limite passou de metade para três quartos. Desde o IU.F125 a conta por partes só faz as
    # faces vistas dos alvos, e com a volta de vizinhas quase do tamanho da planta ainda sai mais barata que a inteira
    # (OBRA-7 LAZER, apagar a V423: 28 de 45 vigas, 19 → 16 + 3 ms contra 22,7 da inteira)
    if len(refazer if uma_passada else perto) * 4 > len(caixas) * 3:
        return None
    import copy as _copy
    caixas_pilares = {f.elemento_id: _caixa_da_figura_pilar(f) for f in pilares}

    def refeitas_de(alvo: set, completas: set = frozenset()) -> dict:
        roda = set(alvo)
        # IU.F99 (14/12/2026): uma volta de vizinhas basta. Tudo o que a figura de uma viga lê das outras (o encontro,
        # o recorte pela de prioridade maior, as faces vistas, o tracejado sob a face vista de outra) fica a menos de
        # 0,6 m dela, e o que muda esse pedaço da vizinha (o esticamento até a face de outra, o recorte por outra) é
        # uma viga que também chega a esse pedaço, a menos de MARGEM_VIZINHANCA (1 m) das refeitas: já está na volta.
        # A segunda volta só pesava (OBRA-7 TÉRREO: 37 a 46 vigas na conta de um pilar movido, para 6 a 15 refeitas;
        # vigas da planta 26 → 16 ms). Os testes e as obras reais conferem com a conta inteira (ESTRUCTO_CONFERIR_PLANTA)
        for _volta in range(1):
            borda = [caixas[v] for v in roda]
            roda |= {vid for vid, c in caixas.items()
                     if vid not in roda and any(_caixas_cruzam(c, b, folga) for b in borda)}
        # IU.F118: a vizinha que chega ao que mudou (`completas`, as de perto) entra com a volta de vizinhas dela, para a
        # figura dela sair como na conta inteira (com o que mudou). Sem isso, na 2ª passada a vizinha de perto saía sem a
        # viga mexida e a refeita que lê o contorno dela mudava de leve (OBRA-7 LAZER: V405 ao lado da V806, na troca da
        # largura da V418 a 16 m dali; V805 depois do vértice da V806: faces vistas 0,6 mm fora, já na main)
        extras = [caixas[v] for v in roda & completas if v not in alvo]
        if extras:
            roda |= {vid for vid, c in caixas.items()
                     if vid not in roda and any(_caixas_cruzam(c, b, folga) for b in extras)}
        parte = _copy.copy(pavimento)
        parte.vigas = [v for v in pavimento.vigas if v.id in roda]
        # IU.F91b (14/12/2026, cortar os tempos do modelador): só os pilares e as lajes cuja caixa chega a MARGEM_VIZINHANCA
        # de uma viga da roda entram na conta (na ordem). Toda leitura deles nas contas das vigas passa antes pela
        # caixa (`_pilares_perto`, `_caixas_longe`, `_na_caixa`, ponto dentro do pilar no X) e fica a menos de 0,6 m;
        # os de longe só custavam a triagem (OBRA-7: ~100 pilares para cada ponta de ~40 vigas). Sem caixa: entra.
        borda = [caixas[v] for v in roda]
        if not borda:
            return {}
        geral = (min(b[0] for b in borda), min(b[1] for b in borda), max(b[2] for b in borda), max(b[3] for b in borda))

        def perto(c) -> bool:
            return c is None or (_caixas_cruzam(c, geral, folga) and any(_caixas_cruzam(c, b, folga) for b in borda))
        parte.lajes = [] if so_contorno else [lj for lj in pavimento.lajes if perto(lajes[lj.id][1])]
        perto_pilares = [f for f in pilares if perto(caixas_pilares.get(f.elemento_id))]
        return {f.elemento_id: f for f in _vigas_da_planta(parte, perto_pilares, alvos=set(alvo), so_contorno=so_contorno)}

    # M3b (13/12/2026, 2ª passada): primeiro só as de perto; a que encosta só é refeita se encosta numa refeita cuja
    # figura mudou (o que ela lê da vizinha é a figura; o resto do que ela lê está a menos de 0,6 m e não mudou), com
    # a volta de vizinhas dela. Na OBRA-7 a roda do grip cai de 37–58 para 20–41 vigas. Pilar mexido muda quase sempre as
    # vigas que chegam nele (a 2ª passada sairia mais cara): uma passada só, como antes. Com ESTRUCTO_CONFERIR_PLANTA
    # os testes conferem com a conta inteira
    if uma_passada:
        refeitas = refeitas_de(refazer)
        return _montar_vigas(pavimento, velho, refazer, refeitas)
    refeitas = refeitas_de(perto)
    mudaram = [c for v in perto if refeitas.get(v) != velho.figuras.get(v) for c in locais.get(v, (caixas[v],))]
    precisam = {vid for vid in encostam if any(_caixas_cruzam(caixas[vid], b, folga) for b in mudaram)}
    # IU.F155 (20/12/2026): a viga com só pontos mexidos pode mudar o contorno também longe dos trechos mexidos: o grip
    # que estica a V25 inclinada da OBRA-1 (TÉRREO) na mesma reta refaz a direção do trecho, e o canto da outra ponta,
    # arredondado a 6 casas, passou de −6,105711 para −6,10571; a V13, que encosta nesse canto e não chegava aos
    # trechos mexidos, ficava com as faces vistas da vez anterior (a conta inteira dava a nova). Os vértices do contorno
    # que mudaram (os de antes e os de agora) também entram como mudados, e as vigas que chegam a eles, de perto ou não,
    # vão para a 2ª passada
    cantos = [c for v in perto if v in locais and refeitas.get(v) != velho.figuras.get(v)
              for c in _vertices_mudados(velho.figuras.get(v), refeitas.get(v))]
    if cantos:
        mudaram += cantos
        precisam |= {vid for vid, c in caixas.items() if vid not in perto
                     and any(_caixas_cruzam(c, b, folga) for b in cantos)}
    refazer = perto
    if precisam:                # cada uma com a volta de vizinhas dela, como as de perto: a conta é a mesma
        segunda = refeitas_de(precisam, perto)
        refeitas.update((vid, segunda[vid]) for vid in precisam if vid in segunda)
        refazer = perto | precisam
    return _montar_vigas(pavimento, velho, refazer, refeitas)


def _vertices_mudados(antiga, nova) -> list:
    """IU.F155: as caixas (um ponto só) dos vértices do contorno que estão numa das figuras e não na outra; sem uma
    delas, nada (a viga nova ou apagada já entra inteira pela caixa dela)."""
    if antiga is None or nova is None or antiga.contornos == nova.contornos:
        return []
    va = {q for anel in antiga.contornos for q in anel}
    vn = {q for anel in nova.contornos for q in anel}
    return [(x, y, x, y) for x, y in va ^ vn]


_FOLGA_FACES_RENTES = 0.01      # m: a `folga` de `_faces_rentes_a_laje` (o ponto de prova fora da face da viga)


def _vigas_que_tocam(figuras: dict, caixas: dict, caixa_laje, guardadas: dict | None = None) -> set:
    """IU.F153: as vigas (das `caixas`, as de agora) cuja figura guardada tem o contorno a até a folga dos pontos de
    prova de `_faces_rentes_a_laje` (mais 1 mm) da caixa do contorno da laje: só nelas um ponto de prova pode cair dentro
    da laje. Viga sem figura guardada (nova) entra. `guardadas`: as caixas das figuras já medidas, preenchido aqui."""
    guardadas = {} if guardadas is None else guardadas
    margem = _FOLGA_FACES_RENTES + 1e-3
    saida = set()
    for vid in caixas:
        f = figuras.get(vid)
        if f is None:
            saida.add(vid)
            continue
        if vid not in guardadas:
            guardadas[vid] = _caixa_dos_pontos(f.contornos)
        cx = guardadas[vid]
        if cx is not None and _caixas_cruzam(cx, caixa_laje, margem):
            saida.add(vid)
    return saida


def _so_apoios_de_vigas_que_nao_existem(antiga, nova, existentes) -> bool:
    """IU.F153 (20/12/2026): a viga mudou só na lista `apoios` e só em ids de vigas que não existem agora (apagar uma
    viga com `propagar` tira o id dela dos apoios das outras). A conta das figuras lê `Viga.apoios` só pelos ids das
    vigas da planta (`escolhidos` em `_receber_no_x`, `apoios_da_viga` e `marcas_de_apoio`, sempre `outra.id in …`):
    um id sem viga não pesa, e o que a viga que sumiu mudava nas outras fica na caixa dela, que já entra como mudada.
    Então essa mudança não põe a viga na conta (a V413 de 34 m, apoiada na V423 apagada, punha 10 vigas)."""
    if antiga is None or nova is None or antiga[0] is not nova[0] or antiga[0].__name__ != "Viga":
        return False
    ia = _indice("apoios")
    va, vn = antiga[1], nova[1]
    if len(va) != len(vn) or type(va[ia]) is not list or type(vn[ia]) is not list:
        return False
    if any(a != b for i, (a, b) in enumerate(zip(va, vn)) if i != ia):
        return False
    k = sum(1 for v in va[:ia] if type(v) is list or type(v) is dict)
    ca, cn = antiga[2], nova[2]
    if len(ca) != len(cn) or any(a != b for i, (a, b) in enumerate(zip(ca, cn)) if i != k) or antiga[3:] != nova[3:]:
        return False
    return not any(i in existentes for i in set(ca[k]) ^ set(cn[k]))


def _trechos_mexidos(antiga, nova) -> list | None:
    """IU.F118 (15/12/2026, cortar os tempos do modelador): as caixas (com a largura e a excentricidade, como
    `_caixa_da_viga`) dos pedaços do eixo que mudaram entre duas assinaturas da mesma viga, quando só os pontos
    mudaram, com o mesmo número de vértices (os trechos guardam a seção, a excentricidade e o desnível pelo índice), sem
    rampa (`dfs_fim`: o topo varia com o comprimento) e sem articulações (abscissas). None nos outros casos (a viga
    inteira conta como mudada, como antes). Motivo: o grip na ponta de uma viga comprida (OBRA-7 LAZER, 25–34 m)
    marcava a caixa da viga inteira, que cruza meia planta, e a conta por partes desistia (45 vigas, 33–48 ms)."""
    if antiga is None or nova is None or antiga[0] is not nova[0] or antiga[0].__name__ != "Viga":
        return None
    ip, idfs, iart = _indice("pontos"), _indice("dfs_fim"), _indice("articulacoes")
    va, vn = antiga[1], nova[1]
    if len(va) != len(vn) or va[idfs] is not None or vn[idfs] is not None or va[iart] or vn[iart]:
        return None
    if type(va[ip]) is not list or type(vn[ip]) is not list:
        return None
    if any(a != b for i, (a, b) in enumerate(zip(va, vn)) if i != ip):
        return None
    # as cópias rasas das listas e dicionários (o que a tela muda no lugar): iguais menos a dos pontos
    k = sum(1 for v in va[:ip] if type(v) is list or type(v) is dict)
    ca, cn = antiga[2], nova[2]
    if len(ca) != len(cn) or any(a != b for i, (a, b) in enumerate(zip(ca, cn)) if i != k) or antiga[3:] != nova[3:]:
        return None
    pedacos = _pedacos_mexidos(ca[k], cn[k], fechado=False)
    if not pedacos:
        return None
    trechos = [t for t in (vn[_indice("secoes_trecho")] or []) if isinstance(t, dict)]
    r = (max([float(vn[_indice("b")] or 0.0)] + [float(t.get("b", 0.0)) for t in trechos])
         + abs(float(vn[_indice("excentricidade")] or 0.0)) + max([0.0] + [abs(float(t.get("exc", 0.0))) for t in trechos]))
    return [_caixa_crescida(p, r) for p in pedacos]


def _caixa_crescida(pontos, r: float) -> tuple[float, float, float, float]:
    xs, ys = [q[0] for q in pontos], [q[1] for q in pontos]
    return (min(xs) - r, min(ys) - r, max(xs) + r, max(ys) + r)


def _indice(nome: str) -> int:
    """Posição do campo `nome` da Viga nos valores da assinatura (os campos menos `revisao`)."""
    i = _INDICES_VIGA.get(nome)
    if i is None:
        from dataclasses import fields as _fields
        from estructo.modelo.elementos import Viga
        i = _INDICES_VIGA[nome] = [f.name for f in _fields(Viga) if f.name != "revisao"].index(nome)
    return i


_INDICES_VIGA: dict = {}


def _pedacos_mexidos(antigos, novos, fechado: bool) -> list | None:
    """IU.F118: os pedaços (listas de pontos; a caixa de cada um cobre o que mudou ali) em que a linha (ou o anel, com
    `fechado`) de pontos `novos` difere de `antigos`, lado a lado (o lado i liga o ponto i ao seguinte). Lado igual não
    entra; lado que só cresceu ou encurtou na mesma reta e no mesmo sentido entra só com o pedaço ganho ou perdido; os
    outros entram com as quatro pontas (a caixa cobre a faixa varrida entre o lado antigo e o novo). None quando o
    número de pontos muda (sem correspondência lado a lado)."""
    a_pts = [(float(x), float(y)) for x, y in antigos]
    n_pts = [(float(x), float(y)) for x, y in novos]
    if len(a_pts) != len(n_pts) or len(n_pts) < 2:
        return None
    n = len(n_pts)
    lados = n if fechado else n - 1
    if not fechado and any(math.dist(p, q) <= 1e-9 for pts in (a_pts, n_pts) for p, q in zip(pts, pts[1:])):
        return None                 # trecho sem comprimento sai das faixas e desloca os índices: a viga inteira
    saida: list = []
    for i in range(lados):
        j = (i + 1) % n
        a0, a1, n0, n1 = a_pts[i], a_pts[j], n_pts[i], n_pts[j]
        if a0 == n0 and a1 == n1:
            continue
        pedacos = _pedacos_do_lado(a0, a1, n0, n1)
        saida += pedacos
        if not fechado and len(pedacos) == 1 and len(pedacos[0]) == 4:
            # o lado mudou de direção: a esquadria dos lados vizinhos (`faixas_da_polilinha`) muda neles inteiros
            for k in (i - 1, i + 1):
                if 0 <= k < lados:
                    saida.append([a_pts[k], a_pts[k + 1], n_pts[k], n_pts[k + 1]])
    return saida


def _pedacos_do_lado(a0, a1, n0, n1) -> list:
    dx, dy = a1[0] - a0[0], a1[1] - a0[1]
    ex, ey = n1[0] - n0[0], n1[1] - n0[1]
    la, ln = math.hypot(dx, dy), math.hypot(ex, ey)
    inteiro = [[a0, a1, n0, n1]]
    if la < 1e-9 or ln < 1e-9:
        return inteiro
    # IU.F155 (20/12/2026): só o lado na horizontal ou na vertical, antes e depois, fica com a direção exata ao
    # esticar ou encurtar. No inclinado, a direção refeita com o comprimento novo muda no último algarismo, e o que se lê
    # dela longe da ponta mexida muda junto (OBRA-2 COBERTURA: o grip na V111 inclinada mudou o ângulo do apoio dela na
    # V143, 1,123302714075443 × …4153, a 6 m da ponta; OBRA-1 TÉRREO: o canto da outra ponta da V25): o lado inteiro
    if not ((dx == 0.0 and ex == 0.0) or (dy == 0.0 and ey == 0.0)):
        return inteiro
    ux, uy = dx / la, dy / la
    tol = 1e-9 * max(1.0, la, ln)
    # mesma reta: as duas pontas do lado novo sobre a reta do antigo, no mesmo sentido
    if (abs((n0[0] - a0[0]) * uy - (n0[1] - a0[1]) * ux) > tol or abs((n1[0] - a0[0]) * uy - (n1[1] - a0[1]) * ux) > tol
            or ex * ux + ey * uy <= 0.0):
        return inteiro
    s0 = (n0[0] - a0[0]) * ux + (n0[1] - a0[1]) * uy
    s1 = (n1[0] - a0[0]) * ux + (n1[1] - a0[1]) * uy
    saida = []
    for p, q in ((min(0.0, s0), max(0.0, s0)), (min(la, s1), max(la, s1))):
        if q > p:
            saida.append([(a0[0] + ux * p, a0[1] + uy * p), (a0[0] + ux * q, a0[1] + uy * q)])
    return saida


def _leitura_da_laje(pavimento, laje):
    """IU.F118: o que as vigas da planta leem da laje (o item dela em `_fundos_das_lajes`: contorno, fundo e se tem
    nervuras), ou None quando ela não entra lá."""
    from estructo.modelo import pavimento_tipo as pt
    lj = pt.ler(laje, pavimento.id, 1)
    if getattr(lj, "sem_contorno", False) or len(lj.contorno) < 3:
        return None
    return (tuple(tuple(q) for q in lj.contorno), -_rebaixo_total(pavimento, lj) - float(lj.espessura),
            getattr(lj, "tipo", "Maciça") != "Maciça")   # nervurada ou treliçada (NERV … ENCH do LDF)


def _montar_vigas(pavimento, velho: _VigasGuardadas, refazer: set, refeitas: dict) -> list[Figura]:
    saida = []
    for v in pavimento.vigas:
        f = refeitas.get(v.id) if v.id in refazer else velho.figuras.get(v.id)
        if v.id in refazer or v.id in velho.figuras:
            if f is not None:
                saida.append(f)
        elif v.id in refeitas:                    # viga nova longe de tudo (não deveria acontecer: está em `mudou`)
            saida.append(refeitas[v.id])
    return saida


# MS.5b (12/12/2026, modelador sem travar): as vigas da planta vizinha (esmaecidas) só leem a própria planta (id,
# vigas, lajes e níveis auxiliares) e a camada; ficam guardadas por esses valores (`assinaturas`): mover um pilar
# refazia também as vigas da planta de baixo (40 ms no OBRA-7). Figuras congeladas: podem ser devolvidas de novo.
_MEMO_VIGAS_VIZINHAS = None


def _figuras_vigas_pelo_valor(pavimento, camada: str) -> list[Figura]:
    global _MEMO_VIGAS_VIZINHAS
    from estructo.modelo.assinaturas import MemoPeloValor, assinaturas
    if _MEMO_VIGAS_VIZINHAS is None:
        _MEMO_VIGAS_VIZINHAS = MemoPeloValor()
    chave = (pavimento.id, camada, assinaturas(pavimento.vigas), assinaturas(pavimento.lajes),
             assinaturas(pavimento.niveis_auxiliares))
    achou, figuras = _MEMO_VIGAS_VIZINHAS.achar((pavimento.id, camada), chave)
    if not achou:
        figuras = _figuras_vigas(pavimento, camada)
        _MEMO_VIGAS_VIZINHAS.guardar((pavimento.id, camada), chave, figuras)
    return list(figuras)


def _receber_no_x(vigas_pav, pilares: Sequence[Figura], escolhidos: dict[str, set[str]]) -> None:
    """D-991: no cruzamento em X fora de pilar, sem escolha entre as duas vigas, a viga que `recebe_no_x` aponta entra
    como apoio da outra em `escolhidos` (o símbolo, os vãos e a marca «*» seguem dela). Vigas iguais ficam como estão."""
    lista = [v for v in vigas_pav if len(v.pontos) >= 2]
    caixas = [_caixa_eixo(v.pontos) for v in lista]
    for i, a in enumerate(lista):
        for j in range(i + 1, len(lista)):
            b = lista[j]
            if not _caixas_tocam(caixas[i], caixas[j]):
                continue
            if b.id in escolhidos.get(a.id, ()) or a.id in escolhidos.get(b.id, ()):
                continue
            achado = ponto_de_encontro(a.pontos, b.pontos)
            if achado is None or achado[1] != "X" or _no_pilar(achado[0], pilares):
                continue
            quem = recebe_no_x(a, b)
            if quem is not None:
                apoiada, recebe = (b, a) if quem == a.id else (a, b)
                escolhidos.setdefault(apoiada.id, set()).add(recebe.id)


def ponto_de_encontro(a: Sequence[Ponto], b: Sequence[Ponto], tol: float = 1e-3) -> tuple[Ponto, str] | None:
    """Onde os eixos a e b se encontram e como (J.2c): ponta com ponta "L", ponta no meio do outro "T", cruzamento
    "X". None se não se tocam."""
    if len(a) < 2 or len(b) < 2:
        return None
    for p in (a[0], a[-1]):
        for q in (b[0], b[-1]):
            if math.dist(p, q) <= tol:
                return (p, "L")
    for p in (a[0], a[-1]):
        if _no_eixo(p, b, tol) is not None:
            return (p, "T")
    for q in (b[0], b[-1]):
        if _no_eixo(q, a, tol) is not None:
            return (q, "T")
    for c, d in zip(a, a[1:]):
        for e, f in zip(b, b[1:]):
            x = _cruzamento(c, d, e, f)
            if x is not None:
                return (x, "X")
    return None


@functools.lru_cache(maxsize=4096)
def _caixa_contorno(contorno: tuple) -> tuple[float, float, float, float]:
    xs, ys = [c[0] for c in contorno], [c[1] for c in contorno]
    return min(xs) - 1e-6, min(ys) - 1e-6, max(xs) + 1e-6, max(ys) + 1e-6


def _caixas_dos_pilares(pilares: Sequence[Figura]) -> list:
    """(figura, caixas de `_caixa_contorno` da seção e da de baixo) de cada pilar, na ordem (`_pilares_perto`)."""
    return [(f, [_caixa_contorno(tuple(c)) for c in (f.contornos[0], f.contorno_abaixo) if c]) for f in pilares]


def _pilares_perto(cx, pilares: Sequence[Figura], caixas: list | None = None) -> list[Figura]:
    """Os pilares (na ordem) com a seção ou a de baixo na caixa `cx`; `caixas` = `_caixas_dos_pilares(pilares)` já
    feitas (MS.5c, 12/12/2026: cada viga refazia as caixas de todos os pilares)."""
    if caixas is None:
        caixas = _caixas_dos_pilares(pilares)
    return [f for f, cs in caixas if any(_caixas_tocam(cx, c) for c in cs)]


def _dentro(p: Ponto, contorno) -> bool:
    """Ponto dentro ou na borda; a caixa descarta antes o que está longe (latência do G05A, J.7)."""
    if not contorno:
        return False
    c = _caixa_contorno(tuple(contorno))
    if not (c[0] <= p[0] <= c[2] and c[1] <= p[1] <= c[3]):
        return False
    return pg.ponto_no_poligono(p, contorno) != pg.FORA


def _no_pilar(p: Ponto, pilares: Sequence[Figura]) -> bool:
    return any(_dentro(p, f.contornos[0]) or (f.contorno_abaixo and _dentro(p, f.contorno_abaixo)) for f in pilares)


def _caixa_eixo(eixo: Sequence[Ponto], folga: float = 0.01) -> tuple[float, float, float, float]:
    xs, ys = [p[0] for p in eixo], [p[1] for p in eixo]
    return min(xs) - folga, min(ys) - folga, max(xs) + folga, max(ys) + folga


def _caixas_tocam(a, b) -> bool:
    return a[0] <= b[2] and b[0] <= a[2] and a[1] <= b[3] and b[1] <= a[3]


# MS.2 (11/12/2026): folga da triagem dos encontros de eixos pela caixa. `ponto_de_encontro` e `_no_eixo` só acham
# ponto a até 1e-3 de um eixo (o cruzamento cai dentro dos dois trechos): eixos com as caixas mais longe que isso não
# se encontram, e a conta deles pode ficar de fora sem mudar a resposta
FOLGA_ENCONTRO = 1e-3 + 1e-6


@functools.lru_cache(maxsize=8192)
def _caixa_do_eixo_guardada(eixo: tuple) -> tuple[float, float, float, float]:
    return _caixa_eixo(eixo, FOLGA_ENCONTRO)


def _eixos_perto(viga: Figura, vigas: Sequence[Figura]) -> list[Figura]:
    """As vigas de `vigas` (na mesma ordem) cujo eixo pode tocar o da `viga` (caixas com `FOLGA_ENCONTRO`)."""
    if len(viga.eixo) < 2:
        return list(vigas)
    cx = _caixa_do_eixo_guardada(tuple(viga.eixo))
    return [o for o in vigas if len(o.eixo) < 2 or _caixas_tocam(cx, _caixa_do_eixo_guardada(tuple(o.eixo)))]


def encontros_de_vigas(vigas: Sequence[Figura], pilares: Sequence[Figura]) -> list[tuple[Ponto, str, str, str]]:
    """Encontros de vigas sem pilar no pavimento ativo (J.2c, resposta à D-30): (ponto, id_a, id_b, "L"/"T"/"X")."""
    ativas = [f for f in vigas if f.camada == "ativo" and f.tipo == "Viga" and len(f.eixo) >= 2]
    caixas = [_caixa_eixo(f.eixo) for f in ativas]
    saida = []
    for i, a in enumerate(ativas):
        for j in range(i + 1, len(ativas)):
            b = ativas[j]
            if not _caixas_tocam(caixas[i], caixas[j]):     # pré-filtro: eixos longe não se encontram
                continue
            achado = ponto_de_encontro(a.eixo, b.eixo)
            if achado is not None and not _no_pilar(achado[0], pilares):
                saida.append((achado[0], a.elemento_id, b.elemento_id, achado[1]))
    return saida


def _angulo_no_ponto(eixo: Sequence[Ponto], p: Ponto) -> float:
    """Ângulo (graus) do trecho do eixo que passa em p (o primeiro, se p é vértice)."""
    for a, b in zip(eixo, eixo[1:]):
        if pg.distancia_ponto_segmento(p, a, b) <= 1e-3:
            return math.degrees(math.atan2(b[1] - a[1], b[0] - a[0]))
    return 0.0


def _no_eixo(p: Ponto, eixo: Sequence[Ponto], tol: float) -> tuple[float, float] | None:
    """(distância às pontas, ângulo do trecho em graus) se p está no eixo; None se não está."""
    for a, b in zip(eixo, eixo[1:]):
        if pg.distancia_ponto_segmento(p, a, b) <= tol:
            return min(math.dist(p, eixo[0]), math.dist(p, eixo[-1])), math.degrees(math.atan2(b[1] - a[1], b[0] - a[0]))
    return None


def apoios_da_viga(viga: Figura, vigas: Sequence[Figura], pilares: Sequence[Figura],
                   escolhidos: dict[str, set[str]] | None = None, faces: Sequence[Ponto] = (),
                   caixas: list | None = None) -> tuple:
    """Onde a viga se apoia, para o símbolo da planta (exemplo do TQS do Eng. Rodrigo, 09/11/2026): triângulo no
    pilar e barra na viga que recebe. Hipótese D-30, pela geometria (os apoios por ID entram com o lançamento, J.2):
    - vértice do eixo dentro de um pilar da planta → apoio no pilar;
    - ponta do eixo sobre o eixo de outra viga, longe das pontas dela (encontro em T) → apoio nessa viga; encontro
      de pontas (canto em L) ou cruzamento sem ponta ficam sem apoio (quem recebe quem não está definido; o "*"
      do desenho sai em `marcas_de_apoio`, J.15b).
    J.2c (resposta à D-30): `escolhidos` = id → apoios definidos pelo usuário (`Viga.apoios`). Entre duas vigas com
    escolha (uma lista a outra), vale a escolha, em qualquer encontro (L, T ou X); sem escolha, a proposta acima."""
    escolhidos = escolhidos or {}
    meus = escolhidos.get(viga.elemento_id, set())
    saida = []
    pontas = (viga.eixo[0], viga.eixo[-1]) if viga.eixo else ()
    if viga.eixo:            # todo ponto testado abaixo está no eixo: só os pilares perto dele contam (J.7)
        pilares = _pilares_perto(_caixa_eixo(viga.eixo, 1e-3), pilares, caixas)
    for p in viga.eixo:
        if _no_pilar(p, pilares):
            saida.append(("pilar", p, 0.0))
    pontas_no_pilar = [p for p in pontas if _no_pilar(p, pilares)]
    pontas_livres = [p for p in pontas if not any(p is q for q in pontas_no_pilar)]
    for q in faces:                    # ponta encostada na face do pilar, com o eixo fora dele (10/11/2026 09h17)
        if not any(math.dist(q, p) <= 0.05 for p in pontas_no_pilar) and not any(
                math.dist(q, x[1]) <= 1e-6 for x in saida):
            saida.append(("pilar", q, 0.0))
    for outra in _eixos_perto(viga, vigas):            # MS.2: as longe não se encontram com esta
        if outra.elemento_id == viga.elemento_id or len(outra.eixo) < 2 or len(viga.eixo) < 2:
            continue
        if outra.elemento_id in meus:                                   # escolha: esta apoia na outra
            achado = ponto_de_encontro(viga.eixo, outra.eixo)
            if achado is not None and not _no_pilar(achado[0], pilares):
                saida.append(("viga", achado[0], _angulo_no_ponto(outra.eixo, achado[0])))
            continue
        if viga.elemento_id in escolhidos.get(outra.elemento_id, set()):
            continue                                                    # escolha: a outra apoia nesta
        for p in pontas_livres:
            achado = _no_eixo(p, outra.eixo, 1e-3)
            if achado is not None and achado[0] > 1e-3:
                saida.append(("viga", p, achado[1]))
                break
    return tuple(saida)


def marcas_de_apoio(viga: Figura, vigas: Sequence[Figura], pilares: Sequence[Figura],
                    escolhidos: dict[str, set[str]] | None = None,
                    caixas: list | None = None) -> tuple[tuple[str, Ponto], ...]:
    """Marcas só de desenho, fora dos apoios estruturais (J.15b, convenção do TQS, pedidos de 11/11/2026 01h45 e
    01h52): "livre" na ponta que não toca pilar, apoio nem outra viga (só o círculo); "indefinido" ("*") no encontro
    de vigas em L ou X sem escolha de quem apoia em quem, fora de pilar, uma vez por par (na viga de menor id).
    `viga.apoios` já calculado (apoios_da_viga)."""
    escolhidos = escolhidos or {}
    meus = escolhidos.get(viga.elemento_id, set())
    saida: list[tuple[str, Ponto]] = []
    if len(viga.eixo) < 2:
        return ()
    pilares = _pilares_perto(_caixa_eixo(viga.eixo, 1e-3), pilares, caixas)
    perto = _eixos_perto(viga, vigas)                  # MS.2: as longe não tocam as pontas nem o eixo desta
    for p in (viga.eixo[0], viga.eixo[-1]):
        if _no_pilar(p, pilares) or any(math.dist(p, x[1]) <= 0.10 for x in viga.apoios):
            continue
        if any(o.elemento_id != viga.elemento_id and len(o.eixo) > 1 and _no_eixo(p, o.eixo, 1e-3) is not None
               for o in perto):
            continue
        saida.append(("livre", p))
    for outra in perto:
        if (outra.elemento_id <= viga.elemento_id or len(outra.eixo) < 2
                or outra.elemento_id in meus or viga.elemento_id in escolhidos.get(outra.elemento_id, set())):
            continue
        achado = ponto_de_encontro(viga.eixo, outra.eixo)
        if achado is not None and achado[1] in ("L", "X") and not _no_pilar(achado[0], pilares):
            saida.append(("indefinido", achado[0]))
    return tuple(saida)


def referencias_de_snap(figuras: Iterable[Figura]) -> snaps.Referencias:
    """Pontos e segmentos das figuras do pavimento ativo (os vizinhos não dão snap).

    IU.F103 (15/12/2026): a parte de cada figura (pontos com a chave de `snaps._sem_repetidos`, segmentos, eixos,
    polígonos e inserções em float) fica guardada pela figura (a figura que não mudou volta a mesma do redesenho por
    partes); depois de um comando só as refeitas são convertidas, e a soma tira os repetidos como `snaps.referencias`.
    O resultado é o de `_referencias_de_snap_inteiras` (OBRA-7, no programa: 24 → 4 ms por comando).

    IU.F111 (15/12/2026): a parte guarda também as matrizes da triagem do cursor (pontos, segmentos, médios e centros
    geométricos), e as referências saem com elas montadas por junção (`Referencias.matriz`, `medios`, `centroides` e as
    caixas de `_perto`). Antes o 1º movimento ou clique depois de cada comando as refazia das ~14 mil tuplas das
    cubetas (LAZER da OBRA-7: ~45 ms no snap do clique). Os valores são os mesmos da conta preguiçosa.

    IU.F139 (19/12/2026, o 1º movimento depois de um comando): o bloco guardado da laje é reconhecido pelas figuras
    (comparadas em C), sem ler o id de cada cubeta, e entra na soma com uma passada só pelos pontos (`_SomaSnap.bloco`).
    LAZER da OBRA-7 (3.284 cubetas): ~5,6 → ~2,5 ms."""
    figuras = list(figuras)
    try:
        return _referencias_de_snap(figuras, True)
    except _BlocoRepetido:          # um bloco tinha ponto já visto (fica marcado): a soma de novo, sem o atalho
        return _referencias_de_snap(figuras, False)


class _BlocoRepetido(Exception):
    """`_SomaSnap.bloco`: o bloco tinha ponto já visto e a soma rápida já mexeu nos vistos (a conta recomeça)."""


def _referencias_de_snap(figuras, atalho: bool) -> snaps.Referencias:
    s = _SomaSnap()
    s.atalho = atalho
    ativos = [f for f in figuras if f.camada == "ativo"]
    n = len(ativos)
    i = 0
    blocos = _MEMO_BLOCOS_SNAP
    while i < n:
        f = ativos[i]
        if f.tipo != "Cubeta":
            s.parte(_parte_guardada(f))
            i += 1
            continue
        # IU.F116: as cubetas seguidas de uma laje são somadas num bloco, guardado enquanto as figuras são as mesmas
        laje = f.elemento_id.partition("#")[0]
        achado = blocos.get(laje)
        if achado is not None:      # IU.F139: as mesmas figuras do bloco guardado, e a sequência da laje acaba nelas
            fim = i + len(achado[0])
            if (fim <= n and all(map(operator.is_, achado[0], ativos[i:fim]))
                    and not (fim < n and ativos[fim].tipo == "Cubeta"
                             and ativos[fim].elemento_id.partition("#")[0] == laje)):
                s.bloco(achado[1])
                i = fim
                continue
        j = i + 1
        while j < n and ativos[j].tipo == "Cubeta" and ativos[j].elemento_id.partition("#")[0] == laje:
            j += 1
        s.bloco(_bloco_guardado(laje, ativos[i:j]))
        i = j
    vistos, novos, insercoes = s.vistos, s.novos, s.insercoes
    segmentos, eixos, poligonos = s.segmentos, s.eixos, s.poligonos
    m_pontos, m_segs, medios, centroides, m_centr = s.m_pontos, s.m_segs, s.medios, s.centroides, s.m_centr
    saida = snaps.Referencias(tuple(vistos.values()), tuple(segmentos), tuple(eixos), (), (), tuple(poligonos),
                              tuple(insercoes.values()))
    object.__setattr__(saida, "_chaves", vistos)        # `snaps.somar` junta sem refazer as chaves
    snaps.guardar_matrizes(saida, np.concatenate(m_pontos)[np.asarray(novos, dtype=bool)] if m_pontos else None,
                           np.concatenate(m_segs) if m_segs else None, tuple(medios),
                           tuple(centroides), np.concatenate(m_centr) if m_centr else None)
    return saida


_MEMO_SNAP: dict = {}           # id da figura → (figura, parte); a figura guardada impede o reuso do endereço
_MAXIMO_MEMO_SNAP = 200_000
_MEMO_BLOCOS_SNAP: dict = {}    # laje → (figuras do bloco, soma do bloco)
_MAXIMO_BLOCOS_SNAP = 4_000


def _parte_guardada(f: Figura) -> tuple:
    memo = _MEMO_SNAP
    achado = memo.get(id(f))
    if achado is None or achado[0] is not f:
        achado = (f, _parte_de_snap(f))
        if len(memo) >= _MAXIMO_MEMO_SNAP:
            memo.clear()
        memo[id(f)] = achado
    return achado[1]


class _SomaSnap:
    """A soma das partes de snap na ordem das figuras (a conta do IU.F103/IU.F111): pontos sem repetidos (o primeiro
    fica), com a marca de novo por ponto (as linhas da matriz que ficam), e as listas e matrizes juntadas.

    IU.F116 (15/12/2026, o 1º movimento depois do comando): um bloco já somado (as cubetas de uma laje) entra de uma
    vez quando nenhum ponto dele já foi visto (a conta em C do dicionário); senão, ponto a ponto, como antes. No LAZER
    da OBRA-7 (3.284 cubetas, ~14 mil pontos, quase nenhum repetido) a soma refeita depois de cada comando levava
    ~15 ms no laço ponto a ponto."""

    def __init__(self) -> None:
        self.vistos: dict = {}
        self.novos: list = []
        self.insercoes: dict = {}
        self.segmentos: list = []
        self.eixos: list = []
        self.poligonos: list = []
        self.m_pontos: list = []
        self.m_segs: list = []
        self.medios: list = []
        self.centroides: list = []
        self.m_centr: list = []
        self.pontos_todos: list | None = None       # no bloco: todos os pontos na ordem (para o caminho ponto a ponto)
        self.repete = False                         # IU.F139: o bloco já teve ponto visto antes dele na soma
        self.atalho = False                         # IU.F139: a soma entra com os blocos numa passada
        self.insercoes_todas: list | None = None

    def parte(self, parte: tuple) -> None:
        pts, segs, eix, pols, ins, (mp, ms, med, cen, mc) = parte
        vistos, novos = self.vistos, self.novos
        for chave, q in pts:
            if chave not in vistos:
                vistos[chave] = q
                novos.append(True)
            else:
                novos.append(False)
        if self.pontos_todos is not None:
            self.pontos_todos += pts
            self.insercoes_todas += ins
        self.segmentos += segs
        self.eixos += eix
        self.poligonos += pols
        insercoes = self.insercoes
        for chave, q in ins:
            if chave not in insercoes:
                insercoes[chave] = q
        if pts:
            self.m_pontos.append(mp)
        if segs:
            self.m_segs.append(ms)
            self.medios += med
        if cen:
            self.centroides += cen
            self.m_centr.append(mc)

    def bloco(self, b: "_SomaSnap") -> None:
        if self.atalho and not b.repete:
            # IU.F139: sem ponto já visto (o comum), uma passada: o tamanho diz se algum ponto já estava; se estava,
            # o valor dele foi trocado pelo do bloco e a soma recomeça, com o bloco marcado (ponto a ponto nele)
            vistos = self.vistos
            n0 = len(vistos)
            vistos.update(b.vistos)                 # a ordem do bloco: a 1ª ocorrência de cada ponto
            if len(vistos) != n0 + len(b.vistos):
                b.repete = True
                raise _BlocoRepetido
            self.novos += b.novos
        elif self.vistos.keys().isdisjoint(b.vistos):
            self.vistos.update(b.vistos)            # a ordem do bloco: a 1ª ocorrência de cada ponto
            self.novos += b.novos
        else:
            vistos, novos = self.vistos, self.novos
            for chave, q in b.pontos_todos:
                if chave not in vistos:
                    vistos[chave] = q
                    novos.append(True)
                else:
                    novos.append(False)
        if self.insercoes.keys().isdisjoint(b.insercoes):
            self.insercoes.update(b.insercoes)
        else:
            for chave, q in b.insercoes_todas:
                if chave not in self.insercoes:
                    self.insercoes[chave] = q
        self.segmentos += b.segmentos
        self.eixos += b.eixos
        self.poligonos += b.poligonos
        self.m_pontos += b.m_pontos
        self.m_segs += b.m_segs
        self.medios += b.medios
        self.centroides += b.centroides
        self.m_centr += b.m_centr


def _bloco_guardado(chave: str, figuras: list) -> _SomaSnap:
    import operator
    achado = _MEMO_BLOCOS_SNAP.get(chave)
    if achado is not None and len(achado[0]) == len(figuras) and all(map(operator.is_, achado[0], figuras)):
        return achado[1]
    b = _SomaSnap()
    b.pontos_todos, b.insercoes_todas = [], []
    for f in figuras:
        b.parte(_parte_guardada(f))
    if b.m_pontos:                                  # o bloco entra como uma matriz só de cada tipo
        b.m_pontos = [np.concatenate(b.m_pontos)]
    if b.m_segs:
        b.m_segs = [np.concatenate(b.m_segs)]
    if b.m_centr:
        b.m_centr = [np.concatenate(b.m_centr)]
    if len(_MEMO_BLOCOS_SNAP) >= _MAXIMO_BLOCOS_SNAP:
        _MEMO_BLOCOS_SNAP.clear()
    _MEMO_BLOCOS_SNAP[chave] = (tuple(figuras), b)
    return b


def _chave_snap(q) -> tuple:
    p = snaps._p(q)
    return (round(p[0], 9), round(p[1], 9)), p


def _parte_de_snap(f: Figura) -> tuple:
    pontos: list = []
    segmentos: list = []
    eixos: list = []
    poligonos: list = []
    insercoes: list = []
    for anel in f.contornos + f.furos + ((f.contorno_abaixo,) if f.contorno_abaixo else ()):
        pontos += anel
        segmentos += list(zip(anel, anel[1:] + anel[:1]))
    if f.tipo != "Viga":        # J.19: Centro geométrico (o da viga cai fora dela e tiraria a ponta do eixo)
        poligonos += [anel for anel in f.contornos if len(anel) >= 3]
    if f.tipo == "Pilar":
        insercoes += f.eixo                   # J.19: o ponto de inserção do pilar é a captura Inserção
    else:
        pontos += f.eixo
        segmentos += list(zip(f.eixo, f.eixo[1:]))
        if f.tipo == "Viga":
            eixos += list(zip(f.eixo, f.eixo[1:]))
    p = snaps._p
    chaves = tuple(map(_chave_snap, pontos))
    segs = tuple((p(a), p(b)) for a, b in segmentos)
    pols = tuple(tuple(p(q) for q in anel) for anel in poligonos)
    # IU.F111: as matrizes da triagem do cursor (as mesmas contas de `snaps.Referencias`, por figura)
    cen = tuple(c for c in map(snaps.centroide, pols) if c is not None)
    matrizes = (np.asarray([q for _c, q in chaves], dtype=float).reshape(-1, 2),
                np.asarray(segs, dtype=float).reshape(-1, 4),
                tuple(((a[0] + b[0]) / 2, (a[1] + b[1]) / 2) for a, b in segs),
                cen, np.asarray(cen, dtype=float).reshape(-1, 2))
    return (chaves, segs, tuple((p(a), p(b)) for a, b in eixos), pols, tuple(map(_chave_snap, insercoes)), matrizes)


def _referencias_de_snap_inteiras(figuras: Iterable[Figura]) -> snaps.Referencias:
    """A conta de antes do IU.F103 (oráculo dos testes)."""
    pontos: list[Ponto] = []
    segmentos: list[tuple[Ponto, Ponto]] = []
    eixos: list[tuple[Ponto, Ponto]] = []
    poligonos: list[tuple[Ponto, ...]] = []
    insercoes: list[Ponto] = []
    for f in figuras:
        if f.camada != "ativo":
            continue
        for anel in f.contornos + f.furos + ((f.contorno_abaixo,) if f.contorno_abaixo else ()):
            pontos += anel
            segmentos += list(zip(anel, anel[1:] + anel[:1]))
        if f.tipo != "Viga":        # J.19: Centro geométrico (o da viga cai fora dela e tiraria a ponta do eixo)
            poligonos += [anel for anel in f.contornos if len(anel) >= 3]
        if f.tipo == "Pilar":
            insercoes += f.eixo                   # J.19: o ponto de inserção do pilar é a captura Inserção
            continue
        pontos += f.eixo
        segmentos += list(zip(f.eixo, f.eixo[1:]))
        if f.tipo == "Viga":
            eixos += list(zip(f.eixo, f.eixo[1:]))
    return snaps.referencias(pontos, segmentos, eixos, poligonos=poligonos, insercoes=insercoes)


# IU.F124 (16/12/2026, cortar os tempos do modelador): as figuras do ativo de cada tipo, para a lista de figuras da vez.
# O redesenho da planta passava por todas as ~3.500 figuras do LAZER da OBRA-7 (quase todas cubetas) em cada conta que só
# lê vigas, pilares ou lajes (vazios, cargas, apoios das lajes, seleção): ~0,3 ms por passada, várias por comando. A
# lista de figuras não muda depois de montada; a guarda confere o objeto, o tamanho e as pontas.
_INDICE_ATIVAS: list = []


def _indice_das_ativas(figuras) -> list:
    g = _INDICE_ATIVAS
    n = len(figuras)
    if g and g[0] is figuras and g[1] == n and (n == 0 or (g[2] is figuras[0] and g[3] is figuras[-1])):
        return g
    por: dict = {}
    for k, f in enumerate(figuras):
        if f.camada == "ativo":
            par = por.get(f.tipo)
            if par is None:
                par = por[f.tipo] = ([], [])
            par[0].append(k)
            par[1].append(f)
    g[:] = [figuras, n, figuras[0] if n else None, figuras[-1] if n else None, por, {}, {}]
    return g


def figuras_ativas(figuras: Sequence[Figura], tipos: tuple[str, ...]) -> tuple[Figura, ...]:
    """As figuras do pavimento ativo (`camada == "ativo"`) dos `tipos`, na ordem de `figuras` (o mesmo que
    `tuple(f for f in figuras if f.camada == "ativo" and f.tipo in tipos)`)."""
    g = _indice_das_ativas(figuras)
    combinadas = g[5]
    achado = combinadas.get(tipos)
    if achado is None:
        pares = [g[4][t] for t in dict.fromkeys(tipos) if t in g[4]]
        if not pares:
            achado = ()
        elif len(pares) == 1:
            achado = tuple(pares[0][1])
        else:
            achado = tuple(f for _k, f in sorted((par for p in pares for par in zip(*p)), key=lambda par: par[0]))
        combinadas[tipos] = achado
    return achado


def elementos_ativos(figuras: Sequence[Figura], tipo: str) -> frozenset:
    """Os ids dos elementos das figuras do ativo do `tipo` (pelo índice de `figuras_ativas`)."""
    g = _indice_das_ativas(figuras)
    achado = g[6].get(tipo)
    if achado is None:
        par = g[4].get(tipo)
        achado = g[6][tipo] = frozenset(map(_ELEMENTO_ID, par[1])) if par else frozenset()
    return achado


def tipos_ativos(figuras: Sequence[Figura]) -> tuple[str, ...]:
    """Os tipos com alguma figura no pavimento ativo (pelo índice de `figuras_ativas`)."""
    return tuple(_indice_das_ativas(figuras)[4])


_ELEMENTO_ID = operator.attrgetter("elemento_id")


# IU.F121 (15/12/2026): caixa de cada figura (imutável) guardada pelo objeto, {id: (figura, caixa)}; a figura guardada
# impede que o endereço seja reaproveitado. A planta a cada comando pedia os pontos das ~3.500 figuras do LAZER (OBRA-7)
_CAIXAS_DAS_FIGURAS: dict = {}
_MAXIMO_CAIXAS = 100_000
_PRIMEIRO, _SEGUNDO, _TERCEIRO, _QUARTO = (operator.itemgetter(k) for k in range(4))


def caixa(figuras: Sequence[Figura]) -> tuple[float, float, float, float] | None:
    """(xmin, ymin, xmax, ymax) de todas as figuras (dos pontos dos contornos)."""
    guardadas = _CAIXAS_DAS_FIGURAS
    # IU.F125 (16/12/2026): todas já guardadas (o comando refaz poucas): as procuras, a conferência do objeto e o mínimo
    # e o máximo sem laço em Python (~3.500 figuras no LAZER da OBRA-7, ~2 ms a cada redesenho). Senão, o laço de sempre
    achados = list(map(guardadas.get, map(id, figuras)))
    if None not in achados and all(map(operator.is_, map(_PRIMEIRO, achados), figuras)):
        caixas = list(filter(None, map(_SEGUNDO, achados)))
        if not caixas:
            return None
        return (min(map(_PRIMEIRO, caixas)), min(map(_SEGUNDO, caixas)), max(map(_TERCEIRO, caixas)),
                max(map(_QUARTO, caixas)))
    caixas = []
    for f in figuras:
        g = guardadas.get(id(f))
        if g is None or g[0] is not f:
            pts = [p for anel in f.contornos for p in anel]
            c = ((min(p[0] for p in pts), min(p[1] for p in pts), max(p[0] for p in pts), max(p[1] for p in pts))
                 if pts else None)
            if len(guardadas) >= _MAXIMO_CAIXAS:
                guardadas.clear()
            guardadas[id(f)] = (f, c)
        else:
            c = g[1]
        if c is not None:
            caixas.append(c)
    if not caixas:
        return None
    return (min(c[0] for c in caixas), min(c[1] for c in caixas), max(c[2] for c in caixas), max(c[3] for c in caixas))


def passo_grade(metros_por_pixel: float, minimo_px: float = 24.0) -> float:
    """Menor passo da série 1, 2, 5 × 10ⁿ (m) com pelo menos `minimo_px` pixels entre as linhas da grade."""
    if not metros_por_pixel > 0:
        raise ValueError("escala inválida")
    alvo = metros_por_pixel * minimo_px
    n = math.floor(math.log10(alvo))
    for k in (n, n + 1):
        for m in (1, 2, 5):
            passo = m * 10.0 ** k
            if passo >= alvo * (1 - 1e-12):
                return passo
    return 10.0 ** (n + 2)


ESCALAS = (20, 25, 50, 75, 100, 125, 200, 250, 500, 1000)   # denominadores usuais de planta de fôrmas (1:N)
ESCALA_VISTA_PADRAO = 50.0     # 1:50, a usual das fôrmas (hipótese D-32; a folha pode trocar a escala da vista)
# Altura das maiúsculas no papel (mm), pela planta de fôrmas 1:50 do escritório do Eng. Rodrigo (DXF do TQS enviado em
# 09/11/2026, alturas medidas no desenho ÷ 50): título do elemento 3,2; seção e espessura 2,4; nível 2,5; cotas 2,0;
# títulos de eixo 4,0.
# marca de nível automática da laje (10/11/2026): este tanto de papel abaixo do ponto do título
MARCA_NIVEL_ABAIXO_MM = 9.0
MARCA_NIVEL_ACIMA_MM = 8.5     # do ponto do título à marca em cima dele (patamar de rampa, `marca_acima_no_patamar`)
# pedido de 11/11/2026 09h22: com desnível, a marca automática fica este tanto abaixo do círculo (cabe o texto do nível,
# 2,5 mm, em cima do traço, com 1 mm de folga)
MARCA_NIVEL_FOLGA_CIRCULO_MM = 6.0
# mm de papel: o tanto que a seção de viga levada para o outro lado pode ficar fora da estrutura da planta
MARGEM_SECAO_FORA_MM = 5.0
# mm de papel: o círculo do desnível que não cabe no trecho da viga anda no máximo isto para fora dele
ALCANCE_CIRCULO_FORA_MM = 20.0
# mm de papel: e fica encostado na viga, a no máximo isto da caixa dela
FOLGA_CIRCULO_FORA_MM = 3.0
# o símbolo da marca de nível (círculo com cruz) desce este tanto de papel abaixo do traço
ALTURA_SIMBOLO_NIVEL_MM = 3.5
FOLGA_TITULO_PILAR_SECAO_CURTA_MM = 1.0   # seção de viga levada ao outro lado num vão curto (V404 do Ático)


def rotulo_da_viga_cabe(viga: Figura, pilares: Sequence[Figura], inicio: float, comprimento: float,
                        tol: float = 1e-3) -> tuple[bool, float]:
    """O título inteiro da viga («V403 19/50 (−150)», `comprimento` m ao longo do texto, começando `inicio` m antes
    ou depois do ponto do título) cabe no trecho livre dela? Pedido da fôrma do Ático da OBRA-3 R02 (10/12/2026): na
    V403 de 1,23 m entre o P11 e o P12 o título passava por cima do pilar e do círculo da V408; o TQS (entrega 029)
    põe a seção do outro lado da viga. Não cabe quando um pilar corta a faixa da viga no trecho do texto ou quando a
    viga acaba antes do fim dele. Devolve (cabe, largura da viga na faixa do título, m)."""
    if not viga.contornos:
        return True, 0.0
    ang = math.radians(viga.angulo_rotulo or 0.0)
    u, n = (math.cos(ang), math.sin(ang)), (-math.sin(ang), math.cos(ang))
    x0, y0 = viga.posicao_rotulo
    t0, t1 = inicio, inicio + comprimento

    def tn(p):
        return (p[0] - x0) * u[0] + (p[1] - y0) * u[1], (p[0] - x0) * n[0] + (p[1] - y0) * n[1]

    pts = [tn(p) for anel in viga.contornos for p in anel]
    # a largura na faixa do título: a face de baixo é o primeiro cruzamento do contorno abaixo do ponto, na normal
    # pelo meio do texto (os cantos da viga reta ficam nas pontas, longe do texto)
    tm = (t0 + t1) / 2
    cortes = []
    for anel in viga.contornos:
        q = [tn(p) for p in anel]
        for (a1, b1), (a2, b2) in zip(q, q[1:] + q[:1]):
            if (a1 - tm) * (a2 - tm) <= 0 and abs(a2 - a1) > 1e-12:
                b = b1 + (b2 - b1) * (tm - a1) / (a2 - a1)
                if b < -tol:
                    cortes.append(b)
    largura = -max(cortes) if cortes else 0.0
    faixa = [(a, b) for a, b in pts if -largura - tol <= b <= tol]
    if not faixa or max(a for a, _b in faixa) < t1 - tol or min(a for a, _b in faixa) > t0 + tol:
        return False, largura                      # a viga acaba antes do fim do texto
    for pil in pilares:
        for anel in pil.contornos:
            q = [tn(p) for p in anel]
            amin, amax = min(a for a, _b in q), max(a for a, _b in q)
            bmin, bmax = min(b for _a, b in q), max(b for _a, b in q)
            if bmax < -largura + tol or bmin > -tol:
                continue                           # fora da faixa da viga
            if amax > t0 + 10 * tol and amin < t1 - 10 * tol:
                return False, largura
    return True, largura


def cabe_abaixo_na_laje(contorno: Sequence[Ponto], ponto: Ponto, folga: float) -> bool:
    """O traço da marca de nível no `ponto` (m) e o símbolo até `folga` (m) abaixo dele ficam dentro da laje (OBRA-3
    R02, fôrma do Ático, 10/12/2026: na L401 pequena a marca caía sobre a viga de baixo)."""
    return all(pg.ponto_no_poligono(q, contorno) == pg.DENTRO for q in (ponto, (ponto[0], ponto[1] - folga)))


SUFIXO_DIMENSAO = "#dim"                    # grip da dimensão: "<id do elemento>#dim" (10/11/2026)
# 04/12/2026 20h10 (Eng. Rodrigo: «ao aumentar a escala para 1:25, os textos ficam separados»): o deslocamento da
# dimensão levada pelo grip acompanha o tamanho do texto. Fica gravado em m do modelo na escala de referência 1:50
# (a da planta de fôrmas) e vale N/50 dele na escala 1:N; o que já estava gravado foi posto, na maioria, em 1:50
ESCALA_REFERENCIA_ROTULO = 50.0


def deslocamento_na_escala(d, denominador: float):
    """O deslocamento gravado (m em 1:50) na escala 1:N da vista; None continua None."""
    if d is None:
        return None
    f = float(denominador) / ESCALA_REFERENCIA_ROTULO
    return (d[0] * f, d[1] * f)


def deslocamento_gravado(d, denominador: float):
    """O inverso: o deslocamento na vista 1:N (m) como fica gravado (m em 1:50)."""
    f = ESCALA_REFERENCIA_ROTULO / float(denominador)
    return (d[0] * f, d[1] * f)


def figura_na_escala(f: Figura, denominador: float) -> Figura:
    """A figura com o título na vista 1:N: o deslocamento do grip do título, gravado em 1:50 e já somado em
    `posicao_rotulo`, passa a valer N/50 (como o da dimensão; título e dimensão juntos em qualquer escala, fila CD de
    05/12/2026). Sem deslocamento, ou em 1:50, a mesma figura."""
    d = f.deslocamento_titulo
    if d is None or float(denominador) == ESCALA_REFERENCIA_ROTULO:
        return f
    k = float(denominador) / ESCALA_REFERENCIA_ROTULO - 1.0
    p = f.posicao_rotulo
    return replace(f, posicao_rotulo=(p[0] + d[0] * k, p[1] + d[1] * k))


def elemento_da_dimensao(ident: str) -> str | None:
    """ID do elemento dono da dimensão no ID do grip dela; None se o ID não é de dimensão."""
    return ident[:-len(SUFIXO_DIMENSAO)] if (ident or "").endswith(SUFIXO_DIMENSAO) else None


SEPARADOR_MARCA_NIVEL = "#nivel:"           # ID da marca na planta: "<id da laje>#nivel:<índice>"


def id_da_marca_nivel(laje_id: str, indice: int) -> str:
    return f"{laje_id}{SEPARADOR_MARCA_NIVEL}{indice}"


def marca_nivel_do_id(ident: str) -> tuple[str, int] | None:
    """(id da laje, índice) de uma marca de nível; None se o ID não é de marca."""
    if SEPARADOR_MARCA_NIVEL not in (ident or ""):
        return None
    laje_id, _, k = ident.rpartition(SEPARADOR_MARCA_NIVEL)
    return (laje_id, int(k)) if k.isdigit() else None


ALTURAS_TEXTO_MM = {"titulo": 3.2, "dimensao": 2.4, "nivel": 2.5, "cota": 2.0, "eixo": 4.0, "furo_viga": 2.0,
                    "consolo": 2.4}                       # a da seção do pilar (Eng. Rodrigo, 26/12/2026)
ALTURA_TEXTO_MM = ALTURAS_TEXTO_MM["dimensao"]     # texto base das anotações da planta


def altura_no_modelo(altura_papel_mm: float, denominador: float) -> float:
    """Altura (m) no modelo de uma anotação com `altura_papel_mm` no papel impresso em 1:N: h·N/1000."""
    if not (altura_papel_mm > 0 and denominador > 0):
        raise ValueError("altura ou escala inválida")
    return altura_papel_mm * denominador / 1000.0


def ler_escala(texto: str) -> float | None:
    """Denominador digitado: "1:50", "1/50", "50" ou "1:62,5"; None se não for uma escala válida."""
    t = texto.strip().replace(" ", "").replace(",", ".")
    for sep in (":", "/"):
        if sep in t:
            antes, _, t = t.partition(sep)
            if antes != "1":
                return None
    try:
        n = float(t)
    except ValueError:
        return None
    return n if math.isfinite(n) and n > 0 else None


def texto_da_escala(denominador: float) -> str:
    """"1:N" com N inteiro (arredondado) quando N ≥ 10, senão com uma casa decimal e vírgula."""
    if denominador >= 10:
        return f"1:{round(denominador)}"
    return f"1:{denominador:.1f}".replace(".", ",")


def linhas_hachura(contorno: Sequence[Ponto], espacamento: float, angulo: float = math.pi / 4) -> list[tuple[Ponto, Ponto]]:
    """Linhas paralelas (direção `angulo`) a cada `espacamento`, recortadas pelo polígono convexo (Cyrus-Beck, Foley et
    al., Computer Graphics, 2ª ed., seção 3.12.4). As retas passam por k·espacamento na normal, a partir da origem."""
    if espacamento <= 0 or len(contorno) < 3:
        return []
    pts = _anti_horario(contorno)
    d = (math.cos(angulo), math.sin(angulo))
    n = (-d[1], d[0])
    proj = [p[0] * n[0] + p[1] * n[1] for p in pts]
    saida = []
    k0, k1 = math.floor(min(proj) / espacamento) + 1, math.ceil(max(proj) / espacamento) - 1
    alongamento = [p[0] * d[0] + p[1] * d[1] for p in pts]
    t_ini, t_fim = min(alongamento) - 1.0, max(alongamento) + 1.0
    for k in range(k0, k1 + 1):
        c = k * espacamento
        base = (n[0] * c, n[1] * c)
        a, b = t_ini, t_fim
        valido = True
        for i in range(len(pts)):
            p, q = pts[i], pts[(i + 1) % len(pts)]
            normal_in = (-(q[1] - p[1]), q[0] - p[0])          # à esquerda da aresta: dentro (anti-horário)
            num = (base[0] - p[0]) * normal_in[0] + (base[1] - p[1]) * normal_in[1]
            den = d[0] * normal_in[0] + d[1] * normal_in[1]
            if abs(den) < 1e-15:
                if num < 0:
                    valido = False
                    break
                continue
            t = -num / den
            if den > 0:
                a = max(a, t)
            else:
                b = min(b, t)
        if valido and b - a > 1e-9:
            saida.append(((base[0] + d[0] * a, base[1] + d[1] * a), (base[0] + d[0] * b, base[1] + d[1] * b)))
    return saida


def tracos_dos_cantos(contorno: Sequence[Ponto], fracao: float = 0.3) -> list[tuple[Ponto, Ponto]]:
    """Pilar que nasce: de cada canto sai um traço para fora, a 45° das faces (pedido de 11/11/2026 19h17: na bissetriz
    do ângulo externo do canto), com `fracao` da distância centro→canto. Canto reentrante (pilar em L): o traço vai
    para a região livre, do lado de fora do pilar."""
    n = len(contorno)
    if n < 3:
        return []
    c = pg.centroide(contorno)
    area2 = sum(contorno[i][0] * contorno[(i + 1) % n][1] - contorno[(i + 1) % n][0] * contorno[i][1] for i in range(n))
    saida = []
    for i, p in enumerate(contorno):
        ant, prox = contorno[i - 1], contorno[(i + 1) % n]
        u1, u2 = _versor_ou_nada((p[0] - ant[0], p[1] - ant[1])), _versor_ou_nada((p[0] - prox[0], p[1] - prox[1]))
        if u1 is None or u2 is None:
            continue
        b = _versor_ou_nada((u1[0] + u2[0], u1[1] + u2[1]))
        if b is None:                                   # vértice alinhado: sem canto
            continue
        giro = (p[0] - ant[0]) * (prox[1] - p[1]) - (p[1] - ant[1]) * (prox[0] - p[0])
        if giro * area2 < 0:                            # canto reentrante: a bissetriz externa é a oposta
            b = (-b[0], -b[1])
        comp = fracao * math.dist(p, c)
        saida.append(((p[0], p[1]), (p[0] + b[0] * comp, p[1] + b[1] * comp)))
    return saida


def _versor_ou_nada(v) -> Ponto | None:
    m = math.hypot(v[0], v[1])
    return None if m < 1e-12 else (v[0] / m, v[1] / m)


# --- vazios: painel fechado por vigas sem laje (pedido de 09/11/2026, exemplo do TQS) ----------------------------
TOL_NO = 1e-4      # m: pontas e cruzamentos mais perto que isso são o mesmo nó


def _cruzamento(a: Ponto, b: Ponto, c: Ponto, d: Ponto) -> Ponto | None:
    """Ponto comum dos segmentos ab e cd quando se cortam em um ponto (paralelos: None; as pontas que tocam o outro
    segmento entram pela busca de nós sobre o segmento)."""
    r = (b[0] - a[0], b[1] - a[1])
    s = (d[0] - c[0], d[1] - c[1])
    den = r[0] * s[1] - r[1] * s[0]
    if abs(den) <= 1e-12:
        return None
    t = ((c[0] - a[0]) * s[1] - (c[1] - a[1]) * s[0]) / den
    u = ((c[0] - a[0]) * r[1] - (c[1] - a[1]) * r[0]) / den
    if -1e-9 <= t <= 1 + 1e-9 and -1e-9 <= u <= 1 + 1e-9:
        return a[0] + t * r[0], a[1] + t * r[1]
    return None


FOLGA_FACE = 0.01   # m: ponta de viga a até isto da face de um pilar ou de outra viga ainda está apoiada nela


_MEMO_LIGACOES: dict = {}          # IU.F146 (20/12/2026): (eixos, pilares, faixas, folga) → ligações, dos últimos arranjos
_MEMO_LIGACOES_MAX = 8


def ligacoes_pela_face(eixos: Sequence[Sequence[Ponto]], pilares: Sequence[Sequence[Ponto]] = (),
                       faixas: Sequence[tuple[int, Sequence[Ponto]]] = (), folga: float = FOLGA_FACE
                       ) -> list[tuple[Ponto, Ponto]]:
    """As `_ligacoes_pela_face` guardadas pelo valor das entradas, como os `paineis` (IU.F146, 20/12/2026, comandos ≤
    50 ms: o ajuste das lajes pede o arranjo de antes do comando, que é o de depois do comando anterior, ~0,9 ms no LAZER
    da OBRA-7). A conta é pura; devolve uma lista nova a cada chamada."""
    if not pilares and not faixas:
        return []
    def pts(poli):
        return tuple((float(q[0]), float(q[1])) for q in poli)
    chave = (tuple(pts(e) for e in eixos), tuple(pts(c) for c in pilares),
             tuple((int(j), pts(poli)) for j, poli in faixas), float(folga))
    achado = _MEMO_LIGACOES.get(chave)
    if achado is None:
        achado = tuple(_ligacoes_pela_face(eixos, pilares, faixas, folga))
        if len(_MEMO_LIGACOES) >= _MEMO_LIGACOES_MAX:
            _MEMO_LIGACOES.pop(next(iter(_MEMO_LIGACOES)))
        _MEMO_LIGACOES[chave] = achado
    return list(achado)


def _ligacoes_pela_face(eixos: Sequence[Sequence[Ponto]], pilares: Sequence[Sequence[Ponto]] = (),
                        faixas: Sequence[tuple[int, Sequence[Ponto]]] = (), folga: float = FOLGA_FACE
                        ) -> list[tuple[Ponto, Ponto]]:
    """FA.1 (Eng. Rodrigo, 17/12/2026 8h19 Cuiabá: «a viga apenas apoiada na face também fecha uma região para receber
    laje; hoje o Estructo só entende a região fechada se as extremidades das vigas estiverem unidas»). Trechos que
    ligam ao arranjo a ponta solta de um eixo que termina na face de um pilar ou de outra viga, como no TQS:

    - ponta dentro da seção de um pilar (ou a até `folga` dela): liga ao centroide da seção (os eixos que chegam ao
      mesmo pilar por faces diferentes passam a ter um nó em comum, e o painel fecha pelo pilar);
    - senão, ponta dentro da faixa de outra viga (`faixas`: (índice do eixo em `eixos`, polígono da faixa em planta)):
      liga ao pé da perpendicular no eixo dela (viga que apoia na face da outra).

    Ponta solta: a que não fica a até TOL_NO de outro eixo (a que já toca outro eixo não muda). Sem pilar nem faixa
    perto, nada muda (o arranjo de antes, bit a bit)."""
    if not pilares and not faixas:
        return []
    segs = [(k, (float(a[0]), float(a[1])), (float(b[0]), float(b[1])))
            for k, eixo in enumerate(eixos) for a, b in zip(eixo, eixo[1:])]

    def perto(p: Ponto, poli) -> bool:
        if len(poli) < 3:
            return False
        if pg.ponto_no_poligono(p, list(poli)) != pg.FORA:
            return True
        n = len(poli)
        return any(pg.distancia_ponto_segmento(p, poli[i], poli[(i + 1) % n]) <= folga for i in range(n))

    pontas = [(k, (float(e[0][0]), float(e[0][1]))) for k, e in enumerate(eixos) if len(e) >= 2] + \
        [(k, (float(e[-1][0]), float(e[-1][1]))) for k, e in enumerate(eixos) if len(e) >= 2]
    if not pontas or not segs:
        return []
    # pontas que caem no mesmo vértice de outro eixo (o caso comum) saem sem conta: célula de 5e-5 m (diagonal
    # 7e-5 < TOL_NO); as que sobram (vigas em T, na face ou soltas) vão à distância aos trechos
    celula = 5e-5
    donos: dict = {}
    for k, eixo in enumerate(eixos):
        for q in eixo:
            donos.setdefault((round(q[0] / celula), round(q[1] / celula)), set()).add(k)
    resto = [(k, p) for k, p in pontas if not (donos.get((round(p[0] / celula), round(p[1] / celula)), set()) - {k})]
    if not resto:
        return []
    import numpy as np                       # as pontas que sobram contra todos os trechos de uma vez (≤ 50 ms)
    dono = np.array([j for j, _a, _b in segs])
    a_ = np.array([a for _j, a, _b in segs])
    d_ = np.array([b for _j, _a, b in segs]) - a_
    l2 = np.maximum((d_ * d_).sum(axis=1), 1e-18)
    soltas = []
    for i0 in range(0, len(resto), 256):     # em blocos: a matriz pontas × trechos não cresce demais
        bloco = resto[i0:i0 + 256]
        pp = np.array([p for _k, p in bloco])
        rel = pp[:, None, :] - a_[None, :, :]
        t = np.clip((rel * d_[None, :, :]).sum(axis=2) / l2[None, :], 0.0, 1.0)
        dist = np.hypot(*(rel - t[:, :, None] * d_[None, :, :]).transpose(2, 0, 1))
        dist[dono[None, :] == np.array([k for k, _p in bloco])[:, None]] = np.inf
        soltas += [bloco[i] for i in np.flatnonzero(dist.min(axis=1) > TOL_NO).tolist()]
    if not soltas:
        return []

    def caixas(polis):
        if not polis:
            return np.zeros((0, 4))
        return np.array([(min(q[0] for q in c) - folga, min(q[1] for q in c) - folga,
                          max(q[0] for q in c) + folga, max(q[1] for q in c) + folga) for c in polis])

    cx_pilares = caixas(pilares)
    cx_faixas = caixas([poli for _j, poli in faixas])

    def candidatos(cx, p):
        if not len(cx):
            return []
        return np.flatnonzero((cx[:, 0] <= p[0]) & (cx[:, 2] >= p[0]) & (cx[:, 1] <= p[1]) & (cx[:, 3] >= p[1])).tolist()

    saida = []
    for k, p in soltas:
        alvo = next((pg.centroide(list(pilares[i])) for i in candidatos(cx_pilares, p) if perto(p, pilares[i])), None)
        if alvo is None:
            for i in candidatos(cx_faixas, p):
                j, poli = faixas[i]
                if j == k or not perto(p, poli):
                    continue
                pes = [_pe_no_segmento(p, a, b) for dono_j, a, b in segs if dono_j == j]
                if pes:
                    alvo = min(pes, key=lambda q: math.dist(p, q))
                    break
        if alvo is not None and math.dist(p, alvo) > TOL_NO:
            saida.append((p, (float(alvo[0]), float(alvo[1]))))
    return saida


def _pe_no_segmento(p: Ponto, a: Ponto, b: Ponto) -> Ponto:
    dx, dy = b[0] - a[0], b[1] - a[1]
    l2 = dx * dx + dy * dy
    if l2 <= 1e-18:
        return a
    t = max(0.0, min(1.0, ((p[0] - a[0]) * dx + (p[1] - a[1]) * dy) / l2))
    return a[0] + t * dx, a[1] + t * dy


def eixos_com_ligacoes(eixos, pilares=(), faixas=()) -> list[list[Ponto]]:
    """Os eixos mais as `ligacoes_pela_face`, cada ligação como um eixo de dois pontos (FA.1)."""
    lista = [list(e) for e in eixos]
    return lista + [list(s) for s in ligacoes_pela_face(lista, pilares, faixas)]


_MEMO_PAINEIS: dict = {}           # MS.2 (11/12/2026): eixos → painéis, dos últimos arranjos (a conta é pura)
_MEMO_PAINEIS_MAX = 8


def paineis(eixos: Sequence[Sequence[Ponto]]) -> list[tuple[Ponto, ...]]:
    """Os painéis de `_paineis_dos_eixos`, guardados pelo valor dos eixos: a planta, a validação e os comandos pedem o
    mesmo arranjo várias vezes por comando (0,07 s cada na OBRA-7). Devolve uma lista nova a cada chamada."""
    chave = tuple(tuple((float(q[0]), float(q[1])) for q in eixo) for eixo in eixos)
    achado = _MEMO_PAINEIS.get(chave)
    if achado is None:
        achado = tuple(_paineis_dos_eixos(eixos))
        if len(_MEMO_PAINEIS) >= _MEMO_PAINEIS_MAX:
            _MEMO_PAINEIS.pop(next(iter(_MEMO_PAINEIS)))
        _MEMO_PAINEIS[chave] = achado
    return list(achado)


def _paineis_dos_eixos(eixos: Sequence[Sequence[Ponto]]) -> list[tuple[Ponto, ...]]:
    """Regiões fechadas pelos eixos das vigas (as faces limitadas do arranjo plano dos segmentos), anti-horárias.

    Método (arranjo de segmentos; de Berg et al., "Computational Geometry", 3ª ed., cap. 2): os eixos são partidos em
    todas as pontas e cruzamentos; trechos em balanço (nó de grau 1) saem, um a um; cada semiaresta u→v segue para a
    aresta seguinte em v no sentido horário a partir de v→u, o que percorre cada face com o interior à esquerda; as de
    área positiva são as limitadas (a externa sai horária). Vértices alinhados no meio de um lado saem do contorno."""
    segmentos = [(tuple(map(float, a)), tuple(map(float, b))) for eixo in eixos for a, b in zip(eixo, eixo[1:])
                 if math.dist(a, b) > TOL_NO]
    candidatos = [p for s in segmentos for p in s]
    for i, (a, b) in enumerate(segmentos):
        for c, d in segmentos[i + 1:]:
            p = _cruzamento(a, b, c, d)
            if p is not None:
                candidatos.append(p)
    nos: list[Ponto] = []
    achados: dict[Ponto, int] = {}

    def no(p: Ponto) -> int:
        k = achados.get(p)          # MT.2i: o mesmo ponto dá o mesmo nó; os cruzamentos de uma malha chegam repetidos
        if k is None:
            k = achados[p] = procurar(p)
        return k

    def procurar(p: Ponto) -> int:
        for k, q in enumerate(nos):
            if math.dist(p, q) <= TOL_NO:
                return k
        nos.append(p)
        return len(nos) - 1

    for p in candidatos:
        no(p)
    arestas: set[tuple[int, int]] = set()
    for a, b in segmentos:
        comp = math.dist(a, b)
        x0, x1 = min(a[0], b[0]) - 2 * TOL_NO, max(a[0], b[0]) + 2 * TOL_NO
        y0, y1 = min(a[1], b[1]) - 2 * TOL_NO, max(a[1], b[1]) + 2 * TOL_NO
        sobre = sorted(((math.dist(a, q), k) for k, q in enumerate(nos) if x0 <= q[0] <= x1 and y0 <= q[1] <= y1
                        and pg.distancia_ponto_segmento(q, a, b) <= TOL_NO),
                       key=lambda x: x[0])
        sobre = [k for t, k in sobre if -TOL_NO <= t <= comp + TOL_NO]
        for i, j in zip(sobre, sobre[1:]):
            if i != j:
                arestas.add((min(i, j), max(i, j)))
    vizinhos: dict[int, set[int]] = {}
    for i, j in arestas:
        vizinhos.setdefault(i, set()).add(j)
        vizinhos.setdefault(j, set()).add(i)
    _podar_soltos(vizinhos)
    # Pontes (15/12/2026, OBRA-3 Cobertura ao apagar uma viga): trecho cujos dois lados são a MESMA face, como a viga
    # que liga um grupo de painéis ao resto só por um lado. A volta da face passa por ele duas vezes e o contorno sai
    # com um lado de largura nula (não é polígono simples: o corte de orelhas recusa e a planta quebrava em `vazios`).
    # A ponte sai como os balanços: o grupo ligado por ela vira uma ilha, que a face de fora contorna sem furo, como a
    # ilha que já vinha solta (mesmo tratamento das ilhas de sempre). Sem ponte, o resultado é o de antes, bit a bit.
    while True:
        ordem = {k: sorted(v, key=lambda j: math.atan2(nos[j][1] - nos[k][1], nos[j][0] - nos[k][0]))
                 for k, v in vizinhos.items()}
        faces = _faces_do_arranjo(ordem)
        face_de = {ab: f for f, face in enumerate(faces) for ab in face}
        pontes = {(min(a, b), max(a, b)) for (a, b), f in face_de.items() if face_de.get((b, a)) == f}
        if not pontes:
            break
        for i, j in pontes:
            vizinhos[i].discard(j)
            vizinhos[j].discard(i)
        for k in [k for k, v in vizinhos.items() if not v]:
            vizinhos.pop(k)
        _podar_soltos(vizinhos)
    saida = []
    for face in faces:
        contorno = [nos[a] for a, _b in face]
        if pg.area_assinada(contorno) > pg.TOL_AREA:
            saida.append(tuple(_sem_alinhados(contorno)))
    return saida


def _podar_soltos(vizinhos: dict[int, set[int]]) -> None:
    """Tira, um a um, os nós de grau 1 (balanços e pontas soltas não fecham painel)."""
    soltos = [k for k, v in vizinhos.items() if len(v) == 1]
    while soltos:
        k = soltos.pop()
        for j in vizinhos.pop(k, set()):
            vizinhos[j].discard(k)
            if len(vizinhos[j]) == 1:
                soltos.append(j)
            elif not vizinhos[j]:
                vizinhos.pop(j)


def _faces_do_arranjo(ordem: dict[int, list[int]]) -> list[list[tuple[int, int]]]:
    """As voltas das faces do arranjo (semiarestas u→v na ordem): cada semiaresta segue para a aresta seguinte em v no
    sentido horário a partir de v→u (interior à esquerda)."""
    usadas: set[tuple[int, int]] = set()
    faces = []
    for u in ordem:
        for v in ordem[u]:
            if (u, v) in usadas:
                continue
            face, a, b = [], u, v
            while (a, b) not in usadas:
                usadas.add((a, b))
                face.append((a, b))
                lista = ordem[b]
                c = lista[(lista.index(a) - 1) % len(lista)]     # a seguinte no sentido horário a partir de b→a
                a, b = b, c
            faces.append(face)
    return faces


def _sem_alinhados(contorno: list[Ponto]) -> list[Ponto]:
    saida = []
    n = len(contorno)
    for i, p in enumerate(contorno):
        a, b = contorno[i - 1], contorno[(i + 1) % n]
        if abs((p[0] - a[0]) * (b[1] - a[1]) - (p[1] - a[1]) * (b[0] - a[0])) > 1e-9 * max(1.0, math.dist(a, b)):
            saida.append(p)
    return saida


def diagonais_do_vazio(contorno: Sequence[Ponto]) -> list[tuple[Ponto, Ponto]]:
    """O X do vazio: de canto a canto. Quadrilátero: as duas diagonais. Outro polígono: os vértices mais perto dos
    cantos da caixa, em diagonal (hipótese D-31)."""
    if len(contorno) == 4:
        return [(contorno[0], contorno[2]), (contorno[1], contorno[3])]
    xmin, ymin = min(p[0] for p in contorno), min(p[1] for p in contorno)
    xmax, ymax = max(p[0] for p in contorno), max(p[1] for p in contorno)

    def perto(c):
        return min(contorno, key=lambda p: math.dist(p, c))
    return [(perto((xmin, ymin)), perto((xmax, ymax))), (perto((xmax, ymin)), perto((xmin, ymax)))]


TRECHO_MIN_X = 0.05     # m: pedaço do X recortado mais curto que isto não sai (bico entre duas faces)


def x_recortado(contorno: Sequence[Ponto]) -> list[tuple[Ponto, Ponto]]:
    """O X do vazio (`diagonais_do_vazio`) recortado pelo próprio vão livre: a linha secciona na face e nunca passa por
    cima de viga, pilar ou outro elemento (pedido do Eng. Rodrigo, 20/12/2026 03h46 UTC: no vão em L a diagonal de canto
    a canto saía do vazio e cruzava a V34 e a V11). No vão convexo o X é o mesmo de antes; no côncavo, cada diagonal
    vira os trechos dela que ficam dentro (D-2391)."""
    diagonais = diagonais_do_vazio(contorno)
    if len(contorno) < 4:
        return diagonais
    try:
        from shapely.geometry import LineString, Polygon
        vao = Polygon(contorno)
        if not vao.is_valid:
            vao = vao.buffer(0)
        if vao.is_empty or vao.convex_hull.area - vao.area <= 1e-6 * max(vao.area, 1e-9):
            return diagonais                                  # convexo: a diagonal fica toda dentro
        saida = []
        for a, b in diagonais:
            corte = LineString([a, b]).intersection(vao)
            for g in getattr(corte, "geoms", [corte]):
                if g.geom_type == "LineString" and g.length >= TRECHO_MIN_X:
                    (x0, y0), (x1, y1) = g.coords[0], g.coords[-1]
                    saida.append(((float(x0), float(y0)), (float(x1), float(y1))))
        return saida
    except Exception:            # noqa: BLE001 (geometria inválida: o X como antes)
        return diagonais


def vigas_do_painel(figuras: Sequence[Figura], painel: Sequence[Ponto], tol: float = TOL_NO) -> list[str]:
    """IDs das vigas do pavimento ativo cujo eixo tem um trecho sobre um lado do painel (colinear e com sobreposição
    de comprimento positivo), na ordem das figuras. Serve à laje lançada pelo vazio (J.2e)."""
    lados = list(zip(painel, list(painel[1:]) + [painel[0]]))
    saida = []
    for f in figuras:
        if f.camada != "ativo" or f.tipo not in ("Viga", "Bordo") or len(f.eixo) < 2:
            continue
        for c, d in zip(f.eixo, f.eixo[1:]):
            if any(_sobrepoe(a, b, c, d, tol) for a, b in lados):
                saida.append(f.elemento_id)
                break
    return saida


def _sobrepoe(a, b, c, d, tol: float) -> bool:
    """Segmentos ab e cd colineares (c e d a até `tol` da reta ab) com trecho comum de comprimento > tol."""
    comp = math.dist(a, b)
    if comp <= tol:
        return False
    ux, uy = (b[0] - a[0]) / comp, (b[1] - a[1]) / comp
    dist = lambda p: abs((p[0] - a[0]) * uy - (p[1] - a[1]) * ux)       # noqa: E731
    if dist(c) > tol or dist(d) > tol:
        return False
    t = lambda p: (p[0] - a[0]) * ux + (p[1] - a[1]) * uy               # noqa: E731
    lo, hi = sorted((t(c), t(d)))
    return min(hi, comp) - max(lo, 0.0) > tol


def vazios(figuras: Sequence[Figura]) -> list[tuple[Ponto, ...]]:
    """Painéis do pavimento ativo fechados por vigas (e fechamentos de bordo, J.2f) e sem laje lançada (o TQS desenha
    um X de canto a canto)."""
    lineares = [f for f in figuras_ativas(figuras, ("Viga", "Bordo")) if len(f.eixo) > 1]           # IU.F124
    eixos = [f.eixo for f in lineares]
    # FA.1 (17/12/2026): a viga que só apoia na face de um pilar ou de outra viga também fecha o painel
    pilares = tuple(tuple(c) for f in figuras_ativas(figuras, ("Pilar",)) for c in f.contornos[:1] if len(c) >= 3)
    faixas = tuple((k, tuple(c)) for k, f in enumerate(lineares) if f.tipo == "Viga" for c in f.contornos if len(c) >= 3)
    lajes = [f.contornos[0] for f in figuras_ativas(figuras, ("Laje",)) if f.contornos]
    # M3 (12/12/2026): a conta só depende dos eixos e dos contornos das lajes; a tela pede duas vezes por redesenho
    # (`vazios_com_x` e o clique) e o comando que não mexe neles achava de novo os mesmos (5 ms no OBRA-7)
    chave = (tuple(tuple(map(tuple, e)) for e in eixos), tuple(tuple(map(tuple, c)) for c in lajes), pilares, faixas)
    achado = _MEMO_VAZIOS.get(chave)
    if achado is None:
        achado = tuple(p for p in paineis(eixos_com_ligacoes(eixos, pilares, faixas)) if not any(_area_em_comum(p, laje) for laje in lajes))
        if len(_MEMO_VAZIOS) >= 4:
            _MEMO_VAZIOS.pop(next(iter(_MEMO_VAZIOS)))
        _MEMO_VAZIOS[chave] = achado
    return list(achado)


_MEMO_VAZIOS: dict = {}            # M3: (eixos, contornos das lajes) → vazios, dos últimos desenhos


def vazios_com_x(figuras: Sequence[Figura], pisos_sobre_solo: Sequence[Ponto] = ()) -> list[tuple[Ponto, ...]]:
    """Os `vazios` que levam o X na planta: tira o painel que contém um ponto de `Pavimento.pisos_sobre_solo` (D-1499,
    10/12/2026: piso sobre o solo não é abertura; a fôrma do escritório só tem X na rampa, nos poços e nos shafts). O
    painel continua em `vazios` (o clique nele ainda lança a laje)."""
    todos = vazios(figuras)
    if not pisos_sobre_solo:
        return todos
    return [c for c in todos if not any(_dentro(q, c) for q in pisos_sobre_solo)]


# D-2391 (20/12/2026, Eng. Rodrigo: «definir quais aberturas são de fato vazio (elevador, shaft, duto de
# exaustão/ventilação); assim atribuímos nomes às aberturas e ao mesmo tempo definimos quais não devem receber o X»;
# nomes do pedido das 03h50 UTC). O vazio sem tipo continua com o X (cartão de 20/12, opção «Sem tipo mantém o X»).
NAO_E_VAZIO = "Não é vazio"
NOMES_VAZIO = ("FOSSO DO ELEVADOR", "SHAFT", "D.E.", "D.V.", "SHAFT ELÉTRICA", "SHAFT HIDRÁULICA")


def _xy(q) -> Ponto:
    return float(q[0]), float(q[1])


def tipo_do_vazio(contorno: Sequence[Ponto], pisos_sobre_solo=(), tipos_vazios=()) -> str:
    """O tipo do vazio: o nome dado (`Pavimento.tipos_vazios`), `NAO_E_VAZIO` (piso sobre o solo, contrapiso) ou ""."""
    if any(_dentro(_xy(q), contorno) for q in pisos_sobre_solo):
        return NAO_E_VAZIO
    return next((str(t[2]) for t in tipos_vazios if _dentro(_xy(t), contorno)), "")


def classificar_vazio(contorno: Sequence[Ponto], ponto: Ponto, tipo: str, pisos_sobre_solo=(), tipos_vazios=()):
    """(pisos_sobre_solo, tipos_vazios) novos com o vazio `contorno` marcado pelo `ponto` (dentro dele) como `tipo`:
    um nome, `NAO_E_VAZIO` ou "" (sem tipo: X sem nome). O que havia dentro do vazio sai."""
    pisos = [_xy(q) for q in pisos_sobre_solo if not _dentro(_xy(q), contorno)]
    tipos = [(*_xy(t), str(t[2])) for t in tipos_vazios if not _dentro(_xy(t), contorno)]
    tipo = tipo.strip()
    if tipo == NAO_E_VAZIO:
        pisos.append(_xy(ponto))
    elif tipo:
        tipos.append((*_xy(ponto), tipo))
    return pisos, tipos


def linhas_do_nome(nome: str) -> list[str]:
    """O nome do vazio em maiúsculas; o de mais de 10 letras em duas linhas, no espaço mais perto do meio (FOSSO DO /
    ELEVADOR, como no exemplo do escritório)."""
    nome = nome.strip().upper()
    if len(nome) <= 10 or " " not in nome:
        return [nome]
    meio = len(nome) / 2
    k = min((i for i, ch in enumerate(nome) if ch == " "), key=lambda i: abs(i - meio))
    return [nome[:k], nome[k + 1:]]


def centro_do_vazio(contorno: Sequence[Ponto]) -> Ponto:
    """Onde vai o nome: o ponto do vão mais longe das bordas (polo de inacessibilidade)."""
    try:
        from shapely.geometry import Polygon
        from shapely.ops import polylabel
        g = Polygon(contorno)
        g = g if g.is_valid else g.buffer(0)
        if g.geom_type != "Polygon":
            g = max(g.geoms, key=lambda q: q.area)
        c = polylabel(g, tolerance=0.01)
        return float(c.x), float(c.y)
    except Exception:            # noqa: BLE001
        xs, ys = [p[0] for p in contorno], [p[1] for p in contorno]
        return (min(xs) + max(xs)) / 2, (min(ys) + max(ys)) / 2


def x_fora_do_quadro(segmentos, caixa) -> list[tuple[Ponto, Ponto]]:
    """O X interrompido no quadro do nome (`caixa` = x0, y0, x1, y1, em m): ficam os trechos fora dele."""
    from shapely.geometry import LineString, box
    quadro = box(*caixa)
    saida = []
    for a, b in segmentos:
        resto = LineString([a, b]).difference(quadro)
        for g in getattr(resto, "geoms", [resto]):
            if g.geom_type == "LineString" and g.length >= TRECHO_MIN_X:
                (x0, y0), (x1, y1) = g.coords[0], g.coords[-1]
                saida.append(((float(x0), float(y0)), (float(x1), float(y1))))
    return saida


def vazios_da_plotagem(figuras: Sequence[Figura]) -> list[tuple[Ponto, ...]]:
    """Os vazios na folha de fôrmas: os da tela (`vazios`), menos no pavimento sem nenhuma laje (só baldrames, piso sobre
    o solo), que não leva X (D-1473, 10/12/2026: a entrega do escritório não marca os painéis do Térreo como vazios)."""
    if not any(f.camada == "ativo" and f.tipo == "Laje" and f.contornos for f in figuras):
        return []
    return vazios(figuras)


FRESTA_VAZIO = 0.02          # m: tiras mais finas que 2 × isto não contam como vão livre (vazio_nas_faces)


def uniao_das_faces(figuras: Sequence[Figura]):
    """A união (shapely) das faces dos elementos ativos que o X do vazio não atravessa (vigas, pilares, lajes e bordos),
    calculada uma vez para todos os vazios da planta (`vazio_nas_faces(..., uniao=)`); None sem nenhuma face e
    `FALHOU_UNIAO` se a geometria não monta (o X fica no painel, como antes)."""
    try:
        from shapely.geometry import Polygon
        from shapely.ops import unary_union
    except ImportError:          # pragma: no cover
        return FALHOU_UNIAO
    try:
        solidos = []
        for f in figuras:
            if f.camada != "ativo" or f.tipo not in ("Viga", "Pilar", "Laje", "Bordo"):
                continue
            for anel in f.contornos:
                if len(anel) >= 3:
                    pol = Polygon(anel)
                    solidos.append(pol if pol.is_valid else pol.buffer(0))
        return unary_union(solidos) if solidos else None
    except Exception:            # noqa: BLE001 (geometria inválida: o X fica no painel)
        return FALHOU_UNIAO


FALHOU_UNIAO = object()
_CALCULAR = object()
_MEMO_X_DOS_VAZIOS: dict = {}       # M3b: (vazio, faces perto) → diagonais


def diagonais_dos_vazios(contornos: Sequence[Sequence[Ponto]], figuras: Sequence[Figura]) -> list:
    """O X de cada vazio (`diagonais_do_vazio` do vão livre de `vazio_nas_faces`).

    M3b (13/12/2026, Eng. Rodrigo «aceito a diferença»): cada vazio usa a união só das faces cuja caixa chega perto da
    caixa dele (a diferença e a abertura morfológica de `vazio_nas_faces` só veem o que está dentro dele) e fica
    guardado pelo valor do contorno e dessas faces: o comando só refaz os X perto do que mudou. Antes era a união de
    todas as faces da planta, refeita a cada comando (~19 ms no TÉRREO da OBRA-7); o X muda no máximo 0,0003 mm
    (179 vazios de 4 obras) e às vezes na ordem das diagonais."""
    if not contornos:
        return []
    faces = []
    for f in figuras:
        if f.camada == "ativo" and f.tipo in ("Viga", "Pilar", "Laje", "Bordo"):
            pts = [q for anel in f.contornos if len(anel) >= 3 for q in anel]
            if pts:
                faces.append((f, min(q[0] for q in pts), min(q[1] for q in pts), max(q[0] for q in pts),
                              max(q[1] for q in pts)))
    saida = []
    for c in contornos:
        c = tuple(tuple(q) for q in c)
        if not c:
            saida.append(list(x_recortado(c)))
            continue
        x0, y0 = min(q[0] for q in c) - FOLGA_X_VAZIO, min(q[1] for q in c) - FOLGA_X_VAZIO
        x1, y1 = max(q[0] for q in c) + FOLGA_X_VAZIO, max(q[1] for q in c) + FOLGA_X_VAZIO
        perto = [f for f, a, b, d, e in faces if not (a > x1 or d < x0 or b > y1 or e < y0)]
        chave = (c, tuple(f.contornos for f in perto))
        achado = _MEMO_X_DOS_VAZIOS.get(chave)
        if achado is None:
            achado = tuple(x_recortado(vazio_nas_faces(c, perto, uniao_das_faces(perto))))
            if len(_MEMO_X_DOS_VAZIOS) >= 2048:
                _MEMO_X_DOS_VAZIOS.clear()
            _MEMO_X_DOS_VAZIOS[chave] = achado
        saida.append(list(achado))
    return saida


FOLGA_X_VAZIO = 0.1     # m: além da caixa do vazio (a abertura morfológica anda FRESTA_VAZIO = 2 cm)


def vazio_nas_faces(contorno: Sequence[Ponto], figuras: Sequence[Figura], uniao=_CALCULAR) -> tuple[Ponto, ...]:
    """O vazio (painel pelos eixos das vigas, `vazios`) recortado pelas faces dos elementos da planta: o X da abertura
    parte dos cantos do vão livre e nunca entra nas vigas, lajes ou pilares (pedido do Eng. Rodrigo, 09/12/2026,
    folha 010 da OBRA-3 R02: o X ia até o eixo das vigas e passava por cima delas e do P2). Fica a maior parte que
    sobra; sem sobra (ou sem shapely), o contorno como veio. `uniao`: a de `uniao_das_faces(figuras)` já calculada
    (11/12/2026, fluidez: a planta com muitos vazios refazia a mesma união para cada um)."""
    if uniao is _CALCULAR:
        uniao = uniao_das_faces(figuras)
    if uniao is FALHOU_UNIAO:
        return tuple(contorno)
    from shapely.geometry import Polygon
    try:
        livre = Polygon(contorno)
        if uniao is not None:
            livre = livre.difference(uniao)
        # as frestas entre as faces (vigas que não se tocam, eixos fora da face) deixam tiras finas: uma abertura
        # morfológica (encolhe e cresce `FRESTA_VAZIO`, cantos vivos) tira as tiras e os bicos
        livre = livre.buffer(-FRESTA_VAZIO, join_style=2).buffer(FRESTA_VAZIO, join_style=2)
        partes = list(getattr(livre, "geoms", [livre]))
        partes = [q for q in partes if q.geom_type == "Polygon" and q.area > 1e-6]
        if not partes:
            return tuple(contorno)
        maior = max(partes, key=lambda q: q.area).simplify(1e-3)
        pts = list(maior.exterior.coords)[:-1]
        return tuple((float(x), float(y)) for x, y in pts) if len(pts) >= 3 else tuple(contorno)
    except Exception:            # noqa: BLE001 (geometria inválida: o X fica no painel)
        return tuple(contorno)


def _recorte_convexo(sujeito: list[Ponto], recorte: Sequence[Ponto]) -> list[Ponto]:
    """Sutherland–Hodgman (Foley et al., "Computer Graphics", 2ª ed., seção 3.14.1): o polígono `sujeito` recortado
    pelo convexo anti-horário `recorte`."""
    saida = list(sujeito)
    n = len(recorte)
    for k in range(n):
        a, b = recorte[k], recorte[(k + 1) % n]
        entrada, saida = saida, []
        if not entrada:
            break

        def dentro(p):
            return (b[0] - a[0]) * (p[1] - a[1]) - (b[1] - a[1]) * (p[0] - a[0]) >= 0.0

        def corte(p, q):
            ex, ey = b[0] - a[0], b[1] - a[1]
            dp = ex * (p[1] - a[1]) - ey * (p[0] - a[0])
            dq = ex * (q[1] - a[1]) - ey * (q[0] - a[0])
            t = dp / (dp - dq)
            return p[0] + t * (q[0] - p[0]), p[1] + t * (q[1] - p[1])
        for i, q in enumerate(entrada):
            p = entrada[i - 1]
            if dentro(q):
                if not dentro(p):
                    saida.append(corte(p, q))
                saida.append(q)
            elif dentro(p):
                saida.append(corte(p, q))
    return saida


def area_em_comum(a: Sequence[Ponto], b: Sequence[Ponto]) -> float:
    """Área (m²) da interseção de dois polígonos simples: triangula os dois e soma a interseção de cada par de
    triângulos (convexo com convexo, recorte de Sutherland–Hodgman). O contorno que o corte de orelhas recusa (lado de
    largura nula, auto-toque) sai pelos trapézios (`triangular_robusto`, 15/12/2026): o redesenho da planta não quebra
    por um contorno ruim; o polígono simples sai bit a bit como antes."""
    from estructo.geometria.triangulacao import triangular_robusto
    pa, ta = triangular_robusto(list(a))
    pb, tb = triangular_robusto(list(b))
    tri_a = [[pa[i] for i in t] for t in ta]
    tri_b = [[pb[i] for i in t] for t in tb]
    soma = 0.0
    for x in tri_a:
        xmin, xmax = min(p[0] for p in x), max(p[0] for p in x)
        ymin, ymax = min(p[1] for p in x), max(p[1] for p in x)
        for y in tri_b:
            if (max(p[0] for p in y) < xmin or min(p[0] for p in y) > xmax
                    or max(p[1] for p in y) < ymin or min(p[1] for p in y) > ymax):
                continue
            r = _recorte_convexo(x, y)
            if len(r) >= 3:
                soma += pg.area(r)
    return soma


def _area_em_comum(painel: Sequence[Ponto], laje: Sequence[Ponto]) -> bool:
    """A laje cobre alguma área do painel (só encostar na borda, como a laje do painel vizinho, não conta)."""
    a, b = _caixa_contorno(tuple(painel)), _caixa_contorno(tuple(laje))
    largura = min(a[2], b[2]) - max(a[0], b[0]) - 2e-6      # a caixa guardada tem 1e-6 de folga de cada lado
    altura = min(a[3], b[3]) - max(a[1], b[1]) - 2e-6
    if largura <= 0 or altura <= 0 or largura * altura <= 1e-6:
        return False             # a área em comum não passa da das caixas (J.7)
    if _reto(painel) and _reto(laje):
        return True              # MT.2i: a parte comum de dois retângulos é a das caixas
    return area_em_comum(painel, laje) > 1e-6


def _reto(contorno: Sequence[Ponto]) -> bool:
    """O contorno é um retângulo de lados paralelos aos eixos."""
    if len(contorno) != 4:
        return False
    (ax, ay), (bx, by), (cx, cy), (dx, dy) = contorno
    return ax == bx and by == cy and cx == dx and dy == ay or ay == by and bx == cx and cy == dy and dx == ax


FOLGA_OCULTA = 0.005      # m: aresta de vizinho a até 5 mm da borda do que está por cima também fica escondida


def _distancia_ao_segmento(p, a, b) -> float:
    ax, ay = a
    dx, dy = b[0] - ax, b[1] - ay
    comp2 = dx * dx + dy * dy
    t = 0.0 if comp2 <= 0 else max(0.0, min(1.0, ((p[0] - ax) * dx + (p[1] - ay) * dy) / comp2))
    return math.hypot(p[0] - (ax + t * dx), p[1] - (ay + t * dy))


TOL_ARESTA_APOIADA = 0.003     # m: a aresta da laje a até 3 mm da face de viga ou pilar é a própria face
SENO_PARALELA = math.sin(math.radians(1.0))   # face paralela à aresta da laje (até 1°, como o Ajustar face, D-68)


def _t_do_cruzamento(a, b, c, d):
    """Parâmetro t em a→b do cruzamento com c→d (None se paralelos ou fora de c→d)."""
    rx, ry = b[0] - a[0], b[1] - a[1]
    sx, sy = d[0] - c[0], d[1] - c[1]
    den = rx * sy - ry * sx
    if abs(den) <= 1e-15:
        return None
    t = ((c[0] - a[0]) * sy - (c[1] - a[1]) * sx) / den
    u = ((c[0] - a[0]) * ry - (c[1] - a[1]) * rx) / den
    return t if -1e-12 <= u <= 1 + 1e-12 else None


def arestas_livres_da_laje(laje: "Figura", apoios: Iterable["Figura"]) -> list:
    """Pedido de 11/11/2026 10h01 (linha clara sobre a face da viga na plotagem): os trechos do contorno da laje (e dos
    furos) que não estão sobre viga ou pilar. O trecho sobre a face já é desenhado pela viga ou pelo pilar; desenhado
    de novo, na pena da laje, aparece ao lado da face. Cada aresta é cortada nos cruzamentos com os contornos dos
    apoios e nas projeções dos vértices deles; cada pedaço vale pelo ponto do meio (dentro do apoio ou a até
    TOL_ARESTA_APOIADA da borda dele = coberto). Pedaços livres vizinhos se juntam; menores que a tolerância somem."""
    return _arestas_livres(laje, _aneis_dos_apoios(apoios))


def _aneis_dos_apoios(apoios: Iterable["Figura"]) -> list:
    """(contorno, caixa crescida pela tolerância) de cada contorno de apoio, na ordem."""
    tol = TOL_ARESTA_APOIADA
    saida = []
    for f in apoios:
        for c in f.contornos:
            if len(c) < 3:
                continue
            saida.append((c, (min(x for x, _ in c) - tol, min(y for _, y in c) - tol,
                              max(x for x, _ in c) + tol, max(y for _, y in c) + tol)))
    return saida


# A.3 do 3º ranking de desempenho (13/12/2026): as arestas livres de cada laje só leem os anéis dela e os dos apoios
# que tocam a caixa dela (na ordem); ficam guardadas por esses valores, e as caixas dos apoios saem uma vez para todas
# as lajes (cada laje refazia as caixas de todos os apoios). Mover um pilar refaz só as lajes em volta dele.
_MEMO_ARESTAS_LIVRES = None


def arestas_livres_das_lajes(lajes: Iterable["Figura"], apoios: Iterable["Figura"]) -> dict:
    """{id da laje: `arestas_livres_da_laje(laje, apoios)`} de cada laje."""
    aneis = _aneis_dos_apoios(apoios)
    return {f.elemento_id: _arestas_livres(f, aneis, guardar=True) for f in lajes}


def _arestas_livres(laje: "Figura", aneis_apoios: list, guardar: bool = False) -> list:
    global _MEMO_ARESTAS_LIVRES
    aneis_laje = [c for c in tuple(laje.contornos) + tuple(laje.furos) if len(c) >= 2]
    if not aneis_laje:
        return []
    tol = TOL_ARESTA_APOIADA
    xs = [x for c in aneis_laje for x, _ in c]
    ys = [y for c in aneis_laje for _, y in c]
    caixa_laje = (min(xs) - tol, min(ys) - tol, max(xs) + tol, max(ys) + tol)
    aneis, caixas = [], []
    for c, cx in aneis_apoios:
        if cx[0] <= caixa_laje[2] and cx[2] >= caixa_laje[0] and cx[1] <= caixa_laje[3] and cx[3] >= caixa_laje[1]:
            aneis.append(c)
            caixas.append(cx)
    if not guardar:
        return _arestas_livres_conta(aneis_laje, aneis, caixas)
    from estructo.modelo.assinaturas import MemoPeloValor
    if _MEMO_ARESTAS_LIVRES is None:
        _MEMO_ARESTAS_LIVRES = MemoPeloValor()
    chave = (aneis_laje, aneis)
    achou, livres = _MEMO_ARESTAS_LIVRES.achar(laje.elemento_id, chave)
    if not achou:
        livres = tuple(_arestas_livres_conta(aneis_laje, aneis, caixas))
        _MEMO_ARESTAS_LIVRES.guardar(laje.elemento_id, chave, livres)
    return list(livres)


def _arestas_livres_conta(aneis_laje: list, aneis: list, caixas: list) -> list:
    tol = TOL_ARESTA_APOIADA

    def coberto(q, perto, u) -> bool:
        """Dentro do apoio, ou a até `tol` de uma borda dele paralela à aresta (a folga vale só de lado, não na ponta)."""
        for anel in perto:
            if pg.ponto_no_poligono(q, anel) != pg.FORA:
                return True
            for k in range(len(anel)):
                c, d = anel[k], anel[(k + 1) % len(anel)]
                lc = math.dist(c, d)
                if lc <= 1e-12 or abs((d[0] - c[0]) * u[1] - (d[1] - c[1]) * u[0]) / lc > SENO_PARALELA:
                    continue
                t = ((q[0] - c[0]) * (d[0] - c[0]) + (q[1] - c[1]) * (d[1] - c[1])) / (lc * lc)
                if 0.0 <= t <= 1.0 and _distancia_ao_segmento(q, c, d) <= tol:
                    return True
        return False

    livres = []
    for anel in aneis_laje:
        n = len(anel)
        for k in range(n):
            a, b = tuple(anel[k]), tuple(anel[(k + 1) % n])
            comp = math.dist(a, b)
            if comp <= tol:
                continue
            caixa = (min(a[0], b[0]) - tol, min(a[1], b[1]) - tol, max(a[0], b[0]) + tol, max(a[1], b[1]) + tol)
            perto = [r for r, cx in zip(aneis, caixas)
                     if cx[0] <= caixa[2] and cx[2] >= caixa[0] and cx[1] <= caixa[3] and cx[3] >= caixa[1]]
            if not perto:
                livres.append((a, b))
                continue
            ts = {0.0, 1.0}
            ux, uy = (b[0] - a[0]) / comp, (b[1] - a[1]) / comp
            for r in perto:
                for m in range(len(r)):
                    c, d = r[m], r[(m + 1) % len(r)]
                    t = _t_do_cruzamento(a, b, c, d)
                    if t is not None:
                        ts.add(t)
                    proj = ((c[0] - a[0]) * ux + (c[1] - a[1]) * uy) / comp      # vértice do apoio projetado
                    ts.add(proj)
            ts = sorted(t for t in ts if 0.0 <= t <= 1.0)
            inicio = None
            for t0, t1 in zip(ts, ts[1:]):
                if t1 - t0 <= 1e-12:
                    continue
                tm = (t0 + t1) / 2
                livre = not coberto((a[0] + (b[0] - a[0]) * tm, a[1] + (b[1] - a[1]) * tm), perto, (ux, uy))
                if livre and inicio is None:
                    inicio = t0
                elif not livre and inicio is not None:
                    if (t0 - inicio) * comp > tol:
                        livres.append(((a[0] + (b[0] - a[0]) * inicio, a[1] + (b[1] - a[1]) * inicio),
                                       (a[0] + (b[0] - a[0]) * t0, a[1] + (b[1] - a[1]) * t0)))
                    inicio = None
            if inicio is not None and (1.0 - inicio) * comp > tol:
                livres.append(((a[0] + (b[0] - a[0]) * inicio, a[1] + (b[1] - a[1]) * inicio), b))
    return livres


def _caixa_dos_aneis(aneis, margem: float = 0.0) -> tuple[float, float, float, float] | None:
    """Caixa (m) dos anéis, alargada pela margem; None sem pontos."""
    xs = [p[0] for a in aneis for p in a]
    if not xs:
        return None
    ys = [p[1] for a in aneis for p in a]
    return (min(xs) - margem, min(ys) - margem, max(xs) + margem, max(ys) + margem)


# IU.F126 (16/12/2026): caixa (sem margem) de cada contorno, guardada pelo objeto ({id: (contorno, caixa)}); o contorno
# guardado impede que o endereço seja reaproveitado. Os contornos da cobertura são os mesmos objetos de um desenho para o
# outro (as figuras que não mudam ficam), e a região mexida pedia os pontos dos ~800 contornos do LAZER (OBRA-7)
_CAIXAS_DOS_CONTORNOS: dict = {}
_MAXIMO_CAIXAS_CONTORNOS = 50_000


def _caixa_do_contorno(c) -> tuple[float, float, float, float] | None:
    """`_caixa_dos_aneis((c,))` guardada pelo objeto."""
    achada = _CAIXAS_DOS_CONTORNOS.get(id(c))
    if achada is not None and achada[0] is c:
        return achada[1]
    caixa = _caixa_dos_aneis((c,))
    if len(_CAIXAS_DOS_CONTORNOS) >= _MAXIMO_CAIXAS_CONTORNOS:
        _CAIXAS_DOS_CONTORNOS.clear()
    _CAIXAS_DOS_CONTORNOS[id(c)] = (c, caixa)
    return caixa


def _sobras_por_identidade(velhos, novos) -> tuple[list, list]:
    """IU.F126: os contornos de `velhos` e de `novos` que sobram depois de casar os mesmos objetos (com repetição). A
    diferença por igualdade das sobras é a mesma das listas inteiras (o que casou pela identidade é igual nos dois
    lados), sem pedir o hash dos ~800 contornos que ficam a cada desenho."""
    from collections import Counter
    saldo = Counter(map(id, novos))
    saldo.subtract(map(id, velhos))
    if not any(saldo.values()):
        return [], []
    falta_v = {k: -v for k, v in saldo.items() if v < 0}
    falta_n = {k: v for k, v in saldo.items() if v > 0}
    sobra_v, sobra_n = [], []
    for c, falta, sobra in [(c, falta_v, sobra_v) for c in velhos] + [(c, falta_n, sobra_n) for c in novos]:
        k = falta.get(id(c))
        if k:
            falta[id(c)] = k - 1
            sobra.append(c)
    return sobra_v, sobra_n


def _caixas_que_cruzam(caixas, outras) -> np.ndarray:
    """IU.F126: para cada caixa de `caixas` (n × 4), se cruza alguma de `outras` (m × 4): `_caixas_cruzam(a, b, 0.0)` em
    lote (as mesmas comparações, em float64 como as do Python)."""
    a = np.asarray(caixas, dtype=float).reshape(-1, 4)[:, None, :]
    b = np.asarray(outras, dtype=float).reshape(-1, 4)[None, :, :]
    longe = (a[..., 0] > b[..., 2]) | (b[..., 0] > a[..., 2]) | (a[..., 1] > b[..., 3]) | (b[..., 1] > a[..., 3])
    return ~longe.all(axis=1)


def _regiao_mexida_da_cobertura(antes: tuple, agora: tuple, margem: float) -> np.ndarray | None:
    """IU.F121: caixas da cobertura em que a união pode ter mudado de um desenho para o outro. `antes` e `agora` são as
    tuplas (cheios, vazados) de contornos. Entram as caixas dos contornos que entraram ou saíram (alargadas pela
    `margem`, que cobre o deslocamento da folga com a esquadria) e as de todos os contornos, antigos e novos, que tocam
    nelas: uma aresta de um contorno que ficou, cortada por um que mudou, termina num ponto arredondado novo no Clipper,
    e o traço dela muda dentro da própria caixa. None: nada mudou.

    IU.F126 (16/12/2026): o que entrou ou saiu sai das sobras do casamento pela identidade (`_sobras_por_identidade`),
    as caixas pelo objeto (`_caixa_do_contorno`) e o cruzamento em lote; devolve as caixas (r × 4, numpy). As mesmas
    caixas da conta de antes (a ordem e as repetidas não contam: a região só serve para «cruza alguma?»)."""
    from collections import Counter
    caixas_mexidas = []
    todos = {}
    for velhos, novos in zip(antes, agora):
        sv, sn = _sobras_por_identidade(velhos, novos)
        if sv or sn:
            cv, cn = Counter(sv), Counter(sn)
            for c in (cv - cn) + (cn - cv):
                caixa = _caixa_do_contorno(c)
                if caixa is not None:
                    caixas_mexidas.append(caixa)
        for c in (*velhos, *novos):
            todos[id(c)] = c
    if not caixas_mexidas:
        return None
    mexidas = np.asarray(caixas_mexidas, dtype=float) + np.array([-margem, -margem, margem, margem])
    caixas = [caixa for caixa in map(_caixa_do_contorno, todos.values()) if caixa is not None]
    if not caixas:
        return mexidas
    caixas = np.asarray(caixas, dtype=float) + np.array([-margem, -margem, margem, margem])
    return np.concatenate([mexidas, caixas[_caixas_que_cruzam(caixas, mexidas)]])


def _aneis_do_vizinho(f) -> list:
    """Os anéis fechados (o 1º ponto repetido no fim) dos contornos e furos do vizinho."""
    return [tuple(a) + (a[0],) for a in f.contornos + f.furos if len(a) >= 2]


def linhas_visiveis_dos_vizinhos(figuras: Sequence[Figura], tipos_visiveis=None,
                                 folga: float = FOLGA_OCULTA,
                                 guarda: dict | None = None) -> dict[tuple[str, str], list[tuple[Ponto, ...]]]:
    """Arestas dos vizinhos (camadas "abaixo" e "acima") que ficam fora do que o pavimento ativo cobre em planta.

    Pedido do Eng. Rodrigo (10/11/2026): "linhas fantasmas de geometria oculta ainda surgem quando o zoom está longe".
    A planta escondia o vizinho só pela ordem de desenho (atrás do preenchimento das lajes, vigas e pilares); com o zoom
    longe, a caneta de 1 pixel do vizinho passa da borda do preenchimento e a linha escondida aparece. Aqui a linha
    escondida sai da geometria (remoção de linhas ocultas em planta): cobertura = união das lajes, vigas e pilares do
    pavimento ativo, sem os furos e as aberturas (por onde se vê o de baixo), alargada pela `folga` para levar junto a
    aresta que coincide com uma borda; as arestas dos vizinhos são recortadas por ela (Clipper, diferença de caminhos
    abertos). Retorna, por (elemento, camada) do vizinho, as polilinhas que sobram (lista vazia: tudo escondido).

    IU.F121 (15/12/2026, o «depois» do grip no LAZER da OBRA-7): com `guarda` (um dicionário da vista, o mesmo a cada
    desenho), o vizinho com os mesmos anéis e longe do que mudou na cobertura (`_regiao_mexida_da_cobertura`) fica com
    as linhas do desenho anterior; só os de perto passam pelo Clipper de novo. A cobertura é sempre a inteira, como
    antes: o resultado é o mesmo da conta inteira (ESTRUCTO_CONFERIR_PLANTA=1 confere)."""
    import pyclipper
    from estructo.geometria.encontros import ESCALA, _int

    def visivel(tipo):
        return tipos_visiveis is None or tipo in tipos_visiveis

    # IU.F126: pelo índice das figuras do ativo por tipo (`figuras_ativas`, na ordem de `figuras`); só a abertura dá
    # contornos vazados e só a laje dá furos
    cheios = [c for f in figuras_ativas(figuras, ("Laje", "Viga", "Pilar")) if visivel(f.tipo)
              for c in f.contornos if len(c) >= 3]
    vazados = [c for f in figuras_ativas(figuras, ("Abertura", "Laje")) if visivel(f.tipo)
               for c in (f.contornos if f.tipo == "Abertura" else f.furos) if len(c) >= 3]
    vizinhos = [f for f in figuras if f.camada != "ativo" and visivel(f.tipo)]
    saida: dict[tuple[str, str], list[tuple[Ponto, ...]]] = {}
    if not vizinhos:
        return saida
    chave_cobertura = (folga, tuple(cheios), tuple(vazados))
    antiga = guarda.get("cobertura") if guarda is not None else None
    cobertura = []
    if antiga is not None and antiga[0] == chave_cobertura:     # IU.F121: a mesma cobertura do desenho anterior
        cobertura = antiga[1]
    elif cheios:
        of = pyclipper.PyclipperOffset()
        for c in cheios:
            of.AddPath(_int(c), pyclipper.JT_MITER, pyclipper.ET_CLOSEDPOLYGON)
        cobertura = of.Execute(folga * ESCALA)
        if vazados and cobertura:
            of = pyclipper.PyclipperOffset()
            for c in vazados:
                of.AddPath(_int(c), pyclipper.JT_MITER, pyclipper.ET_CLOSEDPOLYGON)
            buracos = of.Execute(-folga * ESCALA)
            if buracos:
                pc = pyclipper.Pyclipper()
                pc.AddPaths(cobertura, pyclipper.PT_SUBJECT, True)
                pc.AddPaths(buracos, pyclipper.PT_CLIP, True)
                cobertura = pc.Execute(pyclipper.CT_DIFFERENCE, pyclipper.PFT_NONZERO, pyclipper.PFT_NONZERO)
    anteriores = None             # IU.F121: (elemento, camada) → (anéis, linhas, caixa, figura) do desenho anterior
    regiao = ()
    if guarda is not None:
        if antiga is not None and antiga[0][0] == folga:
            regiao = (_regiao_mexida_da_cobertura(antiga[0][1:], chave_cobertura[1:], 2 * folga + 1e-3)
                      if antiga[0] != chave_cobertura else None)
            anteriores = guarda.get("vizinhos")
        guarda["cobertura"] = (chave_cobertura, cobertura)
        guarda["vizinhos"] = novos_guardados = {}
    for f in vizinhos:
        if guarda is not None:
            chave = (f.elemento_id, f.camada)
            velho = anteriores.get(chave) if anteriores is not None else None
            # IU.F126: a mesma figura (objeto) tem os mesmos anéis; a região em lote (`_caixas_que_cruzam`)
            if velho is not None and (velho[3] is f or velho[0] == _aneis_do_vizinho(f)) and (
                    regiao is None or len(regiao) == 0 or not _caixas_que_cruzam((velho[2],), regiao)[0]):
                saida[chave] = velho[1]
                novos_guardados[chave] = velho if velho[3] is f else (*velho[:3], f)
                continue
        aneis = _aneis_do_vizinho(f)
        if not cobertura:
            saida[(f.elemento_id, f.camada)] = [tuple(map(tuple, a)) for a in aneis]
            if guarda is not None:
                novos_guardados[chave] = (aneis, saida[chave], _caixa_dos_aneis(aneis, 1e-3) or (0, 0, 0, 0), f)
            continue
        pc = pyclipper.Pyclipper()
        for a in aneis:
            pc.AddPath(_int(a), pyclipper.PT_SUBJECT, False)
        pc.AddPaths(cobertura, pyclipper.PT_CLIP, True)
        arvore = pc.Execute2(pyclipper.CT_DIFFERENCE, pyclipper.PFT_NONZERO, pyclipper.PFT_NONZERO)
        # IU.F121: as linhas em ordem fixa (ordenadas). A ordem do Clipper depende da cobertura inteira (a varredura é
        # de toda ela): o vizinho guardado, refeito longe do que mudou, sairia com as mesmas linhas em outra ordem
        saida[(f.elemento_id, f.camada)] = sorted(tuple((x / ESCALA, y / ESCALA) for x, y in linha)
                                                  for linha in pyclipper.OpenPathsFromPolyTree(arvore) if len(linha) >= 2)
        if guarda is not None:
            novos_guardados[chave] = (aneis, saida[chave], _caixa_dos_aneis(aneis, 1e-3) or (0, 0, 0, 0), f)
    import os
    if guarda is not None and os.environ.get("ESTRUCTO_CONFERIR_PLANTA") == "1":
        inteira = linhas_visiveis_dos_vizinhos(figuras, tipos_visiveis, folga)
        assert inteira == saida, "IU.F121: linhas dos vizinhos por partes diferem da conta inteira"
    return saida


# --- J.3b: furo em viga ------------------------------------------------------------------------
def contorno_do_furo(viga, furo) -> tuple[Ponto, ...] | None:
    """Quadro do furo em planta (m): a largura do furo ao longo do eixo e a largura da viga, com o alinhamento e a
    excentricidade dela (PLA-09: o quadro com o X na viga). Furo fora do eixo da viga: None."""
    from estructo.modelo.elementos import ponto_na_viga
    if len(viga.pontos) < 2 or not furo.largura > 0 or not viga.b > 0:
        return None
    lugar = ponto_na_viga(viga, furo.posicao)
    if lugar is None:
        return None
    (cx, cy), (ux, uy) = lugar
    meia = furo.largura / 2
    a, b = (cx - ux * meia, cy - uy * meia), (cx + ux * meia, cy + uy * meia)
    return faixa_viga(a, b, viga.b, viga.alinhamento, viga.excentricidade)


def aresta_mais_proxima(contornos: Sequence[Sequence[Ponto]], ponto: Ponto) -> tuple[Ponto, Ponto] | None:
    """J.15k: a face (aresta do contorno) mais perto do ponto; serve para o Ajustar face escolher a face do elemento
    clicado."""
    melhor, saida = math.inf, None
    for contorno in contornos:
        pts = [tuple(map(float, q)) for q in contorno]
        for a, b in zip(pts, pts[1:] + pts[:1]):
            if math.dist(a, b) <= 1e-9:
                continue
            d = pg.distancia_ponto_segmento(ponto, a, b)
            if d < melhor:
                melhor, saida = d, (a, b)
    return saida


def fundacao_de_cada_pilar(figuras) -> dict[str, str]:
    """Pilar que nasce sobre sapata ou bloco (como em `pilares_sobre_fundacao`) → id da fundação em que nasce."""
    fundacoes = [(f.elemento_id, f.contornos[0]) for f in figuras
                 if f.tipo == "Bloco" and f.camada == "ativo" and f.contornos]
    saida = {}
    for f in figuras:
        if f.tipo != "Pilar" or f.camada != "ativo" or f.situacao != "nasce" or not f.contornos:
            continue
        c = pg.centroide(f.contornos[0])
        ident = next((i for i, anel in fundacoes if pg.ponto_no_poligono(c, anel) != pg.FORA), None)
        if ident is not None:
            saida[f.elemento_id] = ident
    return saida


CHAR_TITULO = 0.95            # largura de um caractere do título (Romans), em alturas de texto
ALTURA_CAIXA_PILAR_MM = 7.0   # mm de papel: nome (3,2) + vão + seção (2,4) do título do pilar
PASSOS_AFASTAR_MM = (8.0, 12.0, 16.0)   # mm de papel: distâncias tentadas ao afastar o título


def _caixa_titulo_pilar(f: Figura, ancora: Ponto, k: float) -> tuple[float, float, float, float]:
    """Caixa (m) do título do pilar com o canto de cima à esquerda em `ancora` (o texto desce e vai à direita)."""
    largura = max(len(f.titulo or "") * ALTURAS_TEXTO_MM["titulo"],
                  len(f.dimensao or "") * ALTURAS_TEXTO_MM["dimensao"]) * CHAR_TITULO * k
    return (ancora[0], ancora[1] - ALTURA_CAIXA_PILAR_MM * k, ancora[0] + largura, ancora[1])


def _caixa_titulo_viga(f: Figura, k: float) -> tuple[float, float, float, float]:
    """Caixa (m) aproximada do título da viga («V314 10/75», nome e seção numa linha) no ponto e no ângulo dele, com a
    base do texto no ponto: a caixa do retângulo girado."""
    a = ALTURAS_TEXTO_MM
    comp = (len(f.titulo or "") * a["titulo"] + (len(f.dimensao or "") + 1) * a["dimensao"]) * CHAR_TITULO * k
    alto = a["titulo"] * k
    ang = math.radians(f.angulo_rotulo or 0.0)
    u, n = (math.cos(ang), math.sin(ang)), (-math.sin(ang), math.cos(ang))
    ini = {"inicio": 0.0, "fim": -comp}.get(f.ancora_rotulo, -comp / 2.0)
    x, y = f.posicao_rotulo
    cantos = [(x + u[0] * t + n[0] * h, y + u[1] * t + n[1] * h) for t in (ini, ini + comp) for h in (0.0, alto)]
    xs, ys = [c[0] for c in cantos], [c[1] for c in cantos]
    return min(xs), min(ys), max(xs), max(ys)


def _mesma_caixa(a, b, tol: float = 0.01) -> bool:
    return all(abs(p - q) <= tol for p, q in zip(a, b))


def afastar_titulos_de_pilares(figuras: Sequence[Figura], denominador: float) -> list[Figura]:
    """Títulos de pilares próximos sem sobreposição (OBRA-3 R02 folha 012, 09/12/2026: P104 sobre P2, P107 sobre P7;
    a entrega afasta o título e liga com linha de chamada). Em ordem de cima para baixo e da esquerda para a direita,
    o título que encosta num título já posto ou noutro pilar vai para o primeiro lugar livre em volta (direita,
    baixo, cima, esquerda; 8, 12 e 16 mm de papel) e fica como movido, o que lhe dá a linha de chamada (PLA-37).
    Título movido pelo grip fica onde está. Só para a plotagem: o modelo não muda."""
    k = denominador / 1000.0
    pilares = [f for f in figuras if f.tipo == "Pilar" and f.camada == "ativo" and f.contornos and f.titulo]
    if len(pilares) < 2:
        return list(figuras)
    caixas_pilar = {f.elemento_id: _caixa_de(f.contornos) for f in pilares}
    # o lugar novo do título não cai sobre o título de uma viga (o P801 (INC) ia para cima do título da V314, OBRA-3
    # R02 folha 023)
    caixas_vigas = [_caixa_titulo_viga(f, k) for f in figuras if f.tipo == "Viga" and f.camada == "ativo" and f.titulo]

    def livre(f, caixa, postas) -> bool:
        if any(_tocam(caixa, c) for c in postas):
            return False
        # o pilar no mesmo lugar (o inclinado P801 que chega sobre o P108, OBRA-3 R02 folha 023) conta como o próprio:
        # o título dele vai para um lugar livre em volta dos dois
        proprio = caixas_pilar[f.elemento_id]
        return not any(_tocam(caixa, cp) for ident, cp in caixas_pilar.items()
                       if ident != f.elemento_id and not _mesma_caixa(cp, proprio))

    postas = [_caixa_titulo_pilar(f, f.posicao_rotulo, k) for f in pilares if f.titulo_movido]
    novas: dict[str, Figura] = {}
    for f in sorted((f for f in pilares if not f.titulo_movido),
                    key=lambda f: (-round(f.posicao_rotulo[1], 3), round(f.posicao_rotulo[0], 3))):
        caixa = _caixa_titulo_pilar(f, f.posicao_rotulo, k)
        if livre(f, caixa, postas):
            postas.append(caixa)
            continue
        x0, y0, x1, y1 = caixas_pilar[f.elemento_id]
        alto = ALTURA_CAIXA_PILAR_MM * k
        escolhida = None
        for passo in PASSOS_AFASTAR_MM:
            d = passo * k
            bx, by = f.posicao_rotulo
            w, m = caixa[2] - caixa[0], d / 2
            for ancora in ((bx + d, by), (bx, by - d), (bx + d, by - d),        # direita, baixo, baixo à direita
                           (x0, y1 + alto + m), (x1 + m, y1 + alto + m),        # em cima, em cima à direita
                           (x0 - m - w, by)):                                  # à esquerda
                c = _caixa_titulo_pilar(f, ancora, k)
                if livre(f, c, postas) and not _tocam(c, (x0, y0, x1, y1)) \
                        and not any(_tocam(c, cv) for cv in caixas_vigas):
                    escolhida = (ancora, c)
                    break
            if escolhida:
                break
        if escolhida is None:
            postas.append(caixa)
            continue
        ancora, c = escolhida
        postas.append(c)
        novas[f.elemento_id] = replace(f, posicao_rotulo=ancora, titulo_movido=True)
    return [novas.get(f.elemento_id, f) if f.tipo == "Pilar" and f.camada == "ativo" else f for f in figuras]


LARGURA_NIVEL_LAJE_MM = 20.0      # mm de papel: o símbolo e o texto do nível da laje («+17,20 m»)
PASSO_AFASTAR_LAJE_MM = 2.0       # mm de papel entre as posições tentadas ao escorregar o título da laje
ALCANCE_AFASTAR_LAJE_MM = 60.0    # mm de papel: o mais longe que o título escorrega


def caixa_titulo_laje(f: Figura, ponto: Ponto, k: float) -> tuple[float, float, float, float]:
    """Caixa (m) do título da laje com o ponto do título em `ponto`: o nome em cima (centrado, base no ponto), o h=
    embaixo e a marca de nível automática `MARCA_NIVEL_ABAIXO_MM` abaixo do ponto (`posicoes_marcas_nivel` da tela)."""
    a = ALTURAS_TEXTO_MM
    largura = max(len(f.titulo or "") * a["titulo"], len(f.dimensao or "") * a["dimensao"]) * CHAR_TITULO
    if f.nivel is not None and f.marcas_nivel is None:
        largura = max(largura, LARGURA_NIVEL_LAJE_MM)
        baixo = MARCA_NIVEL_ABAIXO_MM + 1.0
    else:
        baixo = a["dimensao"] + 1.0
    # o nome fica todo acima do ponto com a caixa inteira da fonte (≈ 1,5 vez a altura da letra) e 1 mm de folga
    caixa = (ponto[0] - (largura / 2 + 1.0) * k, ponto[1] - baixo * k, ponto[0] + (largura / 2 + 1.0) * k,
             ponto[1] + (1.5 * a["titulo"] + 1.0) * k)
    if f.angulo_rotulo:      # rampa: o título gira com ela, e as marcas de nível ficam do outro lado da seta
        ang = math.radians(f.angulo_rotulo)
        c, s = math.cos(ang), math.sin(ang)
        t, baixo = (largura / 2 + 1.0) * k, (a["dimensao"] + 1.0) * k
        return _caixa_de([[(ponto[0] + c * x - s * y, ponto[1] + s * x + c * y) for x in (-t, t)
                           for y in (-baixo, (1.5 * a["titulo"] + 1.0) * k)]])
    if f.direcao:            # o símbolo da direção das vigotas, acima do título, anda junto com ele
        dx, dy = ponto[0] - f.posicao_rotulo[0], ponto[1] - f.posicao_rotulo[1]
        xs = [x + dx for seg in f.direcao for x, _y in seg]
        ys = [y + dy for seg in f.direcao for _x, y in seg]
        caixa = (min(caixa[0], min(xs)), min(caixa[1], min(ys)), max(caixa[2], max(xs)), max(caixa[3], max(ys)))
    return caixa


def marca_acima_no_patamar(f: Figura, ponto: Ponto, figuras: Sequence[Figura], denominador: float) -> Ponto:
    """VI.10e4: no patamar curto em que chega uma rampa, a marca de nível automática (em `ponto`) que cai sobre o título de
    uma viga vai para cima do título da laje, junto da borda esquerda, se cabe na laje; senão fica onde está."""
    pontas = [q for g in figuras if g.pontas_rampa and g.camada == f.camada for q, _z in g.pontas_rampa]
    if f.pontas_rampa or not f.contornos or all(pg.ponto_no_poligono(q, f.contornos[0]) == pg.FORA for q in pontas):
        return ponto
    k = denominador / 1000.0
    largura, alto = LARGURA_NIVEL_LAJE_MM * k, ALTURA_SIMBOLO_NIVEL_MM * k

    def caixa(p):
        return p[0] - alto, p[1] - alto / 2, p[0] + largura, p[1] + alto

    vigas = (g for g in figuras if g.tipo == "Viga" and g.camada == f.camada and g.titulo)
    if not any(_tocam(caixa(ponto), _caixa_titulo_viga(g, k)) for g in vigas):
        return ponto
    novo = (_caixa_de(f.contornos)[0] + 3.0 * k, f.posicao_rotulo[1] + MARCA_NIVEL_ACIMA_MM * k)
    x0, y0, x1, y1 = caixa(novo)
    cabe = all(pg.ponto_no_poligono(q, f.contornos[0]) != pg.FORA for q in (novo, (x1, y0), (x1, y1), (novo[0], y1)))
    return novo if cabe else ponto


def afastar_titulos_de_lajes(figuras: Sequence[Figura], denominador: float) -> list[Figura]:
    """Título da laje fora de cima dos pilares (OBRA-3 R02 folha 023, 10/12/2026: L306, faixa de 46 cm, com o título
    sobre o P9). O título que encosta na seção de um pilar escorrega ao longo da laje (na direção mais comprida dela
    primeiro, depois na outra) até o lugar livre mais perto sem pilar nem título de pilar, com o ponto ainda dentro da
    laje, como a entrega (L306 entre o P8 e o P9). Título movido pelo grip e laje com marcas de nível gravadas ficam
    como estão. Só para a plotagem: o modelo não muda. Chamar depois de `afastar_titulos_de_pilares` (os títulos dos
    pilares já no lugar final)."""
    k = denominador / 1000.0
    pilares = [f for f in figuras if f.tipo == "Pilar" and f.camada == "ativo" and f.contornos]
    lajes = [f for f in figuras if f.tipo == "Laje" and f.camada == "ativo" and f.contornos and f.titulo
             and not f.titulo_movido and not f.sem_contorno]
    if not pilares or not lajes:
        return list(figuras)
    m = 1.0 * k                                   # 1 mm de papel de folga em volta do pilar e do título dele
    secoes = [_caixa_de(f.contornos) for f in pilares]
    ocupados = secoes + [_caixa_titulo_pilar(f, f.posicao_rotulo, k) for f in pilares if f.titulo]
    ocupados = [(c[0] - m, c[1] - m, c[2] + m, c[3] + m) for c in ocupados]
    novas: dict[str, Figura] = {}
    for f in lajes:
        # só o título sobre a seção de um pilar escorrega: encostar só no título do pilar fica como está (nas lajes
        # pequenas do Superior, aprovadas em 09/12, o lugar livre caía sobre vigas e cotas, que a busca não vê)
        if not any(_tocam(caixa_titulo_laje(f, f.posicao_rotulo, k), o) for o in secoes):
            continue
        x0, y0, x1, y1 = _caixa_de(f.contornos)
        eixos = [(0.0, 1.0), (1.0, 0.0)] if (y1 - y0) >= (x1 - x0) else [(1.0, 0.0), (0.0, 1.0)]
        bx, by = f.posicao_rotulo
        escolhido = None
        passos = int(ALCANCE_AFASTAR_LAJE_MM / PASSO_AFASTAR_LAJE_MM)
        for n in range(1, passos + 1):
            d = n * PASSO_AFASTAR_LAJE_MM * k
            for ux, uy in eixos:
                for s in (1.0, -1.0):
                    p = (bx + s * ux * d, by + s * uy * d)
                    if pg.ponto_no_poligono(p, f.contornos[0]) != pg.DENTRO:
                        continue
                    c = caixa_titulo_laje(f, p, k)
                    if not any(_tocam(c, o) for o in ocupados):
                        escolhido = p
                        break
                if escolhido:
                    break
            if escolhido:
                break
        if escolhido is None:
            continue
        dx, dy = escolhido[0] - bx, escolhido[1] - by
        direcao = tuple(tuple((x + dx, y + dy) for x, y in seg) for seg in f.direcao) if f.direcao else f.direcao
        novas[f.elemento_id] = replace(f, posicao_rotulo=escolhido, direcao=direcao)
        ocupados.append(caixa_titulo_laje(f, escolhido, k))
    if not novas:
        return list(figuras)
    return [novas.get(f.elemento_id, f) if f.tipo == "Laje" and f.camada == "ativo" else f for f in figuras]


def pilares_sobre_fundacao(figuras) -> set[str]:
    """Pedido do Eng. Rodrigo (21/11/2026): pilares que nascem sobre uma sapata ou um bloco (figura "Bloco" da camada
    ativa): o centro da seção dentro do contorno da fundação. No modo de plotagem eles ficam sem os traços a 45°."""
    fundacoes = [f.contornos[0] for f in figuras if f.tipo == "Bloco" and f.camada == "ativo" and f.contornos]
    saida = set()
    for f in figuras:
        if f.tipo != "Pilar" or f.camada != "ativo" or f.situacao != "nasce" or not f.contornos:
            continue
        c = pg.centroide(f.contornos[0])
        if any(pg.ponto_no_poligono(c, anel) != pg.FORA for anel in fundacoes):
            saida.add(f.elemento_id)
    return saida


# AT.1 (D-2290): o símbolo fica a esta distância (m) da face do apoio (ou do centro, sem pilar), sobre o trecho articulado
AFASTAMENTO_ARTICULACAO = 0.20


def _texto_fator(f: float) -> str:
    return f"{f:.2f}".rstrip("0").rstrip(".").replace(".", ",") if f > 0 else "0"


def simbolos_de_articulacao(articulacoes, pontos, pilares: Sequence[Sequence[Ponto]] = ()) -> tuple:
    """(ponto, ângulo em graus, texto) de cada articulação em trecho da viga: o círculo vai sobre o eixo, do lado do
    trecho articulado, `AFASTAMENTO_ARTICULACAO` além da face do pilar do apoio; o texto é o fator da flexão e, se
    houver, as outras restrições abaixo de 1 com a inicial (L flexão lateral, T torção, V translação vertical), como o
    valor do fator no símbolo do TQS."""
    from estructo.analitico import articulacao as art
    pontos = [tuple(map(float, p)) for p in pontos]
    if len(pontos) < 2:
        return ()
    trechos, acum = [], 0.0
    for a, b in zip(pontos, pontos[1:]):
        c = math.dist(a, b)
        if c > pg.TOL:
            trechos.append((acum, c, a, b))
            acum += c
    if not trechos:
        return ()

    def em(s):
        s0, c, p0, p1 = next((t for t in trechos if t[0] - 1e-9 <= s <= t[0] + t[1] + 1e-9), trechos[-1])
        u = (s - s0) / c
        return (p0[0] + u * (p1[0] - p0[0]), p0[1] + u * (p1[1] - p0[1])), \
            math.degrees(math.atan2(p1[1] - p0[1], p1[0] - p0[0]))

    saida = []
    for a in articulacoes:
        if not isinstance(a, dict) or not art.articulada(a):
            continue
        sinal = 1.0 if a.get("lado") == "inicio" else -1.0
        s_apoio = float(a.get("s", 0.0))
        d = 0.0                                          # a face do pilar do apoio, andando 5 cm por vez (até 3 m)
        while d < 3.0 and any(len(c) >= 3 and pg.ponto_no_poligono(em(min(max(s_apoio + sinal * d, 0.0), acum))[0], c)
                              != pg.FORA for c in pilares):
            d += 0.05
        s = min(max(s_apoio + sinal * min(d + AFASTAMENTO_ARTICULACAO, acum / 2), 0.0), acum)
        ponto, angulo = em(s)
        ff, fl, ft, ftr = art.fatores(a)
        texto = " ".join([_texto_fator(ff)] + [f"{k}{_texto_fator(f)}" for k, f in (("L", fl), ("T", ft), ("N", ftr))
                                                 if f < 1.0])
        saida.append((ponto, angulo, texto))
    return tuple(saida)
