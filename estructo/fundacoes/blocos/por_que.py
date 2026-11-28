"""Q.8b7: «Por quê?» de uma barra da treliça do bloco (PLANEJAMENTO 7.3).

Árvore de explicação, do geral ao resultado: combinação → solução da treliça → equilíbrio dos dois nós da barra
(força externa e forças de todas as barras do nó, com a soma conferida aqui, independente do solver) → geometria →
resultado (tirante: As = T/fyd; biela: tensões nas extremidades contra o limite da classe do nó).

Fórmulas:
- fyd = fyk/γs, γs = 1,15 (NBR 6118:2023, 12.4.1); As = T/fyd (22.7.4.1.1 remete à treliça; T da barra).
- Tensão na biela junto ao nó: σ = V/(A·sen²θ), com a área do nó repartida entre as bielas dele pela componente
  vertical (Blévot e Frémy, 1967), a mesma de `bielas._tensoes_biela`.
- Limites dos nós: fcd1 = 0,85·αv2·fcd (CCC), fcd3 = 0,72·αv2·fcd (CCT), fcd2 = 0,60·αv2·fcd (CTT), αv2 = 1 − fck/250
  (NBR 6118:2023, 22.3.2).

Sem Qt. Valores formatados na unidade de apresentação (tf na tela; kN só interno).
"""
from __future__ import annotations

import math
from dataclasses import dataclass

import numpy as np

from estructo import unidades as un
from estructo.fundacoes.blocos import bielas as bt
from estructo.fundacoes.blocos.contrato import Bloco
from estructo.fundacoes.blocos.nos import ResultadoNos
from estructo.fundacoes.blocos.vista import ROTULO_TIPO as ROTULO        # o mesmo nome da tabela e do 3D
SOLUCAO = {"elástica": "elástica: energia complementar mínima, sem tração nas bielas",
           "mínimo aço": "mínimo aço: programação linear, menor soma T·L das barras de aço"}
LIMITE = {"CCC": ("fcd1", 0.85), "CCT": ("fcd3", 0.72), "CTT": ("fcd2", 0.60)}


@dataclass(frozen=True)
class Item:
    titulo: str
    valor: str = ""
    filhos: tuple["Item", ...] = ()


def _f(v_kn: float) -> str:
    return un.formatar_grandeza(v_kn, "forca", casas=2, com_unidade=True)


def _mpa(v_kpa: float) -> str:
    return f"{v_kpa / 1000:.2f} MPa".replace(".", ",")


def _vetor(v) -> str:
    """Componentes x; y; z na unidade da tela, sem «−0,00» (o que arredonda a zero sai 0,00)."""
    partes = []
    for c in v:
        txt = un.formatar_grandeza(float(c), "forca", casas=2)
        partes.append(txt.lstrip("-") if txt.lstrip("-").strip("0,.") == "" else txt)
    return "(" + "; ".join(partes) + ") " + un.unidade_de_apresentacao("forca")


def nome_barra(res: bt.ResultadoBT, r: bt.BarraResultado) -> str:
    m = res.modelo
    return f"{ROTULO.get(r.barra.tipo, r.barra.tipo)} {m.nos[r.barra.i].id}–{m.nos[r.barra.j].id}"


def achar(res: bt.ResultadoBT, nome: str) -> bt.BarraResultado:
    for r in res.barras:
        if nome_barra(res, r) == nome:
            return r
    raise KeyError(f"barra «{nome}» não está na treliça")


def equilibrio_no(res: bt.ResultadoBT, k: int) -> tuple[np.ndarray, list[tuple[bt.BarraResultado, np.ndarray]], np.ndarray]:
    """(força externa, [(barra, força da barra sobre o nó)], soma). A barra tracionada puxa o nó para o outro
    extremo: t·(x_outro − x_nó)/L. Equilíbrio: externa + Σ = 0."""
    m = res.modelo
    no = m.nos[k]
    ext = np.array(no.forca, dtype=float)
    parcelas = []
    for r in res.barras:
        if k not in (r.barra.i, r.barra.j):
            continue
        outro = m.nos[r.barra.j if r.barra.i == k else r.barra.i]
        d = np.subtract(outro.xyz, no.xyz)
        L = float(np.linalg.norm(d))
        if L < 1e-12:
            continue
        parcelas.append((r, r.forca * d / L))
    soma = ext + sum((p for _, p in parcelas), np.zeros(3))
    return ext, parcelas, soma


