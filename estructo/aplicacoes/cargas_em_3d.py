"""As cargas da estrutura metálica como a vista 3D e a tabela as mostram (MET.35). Sem Qt."""
from __future__ import annotations

import math
import re
from collections import defaultdict
from dataclasses import dataclass

from estructo.analitico import aco, barras_soltas
from estructo.analitico import cargas_em_planos as cp
from estructo.modelo import cargas_3d as c3
from estructo.modelo import casos_carga as cc
from estructo.modelo import nos_metalicos as nm
from estructo.unidades import casas_de_apresentacao, em_apresentacao, formatar_numero, unidade_de_apresentacao

NO, BARRA, PLANO = "Nó", "Barra", "Plano"
DAS_PROPRIEDADES = ((-1, "carga_permanente", "Permanente"), (-2, "carga_variavel", "Variável"))
PESO_PROPRIO, PP = -3, "PP"                                  # o índice e o caso do peso do perfil, que o pórtico já soma sozinho
CASO_PP = ("Peso próprio", f"{cc.NATUREZAS_CARGA[0]}|{PP}")
BLOCO, SETA, GIRO, PAINEL = "bloco", "seta", "giro", "painel"


def chave_do_caso(carga) -> str:
    """Como a lista de casos da tela identifica o caso: «natureza|id do caso do usuário»."""
    return f"{carga.natureza}|{carga.caso}"


def casos(edificio) -> list[tuple[str, str]]:
    return [(c.nome, f"{c.natureza}|{c.id}") for c in cc.casos_do_edificio(edificio)]


def casos_da_vista(edificio) -> list[tuple[str, str]]:
    """Os que o filtro liga e desliga: o peso próprio, que ninguém lança, e os casos das cargas."""
    return [CASO_PP, *casos(edificio)]


def casas(grandeza: str) -> int:
    """Uma a mais na carga por metro e por m² em tf, que são números pequenos."""
    return casas_de_apresentacao(grandeza, 3 if grandeza in ("pressao", "forca_por_comprimento") and unidade_de_apresentacao(grandeza).startswith("tf") else 2)


def _numero(v: float, grandeza: str) -> str:
    return formatar_numero(em_apresentacao(v, grandeza) + 0.0, casas(grandeza))


def _valor(v: float, grandeza: str) -> str:
    return f"{_numero(v, grandeza)} {unidade_de_apresentacao(grandeza)}"


def grandeza(carga) -> str:
    if isinstance(carga, c3.CargaDePlano):
        return "pressao"
    return {c3.CONCENTRADA: "forca", c3.MOMENTO: "momento"}.get(carga.tipo, "forca_por_comprimento")


def rotulo(carga) -> str:
    """O valor com a unidade da tela."""
    g = grandeza(carga)
    if getattr(carga, "tipo", "") == c3.TRAPEZOIDAL:
        return f"{_numero(carga.valor, g)} a {_valor(carga.valor_fim, g)}"
    return _valor(carga.valor, g)


def das_propriedades(peca) -> list[tuple[int, c3.CargaNaBarra]]:
    """A carga por metro das propriedades da barra (a da macro de terças, por exemplo), com índice negativo: não está em `cargas_3d`."""
    return [(k, c3.CargaNaBarra(valor=v, natureza=n)) for k, campo, n in DAS_PROPRIEDADES if (v := getattr(peca, campo, 0.0))]


def peso_dos_perfis(peca, caminho) -> list[tuple[int, c3.CargaNaBarra]]:
    """O peso de cada trecho de aço, por metro da peça, como `analitico.aco` o leva ao pórtico: 77 kN/m³ × a área do catálogo.
    A viga marcada «sem peso próprio» e a peça de concreto não têm. O pilar muda de perfil de um lance para o outro."""
    if getattr(peca, "sem_peso_proprio", False):
        return []
    if getattr(peca, "transpasses", ()):                                 # MET.9g: a média, com os dois perfis em cada transpasse
        return [(0, c3.CargaNaBarra(valor=barras_soltas.cargas(peca)["PP"] / caminho.comprimento, natureza=cc.NATUREZAS_CARGA[0], caso=PP))]
    return [(i, c3.CargaNaBarra(valor=aco.peso_por_metro(t.perfil), natureza=cc.NATUREZAS_CARGA[0], caso=PP))
            for i, t in enumerate(caminho.trechos) if t.perfil]


# --- o desenho ------------------------------------------------------------------------------------------------------
@dataclass(frozen=True)
class Figura:
    """Uma carga no espaço. `direcao` é a da carga positiva; o valor negativo aponta ao contrário."""
    forma: str
    de: str                          # BARRA ou PLANO
    id: str                          # da peça ou da carga em plano
    indice: int                      # em `cargas_3d` da peça
    caso: str
    texto: str
    direcao: c3.Ponto3
    linha: tuple[tuple[c3.Ponto3, float], ...] = ()          # BLOCO: (ponto, valor); SETA e GIRO: um só
    pontos: tuple[c3.Ponto3, ...] = ()                       # PAINEL


