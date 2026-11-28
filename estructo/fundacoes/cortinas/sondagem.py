"""P.6h6: as camadas do solo da cortina de estacas a partir da sondagem SPT do modelo (P.17f). Sem Qt; kN, m, kPa, graus.

Porte de `murocalc/sondagem_projeto.py` (item 8.57 do MuroCalc: `propor` e `_aplicar_cortina`), com as correlações do
SapataCalc já trazidas para o Estructo (`fundacoes/sapatas/sapatacalc/correlacoes.py`, a mesma lógica do
`murocalc/correlacoes.py`):
- γ e γsat pela tabela de Godoy (1972), pelo estado do NSPT médio da camada (NBR 6484:2020, Tabela A.1);
- φ' = √(20·N) + 15° (Teixeira, 1996), limitado a 40°, e c' = 0 nas areias e nos siltes arenosos (drenados);
- E = α·K·N (Teixeira & Godoy, 1996), a mola de Schmitt (1995) no deslocamento, como no app;
- NSPT médio ponderado pela parcela de cada metro na camada, N limitado a 40 (`correlacoes.n_medio`).

Decisões do Eng. Rodrigo (D-683, cartões de 27/11/2026, opções recomendadas enquanto não responde):
1. Camada sem φ' drenado pela correlação (argila, silte argiloso, aterro, turfa, rocha, sem NSPT): γ, γsat, φ' e c' do
   empuxo efetivo da cortina (o informado na cortina ou no edifício), com aviso. O Su = 10·N fica de fora (é de curto
   prazo, D-190 do app).
2. Furo: o escolhido na cortina (`cortina.sondagem`, o id); sem escolha, o mais próximo da linha da cortina em planta.
3. NA: o da cortina quando informado; senão o do furo; furo sem NA e não declarado seco → NA na superfície do terreno
   contido, com aviso (D-11 do app, a favor da segurança).
O trecho acima da boca do furo (terreno contido acima dela) também usa o empuxo efetivo, com aviso.
"""
from __future__ import annotations

import math
from dataclasses import dataclass, field

from estructo.fundacoes.sapatas.sapatacalc import correlacoes as cr

TOL_Z = 1e-3
FONTE_GAMMA = "Godoy (1972)"
FONTE_PHI = "Teixeira (1996)"


@dataclass(frozen=True)
class SoloDaSondagem:
    """O que a cortina recebe: `solos` e `perfil` no formato do app (`cortina.solos`/`cortina.perfil`, item 8.53d,
    D-183), a cota do NA do lado contido (None = sem água) e os avisos."""
    furo: str
    solos: list = field(default_factory=list)
    perfil: list = field(default_factory=list)
    na_contido: float | None = None
    avisos: tuple[str, ...] = ()


def _g(v: float) -> str:
    return f"{v:.2f}".rstrip("0").rstrip(".").replace(".", ",")


def _dist_ponto_segmento(p, a, b) -> float:
    ax, ay = a
    bx, by = b
    dx, dy = bx - ax, by - ay
    L2 = dx * dx + dy * dy
    t = 0.0 if L2 <= 0 else max(0.0, min(1.0, ((p[0] - ax) * dx + (p[1] - ay) * dy) / L2))
    return math.hypot(p[0] - (ax + t * dx), p[1] - (ay + t * dy))


def distancia_ao_eixo(sondagem, pontos) -> float:
    """m: a menor distância em planta do furo à linha da cortina."""
    p = (float(sondagem.x), float(sondagem.y))
    pts = [(float(x), float(y)) for x, y in pontos]
    if len(pts) == 1:
        return math.hypot(p[0] - pts[0][0], p[1] - pts[0][1])
    return min(_dist_ponto_segmento(p, a, b) for a, b in zip(pts, pts[1:]))


def furo_da_cortina(edificio, cortina):
    """(sondagem, cota da planta onde foi lançada) que a cortina usa, ou None sem sondagem no modelo. ValueError se a
    cortina aponta um furo que não existe."""
    todos = [(s, float(pav.cota)) for pav in edificio.pavimentos for s in getattr(pav, "sondagens", ())]
    escolhido = getattr(cortina, "sondagem", None)
    if escolhido:
        for s, cota in todos:
            if s.id == escolhido:
                return s, cota
        raise ValueError(f"{cortina.nome or 'Cortina'}: a sondagem escolhida não existe mais no modelo")
    com_camadas = [(s, c) for s, c in todos if s.camadas]
    if not com_camadas or not cortina.pontos:
        return None
    return min(com_camadas, key=lambda sc: (distancia_ao_eixo(sc[0], cortina.pontos), sc[0].nome))


