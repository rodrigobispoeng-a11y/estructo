"""RE.1 (24/12/2026): o memorial mais enxuto sem perder informação (pedido do Eng. Rodrigo). Sem Qt.

Regras de escrita usadas pelo «Intermediário» (`desenho.memorial_pdf`); o «Completo» continua com o registro inteiro:
- a mesma verificação feita em várias combinações sai uma vez, na combinação que governa (a de maior aproveitamento);
  das que não atendem, a pior sai com a conta e as outras com o nome e o aproveitamento;
- a nota de cálculo sem números do elemento, que se repete, sai uma vez no documento, com a indicação do item;
- as listas de combinações e de elementos com o mesmo texto saem numa linha.
Nada é recalculado: o aproveitamento é o solicitante / resistente da verificação ou o da comparação que o motor escreveu.
Sem um número que ordene as combinações, todas ficam (nunca se escolhe uma no escuro).
"""
from __future__ import annotations

import re
from dataclasses import replace
from itertools import pairwise

from estructo import memoria as me

_NUMERO = r"-?\d+(?:,\d+)?"
_COMPARACAO = re.compile(rf"({_NUMERO})[ ]?(?:[a-zA-Z%°²³/·]+ )?\s*(≤|≥|<|>)\s*"
                         rf"(?:(?!{_NUMERO}(?![\d,]*[·Ø]))[^=≤≥<>;]*?= ?)?({_NUMERO})(?![\d,]*[·Ø])")
_MEDIDA = re.compile(r"\d ?(?:tf|cm|mm|m|MPa|kN|°)(?![a-zA-Z])|= ?-?\d")
_COMBINACAO = re.compile(r"^(\D+?)(\d+)((?: \(.*?\))?(?: com carga concentrada .*)?)$")


def _valor(t: str) -> float:
    return float(t.replace(",", "."))


def _sem_parenteses(t: str) -> str:
    antes = None
    while antes != t:
        antes, t = t, re.sub(r"\s*\([^()]*\)", "", t)
    return t


def aproveitamento_do_texto(texto: str) -> float | None:
    """O maior aproveitamento das comparações escritas na conta («VSd = 5,00 tf ≤ VRd1 = 10,00 tf» → 0,50; «a ≥ b» →
    b/a). O que está entre parênteses é informativo e não conta. None sem comparação de dois números."""
    razoes = []
    for a, sinal, b in _COMPARACAO.findall(_sem_parenteses(texto)):
        a, b = abs(_valor(a)), abs(_valor(b))
        cima, baixo = (a, b) if sinal in "≤>" else (b, a)
        if baixo > 0:
            razoes.append(cima / baixo)
    return max(razoes, default=None)


def aproveitamento(v: me.Verificacao) -> float | None:
    if v.indice is not None:
        return v.indice
    return v.razao if v.razao is not None else aproveitamento_do_texto(v.calculo)


def nomes_das_combinacoes(texto: str) -> list[str]:
    return [x for x in texto.split(", ") if x]


def _lista(itens: list[str]) -> str:
    return itens[0] if len(itens) == 1 else ", ".join(itens[:-1]) + f" e {itens[-1]}"


def _serie(prefixo: str, numeros: list[int]) -> str:
    """[1, 2, 3, 5] → «ELU1 a ELU3 e ELU5»."""
    grupos = [[numeros[0]]]
    for a, b in pairwise(numeros):
        if b == a + 1:
            grupos[-1].append(b)
        else:
            grupos.append([b])
    partes = []
    for g in grupos:
        partes += [f"{prefixo}{g[0]} a {prefixo}{g[-1]}"] if len(g) > 2 else [f"{prefixo}{n}" for n in g]
    return _lista(partes)