def _a_vista(carga, ocultos) -> bool:
    return not carga.nula and chave_do_caso(carga) not in ocultos


def figuras(edificio, caminhos, ocultos=()) -> list[Figura]:
    """`caminhos`: os das peças à vista. `ocultos`: as chaves dos casos desligados no filtro."""
    pecas, saida = c3.objetos(edificio), []
    for c in caminhos:
        peca = pecas.get(c.id)
        for k, carga in (*das_propriedades(peca), *enumerate(peca.cargas_3d)) if peca is not None else ():
            if _a_vista(carga, ocultos) and not c3.defeito(carga):
                saida += _da_peca(c, k, carga)
        for i, carga in peso_dos_perfis(peca, c) if peca is not None and CASO_PP[1] not in ocultos else ():
            t = c.trechos[i]
            saida.append(Figura(BLOCO, BARRA, c.id, PESO_PROPRIO, CASO_PP[1], rotulo(carga), c3.vetor(carga, c.eixos(i)),
                                ((t.a, carga.valor), (t.b, carga.valor))))
    for carga in edificio.cargas_de_plano:
        if _a_vista(carga, ocultos) and not c3.defeito_do_plano(carga):
            saida.append(Figura(PAINEL, PLANO, carga.id, 0, chave_do_caso(carga), f"{carga.nome}  {rotulo(carga)}", _com_sinal(carga),
                                pontos=tuple(carga.pontos)))
    return saida


def _com_sinal(carga) -> c3.Ponto3:
    return tuple(math.copysign(1.0, carga.valor) * x for x in c3.vetor_do_plano(carga))


def _da_peca(c, k: int, carga) -> list[Figura]:
    comum = (BARRA, c.id, k, chave_do_caso(carga), rotulo(carga))
    if carga.tipo in c3.PONTUAIS:
        if c3.fora_da_peca(carga, c.comprimento):
            return []
        i = next((i for i, t in enumerate(c.trechos) if carga.inicio <= t.s1 + 1e-9), len(c.trechos) - 1)
        return [Figura(GIRO if carga.tipo == c3.MOMENTO else SETA, *comum, c3.vetor(carga, c.eixos(i)), ((c.em(carga.inicio), carga.valor),))]
    saida = []
    for i, t in enumerate(c.trechos):
        partes = [r for q in c3.trechos(carga, c.comprimento) if (r := c3._recortado(q, t.s0, t.s1)) is not None]  # noqa: SLF001
        if partes:
            linha = [(t.em(partes[0][0]), partes[0][1])]
            for s0, w0, s1, w1 in partes:
                if abs(w0 - linha[-1][1]) > 1e-9:
                    linha.append((t.em(s0), w0))
                linha.append((t.em(s1), w1))
            saida.append(Figura(BLOCO, *comum, c3.vetor(carga, c.eixos(i)), tuple(linha)))
    return saida


def do_plano_nas_pecas(carga, caminhos) -> list[Figura]:
    """O que cada peça recebe da carga em plano, em força por metro de peça."""
    por_peca = {(c.id, c.ocorrencia): c for c in caminhos}
    sentido, saida = c3.vetor_do_plano(carga), []
    for chave, trechos in cp.repartir(carga, caminhos)[0].items():
        c, linha = por_peca[chave], []
        for s0, w0, s1, w1 in trechos:
            if linha and (abs(s0 - linha[-1][2]) > 1e-6):
                saida.append(_faixa(carga, c, linha, sentido))
                linha = []
            linha += [(c.em(s0), w0, s0), (c.em(s1), w1, s1)]
        saida.append(_faixa(carga, c, linha, sentido))
    return saida


def _faixa(carga, c, linha, sentido) -> Figura:
    maior = max((w for _p, w, _s in linha), key=abs)
    return Figura(BLOCO, PLANO, carga.id, 0, chave_do_caso(carga), _valor(maior, "forca_por_comprimento"), sentido, tuple((p, w) for p, w, _s in linha))


# --- a tabela -------------------------------------------------------------------------------------------------------
@dataclass(frozen=True)
class Linha:
    onde: str
    tipo: str
    caso: str
    valor: str
    direcao: str
    trecho: str
    vertical: float                  # kN para baixo, somadas as repetições do pavimento-tipo
    de: str
    id: str                          # da peça, da carga em plano ou do nó
    indice: int
    chave: str


def ordem_do_nome(nome: str) -> list:
    """B2 antes de B10."""
    return [int(p) if p.isdigit() else p for p in re.split(r"(\d+)", nome)]