def _item_no(res: bt.ResultadoBT, k: int, verif: ResultadoNos | None) -> Item:
    m = res.modelo
    no = m.nos[k]
    ext, parcelas, soma = equilibrio_no(res, k)
    origem = {"pilar": f"carga do pilar {no.dono}", "estaca": f"reação da estaca {no.dono}",
              "arranque": f"arranque do pilar {no.dono}", "suspensao": f"suspensão da estaca {no.dono}"}
    filhos = [Item(f"Força externa ({origem.get(no.tipo, no.tipo)})", _vetor(ext))]
    sem_forca = 0
    for r, p in parcelas:
        if abs(r.forca) < 1e-6:
            sem_forca += 1                                   # barra sem força: fora da lista, só contada
            continue
        filhos.append(Item(f"{nome_barra(res, r)}: {_f(r.forca)}", _vetor(p)))
    if sem_forca:
        filhos.append(Item(f"Barras sem força neste nó: {sem_forca}", "omitidas"))
    filhos.append(Item("Soma das forças no nó (deve ser nula)", _f(float(np.linalg.norm(soma)))))
    titulo = f"Equilíbrio do nó {no.id}"
    if verif is not None:
        try:
            v = verif.no(no.id)
            titulo += f" ({v.classe})"
        except StopIteration:
            pass
    return Item(titulo, "x; y; z", tuple(filhos))


def _item_tensao(rotulo: str, sigma: float | None, no_id: str, bloco: Bloco, verif: ResultadoNos | None) -> Item:
    if sigma is None:
        return Item(f"Tensão {rotulo}", "sem área de nó (arranque ou suspensão): não se aplica")
    filhos = [Item("σ = V/(A·sen²θ), área do nó repartida pela componente vertical (Blévot)", _mpa(sigma))]
    if verif is not None:
        try:
            v = verif.no(no_id)
        except StopIteration:
            v = None
        if v is not None:
            nome, k = LIMITE[v.classe]
            a = bt.alpha_v2(bloco.fck)
            fcd = bloco.fck / bt.GAMA_C
            coef = f"{k:.2f}".replace(".", ",")
            filhos.append(Item(f"Limite do nó {no_id} ({v.classe}): {nome} = {coef}·αv2·fcd, αv2 = 1 − fck/250 "
                               "(NBR 6118:2023, 22.3.2)", _mpa(k * a * fcd * 1000.0)))
            filhos.append(Item("Taxa σ/limite desta biela", f"{sigma / (k * a * fcd * 1000.0):.2f}".replace(".", ",")))
    return Item(f"Tensão {rotulo}", _mpa(sigma), tuple(filhos))


def explicar(res: bt.ResultadoBT, bloco: Bloco, nome: str, combinacao: str = "", metodo_reacoes: str = "",
             verif: ResultadoNos | None = None) -> Item:
    """Árvore do «Por quê?» da barra `nome` (como na tabela: «Tirante E1–E2»)."""
    r = achar(res, nome)
    m = res.modelo
    a, b = m.nos[r.barra.i], m.nos[r.barra.j]
    natureza = "tração" if r.forca > 0 else ("compressão" if r.forca < 0 else "sem força")
    itens = [Item("Combinação", combinacao or "-")]
    if metodo_reacoes:
        itens.append(Item("Reações das estacas", metodo_reacoes))
    itens.append(Item("Solução da treliça", SOLUCAO.get(res.solucao, res.solucao),
                      (Item("Resíduo do equilíbrio global |B·t + f|", _f(res.residuo)),)))
    itens += [_item_no(res, r.barra.i, verif), _item_no(res, r.barra.j, verif)]
    geo = [Item("Comprimento", un.formatar_grandeza(r.comprimento, "comprimento", casas=3, com_unidade=True))]
    if r.theta is not None:
        geo.append(Item("Ângulo com a horizontal θ", f"{r.theta:.1f}°".replace(".", ",")))
    itens.append(Item("Geometria", "", tuple(geo)))
    if r.barra.tipo in bt.ACO and r.forca > 0:
        fyd = bloco.fyk / bt.GAMA_S * 1000.0                         # kPa
        As = r.forca / fyd                                            # m²
        itens.append(Item("Armadura necessária As = T/fyd",
                          un.formatar_grandeza(As, "area_secao", casas=2, com_unidade=True),
                          (Item("fyd = fyk/γs, γs = 1,15 (NBR 6118:2023, 12.4.1)", _mpa(fyd)),
                           Item("T", _f(r.forca)))))
    if r.barra.tipo == "biela" and r.forca < 0:
        topo, base = (a, b) if a.xyz[2] > b.xyz[2] else (b, a)
        itens.append(_item_tensao(f"junto a {topo.id}", r.sigma_topo, topo.id, bloco, verif))
        itens.append(_item_tensao(f"junto a {base.id}", r.sigma_base, base.id, bloco, verif))
    return Item(nome, f"{_f(r.forca)} ({natureza})", tuple(itens))


def texto(item: Item, nivel: int = 0) -> str:
    """A árvore em texto indentado (para copiar e para o memorial)."""
    linha = "  " * nivel + item.titulo + (f": {item.valor}" if item.valor else "")
    return "\n".join([linha] + [texto(f, nivel + 1) for f in item.filhos])
