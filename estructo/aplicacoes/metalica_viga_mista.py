"""O desenho das vigas mistas (AS.9g): o corte na viga e o corte ao longo dela, um par por combinação de laje, pino e perfil, e o quadro dos conectores.
Sem Qt. Medidas em mm, com o zero na face de cima da mesa."""
from __future__ import annotations

import re
from collections import Counter

from estructo.aplicacoes import metalica_vistas as mv
from estructo.aplicacoes import sapata_desenho as sd
from estructo.aplicacoes.metalica_folha import (
    COTA_1,
    COTA_2,
    LIGACOES,
    N_CHAPA,
    N_CHUMBADOR,
    N_FURO,
    N_MARCA,
    N_PERFIL,
    N_QUADRO,
    SUBTITULO_MM,
    _documento,
    _Folha,
    _mm,
)
from estructo.aplicacoes.sapata_desenho import N_TITULO
from estructo.desenho.titulos import TITULO_DETALHE_MM
from estructo.modelo import perfis_metalicos as pf
from estructo.modelo import produtos_fechamento as pr
from estructo.modelo import vigas_mistas as mistas

NOME = "Vigas mistas"
ESCALA = 10
MEIA_LAJE = 450.0            # mm mostrados de cada lado da viga
NOTAS = ("Pinos com cabeça de aço com ruptura de 415 MPa ou mais, soldados por arco elétrico à mesa através da fôrma; qualificar a solda antes (AWS D1.1).",
         "Prender a fôrma à mesa a cada 45 cm ou menos.",
         "Armadura de costura (CA-50) em cima da fôrma, atravessando a viga, com a área do relatório Perfis de aço.",
         "Com a borda da laje a menos de 30 cm, armadura em laço em volta dos pinos, com a área do mesmo relatório.")
SEM_ESCORA = "Vigas calculadas sem escoramento durante a concretagem."
COM_ESCORA = "{}scoradas, com as escoras encostadas e sem folga, até o concreto chegar a 75 % do fck."


def _notas(trechos, todos) -> tuple[str, ...]:
    """AS.9l: a nota da escora diz quais vigas a têm. A viga em duas áreas, só uma escorada, é escorada em alguns vãos ou em nenhum.
    `todos`: com os trechos sem pino próprio."""
    com_pinos, por = {(t.apoio.id, t.apoio.ocorrencia) for t in trechos}, {}
    for t in todos:
        if t.mista and (t.apoio.id, t.apoio.ocorrencia) in com_pinos:
            por.setdefault((t.apoio.nome, t.apoio.id, t.apoio.ocorrencia), set()).add(t.escorada)

    def nomes(de) -> str:
        return ", ".join(sorted({k[0] for k, v in por.items() if v == de}, key=_natural))
    com, sem, partes = nomes({True}), nomes({False}), nomes({True, False})
    if not com and not partes:
        escora = (SEM_ESCORA,)
    elif not sem and not partes:
        escora = (COM_ESCORA.format("Vigas e"),)
    else:
        escora = (*([COM_ESCORA.format(f"{com}: e")] if com else []),
                  *([f"{partes}: escoradas só nos vãos que o relatório Perfis de aço indica."] if partes else []),
                  *(["As outras vigas são calculadas sem escoramento durante a concretagem."] if sem else []))
    return (*NOTAS[:2], *escora, *NOTAS[2:])


def _natural(nome: str) -> list:
    return [int(q) if q.isdigit() else q for q in re.split(r"(\d+)", nome)]


NA_ONDA = "Nas vigas ao longo das chapas, a posição do pino na onda muda de viga para viga: ver a planta dos pinos."


def _perfil(edificio, t) -> str:
    return t.apoio.peca(edificio)[0].perfil