def _do_empuxo(ef) -> dict:
    return dict(gamma=float(ef.gama), gamma_sat=float(ef.gama_sat), phi=math.degrees(ef.phi), c=float(ef.coesao))


def solo_da_sondagem(edificio, cortina, ef, cota_topo: float) -> SoloDaSondagem | None:
    """As camadas da cortina pelo furo dela (None = sem sondagem no modelo: fica o solo homogêneo do empuxo).
    `ef`: o empuxo efetivo da cortina; `cota_topo`: cota do topo do terreno contido (m)."""
    from estructo.modelo.sondagens import cota_da_boca, para_dicionario
    achado = furo_da_cortina(edificio, cortina)
    if achado is None:
        return None
    s, cota_planta = achado
    nome = cortina.nome or "Cortina"
    if not s.camadas:
        raise ValueError(f"{nome}: a sondagem {s.nome} não tem camadas")
    furo = para_dicionario(s)
    boca = cota_da_boca(s, cota_planta)
    topo_em = boca - float(cota_topo)              # profundidade, no furo, do topo do terreno contido
    padrao = _do_empuxo(ef)
    avisos: list[str] = []
    linhas: list[dict] = []                       # {ate (do topo), parâmetros, nome}
    if s.camadas[0].topo - topo_em > TOL_Z:
        linhas.append(dict(padrao, ate=round(s.camadas[0].topo - topo_em, 9), nome="Sem sondagem"))
        avisos.append(f"{nome}: os {_g(s.camadas[0].topo - topo_em)} m do topo do terreno contido até a primeira "
                      f"camada do furo {s.nome} usam o solo do empuxo da cortina (D-683).")
    for c in s.camadas:
        a, b = max(float(c.topo), topo_em), float(c.base)
        if b - a <= TOL_Z:
            continue
        n, av = cr.n_medio(furo["nspt"], a, b)
        p = cr.propriedades(c.tipo, n)
        tipo = c.tipo or "Solo"
        rotulo = tipo if n is None else f"{tipo} (N {_g(round(n, 1))})"
        if p.drenado and p.phi is not None and p.gamma is not None:
            # areia e silte arenoso: correlação (Godoy, 1972; Teixeira, 1996); c' = 0 em solo granular
            d = dict(gamma=p.gamma, gamma_sat=p.gamma_sat, phi=round(p.phi, 1), c=0.0)
            if p.E is not None:
                d["E"] = round(p.E, 2)         # mola por Schmitt (1995), `deslocamento.kh_schmitt` do app
        else:
            d = dict(padrao)
            avisos.append(f"{nome}: camada {_g(a)}–{_g(b)} m do furo {s.nome} ({tipo}) sem φ' drenado pela "
                          "correlação do NSPT: γ, φ' e c' do empuxo da cortina (D-683).")
        linhas.append(dict(d, ate=round(b - topo_em, 9), nome=rotulo))
    if not linhas:
        raise ValueError(f"{nome}: o furo {s.nome} termina acima do topo do terreno contido")
    fundo = s.camadas[-1].base - topo_em
    avisos.append(f"{nome}: furo {s.nome} até {_g(fundo)} m abaixo do topo do terreno contido; a última camada vale "
                  "até o pé da estaca.")
    solos, perfil = [], []
    for j, k in enumerate(linhas):
        params = {a: v for a, v in k.items() if a not in ("ate", "nome")}
        igual = next((x for x in solos if {a: v for a, v in x.items() if a != "name"} == params), None)
        if igual is None:
            nome_solo, i = k["nome"], 2
            while any(x["name"] == nome_solo for x in solos):
                nome_solo, i = f"{k['nome']} {i}", i + 1
            igual = dict(params, name=nome_solo)
            solos.append(igual)
        perfil.append(dict(ate=None if j == len(linhas) - 1 else k["ate"], solo=igual["name"]))
    # NA (D-683, 3): o da cortina; senão o do furo; furo sem NA e não seco: na superfície (D-11 do app)
    if ef.nivel_agua is not None:                 # o da cortina (ou o do empuxo do edifício que ela herda)
        na = float(ef.nivel_agua)
    elif s.nivel_agua is not None:
        na = min(boca - float(s.nivel_agua), float(cota_topo))
    elif s.seco:
        na = None
    else:
        na = float(cota_topo)
        avisos.append(f"{nome}: o furo {s.nome} não tem NA e não está declarado seco: NA adotado no topo do terreno "
                      "contido, a favor da segurança (D-11 do MuroCalc, D-683).")
    return SoloDaSondagem(furo=s.nome, solos=solos, perfil=perfil, na_contido=na, avisos=tuple(avisos))
