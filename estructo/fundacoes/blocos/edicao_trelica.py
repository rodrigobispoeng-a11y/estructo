"""Q.5e: edição da treliça do B3 (ligar, desligar e acrescentar barras) guardada no bloco. Sem Qt; kN, m.

A treliça é montada de novo em cada combinação (`bielas.montar`): os nós do pilar mudam com a parte tracionada da seção
(Q.5d3) e o nó de suspensão só existe com estaca tracionada. Por isso a edição não guarda índices de barras, e sim
uma lista ordenada de operações sobre os extremos, pelo nome estável dos nós:

- o id de um nó (`E1`, `<pilar>.2`, `S.E3`, `A.<pilar>.1`, `E1.Mx`), que vale só para esse nó;
- o id de um pilar do bloco, que vale para todos os nós do pilar no topo (os quartos ou partes da seção).

Cada operação atua nos pares (nó de `de`, nó de `para`) com nós diferentes:

- «desligar»: as barras existentes entre os pares saem do equilíbrio (`Barra.ativa = False`); com `tipo`, só as
  desse tipo;
- «ligar»: volta a ligar barras desligadas antes (mesma regra);
- «acrescentar»: cria a barra do `tipo` pedido entre cada par que ainda não a tem (uma desligada do mesmo tipo é
  religada).

As operações valem na ordem da lista. A que não acha o nó ou a barra numa combinação não falha: vira aviso, porque o
nó pode só existir em outra combinação. Quem decide se a treliça editada fecha é o `bielas.resolver`: topologia que
vira mecanismo para as cargas é recusada com o resíduo do equilíbrio (Q.5e); biela tracionada e tirante comprimido
saem como avisos, como na treliça automática. O equilíbrio de cada nó é o do método dos nós (Schlaich, Schäfer e
Jennewein, «Toward a consistent design of structural concrete», PCI Journal 32(3), 1987); a escolha das barras é do
engenheiro (NBR 6118:2023, 22.3.1, modelo de bielas e tirantes).
"""
from __future__ import annotations

from dataclasses import dataclass, replace

ACOES = ("desligar", "ligar", "acrescentar")
TIPOS = ("biela", "tirante", "superior", "nodal", "suspensao", "arranque")   # os de `bielas.Barra`


@dataclass(frozen=True)
class EdicaoBarra:
    acao: str
    de: str                  # id de nó ou de pilar
    para: str
    tipo: str = ""           # tipo da barra; vazio = qualquer (só em desligar e ligar)

    def __post_init__(self):
        if self.acao not in ACOES:
            raise ValueError(f"edição da treliça: ação desconhecida ({self.acao!r}); use {', '.join(ACOES)}")
        if self.tipo and self.tipo not in TIPOS:
            raise ValueError(f"edição da treliça: tipo de barra desconhecido ({self.tipo!r})")
        if self.acao == "acrescentar" and not self.tipo:
            raise ValueError("edição da treliça: diga o tipo da barra a acrescentar (biela, tirante...)")
        if not str(self.de).strip() or not str(self.para).strip():
            raise ValueError("edição da treliça: diga os dois extremos da barra")
        if self.de == self.para:
            raise ValueError("edição da treliça: os dois extremos são o mesmo nó")

    def para_dict(self) -> dict:
        return {"acao": self.acao, "de": self.de, "para": self.para, "tipo": self.tipo}

    @staticmethod
    def de_dict(d: dict) -> "EdicaoBarra":
        return EdicaoBarra(str(d.get("acao", "")), str(d.get("de", "")), str(d.get("para", "")),
                           str(d.get("tipo", "") or ""))

    def descricao(self) -> str:
        return f"{self.acao} {self.tipo or 'barras'} {self.de}–{self.para}"


def extremos(modelo, ref: str) -> list[int]:
    """Índices dos nós de `ref`: o nó com esse id; sem ele, os nós de topo do pilar com esse id."""
    exato = [k for k, n in enumerate(modelo.nos) if n.id == ref]
    if exato:
        return exato
    return [k for k, n in enumerate(modelo.nos) if n.tipo == "pilar" and n.dono == ref]


def aplicar(modelo, edicoes):
    """`bielas.ModeloBT` com as operações de `edicoes` (sequência de `EdicaoBarra` ou de dicionários) aplicadas."""
    from estructo.fundacoes.blocos.bielas import Barra
    edicoes = [e if isinstance(e, EdicaoBarra) else EdicaoBarra.de_dict(e) for e in edicoes]
    if not edicoes:
        return modelo
    barras = list(modelo.barras)
    avisos = list(modelo.avisos)
    feitas = 0
    for e in edicoes:
        ii, jj = extremos(modelo, e.de), extremos(modelo, e.para)
        if not ii or not jj:
            falta = e.de if not ii else e.para
            avisos.append(f"edição da treliça sem efeito nesta combinação ({e.descricao()}): nó {falta} não existe")
            continue
        pares = {frozenset((i, j)) for i in ii for j in jj if i != j}
        mudou = 0
        if e.acao in ("desligar", "ligar"):
            ativa = e.acao == "ligar"
            for k, b in enumerate(barras):
                if frozenset((b.i, b.j)) in pares and (not e.tipo or b.tipo == e.tipo) and b.ativa != ativa:
                    barras[k] = replace(b, ativa=ativa)
                    mudou += 1
        else:
            for par in sorted(pares, key=sorted):
                i, j = sorted(par)
                k = next((k for k, b in enumerate(barras) if frozenset((b.i, b.j)) == par and b.tipo == e.tipo), None)
                if k is None:
                    barras.append(Barra(i, j, e.tipo))
                    mudou += 1
                elif not barras[k].ativa:
                    barras[k] = replace(barras[k], ativa=True)
                    mudou += 1
        if mudou:
            feitas += 1
        else:
            avisos.append(f"edição da treliça sem efeito nesta combinação ({e.descricao()}): nenhuma barra mudou")
    if feitas:
        avisos.append(f"treliça editada pelo usuário: {feitas} de {len(edicoes)} edições aplicadas (Q.5e)")
    return replace(modelo, barras=tuple(barras), avisos=tuple(avisos))


def traduzir_ref(ref: str, mapa: dict[str, str]) -> str:
    """Q.8b4: `ref` com o id do dono trocado pelo `mapa` (id de pilar → nome na tela, ou o contrário), mantendo o
    prefixo `S.`/`A.` e o sufixo do nó (`.2`, `.Mx`). Sem dono no mapa, `ref` volta igual."""
    pre = ref[:2] if ref[:2] in ("S.", "A.") else ""
    base = ref[len(pre):]
    for de, para in sorted(mapa.items(), key=lambda kv: -len(kv[0])):    # o id mais longo primeiro (P1 × P10)
        if base == de or base.startswith(de + "."):
            return pre + para + base[len(de):]
    return ref


def traduzir(edicoes, mapa: dict[str, str]) -> tuple[EdicaoBarra, ...]:
    """As edições com os extremos traduzidos por `traduzir_ref`."""
    saida = []
    for e in edicoes:
        e = e if isinstance(e, EdicaoBarra) else EdicaoBarra.de_dict(e)
        saida.append(replace(e, de=traduzir_ref(e.de, mapa), para=traduzir_ref(e.para, mapa)))
    return tuple(saida)