def documento(edificio, tabela):
    """None quando nenhuma viga tem pinos. `tabela`: a que desenha os quadros da lista de material."""
    todos = mistas.trechos(edificio)[0]
    trechos = [t for t in todos if t.linhas]
    if not trechos:
        return None
    f = _Folha(ESCALA)
    perfis = {t.apoio.id: _perfil(edificio, t) for t in trechos}
    tipos = [k for k, _n in Counter((t.igual, perfis[t.apoio.id]) for t in trechos).most_common()]
    y, direita = 0.0, 0.0
    for n, chave in enumerate(tipos, 1):
        t = min((t for t in trechos if (t.igual, perfis[t.apoio.id]) == chave), key=lambda t: t.ao_longo and any(t.bordas))
        fundo = _detalhe(f, t, pf.perfil(chave[1]), n, y)
        direita = max(direita, f.caixa()[2])
        y = fundo - 22.0 * f.mm
    f.em(0.0, 0.0)
    por: dict[tuple, int] = {}
    for t in sorted(trechos, key=lambda t: _natural(t.apoio.nome)):
        chave = (t.apoio.nome, perfis[t.apoio.id], str(tipos.index((t.igual, perfis[t.apoio.id])) + 1), t.pino.removeprefix("Pino com cabeça "),
                 f"{t.linha} a cada {_mm(t.passo * 1000)} mm")
        por[chave] = por.get(chave, 0) + t.quantos
    x = direita + 14.0 * f.mm
    total = sum(por.values())
    colunas = (("VIGA", 18), ("PERFIL", 42), ("TIPO", 12), ("PINO", 32), ("DISTRIBUIÇÃO", 38), ("QUANT.", 16))
    _d, yq = tabela(f, x, 0.0, "CONECTORES DE CISALHAMENTO", colunas, [[*k, str(q)] for k, q in por.items()],
                    f"TOTAL {total} PINOS, {sum(t.quantos * mistas.massa_do_pino(t.d, t.hcs) for t in trechos):.1f} kg".replace(".", ","))
    yq -= 8.0 * f.mm
    f.texto(N_QUADRO, "NOTAS", (x, yq), altura_mm=SUBTITULO_MM, alinhar="esquerda")
    linhas = [("    " if j else f"{k}. ") + q for k, nota in enumerate((*_notas(trechos, todos), *([NA_ONDA] if any(t.ao_longo for t in trechos) else [])), 1) for j, q in enumerate(sd.quebrar(nota, 74))]
    for k, q in enumerate(linhas):
        f.texto(N_QUADRO, q, (x, yq - (5.0 + 3.8 * k) * f.mm), alinhar="esquerda")
    return _documento(f, NOME, LIGACOES, 998)


def _pino(f: _Folha, x: float, t) -> None:
    d, h = t.d * 1000, t.hcs * 1000
    cabeca, alta = (v * 1000 for v in mistas.CABECAS[t.d])
    f.anel(N_CHUMBADOR, [(x - d / 2, 0), (x + d / 2, 0), (x + d / 2, h - alta), (x + cabeca / 2, h - alta), (x + cabeca / 2, h), (x - cabeca / 2, h),
                         (x - cabeca / 2, h - alta), (x - d / 2, h - alta)])


