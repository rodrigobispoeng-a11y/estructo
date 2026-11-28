"""Janela de análise da cortina de estacas (dado puro, sem Qt). kN, m internos.

Pedido do Eng. Rodrigo (28/11/2026): «uma janela de análise exclusiva para a cortina de estacas, mostrando diagramas de
empuxo, diagrama de esforços, etc. No estilo do pórtico espacial, mas que mostre somente a cortina».

Nada é calculado aqui: os diagramas são os que o motor do MuroCalc já devolve para cada fase de cada trecho
(`dimensionamento.dimensionar_cortina` → `analise["fases"][k]["analise"]["resumo"]["diagramas"]`, item 8.37 do app):
- empuxo: `pressoes` (ativo, passivo e água, kN/m por estaca, z a partir do topo do terreno contido);
- esforços: `esforcos` (M em kN·m e V em kN por estaca, característicos; o cálculo usa γf da fase);
- deslocamento: `deslocada` (y em m, positivo para a escavação);
- reações dos apoios: `reacoes` da fase (Rk por metro de cortina, kN/m).

Este módulo só os põe no espaço, no formato do visualizador do pórtico (`analitico.visualizador_esforcos.Cena3D`),
para a tela usar os mesmos atores (gradiente de cores, legenda, máximos e mínimos):
- cada trecho tem o eixo da linha da cortina e a normal `n` do lado contido para o escavado (a de
  `analitico.cortina_portico._direcao`);
- o diagrama de uma grandeza fica no plano vertical normal à cortina, numa estação do trecho (no meio, ou em cada
  estaca), com a base no eixo da estaca, na cota topo − z;
- M, V e o deslocamento crescem para `n` com o sinal do motor; o empuxo cresce para −n: o ativo (positivo) fica do lado
  contido e o passivo (negativo no motor) do lado escavado, cada um do lado em que o solo empurra;
- a envoltória das fases é o máximo e o mínimo, cota a cota, entre as fases calculadas (interpolação linear nas
  estações do motor, que diferem de fase para fase).
"""
from __future__ import annotations

import math
from dataclasses import dataclass, field

from estructo.analitico import visualizador_esforcos as ve

ENVOLTORIA = "Envoltória das fases"
# chave → (rótulo da legenda, grandeza física da tela, fonte no motor)
GRANDEZAS: dict[str, tuple[str, str, str]] = {
    "E": ("Empuxo por estaca", "forca_por_comprimento", "pressoes"),
    "M": ("Momento fletor por estaca (Mk)", "momento", "esforcos"),
    "V": ("Força cortante por estaca (Vk)", "forca", "esforcos"),
    "D": ("Deslocamento horizontal", "comprimento", "deslocada"),
}
PARCELAS_EMPUXO = (("ativo", "ativo"), ("passivo", "passivo"), ("agua", "água"))
PASSO_ENVOLTORIA = 0.05            # m: as cotas da envoltória (as estações do motor diferem de fase para fase)


@dataclass(frozen=True)
class Apoio:
    """Apoio de uma fase (laje, estronca ou tirante) num trecho, para a vista e a tabela."""
    trecho: str
    tipo: str
    z: float                       # m, do topo do terreno contido
    Rk_m: float | None             # kN/m de cortina (positivo: o apoio escora a cortina)
    Rk: float | None               # kN por estaca
    linha: int | None
    base: tuple[float, float, float]
    normal: tuple[float, float, float]


@dataclass(frozen=True)
class TrechoNoEspaco:
    nome: str
    a: tuple[float, float]
    b: tuple[float, float]
    normal: tuple[float, float]    # do lado contido para o escavado
    estacas: tuple[tuple[float, float], ...]
    D: float
    z_pe: float
    h_viga: float
    b_viga: float
    fases: tuple[str, ...]
    fundo: dict[str, float] = field(default_factory=dict)       # fase → cota de escavação (m, do topo)

    @property
    def meio(self) -> tuple[float, float]:
        return ((self.a[0] + self.b[0]) / 2, (self.a[1] + self.b[1]) / 2)


def _direcao(a, b, lado_contido: str):
    from estructo.analitico.cortina_portico import _direcao as d
    return d(a, b, lado_contido)


def _fase(analise: dict, nome: str) -> dict | None:
    return next((f for f in analise.get("fases") or () if f["fase"]["nome"] == nome), None)


def nomes_das_fases(trecho) -> list[str]:
    return [f["fase"]["nome"] for f in trecho.analise.get("fases") or ()]


def _diagramas(trecho, fase: str) -> dict:
    f = _fase(trecho.analise, fase)
    return ((f or {}).get("analise") or {}).get("resumo", {}).get("diagramas") or {}


