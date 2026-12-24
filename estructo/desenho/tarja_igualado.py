"""Tarja «Elemento IGUALADO» (pedido do Eng. Rodrigo, 21/11/2026, com a figura do BE13 do escritório). Sem Qt.

O elemento igualado a outro pelo «Igualar elementos similares» (`modelo.igualacao`) continua com o detalhe próprio no
editor de armaduras, mas quem vai para a prancha é o detalhe do grupo; para não confundir, o desenho dele leva uma tarja
vermelha grande na diagonal (de baixo à esquerda para cima à direita, como a figura) com o texto «Elemento IGUALADO».
A tarja fica num nível próprio («Tarja IGUALADO»), vermelho na tela (`cores_tela`).
"""
from __future__ import annotations

import math

from estructo.desenho import documento as dd
from estructo.desenho.detalhes_tipicos import Primitiva
from estructo.modelo.elementos import DesenhoPlanta

N_TARJA = 249
NOME_NIVEL = "Tarja IGUALADO"
TEXTO = "Elemento IGUALADO"
LARGURA = 0.16                 # largura da faixa / diagonal do desenho (figura do BE13)
EXCESSO = 0.06                 # a faixa passa das pontas da diagonal (fração dela)
OCUPACAO = 0.62                # comprimento do texto / diagonal
LARGURA_LETRA = 0.8            # largura média da letra (Romans) / altura, como `sapata_desenho.LARGURA_LETRA`
TEXTO_MINIMO_MM = 5.0          # letra mínima da tarja em inclinação fixa («IMPOSSÍVEL DIMENSIONAR»), no papel


def tem_tarja(doc: dd.DocumentoDesenho) -> bool:
    return doc.nivel(N_TARJA) is not None


def tarjar(doc: dd.DocumentoDesenho, grupo: str = "") -> bool:
    """Põe a tarja sobre o desenho (uma vez só). `grupo`: o nome do detalhe do grupo («B1=B2»), guardado em
    `doc.aplicacao["igualado_em"]`. Devolve se pôs."""
    if tem_tarja(doc):
        return False
    if not _por_tarja(doc, N_TARJA, NOME_NIVEL, TEXTO):
        return False
    doc.aplicacao = dict(doc.aplicacao or {}, igualado_em=grupo)
    return True


# --- tarja «Desenho fora do projeto» (pedido do Eng. Rodrigo, 25/11/2026) -------------------------------------------
# O detalhe tirado da folha de propósito (Delete/Excluir com confirmação) fica fora da emissão; para ficar bem claro, o
# desenho leva a mesma tarja diagonal vermelha, com outro texto, num nível próprio. Volta para uma folha: a tarja sai.
N_TARJA_FORA = 251                  # 248 é o dos blocos de EPS da treliçada (N_ENCHIMENTO)
NOME_NIVEL_FORA = "Tarja FORA DO PROJETO"
TEXTO_FORA = "Desenho fora do projeto"


def fora_do_projeto(doc: dd.DocumentoDesenho) -> bool:
    return doc.nivel(N_TARJA_FORA) is not None


def tarjar_fora(doc: dd.DocumentoDesenho) -> bool:
    """Põe a tarja «Desenho fora do projeto» (uma vez só). Devolve se pôs."""
    if fora_do_projeto(doc):
        return False
    return _por_tarja(doc, N_TARJA_FORA, NOME_NIVEL_FORA, TEXTO_FORA)


def tirar_tarja_fora(doc: dd.DocumentoDesenho) -> bool:
    """Tira a tarja «Desenho fora do projeto» (o detalhe voltou para uma folha). Devolve se tirou."""
    if not fora_do_projeto(doc):
        return False
    doc.objetos = [o for o in doc.objetos if o.nivel != N_TARJA_FORA]
    doc.niveis = [n for n in doc.niveis if n.numero != N_TARJA_FORA]
    return True