def combinacoes_curtas(texto: str, todas=()) -> str:
    """«ELU1, ELU2 (VTN), ELU3, ELU4 (VTN), ELU5» → «ELU1, ELU3 e ELU5; ELU2 e ELU4 (VTN)». Até três, como está. Com
    `todas` (as combinações do elemento), a lista que tem todas as de um tipo vira «todas as 12 ELU»."""
    nomes = nomes_das_combinacoes(texto)
    if len(nomes) <= 3:
        return texto
    tipos = {m.group(1) if (m := _COMBINACAO.match(n)) else "" for n in nomes}
    if len(tipos) == 1 and (tipo := tipos.pop()) and set(nomes) == {
            n for n in todas if (m := _COMBINACAO.match(n)) and m.group(1) == tipo}:
        return f"todas as {len(nomes)} {tipo.strip()}"
    grupos: dict[tuple[str, str], list[int]] = {}
    for n in nomes:
        m = _COMBINACAO.match(n)
        if m is None:
            return texto
        grupos.setdefault((m.group(1), m.group(3)), []).append(int(m.group(2)))
    return "; ".join(_serie(p, sorted(ns)) + s for (p, s), ns in grupos.items())


def _br(v: float) -> str:
    return f"{v:.2f}".replace(".", ",")


def so_a_que_governa(blocos: list, conta=lambda v: v.calculo or v.observacao) -> list:
    """A mesma verificação (nome e situação iguais na seção) em combinações diferentes vira a que governa. `conta`: o
    texto da conta de cada verificação que fica (as notas repetidas saem ali)."""
    grupos: dict[tuple[str, str], list] = {}
    for b in blocos:
        if isinstance(b, me.Verificacao) and b.combinacao:
            grupos.setdefault((b.nome, b.situacao), []).append(b)
    trocas: dict[int, me.Verificacao | None] = {}
    notas: dict[int, str] = {}
    for (_nome, situacao), vs in grupos.items():
        if len(vs) < 2 or situacao not in (me.ATENDE, me.NAO_ATENDE):
            continue
        taxas = [aproveitamento(v) for v in vs]
        if any(t is None for t in taxas):
            continue
        k = max(range(len(vs)), key=lambda i: taxas[i])
        if situacao == me.ATENDE:
            n = len({c for v in vs for c in nomes_das_combinacoes(v.combinacao)})
            nota = f"Governa entre {n} combinações; as demais também atendem."
        else:
            outras = sorted((i for i in range(len(vs)) if i != k), key=lambda i: -taxas[i])
            nota = "Também não atende em " + _lista(
                [combinacoes_curtas(vs[i].combinacao) + ("" if vs[i].indice is not None else f" ({_br(taxas[i])})")
                 for i in outras]) + "."
        for v in vs:
            trocas[id(v)] = None
        notas[id(vs[k])] = nota
        trocas[id(vs[k])] = vs[k]
    saida = []
    for b in blocos:
        if isinstance(b, me.Verificacao):
            if trocas.get(id(b), b) is None:
                continue
            texto, nota = conta(b).rstrip(), notas.get(id(b), "")
            if nota and texto:
                texto = f"{texto if texto.endswith('.') else texto + '.'} {nota}"
            b = replace(b, calculo=texto or b.calculo)
        saida.append(b)
    return saida