def _interp(zs, vs, z: float) -> float | None:
    if not zs or z < zs[0] - 1e-9 or z > zs[-1] + 1e-9:
        return None
    for k in range(1, len(zs)):
        if z <= zs[k] + 1e-12:
            z0, z1 = zs[k - 1], zs[k]
            if z1 - z0 <= 1e-12:
                return vs[k]
            return vs[k - 1] + (vs[k] - vs[k - 1]) * (z - z0) / (z1 - z0)
    return vs[-1]


def curvas(trecho, fase: str, grandeza: str) -> dict[str, list[tuple[float, float]]]:
    """{nome da curva: [(z, valor)]} de uma fase, na unidade interna do motor (kN/m, kN·m, kN, m). No empuxo, uma
    curva por parcela não nula (ativo, passivo, água); nas demais, uma só."""
    d = _diagramas(trecho, fase)
    if grandeza == "E":
        p = d.get("pressoes") or {}
        saida = {}
        for chave, rotulo in PARCELAS_EMPUXO:
            pts = [(float(z), float(v)) for z, v in p.get(chave) or ()]
            if any(abs(v) > 1e-9 for _z, v in pts):
                saida[rotulo] = pts
        return saida
    if grandeza == "M":
        e = d.get("esforcos") or {}
        return {"M": list(zip(map(float, e.get("z") or ()), map(float, e.get("M") or ())))}
    if grandeza == "V":
        e = d.get("esforcos") or {}
        return {"V": list(zip(map(float, e.get("z_V") or ()), map(float, e.get("V") or ())))}
    if grandeza == "D":
        e = d.get("deslocada") or {}
        return {"D": list(zip(map(float, e.get("z") or ()), map(float, e.get("y") or ())))}
    raise ValueError(f"grandeza desconhecida: {grandeza}")


def envoltoria(trecho, grandeza: str) -> dict[str, list[tuple[float, float]]]:
    """Máximo e mínimo, cota a cota (passo `PASSO_ENVOLTORIA`), entre as fases do trecho; em cada cota só entram as
    fases que têm valor nela. No empuxo, por parcela."""
    por_curva: dict[str, list[list[tuple[float, float]]]] = {}
    for fase in nomes_das_fases(trecho):
        for nome, pts in curvas(trecho, fase, grandeza).items():
            por_curva.setdefault(nome, []).append(pts)
    saida = {}
    for nome, lista in por_curva.items():
        z_max = max(p[-1][0] for p in lista if p)
        n = int(math.ceil(z_max / PASSO_ENVOLTORIA - 1e-9))
        zs = [min(k * PASSO_ENVOLTORIA, z_max) for k in range(n + 1)]
        # as estações do motor também entram (o pico de cada fase não pode cair entre duas cotas da grade)
        zs = sorted(set(zs) | {z for p in lista for z, _v in p})
        maximos, minimos = [], []
        for z in zs:
            vals = [v for p in lista if (v := _interp([q[0] for q in p], [q[1] for q in p], z)) is not None]
            if vals:
                maximos.append((z, max(vals)))
                minimos.append((z, min(vals)))
        saida[f"{nome} máx."] = maximos
        saida[f"{nome} mín."] = minimos
    return saida


def trechos_no_espaco(cortina, resultado, cota_planta: float) -> list[TrechoNoEspaco]:
    """Os trechos do resultado na planta: eixo, normal, estacas (do `geometria.estacas` do motor, t ao longo do
    trecho, em `geotecnia.geometria`), pé, viga e as cotas de escavação de cada fase."""
    from estructo.modelo import cortinas as mc
    pts = [(float(x), float(y)) for x, y in cortina.pontos]
    saida = []
    for (a, b), t in zip(mc._trechos(pts), resultado.trechos):
        ux, uy, L = _direcao(a, b, cortina.lado_contido)
        ex, ey = (b[0] - a[0]) / L, (b[1] - a[1]) / L
        geo = t.analise.get("geometria") or (t.analise.get("geotecnia") or {}).get("geometria") or {}
        estacas = tuple((a[0] + ex * float(e["t"]), a[1] + ey * float(e["t"])) for e in geo.get("estacas") or ())
        res = t.analise.get("resumo") or {}
        fundo = {}
        for f in t.analise.get("fases") or ():
            r = (f.get("analise") or {}).get("resumo", {}).get("diagramas", {}).get("pressoes", {})
            fundo[f["fase"]["nome"]] = float(r.get("z_fundo", res.get("H", cortina.altura_escavacao)))
        saida.append(TrechoNoEspaco(t.nome, a, b, (ux, uy), estacas, float(res.get("D", cortina.diametro)),
                                    float(res.get("z_pe", 0.0)), float(cortina.altura_viga),
                                    float(cortina.largura_viga), tuple(nomes_das_fases(t)), fundo))
    return saida