def _detalhe(f: _Folha, t, perfil, n: int, y: float) -> float:
    """O corte na viga, à esquerda, e o corte ao longo dela. Devolve o fundo (m)."""
    produto = pr.produtos()[t.produto]
    ht, hf, mm = t.altura * 1000, produto.altura * 1000, f.mm
    topo = y - 30.0 * mm - ht / 1000
    laje = f"LAJE {_mm(ht / 10)} cm, C{t.fck:g}, FÔRMA {t.produto.upper()}"
    f.em(MEIA_LAJE / 1000 + 14.0 * mm, topo)
    f.sublinhado(f"VIGA MISTA TÍPICA {n}", (0.0, y), f"1:{ESCALA}", TITULO_DETALHE_MM, N_TITULO)
    # corte na viga: a chapa que a atravessa corre no plano do desenho, com a nervura embaixo e a crista ao fundo
    b = perfil.b / 2
    if t.ao_longo:                                                           # AS.9h: a onda cortada de través, no lugar dela em relação à viga
        from estructo.aplicacoes.metalica_deck_detalhes import ondas_no_corte
        corte = ondas_no_corte(produto, t.chapas, t.apoio.s, -MEIA_LAJE, MEIA_LAJE)
        mv.hachura(f, [*(q for linha in corte for q in linha), (corte[-1][-1][0], ht), (corte[0][0][0], ht)], "Concreto", 0.6)
        for linha in corte:
            f.prim(N_CHAPA, "Polilinha", [f.p(q) for q in linha])
    else:
        mv.hachura(f, [(-MEIA_LAJE, 0.0), (MEIA_LAJE, 0.0), (MEIA_LAJE, ht), (-MEIA_LAJE, ht)], "Concreto", 0.6)
        f.reta(N_CHAPA, (-MEIA_LAJE, 0.0), (MEIA_LAJE, 0.0))
        f.reta(N_CHAPA, (-MEIA_LAJE, hf), (MEIA_LAJE, hf), False)
    f.anel(N_PERFIL, [(u * 1000, v * 1000 - perfil.h / 2) for u, v in pf.contorno(perfil)])
    xs = [v * 1000 for v in t.na_secao]
    for x in xs:
        _pino(f, x, t)
    costura = hf + 15.0
    pontas = (corte[0][0][0], corte[-1][-1][0]) if t.ao_longo else (-MEIA_LAJE, MEIA_LAJE)
    f.reta(N_FURO, (pontas[0] + 40, costura), (pontas[1] - 40, costura))
    f.medida((MEIA_LAJE, 0.0), (MEIA_LAJE, ht), (1.0, 0.0), COTA_2)
    f.cadeia([0.0, hf, ht], lambda v: (MEIA_LAJE, v), (1.0, 0.0), COTA_1)
    f.medida((-MEIA_LAJE, 0.0), (-MEIA_LAJE, t.hcs * 1000), (-1.0, 0.0), COTA_1)
    if len(xs) > 1:
        f.cadeia(xs, lambda v: (v, ht), (0.0, 1.0), COTA_1)
    f.rotulos([(t.pino.upper() if t.linha == 1 else f"{t.linha} × {t.pino.upper()}", (xs[-1], t.hcs * 1000)), ("COSTURA", (max(-MEIA_LAJE * 0.75, pontas[0] + 60), costura))], ht, COTA_2)
    f.texto(N_MARCA, perfil.nome, f.p((b + 30, -perfil.h / 2)), alinhar="esquerda")
    f.texto(N_QUADRO, laje, f.p((-MEIA_LAJE, -perfil.h - 60)), alinhar="esquerda")
    fundo = f.caixa()[1]
    if t.ao_longo:
        return min(fundo, _de_lado(f, t, perfil, y, topo, costura))
    # corte ao longo da viga: três linhas de pinos, com as nervuras cortadas
    nervura = mistas.passo_da_nervura(produto) * 1000
    cada = round(t.passo * 1000 / nervura)
    vaos = 2 * cada + 1
    x0, x1 = -nervura / 2, (vaos - 0.5) * nervura
    f.em(f.x0 + MEIA_LAJE / 1000 + 36.0 * mm + nervura / 2000, topo)
    f.sublinhado("CORTE AO LONGO DA VIGA", (f.x0 + x0 / 1000, y), f"1:{ESCALA}")
    baixo, rampa = (nervura - (produto.crista + 2 * produto.rampa) * 1000) / 2, produto.rampa * 1000
    onda = [q for k in range(vaos) for q in ((k * nervura - baixo - rampa, hf), (k * nervura - baixo, 0.0), (k * nervura + baixo, 0.0), (k * nervura + baixo + rampa, hf))]
    onda = [(x0, hf), *onda, (x1, hf)]
    mv.hachura(f, [*onda, (x1, ht), (x0, ht)], "Concreto", 0.6)
    f.prim(N_CHAPA, "Polilinha", [f.p(q) for q in onda])
    for v in (0.0, -perfil.tf, -perfil.h + perfil.tf, -perfil.h):
        f.reta(N_PERFIL, (x0, v), (x1, v))
    linhas = [k * cada * nervura for k in range(3)]
    for x in linhas:
        _pino(f, x, t)
        f.prim(N_FURO, "Círculo", [f.p((x + 30, costura))], raio=0.5 * mm)
    f.cadeia(linhas, lambda v: (v, ht), (0.0, 1.0), COTA_1)
    return min(fundo, f.caixa()[1])


def _de_lado(f: _Folha, t, perfil, y: float, topo: float, costura: float) -> float:
    """O corte ao longo da viga com as nervuras no mesmo sentido: três linhas de pinos. Devolve o fundo (m)."""
    passo, ht, hf = t.passo * 1000, t.altura * 1000, pr.produtos()[t.produto].altura * 1000
    x0, x1 = -passo / 2, 2.5 * passo
    f.em(f.x0 + (MEIA_LAJE + passo / 2) / 1000 + 36.0 * f.mm, topo)
    f.sublinhado("CORTE AO LONGO DA VIGA", (f.x0 + x0 / 1000, y), f"1:{ESCALA}")
    mv.hachura(f, [(x0, 0.0), (x1, 0.0), (x1, ht), (x0, ht)], "Concreto", 0.6)
    f.reta(N_CHAPA, (x0, 0.0), (x1, 0.0))
    f.reta(N_CHAPA, (x0, hf), (x1, hf), False)
    for v in (0.0, -perfil.tf, -perfil.h + perfil.tf, -perfil.h):
        f.reta(N_PERFIL, (x0, v), (x1, v))
    linhas = [k * passo for k in range(3)]
    for x in linhas:
        _pino(f, x, t)
        f.prim(N_FURO, "Círculo", [f.p((x + 30, costura))], raio=0.5 * f.mm)
    f.cadeia(linhas, lambda v: (v, ht), (0.0, 1.0), COTA_1)
    return f.caixa()[1]