class NotasDoDocumento:
    """O que já foi escrito no documento e em que item: critério de cálculo ou nota igual sai uma vez."""

    def __init__(self) -> None:
        self._onde: dict[str, str] = {}

    def criterio(self, texto: str, numero: str) -> str | None:
        """`item` do parágrafo de critério; o que traz medida do elemento sai sempre (None)."""
        return None if _MEDIDA.search(texto) else self.item(texto, numero)

    def item(self, texto: str, numero: str) -> str | None:
        """O item onde o texto já saiu; None quando sai agora (e fica registrado em `numero`)."""
        if texto in self._onde:
            return self._onde[texto]
        self._onde[texto] = numero
        return None

    def conta(self, texto: str, numero: str) -> str:
        """A conta (a primeira frase fica sempre) sem as frases repetidas que não têm número do elemento; no lugar delas, «Notas: ver 4.1.6.»."""
        ficam, itens = [], []
        for k, frase in enumerate(re.split(r"(?<=\.) (?=[A-ZÁÉÍÓÚÂÊÔÃÕ])", texto)):
            abre = re.match(r"(Aviso \([^()]*\)): (.+)", frase, re.S)       # «Aviso (P5: momento no pilar): …»
            corpo = abre.group(2) if abre else frase
            if k == 0 or len(corpo) < 40 or _MEDIDA.search(corpo):
                ficam.append(frase)
                continue
            onde = self.item(corpo, numero)
            if onde is None or onde == numero:
                ficam.append(frase)
            elif abre:
                ficam.append(f"{abre.group(1)}: ver {onde}.")
            elif onde not in itens:
                itens.append(onde)
        if itens:
            ficam.append(f"Notas: ver {_lista(itens)}.")
        return " ".join(ficam)


_AVISOS_COM_NUMERO_NA_TABELA = (
    (re.compile(r"^(.+?): As calculada \(.*?\) menor que As,min \(.*?\): adotada As,min"),
     "As calculada menor que As,mín: adotada As,mín (valores na tabela da flexão)"),
    (re.compile(r"^(.+?): TSd = .*?: torção desprezada"),
     "torção abaixo do limite dos critérios, desprezada (torção de compatibilidade, 17.5.1.2)"),
)


def avisos_juntos(avisos) -> list[str]:
    """Os avisos da mínima adotada e da torção desprezada, um por seção da viga, numa linha cada; os outros ficam."""
    saida: list = []
    grupos: dict[str, list[str]] = {}
    for a in avisos:
        for padrao, texto in _AVISOS_COM_NUMERO_NA_TABELA:
            if m := padrao.match(a):
                if texto not in grupos:
                    grupos[texto] = []
                    saida.append((texto,))
                grupos[texto].append(m.group(1))
                break
        else:
            saida.append(a)
    return [f"{_lista(grupos[x[0]])}: {x[0]}" if isinstance(x, tuple) else x for x in saida]


def juntar_por_texto(pares) -> list[tuple[list[str], object]]:
    """[(elemento, texto)] → [([elementos], texto)], na ordem em que os textos aparecem."""
    saida: dict = {}
    for elemento, texto in pares:
        quais = saida.setdefault(texto, [])
        if elemento not in quais:
            quais.append(elemento)
    return [(quais, texto) for texto, quais in saida.items()]


def pendencias_juntas(pendencias, elementos) -> list[str]:
    """«Sapata S4: X», «Sapata S5: X» → «Sapata S4 e Sapata S5: X»; os textos sem elemento ficam como estão."""
    nomes = sorted(elementos, key=len, reverse=True)
    pares = []
    for p in pendencias:
        nome = next((n for n in nomes if p.startswith(f"{n}: ")), "")
        texto = p[len(nome) + 2:].removeprefix(f"{nome.split()[-1]}: ") if nome else p      # «Punção P1: P1: X»
        pares.append((nome, texto))
    return [f"{_lista(quais)}: {t}" if quais != [""] else t for quais, t in juntar_por_texto(pares)]


def hipoteses_uma_vez(textos: list[str], elemento: str, numero: str, vistas: dict[str, str]) -> list[str]:
    """RE.2: hipótese ou pendência idêntica (valores inclusive) à de um elemento anterior vira «Iguais às do item 4.1 (2)».
    `vistas`: texto sem o nome do elemento → número do item em que saiu por extenso; é preenchido aqui."""
    nome = elemento.split()[-1] if elemento else ""
    saida, iguais = [], {}
    for t in textos:
        chave = t.removeprefix(f"{nome}: ") if nome else t
        if vistas.setdefault(chave, numero) == numero:
            saida.append(t)
        else:
            iguais[vistas[chave]] = iguais.get(vistas[chave], 0) + 1
    return saida + [f"{'Igual à' if n == 1 else 'Iguais às'} do item {item} ({n})." for item, n in iguais.items()]