def cena(cortina, resultado, cota_planta: float, grandeza: str, fase: str, trechos: set[str] | None = None,
         em_todas_as_estacas: bool = False) -> ve.Cena3D:
    """A `Cena3D` do visualizador do pórtico com os diagramas da cortina (uma «barra» por estação de cada trecho).
    `fase` = nome da fase ou `ENVOLTORIA`. `trechos` None: todos."""
    from estructo.modelo import cortinas as mc
    topo = mc.cota_do_topo(cortina, cota_planta)
    c = ve.Cena3D(fase, grandeza)
    sinal = -1.0 if grandeza == "E" else 1.0
    for esp, t in zip(trechos_no_espaco(cortina, resultado, cota_planta), resultado.trechos):
        if trechos is not None and esp.nome not in trechos:
            continue
        cs = envoltoria(t, grandeza) if fase == ENVOLTORIA else curvas(t, fase, grandeza)
        estacoes = esp.estacas if em_todas_as_estacas and esp.estacas else (esp.meio,)
        n = (sinal * esp.normal[0], sinal * esp.normal[1], 0.0)
        for k, (x, y) in enumerate(estacoes):
            for nome, pts in cs.items():
                if len(pts) < 2:
                    continue
                pd = tuple(ve.PontoDiagrama(z, (x, y, topo - z), v, n) for z, v in pts)
                bid = f"{esp.nome}:{k + 1}:{nome}"
                c.diagramas[bid] = ve.Diagrama3D(bid, "pilar", f"{esp.nome}:{nome}", pd)
    vals = [p.valor for d in c.diagramas.values() for p in d.pontos]
    c.maximo, c.minimo = (max(vals), min(vals)) if vals else (0.0, 0.0)
    return c


def apoios(cortina, resultado, cota_planta: float, fase: str) -> list[Apoio]:
    """Os apoios da fase (lajes, estroncas, tirantes) em cada trecho, com a reação do motor, no meio do trecho.
    Na envoltória: os da fase final."""
    from estructo.modelo import cortinas as mc
    topo = mc.cota_do_topo(cortina, cota_planta)
    saida = []
    for esp, t in zip(trechos_no_espaco(cortina, resultado, cota_planta), resultado.trechos):
        nome = fase
        if fase == ENVOLTORIA:
            finais = [f["fase"]["nome"] for f in t.analise.get("fases") or () if f["fase"].get("final")]
            nome = finais[-1] if finais else (esp.fases[-1] if esp.fases else "")
        f = _fase(t.analise, nome)
        reac = ((f or {}).get("analise") or {}).get("resumo", {}).get("reacoes")
        if reac is None:
            reac = ((t.analise.get("resumo") or {}).get("reacoes_fases") or [])
            reac = next((r.get("reacoes") or [] for r in reac if r.get("nome") == nome), [])
        for r in reac or ():
            z = float(r.get("cota", 0.0))
            x, y = esp.meio
            saida.append(Apoio(esp.nome, str(r.get("tipo", "")), z,
                               None if r.get("Rk_m") is None else float(r["Rk_m"]),
                               None if r.get("Rk") is None else float(r["Rk"]), r.get("linha"),
                               (x, y, topo - z), (esp.normal[0], esp.normal[1], 0.0)))
    return saida


def tabela(trecho, fase: str, grandeza: str) -> tuple[list[str], list[tuple[float, ...]]]:
    """(curvas, linhas): z e o valor de cada curva nas estações (a união das cotas, valor None onde a curva não
    chega), unidade interna do motor."""
    cs = envoltoria(trecho, grandeza) if fase == ENVOLTORIA else curvas(trecho, fase, grandeza)
    nomes = list(cs)
    zs = sorted({round(z, 6) for p in cs.values() for z, _v in p})
    linhas = []
    for z in zs:
        linha = [z]
        for nome in nomes:
            p = cs[nome]
            linha.append(_interp([q[0] for q in p], [q[1] for q in p], z))
        linhas.append(tuple(linha))
    return nomes, linhas


# ------------------------------------------------------------------------------------------- veredito (passa ou não)
# Pedido do Eng. Rodrigo (28/11/2026): «uma informação mais clara se a cortina passa ou não». Nada é verificado aqui:
# as verificações são as do motor (`analise["geotecnia"]["checks"]` e `analise["estrutura"]["checks"]` de cada trecho),
# só agrupadas para a tela e resumidas num veredito.
PASSA, NAO_PASSA, PASSA_COM_RESSALVAS, SEM_ANALISE = "PASSA", "NÃO PASSA", "PASSA COM RESSALVAS", "SEM ANÁLISE"
GRUPOS_VERIFICACAO = ("Geotecnia", "Tirantes", "Estacas", "Viga de coroamento", "Vedação")