# --- tarja «IMPOSSÍVEL DIMENSIONAR» (pedido do Eng. Rodrigo, 07/12/2026) -------------------------------------------
# O elemento que o dimensionamento recusa (o motivo vai à Central de avisos) sai com a geometria desenhada, sem
# armadura (`aplicacoes.impossivel_dimensionar`), e a mesma faixa vermelha da «IGUALADO», com este texto, a 45°
# («a geometria do elemento pode ser desenhada, mas sem armaduras e com a tarja por cima a 45º»). Na laje, que sai
# na planta do pavimento junto com as outras, a faixa fica sobre a caixa da laje recusada.
N_TARJA_IMPOSSIVEL = 244            # 248 enchimento, 249 igualado, 251 fora do projeto, 252 cotas, 253 forma
NOME_NIVEL_IMPOSSIVEL = "Tarja IMPOSSÍVEL DIMENSIONAR"
TEXTO_IMPOSSIVEL = "IMPOSSÍVEL DIMENSIONAR"
ANGULO_IMPOSSIVEL = math.radians(45.0)


def impossivel(doc: dd.DocumentoDesenho) -> bool:
    return doc.nivel(N_TARJA_IMPOSSIVEL) is not None


def tarjar_impossivel(doc: dd.DocumentoDesenho, caixa: tuple | None = None, limite: tuple | None = None) -> bool:
    """Põe a tarja «IMPOSSÍVEL DIMENSIONAR» a 45° centrada na `caixa` (x0, y0, x1, y1): a das vistas do elemento, ou a
    de um elemento dentro do desenho (a laje recusada na planta); sem ela, o desenho inteiro. `limite`: a caixa cuja
    diagonal a faixa não passa (padrão: a própria `caixa`). Várias caixas no mesmo documento: uma faixa em cada.
    Devolve se pôs."""
    return _por_tarja(doc, N_TARJA_IMPOSSIVEL, NOME_NIVEL_IMPOSSIVEL, TEXTO_IMPOSSIVEL, angulo=ANGULO_IMPOSSIVEL,
                      caixa=caixa, limite=limite)


# --- tarja «NÃO DETALHADA» (EO.2, 07/12/2026, D-1330) -------------------------------------------------------------
# A laje que o detalhamento automático não cobre nesta versão (contorno não retangular, borda livre, furo inclinado:
# `lajes.painel.ErroPainel` «… entra nesta versão», «… fica para a L.7c») não é impossível de dimensionar: a tarja
# «IMPOSSÍVEL DIMENSIONAR» afirmava um defeito do projeto que não existe (OBRA-3: L106, L111, L201, L301…, todas com
# armação na entrega real). Ela sai sem ferro, com a mesma faixa vermelha e o texto «NÃO DETALHADA», para o
# engenheiro detalhar à mão no editor; o motivo vai à Central de avisos.
N_TARJA_NAO_DETALHADA = 243
NOME_NIVEL_NAO_DETALHADA = "Tarja NÃO DETALHADA"
TEXTO_NAO_DETALHADA = "NÃO DETALHADA"


def tarjar_nao_detalhada(doc: dd.DocumentoDesenho, caixa: tuple | None = None, limite: tuple | None = None) -> bool:
    """A tarja «NÃO DETALHADA» a 45°, como a `tarjar_impossivel`. Devolve se pôs."""
    return _por_tarja(doc, N_TARJA_NAO_DETALHADA, NOME_NIVEL_NAO_DETALHADA, TEXTO_NAO_DETALHADA,
                      angulo=ANGULO_IMPOSSIVEL, caixa=caixa, limite=limite)


# --- tarja «CABOS NÃO GERADOS» (pedido do Eng. Rodrigo, 11/12/2026) -----------------------------------------------
# Novo fluxo (thread «Reorganizar o fluxo global e detalhamento»): o processamento global arma a passiva das vigas
# protendidas e os cabos saem no «Gerar detalhamento» ou no botão «Gerar elevação e detalhamento dos cabos» do
# editor. Enquanto isso, o detalhe da viga só com a passiva leva a mesma faixa vermelha a 45° com este texto; ao gerar
# os cabos ele é refeito sem ela.
N_TARJA_SEM_CABOS = 197                 # 220–252 ocupados no detalhe da viga protendida (cabos 230–248)
NOME_NIVEL_SEM_CABOS = "Tarja CABOS NÃO GERADOS"
TEXTO_SEM_CABOS = "CABOS NÃO GERADOS"


def sem_cabos(doc: dd.DocumentoDesenho) -> bool:
    return doc.nivel(N_TARJA_SEM_CABOS) is not None


def tarjar_sem_cabos(doc: dd.DocumentoDesenho, caixa: tuple | None = None) -> bool:
    """A tarja «CABOS NÃO GERADOS» a 45°, como a `tarjar_impossivel`, uma vez só. Devolve se pôs."""
    if sem_cabos(doc):
        return False
    return _por_tarja(doc, N_TARJA_SEM_CABOS, NOME_NIVEL_SEM_CABOS, TEXTO_SEM_CABOS, angulo=ANGULO_IMPOSSIVEL,
                      caixa=caixa)