def linhas(edificio, caminhos=None) -> list[Linha]:
    caminhos = c3.caminhos(edificio) if caminhos is None else caminhos
    grupos, saida = defaultdict(list), []
    for c in caminhos:
        grupos[c.id].append(c)

    def nome_do_caso(carga) -> str:
        return cc.caso_da_carga(edificio, carga).nome

    def m(v: float) -> str:
        return formatar_numero(v, 2)
    for n in edificio.nos_metalicos:
        for k, c in enumerate(n.cargas):
            partes = [f"{q[0].upper()}{q[1]} {_valor(getattr(c, q), 'forca' if q[0] == 'f' else 'momento')}" for q in nm.COMPONENTES if getattr(c, q)]
            saida.append(Linha(n.nome, NO, nome_do_caso(c), "  ".join(partes), "", "", c.fz, NO, n.id, k, chave_do_caso(c)))
    ordem = {NO: 0, BARRA: 1, PLANO: 2, PP: 3}
    for peca in c3.objetos(edificio).values():
        for k, c in (*das_propriedades(peca), *enumerate(peca.cargas_3d)):
            soma = sum(_vertical(c, x) for x in grupos.get(peca.id, ()))
            comprimento = grupos[peca.id][0].comprimento if peca.id in grupos else 0.0
            trecho = "Toda a peça" if c.tipo == c3.UNIFORME else f"a {m(c.inicio)} m" if c.tipo in c3.PONTUAIS else \
                f"{m(c.inicio)} a {m(comprimento if c.fim is None else c.fim)} m"
            direcao = c.direcao + (" (em volta)" if c.tipo == c3.MOMENTO else " (projetada)" if c.projetada else "")
            saida.append(Linha(peca.nome, c.tipo if k >= 0 else "Das propriedades", nome_do_caso(c), rotulo(c), direcao, trecho, soma, BARRA, peca.id, k, chave_do_caso(c)))
    for peca in c3.objetos(edificio).values():
        pesos = [(c, c.trechos[i], carga) for c in grupos.get(peca.id, ()) for i, carga in peso_dos_perfis(peca, c)]
        for perfil in dict.fromkeys(t.perfil for _c, t, _q in pesos):                      # uma linha por perfil: o pilar pode ter dois
            dele = [(t.s1 - t.s0, q) for _c, t, q in pesos if t.perfil == perfil]
            saida.append(Linha(peca.nome, "Peso do perfil", CASO_PP[0], rotulo(dele[0][1]), c3.VERTICAL, perfil,
                               sum(n * q.valor for n, q in dele), PP, peca.id, PESO_PROPRIO, CASO_PP[1]))
    for c in edificio.cargas_de_plano:
        v = -c3.vetor_do_plano(c)[2] * c.valor * c3.fator_do_plano(c) * c3.area(c.pontos)
        saida.append(Linha(c.nome, "Em plano", nome_do_caso(c), rotulo(c), c.direcao + (" (projetada)" if c.projetada else ""),
                           f"{m(c3.area(c.pontos))} m²", v, PLANO, c.id, 0, chave_do_caso(c)))
    return sorted(saida, key=lambda x: (ordem[x.de], ordem_do_nome(x.onde)))


def _vertical(carga, caminho) -> float:
    """kN para baixo de uma ocorrência da peça."""
    if carga.tipo == c3.MOMENTO or c3.defeito(carga):
        return 0.0
    if carga.tipo == c3.CONCENTRADA:
        return -c3.vetor(carga, caminho.eixos(0))[2] * c3.total(carga, caminho.comprimento, caminho.trechos[0].eixo)
    soma = 0.0
    for i, t in enumerate(caminho.trechos):
        partes = [r for q in c3.trechos(carga, caminho.comprimento) if (r := c3._recortado(q, t.s0, t.s1)) is not None]  # noqa: SLF001
        soma -= c3.vetor(carga, caminho.eixos(i))[2] * c3.fator_projetado(carga, t.eixo) * sum((w0 + w1) / 2 * (s1 - s0) for s0, w0, s1, w1 in partes)
    return soma


def tirar(edificio, cargas):
    """Uma diferença só que apaga as cargas `(de, id, índice)`, como estão nas figuras e nas linhas da tabela."""
    from estructo.modelo import comandos as cm
    tirados, difs = defaultdict(set), []
    for de, ident, indice in cargas:
        if indice != PESO_PROPRIO:
            tirados[de, ident].add(indice)
    nos = {n.id: n for n in edificio.nos_metalicos}
    for (de, ident), indices in tirados.items():
        if de == PLANO:
            difs.append(cm.apagar(edificio, [ident]))
        elif de == BARRA:
            campos = {campo: 0.0 for k, campo, _n in DAS_PROPRIEDADES if k in indices}
            if any(k >= 0 for k in indices):
                campos["cargas_3d"] = [c for k, c in enumerate(c3.objetos(edificio)[ident].cargas_3d) if k not in indices]
            difs.append(cm.alterar(edificio, ident, **campos))
        else:
            n = nos[ident]
            difs.append(nm.definir(edificio, [n.ponto], n.vinculo, n.restricoes, [c for k, c in enumerate(n.cargas) if k not in indices]))
    if not difs:
        raise cm.ComandoRecusado("o peso próprio vem do perfil: para mudar, troque o perfil da peça" if cargas else "escolha as cargas que vão sair")
    return cm.Diferenca(f"Apagar {sum(map(len, tirados.values()))} carga(s)", edificio.id,
                        *(tuple(x for d in difs for x in getattr(d, lista)) for lista in ("criados", "alterados", "apagados")))