@dataclass(frozen=True)
class Verificacao:
    trecho: str
    grupo: str
    nome: str
    estado: str                      # o do motor: Atende, Não atende, Não aplicável, Não verificado
    valor: float | None
    limite: float | None
    aproveitamento: float | None     # solicitação/capacidade (1 = no limite); None se o sentido não é conhecido
    detalhe: str
    fonte: str
    fase: str | None                 # a fase do motor a que a verificação se refere (para a tela ir até ela)
    aviso: bool = False              # «AVISO:» no detalhe do motor (atende com ressalva)


def _grupo_da_verificacao(ck: dict) -> str:
    origem, elemento = ck.get("origem"), ck.get("elemento")
    if origem == "tirantes" or elemento == "tirante":
        return "Tirantes"
    if origem == "viga" or elemento == "viga_coroamento":
        return "Viga de coroamento"
    if elemento == "vedacao" or origem == "vedacao":
        return "Vedação"
    if ck.get("grupo") == "estrutura":
        return "Estacas"
    return "Geotecnia"


def _aproveitamento(ck: dict) -> float | None:
    """Solicitação/capacidade. O sentido vem do detalhe do motor («≤?» ou «≥?»); numa verificação que não atende, o
    valor está do lado errado do limite, e a razão maior que 1 é a que vale nos dois sentidos."""
    v, l = ck.get("valor"), ck.get("limite")
    if not isinstance(v, (int, float)) or not isinstance(l, (int, float)) or v <= 0 or l <= 0:
        return None
    if ck.get("estado") == "Não atende" or (ck.get("detalhe") or "").lstrip().upper().startswith("AVISO"):
        return max(v / l, l / v)         # aviso do motor: passou do limite «brando» (o deslocamento até 3× o limite)
    d = ck.get("detalhe") or ""
    menor, maior = "≤?" in d, "≥?" in d
    if menor == maior:
        return None
    return v / l if menor else l / v


def _fase_da_verificacao(ck: dict, fases: list[str]) -> str | None:
    if ck.get("fase") in fases:
        return ck["fase"]
    nome = ck.get("verificacao") or ""
    for f in sorted(fases, key=len, reverse=True):
        if nome.endswith(f"fase {f}"):
            return f
    return None


def verificacoes(resultado) -> list[Verificacao]:
    saida = []
    for t in getattr(resultado, "trechos", None) or ():
        a = t.analise or {}
        fases = nomes_das_fases(t)
        for chave in ("geotecnia", "estrutura"):
            for ck in (a.get(chave) or {}).get("checks") or ():
                det = ck.get("detalhe") or ""
                saida.append(Verificacao(
                    trecho=t.nome, grupo=_grupo_da_verificacao(ck), nome=ck.get("verificacao") or "",
                    estado=ck.get("estado") or "", valor=ck.get("valor"), limite=ck.get("limite"),
                    aproveitamento=_aproveitamento(ck), detalhe=det, fonte=ck.get("fonte") or "",
                    fase=_fase_da_verificacao(ck, fases), aviso=det.lstrip().upper().startswith("AVISO")))
    return saida


@dataclass(frozen=True)
class Veredito:
    rotulo: str                      # PASSA, NÃO PASSA, PASSA COM RESSALVAS, SEM ANÁLISE
    falhas: tuple[Verificacao, ...]
    nao_verificadas: tuple[Verificacao, ...]
    avisos: tuple[Verificacao, ...]
    total: int
    motivo: str = ""                 # SEM ANÁLISE: o erro do cálculo


def veredito(resultado) -> Veredito:
    """NÃO PASSA com qualquer verificação «Não atende»; PASSA COM RESSALVAS com alguma «Não verificado» ou com aviso
    do motor; PASSA no resto. Sem trechos ou com erro de cálculo: SEM ANÁLISE."""
    if resultado is None or getattr(resultado, "erro", None) or not getattr(resultado, "trechos", None):
        return Veredito(SEM_ANALISE, (), (), (), 0, getattr(resultado, "erro", None) or "sem trechos calculados")
    vs = verificacoes(resultado)
    falhas = tuple(v for v in vs if v.estado == "Não atende")
    nao_ver = tuple(v for v in vs if v.estado == "Não verificado")
    avisos = tuple(v for v in vs if v.aviso and v.estado == "Atende")
    rotulo = NAO_PASSA if falhas else PASSA_COM_RESSALVAS if nao_ver or avisos else PASSA
    return Veredito(rotulo, falhas, nao_ver, avisos, len(vs))