# --- tarja «DETALHE NÃO EXECUTIVO» (PRE.4b, D-2787) -------------------------------------------------------------------
# O detalhe por viga desenha a caixa b × h, sem a seção I, T, L ou calha, o dente nem a capa da peça pré-moldada. Desde a PRE.6d a
# armadura sai da seção real, mas o desenho não serve para a fábrica: vale o detalhe por peça, quando a peça o tem.
N_TARJA_SECAO = 196
NOME_NIVEL_SECAO = "Tarja DETALHE NÃO EXECUTIVO"
TEXTO_SECAO = "DETALHE NÃO EXECUTIVO"


def tarjar_nao_executivo(doc: dd.DocumentoDesenho) -> bool:
    if doc.nivel(N_TARJA_SECAO) is not None:
        return False
    return _por_tarja(doc, N_TARJA_SECAO, NOME_NIVEL_SECAO, TEXTO_SECAO, angulo=ANGULO_IMPOSSIVEL)


def _por_tarja(doc: dd.DocumentoDesenho, numero: int, nome_nivel: str, texto: str, angulo: float | None = None,
               caixa: tuple | None = None, limite: tuple | None = None) -> bool:
    """A faixa vermelha com o texto, no nível `numero` (a geometria da figura do BE13): na diagonal da caixa do
    desenho ou, com `angulo` (rad), nessa inclinação, centrada na `caixa` (padrão: a do desenho)."""
    c = dd.caixa(doc, so_visiveis=False) if caixa is None else caixa
    if c is None:
        return False
    x0, y0, x1, y1 = c
    dx, dy = x1 - x0, y1 - y0
    diag = math.hypot(dx, dy)
    if diag <= 0:
        return False
    u = (dx / diag, dy / diag) if angulo is None else (math.cos(angulo), math.sin(angulo))
    if angulo is not None:
        # na inclinação fixa, a faixa não passa muito da peça: o lado menor da caixa a 45° (√2·menor), mas nunca com
        # a letra abaixo de TEXTO_MINIMO_MM no papel (a elevação comprida e baixa da viga); e nunca além da diagonal
        # do `limite`
        mm0 = doc.escala / 1000.0
        minimo = len(texto) * LARGURA_LETRA * TEXTO_MINIMO_MM * mm0 / OCUPACAO
        lx0, ly0, lx1, ly1 = limite if limite is not None else c
        diag = min(max(diag, math.hypot(lx1 - lx0, ly1 - ly0)), max(math.sqrt(2.0) * min(dx, dy), minimo))
    n = (-u[1], u[0])
    meio = ((x0 + x1) / 2, (y0 + y1) / 2)
    m = diag * (0.5 + EXCESSO)
    w = diag * LARGURA / 2
    cantos = [(meio[0] + s * m * u[0] + t * w * n[0], meio[1] + s * m * u[1] + t * w * n[1])
              for s, t in ((-1, -1), (1, -1), (1, 1), (-1, 1))]
    if doc.nivel(numero) is None:
        doc.niveis.append(dd.NivelDesenho(numero, nome_nivel))
    doc.objetos.append(dd.ObjetoDesenho(nivel=numero, primitiva=Primitiva("Polilinha", cantos, fechada=True)))
    mm = doc.escala / 1000.0                                   # m do desenho por mm de papel
    comprimento = diag * OCUPACAO
    altura_mm = comprimento / (len(texto) * LARGURA_LETRA * mm)
    altura_mm = min(altura_mm, 0.8 * 2 * w / mm)               # cabe na largura da faixa
    larg = len(texto) * LARGURA_LETRA * altura_mm * mm
    h = altura_mm * mm
    ang = math.atan2(u[1], u[0])
    # a anotação guarda o canto de baixo à esquerda do texto
    p = (meio[0] - u[0] * larg / 2 - n[0] * h / 2, meio[1] - u[1] * larg / 2 - n[1] * h / 2)
    doc.objetos.append(dd.ObjetoDesenho(nivel=numero, anotacao=DesenhoPlanta(
        tipo="Texto", pontos=[p], texto=texto, altura_texto=altura_mm, angulo=ang)))
    return True