_ARTIGOS = {"Viga": "às vigas", "Laje": "às lajes", "Sapata": "às sapatas", "Cortina": "às cortinas",
            "Pilar": "aos pilares", "Bloco": "aos blocos", "Muro": "aos muros"}
MINIMO_COMUNS = 3               # elementos do mesmo tipo a partir dos quais os dados iguais saem uma vez


def _titulo_sem_local(titulo: str) -> str:
    return titulo.split(": ", 1)[-1]


def dados_comuns(memorias) -> tuple[dict[int, tuple[str, list]], list]:
    """RE.3: os dados (concreto, aço, cobrimento, combinações…) com o mesmo valor em todos os elementos de um tipo saem
    numa tabela só, antes do primeiro deles. Devolve ({posição do primeiro: (título, pares)}, memórias sem esses pares).
    O dado que muda num elemento continua em todos, para nenhum valor ficar subentendido. As memórias recebidas não mudam."""
    grupos: dict[tuple[str, str], list[int]] = {}
    for i, m in enumerate(memorias):
        if m.secoes and any(isinstance(b, me.ChaveValor) for b in m.secoes[0].blocos):
            grupos.setdefault((m.elemento.split()[0], _titulo_sem_local(m.secoes[0].titulo)), []).append(i)
    tabelas: dict[int, tuple[str, list]] = {}
    saida = list(memorias)
    for (tipo, titulo), quais in grupos.items():
        if len(quais) < MINIMO_COMUNS:
            continue
        listas = [b.pares for i in quais for k, s in enumerate(memorias[i].secoes)
                  if k == 0 or _titulo_sem_local(s.titulo) == titulo
                  for b in s.blocos if isinstance(b, me.ChaveValor)]
        comuns = [tuple(p) for p in listas[0] if all(tuple(p) in {tuple(x) for x in ps} for ps in listas)]
        if len(comuns) < 2:
            continue
        tabelas[quais[0]] = (f"Dados comuns {_ARTIGOS.get(tipo, 'aos elementos')}", comuns)
        for i in quais:
            m = memorias[i]
            blocos = []
            for b in m.secoes[0].blocos:
                if isinstance(b, me.ChaveValor):
                    ficam = [p for p in b.pares if tuple(p) not in comuns]
                    if not ficam:
                        continue
                    b = replace(b, pares=ficam)
                blocos.append(b)
            saida[i] = replace(m, secoes=[replace(m.secoes[0], blocos=blocos), *m.secoes[1:]])
    return tabelas, saida


def juntar_colunas(a, b):
    """RE.3: dois grupos de seções em tabela (dados e esbeltez dos lances do pilar), sem verificação e com as mesmas linhas,
    numa tabela só. A coluna de texto igual em todas as linhas do segundo vira nota. (colunas, linhas, notas) ou None quando
    não dá para juntar. `a`, `b`: [(item, seção)]."""
    if len(a) != len(b) or any(isinstance(x, me.Verificacao) for _n, s in (*a, *b) for x in s.blocos):
        return None
    if any(sa.resumo[1][0] != sb.resumo[1][0] for (_x, sa), (_y, sb) in zip(a, b, strict=True)):
        return None
    colunas, linhas, notas = list(a[0][1].resumo[0]), [list(s.resumo[1]) for _n, s in a], []
    for j, c in enumerate(b[0][1].resumo[0]):
        if j == 0:
            continue
        valores = [str(s.resumo[1][j]) for _n, s in b]
        if max(map(len, valores)) > 14:
            if len(set(valores)) > 1:
                return None
            notas.append(f"{c}: {valores[0]}")
            continue
        colunas.append(c)
        for linha, v in zip(linhas, valores, strict=True):
            linha.append(v)
    return (colunas, linhas, notas) if len(colunas) <= 9 else None
