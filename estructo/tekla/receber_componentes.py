"""A ligação feita com um componente do Tekla vira a ligação do Estructo, com os parâmetros (TK.5b, D-3333). Sem Qt.

O componente diz o número e as peças que liga; os parâmetros saem do que ele fez: as chapas, os parafusos e as soldas, medidos no referencial da
própria ligação do Estructo. Com as medidas, a ligação é gerada e comparada com o que veio do Tekla, chapa a chapa e furo a furo. Só fica quando
reproduz o que está lá; se não, tudo continua como peças soltas e a lista do que entrou diz por quê. O enrijecedor que ela não reproduz fica solto.
"""
from __future__ import annotations

import math
from collections import Counter
from dataclasses import dataclass, field, replace

import numpy as np

from estructo.geometria import ligacoes_metalicas as gl
from estructo.modelo import comandos as cmd
from estructo.modelo import ligacoes_modelo as lm
from estructo.modelo import pecas_soldadas as ps
from estructo.modelo import perfis_metalicos as pf
from estructo.tekla.componentes import equivalente, pelo_numero
from estructo.tekla.ligacoes import NA_ESPESSURA, TOL, mesma_chapa, mesmos_furos, mesmos_parafusos
from estructo.tekla.vinculo import chave_da_peca

PARALELA = 0.9999
PERTO_DO_RECORTE = 0.5         # m: do recorte das mesas daqui ao do Tekla
JUNTO = 1.0                      # mm: duas linhas de furos na mesma altura
EXATO = 0.05                     # mm: o canto da caixa que o Tekla dá ao da viga cortada a prumo


class NaoReproduz(ValueError):
    """Por que a ligação do Estructo não faz o mesmo que o componente."""


class _OutroTipo(Exception):
    """O mesmo componente do Tekla faz duas ligações diferentes daqui: a 14 emenda com chapas de topo."""

    def __init__(self, tipo: str) -> None:
        super().__init__(tipo)
        self.tipo = tipo


_NAO = (NaoReproduz, lm.LigacaoInvalida, cmd.ComandoRecusado)


@dataclass
class Feito:
    """O que um componente do Tekla fez, já nos objetos lidos."""
    numero: int
    nome: str
    ligadas: list[str] = field(default_factory=list)          # os elementos: o que recebe primeiro
    chapas: list = field(default_factory=list)
    parafusos: list = field(default_factory=list)
    soldas: list = field(default_factory=list)
    furos: list = field(default_factory=list)                 # grupos do Tekla só com os furos, sem parafuso: os da placa de base
    notas: list[str] = field(default_factory=list)

    @property
    def rotulo(self) -> str:
        return f"{self.nome} ({self.numero})" if self.numero > 0 and self.nome else self.nome or f"componente {self.numero}"


@dataclass
class Lido:
    """Um componente depois da leitura: a ligação que ele virou, ou por que ficou solto."""
    feito: Feito
    ligacao: lm.LigacaoMetalica | None = None
    motivo: str = ""


def registro(ligacao: str, x: lm.LigacaoMetalica) -> dict:
    """O que o edifício guarda de um componente: a ligação que ele é aqui e os parâmetros lidos, para saber depois o que mudou lá."""
    return {"ligacao": ligacao, "parametros": lm.conferir(x.tipo, x.parametros)}


def do_modelo(r) -> dict[str, Feito]:
    """GUID do componente → o que ele fez."""
    feitos: dict[str, Feito] = {}

    def de(dados) -> Feito | None:
        c = dados.get("componente")
        if not c or not c.get("guid"):
            return None
        f = feitos.setdefault(c["guid"], Feito(int(c.get("numero") or 0), str(c.get("nome") or "")))
        if not f.ligadas:
            f.ligadas = list(dict.fromkeys(i for g in c.get("pecas") or () if (i := r.de_quem.get(g))))
        return f
    for campo, lista in (("chapas", r.e.chapas_metalicas), ("parafusos", r.e.parafusos_metalicos), ("soldas", r.e.soldas_metalicas)):
        for x in lista:
            dados = r.grupos.get(x.id) or [p.dados for p in r.origem.get(x.id, ())]
            f = next((f for d in dados if (f := de(d)) is not None), None)
            if f is not None:
                getattr(f, campo).append(x)
    for d in (*r.dados.get("pecas", ()), *r.dados.get("parafusos", ()), *r.dados.get("soldas", ())):     # o que não entrou também é contado
        f = de(d)
        if f is not None and d.get("so_furo") and d.get("pontos"):
            f.furos.append(d)
    return feitos


def montar(r, chapas=(), ligacoes=(), conhecidos=()) -> None:
    """`chapas`: as do edifício aberto, cada uma com True se é de uma ligação, e `ligacoes` dele. O componente que já está lá solto continua solto, para nada entrar em dobro.
    `conhecidos`: os GUIDs dos componentes que são, ou já foram, ligações dele."""
    feitos = {g: f for g, f in do_modelo(r).items() if g in conhecidos or not _ja_solto(r, f, chapas, ligacoes)}
    if not feitos:
        return
    prontas, soltas, motivos = Counter(), Counter(), Counter()
    with gl.muitas(r.e, len(feitos)):
        for g, f in feitos.items():
            r.componentes[g] = lido = Lido(f)
            certo = equivalente(f.numero, f.nome)
            tipo = certo or pelo_numero(f.numero)
            try:
                if not tipo:
                    raise NaoReproduz("")
                sobra = _ligar(r, tipo, f)
            except _OutroTipo as erro:
                tipo = erro.tipo
                try:
                    sobra = _ligar(r, tipo, f)
                except _NAO as motivo:
                    lido.motivo = str(motivo)
                    _solta(soltas, motivos, f, certo, motivo)
                    continue
            except _NAO as motivo:
                lido.motivo = str(motivo)
                _solta(soltas, motivos, f, certo, motivo)
                continue
            lido.ligacao = r.e.ligacoes_metalicas[-1]
            prontas[f"{f.rotulo} → {tipo}" + (f", com {sobra} chapa(s) solta(s)" if sobra else "") + "".join(f"; {n}" for n in f.notas)] += 1
    if prontas:
        r.avisos.append("Ligações feitas com componentes do Tekla, que entraram como ligações do Estructo com os parâmetros: " + _lista(prontas) + ".")
    if soltas:
        r.avisos.append("Ligações feitas com componentes do Tekla, que entraram como chapas, parafusos e soldas soltas: " + _lista(soltas) + ".")
    if motivos:
        r.avisos.append("Por que ficaram soltas: " + _lista(motivos) + ".")


def _ja_solto(r, f: Feito, chapas, ligacoes) -> bool:
    """Alguma chapa dele está no edifício, e nenhuma numa ligação: a ligação pode ter deixado enrijecedores soltos ao lado."""
    de_ligacao = set()
    for c in f.chapas:
        ids = {chave_da_peca(i)[0] for p in r.origem[c.id] for i in p.dados.get("vinculo") or ()}
        de_ligacao |= {dela for q, dela in chapas if q.id in ids or mesma_chapa(c, q, NA_ESPESSURA if dela else TOL)}
    if de_ligacao != {False}:
        return False
    # a viga soldada não tem chapa própria: vale a ligação daqui entre as mesmas peças
    ligadas = {chave_da_peca(i)[0] for q in f.ligadas for p in r.origem.get(q, ()) for i in (*(p.dados.get("vinculo") or ()), p.dados.get("id")) if i}
    return not any(x.tipo == lm.VIGA_SOLDADA and set(x.pecas) <= ligadas for x in ligacoes)


def _solta(soltas: Counter, motivos: Counter, f: Feito, certo: str, motivo) -> None:
    soltas[f.rotulo + (f", aqui «{certo}»" if certo else "")] += 1
    if str(motivo):
        motivos[f"{f.rotulo}: {motivo}"] += 1


def _lista(contas: Counter) -> str:
    itens = [f"{n} × {t}" for t, n in sorted(contas.items(), key=lambda q: (-q[1], q[0]))]
    return "; ".join(itens[:20]) + (f" e mais {len(itens) - 20}" if len(itens) > 20 else "")


# --- montar e comparar --------------------------------------------------------------------------------------------------
def _ligar(r, tipo: str, f: Feito) -> int:
    """Troca as peças soltas pela ligação que faz o mesmo; devolve quantas chapas ficaram soltas."""
    if tipo not in _MEDIR:
        raise NaoReproduz("a chapa de nó do Tekla tem contorno próprio")
    if not f.ligadas:
        raise NaoReproduz("o Tekla não disse que peças ela liga")
    um_so = tipo in lm.DE_UMA_PECA
    if not um_so and len(f.ligadas) != 2 and not (tipo in lm.DE_EMENDA and len(f.ligadas) == 1):       # as duas vigas em linha são uma só aqui
        raise NaoReproduz(f"liga {len(f.ligadas)} peças, e aqui são duas")
    de_aco = ps.pecas(r.e)
    if any(i not in de_aco for i in f.ligadas):
        raise NaoReproduz("uma das peças que ela liga não é de aço")
    pecas = f.ligadas[:1] if um_so else f.ligadas if tipo in lm.DE_EMENDA else f.ligadas[::-1]
    x = lm.LigacaoMetalica(lm.proximo_nome(r.e, tipo), tipo, list(pecas))
    de_furos = _chumbadores_dos_furos(r, f) if tipo == lm.BASE and not f.parafusos else {}
    todas = {o.id: o.id for o in (*f.chapas, *f.parafusos)}
    x.criadas = todas                                                    # o que o componente fez não conta como furação de outra ligação
    if f.furos and not de_furos:
        raise NaoReproduz("tem furos sem parafuso")
    v = _MEDIR[tipo](r, gl._Obra(r.e, x), f)  # noqa: SLF001
    tentativas = [v, {**v, "enrijecer": False}] if v.get("enrijecer") else [v]
    for k, valores in enumerate(tentativas):
        x.parametros = lm.conferir(tipo, valores)
        try:
            feito = gl.gerar(r.e, x)
            iguais, juntos = _iguais(feito, f)
            x.criadas = {k: i for k, i in iguais.items() if i not in de_furos}
            if gl.gerar(r.e, x).objetos().keys() != feito.objetos().keys():       # a chapa que sobra faria as vezes de uma da ligação
                raise NaoReproduz("há uma chapa solta no lugar de uma das dela")
            break
        except (NaoReproduz, lm.LigacaoInvalida):
            if k == len(tentativas) - 1:
                raise
            x.criadas = todas
    novos = {k: de_furos[i] for k, i in iguais.items() if i in de_furos}
    iguais = {k: i for k, i in iguais.items() if k not in novos}
    _soldas_e_cortes(r, x, feito, f)
    for i, com in juntos.items():
        r.grupos[com] = [*r.grupos[com], *r.grupos.pop(i)]
    r.e.parafusos_metalicos = [q for q in r.e.parafusos_metalicos if q.id not in juntos]
    dela = set(iguais.values()) | set(x.pecas)
    trocadas = [s for s in f.soldas if s.id not in iguais.values() and set(s.ids) <= dela]
    fora = {s.id for s in trocadas}
    r.e.soldas_metalicas = [s for s in r.e.soldas_metalicas if s.id not in fora]
    lidas = [d for s in trocadas for d in r.grupos.pop(s.id, ())]
    cmd.aplicar(r.e, lm.lancar(r.e, x))
    x = next(q for q in r.e.ligacoes_metalicas if q.id == x.id)
    for chave, i in x.criadas.items():
        if chave not in iguais:                                # o chumbador, que lá é só o furo, e a solda que lá são duas ou mais
            r.grupos[i] = novos.get(chave) or lidas or [{}]
    if novos:
        r.fora["grupos de furos sem parafuso"] -= len(f.furos)
        r.fora = +r.fora
        f.notas.append("os furos receberam chumbadores químicos, com o embutimento a conferir")
    return sum(c.id not in dela for c in f.chapas)


def _chumbadores_dos_furos(r, f: Feito) -> dict[str, list[dict]]:
    """A placa de base do Tekla costuma trazer só os furos dos chumbadores: um grupo deles para cada diâmetro, só para medir e comparar."""
    from estructo.tekla.receber_ligacoes import _diametro
    por_diametro: dict[str, list[dict]] = {}
    for d in f.furos:
        por_diametro.setdefault(_diametro(r, float(d["diametro"])), []).append(d)
    f.parafusos = [ps.ParafusosMetalicos("", lugares=[tuple(c / 1000.0 for c in q) for d in ds for q in d["pontos"]], direcao=(0.0, 0.0, -1.0), diametro=diametro,
                                         classe="ASTM A36") for diametro, ds in por_diametro.items()]
    return {g.id: ds for g, ds in zip(f.parafusos, por_diametro.values())}


def _iguais(feito: gl.Feito, f: Feito) -> tuple[dict[str, str], dict[str, str]]:
    """Chave na ligação → id do que veio do Tekla, e grupo de parafusos → o grupo a que ele se junta. Tudo o que ela gera tem de estar lá, e nenhum parafuso de lá pode sobrar."""
    iguais: dict[str, str] = {}
    juntos: dict[str, str] = {}
    livres = list(f.chapas)
    for chave, c in feito.chapas.items():
        q = next((q for q in livres if mesma_chapa(c, q, NA_ESPESSURA)), None)
        if q is None:
            raise NaoReproduz("a chapa tem outra forma ou outra posição")
        if not mesmos_furos(*(_so_os_da_chapa(k, f) for k in (c, q))):
            raise NaoReproduz("a chapa tem furos diferentes")
        if c.aco != q.aco:
            raise NaoReproduz("as chapas são de aços diferentes")
        livres.remove(q)
        iguais[chave] = q.id
    grupos = list(f.parafusos)
    for chave, g in feito.parafusos.items():
        # o componente pode fazer mais de um grupo com os furos de uma chapa
        meus = [q for q in grupos if q.diametro == g.diametro and _nas_linhas(q, g)]
        if not meus or not mesmos_parafusos({**_dados(g), "pontos": [p for q in meus for p in _dados(q)["pontos"]]}, _dados(g)):
            raise NaoReproduz("os furos estão noutra posição")
        grupos = [q for q in grupos if q not in meus]
        iguais[chave] = meus[0].id
        juntos.update((q.id, meus[0].id) for q in meus[1:])
    if grupos:
        raise NaoReproduz("há parafusos que ela não tem")
    ids = {c.id: iguais[k] for k, c in feito.chapas.items()} | {k: iguais[k] for k in feito.chapas}
    lidas = [set(s.ids) for s in f.soldas]
    for s in feito.soldas.values():
        a = ids.get(s.principal, s.principal)
        for b in s.secundarias:
            tipos = {q.tipo for q in f.soldas if {a, ids.get(b, b)} <= set(q.ids)}
            if not tipos:
                raise NaoReproduz("a solda une outras peças, ou não está no Tekla")
            if tipos != {s.tipo}:
                raise NaoReproduz("a solda é de outro tipo")
    das_dela = [{ids.get(i, i) for i in s.ids} for s in feito.soldas.values()]
    dela = {i for q in das_dela for i in q} | set(iguais.values())
    if any(q <= dela and not any(q <= p for p in das_dela) for q in lidas):
        raise NaoReproduz("há uma solda que ela não tem")
    for chave, s in feito.soldas.items():
        presos = {ids.get(i, i) for i in s.ids}
        q = next((q for q in f.soldas if set(q.ids) == presos and q.id not in iguais.values()), None)
        if q is not None:
            iguais[chave] = q.id
    if not feito.chapas and not feito.parafusos and not any(k in iguais for k in feito.soldas):
        raise NaoReproduz("não há a solda da viga no apoio")
    return iguais, juntos


def _so_os_da_chapa(c, f: Feito):
    """A chapa só com os furos que não são de um parafuso: esses são comparados com ele."""
    lugares = [c.no_plano(p)[:2] for g in f.parafusos for p in g.lugares]
    return replace(c, furos=[q for q in c.furos if not any(math.dist(q[:2], p) < 0.002 for p in lugares)])


def _soldas_e_cortes(r, x, feito: gl.Feito, f: Feito) -> None:
    """O que não impede a ligação e muda nela: a perna de uma solda e o recorte das mesas, ditos na lista."""
    ids = {c.id: x.criadas.get(k) for k, c in feito.chapas.items()} | {k: x.criadas.get(k) for k in feito.chapas}
    for s in feito.soldas.values():
        presos = {ids.get(i, i) for i in s.ids}
        pernas = sorted({q.perna for q in f.soldas if set(q.ids) <= presos and q.perna > 0.0})
        if s.tipo == ps.FILETE and pernas and (not s.perna or abs(pernas[-1] - s.perna) > 0.6) and not (s.perna and any("ficou a menor" in n for n in f.notas)):
            f.notas.append(f"solda de {pernas[-1]:g} mm no Tekla, " + (f"{s.perna:g} mm aqui" if s.perna else "com a perna automática aqui"))
    if any(not any(math.dist(q[1], c) < PERTO_DO_RECORTE for p in r.origem.get(q[0], ()) for c in _recortes_de(p.dados)) for q in feito.recortes):
        f.notas.append("as mesas são recortadas aqui, e no Tekla não")
    f.notas = list(dict.fromkeys(f.notas))


def _recortes_de(d: dict) -> list:
    """m: o meio de cada corte da peça feito com outra peça."""
    pontos = ([q["p"] for q in c.get("contorno") or ()] or c.get("linha") for c in d.get("cortes", ()) if c.get("classe") in ("Beam", "ContourPlate"))
    return [np.mean(np.array(p, float), axis=0) / 1000.0 for p in pontos if p]


def _nas_linhas(q, g) -> bool:
    """Cada parafuso de `q` está numa linha dos de `g`, no mesmo lugar ao longo dela: as talas de cima e de baixo têm as mesmas linhas."""
    w = np.array(g.direcao, float)
    d = np.array(q.lugares, float)[:, None, :] - np.array(g.lugares, float)[None, :, :]
    s = d @ w
    perto = (np.sqrt(np.maximum((d ** 2).sum(axis=2) - s ** 2, 0.0)) < 0.002) & (np.abs(s) < 0.10)
    return abs(float(np.dot(q.direcao, w))) > PARALELA and bool(perto.any(axis=1).all())


def _dados(g) -> dict:
    return {"pontos": [[1000.0 * c for c in q] for q in g.lugares], "direcao": g.direcao}


# --- medir --------------------------------------------------------------------------------------------------------------
class _Eixos:
    """mm no referencial da ligação."""

    def __init__(self, o, X, Y, Z):
        self.o, self.R = np.array(o, float), np.array([X, Y, Z], float)

    def p(self, q) -> np.ndarray:
        return 1000.0 * (self.R @ (np.array(q, float) - self.o))

    def chapa(self, c) -> np.ndarray:
        """Os cantos, no meio da espessura."""
        return np.array([self.p(c.ponto(*q, sum(c.faixa) / 2)) for q in c.contorno])

    def normal(self, c) -> int:
        """O eixo a que a chapa é perpendicular; -1 quando a nenhum."""
        n = np.abs(self.R @ np.array(c.normal, float))
        return int(np.argmax(n)) if n.max() > PARALELA else -1

    def furos(self, grupos) -> np.ndarray:
        return np.array([self.p(q) for g in grupos for q in g.lugares]).reshape(-1, 3)


def _r(x: float, casas: int = 2) -> float:
    return round(float(x), casas) + 0.0


def _niveis(valores) -> list[float]:
    """Os valores diferentes, em ordem."""
    saida: list[list[float]] = []
    for v in sorted(float(q) for q in valores):
        if saida and v - saida[-1][-1] <= JUNTO:
            saida[-1].append(v)
        else:
            saida.append([v])
    return [sum(q) / len(q) for q in saida]


def _passos(niveis) -> str:
    vaos = [_r(b - a, 1) for a, b in zip(niveis, niveis[1:])]
    return "" if not vaos else f"{vaos[0]:g}" if len(set(vaos)) == 1 else "; ".join(f"{v:g}" for v in vaos)


def _encontro(obra, f: Feito):
    """A ponta da viga em que o componente está."""
    todos = gl._encontros(obra, *obra.x.pecas[:2])  # noqa: SLF001
    pontos = [q for c in f.chapas for q in [c.ponto(*np.mean(np.array(c.contorno), axis=0), sum(c.faixa) / 2)]] or [q for g in f.parafusos for q in g.lugares]
    if len(todos) > 1:
        raise NaoReproduz("a viga chega ao apoio em mais de um lugar")
    e = todos[0]
    if pontos and np.linalg.norm(np.mean(np.array(pontos), axis=0) - e.o) > 1.5:
        raise NaoReproduz("as chapas estão longe do encontro das peças")
    return e, _Eixos(e.o, e.X, e.Y, e.Z)


def _dos_parafusos(f: Feito) -> dict:
    tipos = {(g.diametro, g.classe) for g in f.parafusos}
    if len(tipos) != 1:
        raise NaoReproduz("tem parafusos de mais de um tipo" if tipos else "não tem parafusos")
    [(diametro, classe)] = tipos
    return {"diametro": diametro, "classe": classe}


def _da_solda(f: Feito, meus, dela, por_partes: bool = False) -> dict:
    """A solda que une uma destas peças a uma destas chapas. `por_partes`: o Tekla solda a alma e cada mesa à parte, e juntas são o contorno."""
    ss = [s for s in f.soldas if set(s.ids) & set(meus) and set(s.ids) & set(dela)]
    if not ss:
        return {}
    tipos = {s.tipo for s in ss}
    if ps.PARCIAL in tipos:
        raise NaoReproduz("a solda é de penetração parcial, com uma profundidade que a ligação daqui não guarda")
    if len(tipos) > 1:
        raise NaoReproduz("tem filete e solda de penetração na mesma chapa ou viga")
    [tipo] = tipos
    pernas = sorted({s.perna for s in ss if 3.0 <= s.perna <= 50.0}) if tipo == ps.FILETE else []
    if len(pernas) > 1:
        f.notas.append(f"soldas de {pernas[0]:g} a {pernas[-1]:g} mm, ficou a menor")
    contorno = por_partes and len(ss) > 1 and all(s.lados != ps.UM_LADO for s in ss)
    return {"solda": tipo, "lados": ps.CONTORNO if contorno else ss[0].lados, **({"perna": pernas[0]} if pernas else {})}


def _chanfro(cantos, a: int, b: int) -> float:
    """mm: o corte a 45° dos cantos da chapa, no plano dos eixos a e b; zero na chapa de cantos vivos."""
    cortes = [abs(p[a] - q[a]) for p, q in zip(cantos, (*cantos[1:], cantos[0])) if abs(p[a] - q[a]) > 0.5 and abs(p[b] - q[b]) > 0.5]
    return _r(sum(cortes) / len(cortes)) if cortes else 0.0


def _no_pilar(obra, f: Feito, principal) -> dict:
    """Os enrijecedores do pilar na altura das mesas da viga."""
    a = obra.de[obra.x.pecas[1]][0].R[:, 0]
    enr = [c for c in f.chapas if c not in principal and abs(float(np.dot(c.normal, a))) > PARALELA]
    return {"enrijecer": True, "t_enrijecedor": enr[0].espessura, **({"aco": enr[0].aco} if not principal else {})} if enr else {"enrijecer": False}


def _uma(chapas, texto: str):
    if len(chapas) != 1:
        raise NaoReproduz(texto)
    return chapas[0]


def _placa_de_topo(q, cos: float, cantos, z0: float, furos) -> dict:
    """Largura, sobras e furação da chapa no topo do perfil; `z0`: a altura do eixo dele na chapa."""
    h = pf.perfil(q.nome).h / cos
    zs, ys = _niveis(furos[:, 2]), _niveis(np.abs(furos[:, 1]))
    if len(ys) not in (1, 2) or len(furos) != 2 * len(ys) * len(zs):
        raise NaoReproduz("os furos não formam duas ou quatro colunas inteiras")
    topo, fundo = cantos[:, 2].max(), cantos[:, 2].min()
    v = {"largura": _r(np.ptp(cantos[:, 1])), "sobra_cima": _r(topo - z0 - h / 2), "sobra_baixo": _r(-h / 2 - (fundo - z0)), "chanfro": _chanfro(cantos, 1, 2),
         "linhas": len(zs), "colunas": str(2 * len(ys)), "borda": _r(topo - zs[-1]), "gabarito": _r(2 * ys[0]),
         "passos": _passos([-z for z in zs[::-1]])}
    if len(ys) == 2:
        v["passo_colunas"] = _r(ys[1] - ys[0])
    return v


def _topo(r, obra, f: Feito) -> dict:
    e, eixos = _encontro(obra, f)
    c = _uma([c for c in f.chapas if eixos.normal(c) == 0], "não tem uma chapa de topo só")
    cantos = eixos.chapa(c)
    return {"espessura": c.espessura, "aco": c.aco, **_placa_de_topo(e.q, e.cos, cantos, c.espessura * e.tan, eixos.furos(f.parafusos)),
            **_dos_parafusos(f), **_da_solda(f, [obra.x.pecas[0]], [c.id], True), **_no_pilar(obra, f, [c]), **_recortes_medidos(r, e, eixos, obra.x.pecas[0])}


def _recortes_medidos(r, e, eixos, viga: str) -> dict:
    """O recorte das mesas da viga na viga de apoio, medido nos cortes que são chapas no plano da alma. O que não se mede fica com o automático."""
    if e.em_pe or abs(e.tan) > 1e-4:
        return {}
    meia, v, ate = pf.perfil(e.q.nome).h / 2, {}, []
    for d in (c for p in r.origem.get(viga, ()) for c in p.dados.get("cortes", ()) if c.get("classe") == "ContourPlate"):
        cantos = np.array([eixos.p(np.array(q["p"], float) / 1000.0) for q in d.get("contorno") or ()]).reshape(-1, 3)
        if len(cantos) < 4 or np.ptp(cantos[:, 1]) > 1.0 or cantos[:, 0].min() > 1000.0 * PERTO_DO_RECORTE:
            continue
        z0, z1 = cantos[:, 2].min(), cantos[:, 2].max()
        for chave, passa, tira in (("recorte_cima", z1 > meia - 0.5 and z0 > 0, meia - z0), ("recorte_baixo", z0 < 0.5 - meia and z1 < 0, z1 + meia)):
            if passa and tira > 0.5:
                v[chave] = _r(max(tira, v.get(chave, 0.0)))
                ate.append(cantos[:, 0].max())
    return {**v, "recorte_comprimento": _r(max(ate))} if v else {}


def _soldada(r, obra, f: Feito) -> dict:
    if f.parafusos:
        raise NaoReproduz("tem parafusos")
    todos = gl._encontros(obra, *obra.x.pecas[:2])  # noqa: SLF001
    raiz = _folga(r, todos[0], obra.x.pecas[0]) if len(todos) == 1 else None
    if raiz is not None and raiz > 0.5:                        # a abertura de raiz da solda de penetração
        f.notas.append(f"a viga começa a {_r(raiz, 1):g} mm da face do pilar no Tekla, e aqui encosta nela")
    s = next((s for s in f.soldas if set(s.ids) == set(obra.x.pecas)), None)
    return {**_da_solda(f, [obra.x.pecas[0]], [obra.x.pecas[1]], True), **({"onde": s.uniao} if s is not None and s.uniao in (ps.OBRA, ps.FABRICA) else {}), **_no_pilar(obra, f, [])}


def _simples(r, obra, f: Feito) -> dict:
    e, eixos = _encontro(obra, f)
    p = pf.perfil(e.q.nome)
    chapas = [c for c in f.chapas if eixos.normal(c) == 1]
    if len(chapas) not in (1, 2) or len(chapas) != len(f.chapas):
        raise NaoReproduz("não é só uma chapa de um lado ou dos dois lados da alma")
    c, cantos = chapas[0], eixos.chapa(chapas[0])
    furos = eixos.furos(f.parafusos)
    if not len(furos):
        raise NaoReproduz("não tem parafusos")
    inclinada = abs(e.tan) > 1e-4 and _acompanha(cantos, e.tan)
    cos = e.cos if inclinada else 1.0
    xs, zs = _niveis(furos[:, 0]), _niveis(furos[:, 2])
    if len(furos) != len(xs) * len(zs):
        raise NaoReproduz("os furos não formam linhas e colunas inteiras")
    if inclinada:                                              # medida como se a viga fosse reta: na vertical, a partir do eixo dela
        cantos, furos = (np.column_stack((q[:, 0], q[:, 1], q[:, 2] - e.tan * q[:, 0])) for q in (cantos, furos))
    mais_alto = furos[:, 2].max()                              # o furo mais perto da borda de cima
    a, b = gl._alma(e.q)  # noqa: SLF001
    lado = lm.DOIS_LADOS if len(chapas) == 2 else lm.UM_LADO if (cantos[0, 1] > (a + b) / 2) == (p.forma == "I") else lm.OUTRO_LADO
    desce = 0.0 if inclinada else e.tan * (xs[0] + xs[-1]) / 2
    topo = cantos[:, 2].max()
    x1 = max(0.0, gl._extensao(e.w, e, e.X)[1])  # noqa: SLF001
    fora = x1 if x1 > 1.0 and e.em_pe else 0.0
    folga = _folga(r, e, obra.x.pecas[0])
    if folga is not None and folga < 0.0 and abs(e.tan) > 1e-4:
        folga = None
    dentro = folga is not None and bool(folga < fora - 0.5)
    fora = 0.0 if dentro else fora
    if folga is None:
        f.notas.append("a folga da viga não se mediu e ficou 10 mm")
        if xs[0] < fora + 10.0:                                # o parafuso está entre as mesas do pilar, e a viga também
            dentro, fora = True, 0.0
    folga = _r(folga - fora) if folga is not None else 10.0
    v = {"espessura": c.espessura, "aco": c.aco, "largura": _r(cantos[:, 0].max()), "altura": _r(np.ptp(cantos[:, 2])), "lado": lado, "folga": folga, "dentro": dentro, "inclinada": inclinada,
         "chanfro": _chanfro(cantos, 0, 2), "do_topo": _r(p.h / 2 - (topo - desce) * cos), "linhas": len(zs), "colunas": len(xs), "passos": _passos([-z for z in zs[::-1]]),
         "borda": _r((topo - mais_alto) * cos), "borda_h": _r(xs[0] - fora - folga), **_dos_parafusos(f), **_da_solda(f, [obra.x.pecas[1]], [q.id for q in chapas])}
    if len(xs) > 1:
        if len({_r(q - p, 0) for p, q in zip(xs, xs[1:])}) > 1:
            raise NaoReproduz("as colunas de furos não têm o mesmo espaçamento")
        v["passo_colunas"] = _r((xs[-1] - xs[0]) / (len(xs) - 1))
    return v


def _acompanha(cantos, tan: float) -> bool:
    """As bordas de cima e de baixo da chapa seguem a viga, e não a horizontal."""
    lados = [q - p for p, q in zip(cantos, (*cantos[1:], cantos[0]))]
    seguem, retas = (sum(abs(d[0]) for d in lados if abs(d[2] - t * d[0]) < 0.5) for t in (tan, 0.0))
    return bool(seguem > retas)


def _folga(r, e, viga: str) -> float | None:
    """mm, da face do apoio à ponta da viga como ela está no Tekla. None quando não se mede."""
    pontas = [_comeco_inclinada(p.dados, e) if abs(e.tan) > 1e-4 else _comeco(p.dados, e.q, e.o, e.X, e.Y, e.Z) for p in r.origem.get(viga, ())]
    return min(pontas) if pontas and None not in pontas else None


def _comeco(d: dict, q, o, X, Y, Z) -> float | None:
    """mm, na direção X a partir de `o`: onde começa a peça horizontal, pela caixa do sólido. Fora dos eixos do modelo, o canto da caixa é o da mesa, e
    as duas direções em planta têm de dar o mesmo."""
    if not d.get("minimo") or not d.get("maximo"):
        return None
    p = pf.perfil(q.nome)
    saida = []
    for k in (0, 1, 2):
        if abs(X[k]) > 0.05:
            canto = (d["minimo"] if X[k] > 0 else d["maximo"])[k]
            meia = (p.b * abs(Y[k]) + p.h * abs(Z[k])) / 2
            saida.append((canto - 1000.0 * o[k] + float(np.sign(X[k])) * meia) / X[k])
    if len(saida) > 1 and sum(math.dist(c, o) < PERTO_DO_RECORTE for c in _recortes_de(d)) > 1:                     # com as duas mesas recortadas, o canto é o da alma
        return None
    return float(np.mean(saida)) if np.ptp(saida) < JUNTO + 0.5 else None


def _comeco_inclinada(d: dict, e) -> float | None:
    """mm: onde começa a viga inclinada cortada a prumo. O canto da caixa que fica na ponta tem de estar na altura que esse corte dá; se não estiver, a
    ponta foi cortada de outro jeito, ou tem recorte, e não se mede. Na viga quase horizontal o canto do corte em esquadro fica quase no mesmo lugar, e
    também não se mede."""
    if not d.get("minimo") or not d.get("maximo") or abs(e.X[2]) > 1e-4 or abs(e.Y[2]) > 1e-4:
        return None
    p = pf.perfil(e.q.nome)
    if p.h * (1 / e.cos - e.cos) < 4 * EXATO:                   # a diferença entre os dois cortes, no canto
        return None
    xs = [((d["minimo"] if e.X[k] > 0 else d["maximo"])[k] - 1000.0 * e.o[k] + float(np.sign(e.X[k])) * p.b / 2 * abs(e.Y[k])) / e.X[k] for k in (0, 1) if abs(e.X[k]) > 0.05]
    x, sobe = float(np.mean(xs)), e.tan > 0
    canto = 1000.0 * e.o[2] + x * e.tan + (-p.h if sobe else p.h) / 2 / e.cos
    ok = np.ptp(xs) < JUNTO + 0.5 and abs((d["minimo"] if sobe else d["maximo"])[2] - canto) < EXATO
    return x if ok else None


def _emenda(obra, f: Feito):
    """(emenda, referencial, posição na peça única)."""
    posicao = {}
    if len(obra.x.pecas) == 1:
        linhas = gl._linhas(obra, obra.x.pecas[0])  # noqa: SLF001
        if len(linhas) != 1 or not f.chapas:
            raise NaoReproduz("a peça se repete em mais de um pavimento")
        [(_trechos, inicio, eixo)] = linhas
        meio = np.mean([c.ponto(*q, sum(c.faixa) / 2) for c in f.chapas for q in c.contorno], axis=0)
        posicao = {"posicao": _r(1000.0 * float((meio - inicio) @ eixo))}
    m = gl._emendas(obra, {"posicao": None, **posicao}, gl.Feito())  # noqa: SLF001
    if len(m) != 1:
        raise NaoReproduz("as peças se encontram em mais de um lugar")
    return m[0], _Eixos(m[0].o, m[0].X, m[0].Y, m[0].Z), posicao


def _talas(r, obra, f: Feito) -> dict:
    m, eixos, posicao = _emenda(obra, f)
    if f.chapas and all(eixos.normal(c) == 0 for c in f.chapas):
        raise _OutroTipo(lm.EMENDA_TOPO)
    p = pf.perfil(m.a.nome)
    mesas = [c for c in f.chapas if eixos.normal(c) == 2]
    almas = [c for c in f.chapas if eixos.normal(c) == 1]
    if len(mesas) + len(almas) != len(f.chapas) or not f.chapas:
        raise NaoReproduz("tem chapas que não são talas")
    fora = [c for c in mesas if abs(eixos.chapa(c)[0, 2]) > p.h / 2]
    furos = {k: [g for g in f.parafusos if abs(float(np.array(g.direcao) @ eixos.R[k])) > PARALELA] for k in (1, 2)}
    v = {"talas": lm.MESAS_E_ALMA if mesas and almas else lm.SO_MESAS if mesas else lm.SO_ALMA, "internas": len(fora) < len(mesas), **_dos_parafusos(f),
         "aco": f.chapas[0].aco, **posicao}
    primeiros, bordas, passos = [], [], []
    for lista, k in ((fora, 2), (almas, 1)):
        if not lista:
            continue
        cantos, fs = eixos.chapa(lista[0]), eixos.furos(furos[k])
        if not len(fs):
            raise NaoReproduz("há tala sem parafusos")
        xs = _niveis(np.abs(fs[:, 0]))
        primeiros.append(xs[0])
        bordas.append(cantos[:, 0].max() - xs[-1])
        passos += [q - p for p, q in zip(xs, xs[1:])]
        if k == 2:
            v.update(t_mesa=lista[0].espessura, largura=_r(np.ptp(cantos[:, 1])), na_mesa=len(xs), gabarito=_r(2 * _niveis(np.abs(fs[:, 1]))[0]))
        else:
            zs = _niveis(fs[:, 2])
            passos += [q - p for p, q in zip(zs, zs[1:])]
            v.update(t_alma=lista[0].espessura, altura=_r(np.ptp(cantos[:, 2])), linhas=len(zs), colunas=len(xs))
    if any(np.ptp(q) > JUNTO for q in (primeiros, bordas, passos) if len(q) > 1):
        raise NaoReproduz("as talas das mesas e da alma têm furações diferentes")
    vao = _vao(r, m, obra.x.pecas)
    if vao is None:
        f.notas.append("a folga entre as vigas não se mediu e saiu dos furos")
    elif abs(vao - 2 * (primeiros[0] - bordas[0])) > 2 * JUNTO:
        raise NaoReproduz(f"as vigas estão a {vao:.0f} mm uma da outra, e os furos pedem {2 * (primeiros[0] - bordas[0]):.0f} mm")
    v.update(borda=_r(bordas[0]), folga=_r(2 * (primeiros[0] - bordas[0])), **({"passo": _r(passos[0])} if passos else {}))
    return v


def _vao(r, m, pecas) -> float | None:
    """mm entre as pontas das duas vigas no Tekla."""
    if abs(m.X[2]) > 1e-4:
        return None
    lados: dict[bool, list] = {False: [], True: []}
    for d in (p.dados for i in dict.fromkeys(pecas) for p in r.origem.get(i, ())):
        if not d.get("minimo") or not d.get("maximo"):
            return None
        meio = (np.array(d["minimo"], float) + np.array(d["maximo"], float)) / 2000.0
        depois = bool((meio - m.o) @ m.X > 0)
        s = 1.0 if depois else -1.0
        lados[depois].append(_comeco(d, m.b if depois else m.a, m.o, s * m.X, m.Y, m.Z))
    if not all(lados.values()) or None in (*lados[False], *lados[True]):
        return None
    return min(lados[False]) + min(lados[True])


def _emenda_de_topo(r, obra, f: Feito) -> dict:
    m, eixos, posicao = _emenda(obra, f)
    chapas = [c for c in f.chapas if eixos.normal(c) == 0]
    if len(chapas) != 2 or len(f.chapas) != 2:
        raise NaoReproduz("não são duas chapas de topo")
    maior = max((m.a, m.b), key=lambda q: pf.perfil(q.nome).h)
    return {**posicao, "espessura": chapas[0].espessura, "aco": chapas[0].aco, **_placa_de_topo(maior, 1.0, eixos.chapa(chapas[0]), 0.0, eixos.furos(f.parafusos)),
            **_dos_parafusos(f), **_da_solda(f, obra.x.pecas, [c.id for c in chapas], True)}


def _base(r, obra, f: Feito) -> dict:
    q, pe = min(((q, p) for q in obra.de[obra.x.pecas[0]] for p, _n in gl._pontas(q)), key=lambda t: t[1][2])  # noqa: SLF001
    eixos = _Eixos(pe, q.R[:, 1], q.R[:, 2], (0.0, 0.0, 1.0))
    c = _uma([c for c in f.chapas if eixos.normal(c) == 2], "não tem uma placa de base só")
    cantos, furos = eixos.chapa(c), eixos.furos(f.parafusos)
    if not len(furos):
        raise NaoReproduz("não tem chumbadores")
    cx, cy = ((cantos[:, k].max() + cantos[:, k].min()) / 2 for k in (0, 1))
    xs, ys = _niveis(furos[:, 0]), _niveis(furos[:, 1])
    graute = _r(cantos[0, 2] - c.espessura / 2)
    if graute < 0:
        raise NaoReproduz("a placa está abaixo do pé do pilar")
    v = {"espessura": c.espessura, "aco": c.aco, "largura": _r(np.ptp(cantos[:, 0])), "comprimento": _r(np.ptp(cantos[:, 1])), "chanfro": _chanfro(cantos, 0, 1),
         "desvio_x": _r(cx), "desvio_y": _r(cy), "graute": graute, "na_largura": len(xs), "no_comprimento": len(ys), "borda": _r(cantos[:, 0].max() - xs[-1]),
         **_da_solda(f, [obra.x.pecas[0]], [c.id], True), "diametro": _dos_parafusos(f)["diametro"], "chumbador": f.parafusos[0].tipo if f.parafusos[0].chumbador else ps.QUIMICO}
    for chave, niveis in (("passo_x", xs), ("passo_y", ys)):
        if len(niveis) > 1:
            if len({_r(b - a, 0) for a, b in zip(niveis, niveis[1:])}) > 1:
                raise NaoReproduz("os chumbadores não têm o mesmo espaçamento")
            v[chave] = _r((niveis[-1] - niveis[0]) / (len(niveis) - 1))
    lidos = f.furos or r.grupos.get(f.parafusos[0].id) or ()
    if lidos and lidos[0].get("folga"):
        v["furo"] = _r(float(lidos[0]["diametro"]) + float(lidos[0]["folga"]))
    if f.parafusos[0].chumbador and f.parafusos[0].embutimento:
        v["embutimento"] = f.parafusos[0].embutimento
    return v


def _enrijecedores(r, obra, f: Feito) -> dict:
    linhas = gl._linhas(obra, obra.x.pecas[0])  # noqa: SLF001
    if len(linhas) != 1:
        raise NaoReproduz("a peça se repete em mais de um pavimento")
    [(trechos, inicio, eixo)] = linhas
    eixos = _Eixos(inicio, eixo, trechos[0].R[:, 1], trechos[0].R[:, 2])
    if not f.chapas or f.parafusos or any(eixos.normal(c) != 0 for c in f.chapas):
        raise NaoReproduz("as chapas não são perpendiculares à peça")
    p, cantos = pf.perfil(trechos[0].nome), [eixos.chapa(c) for c in f.chapas]
    xs = _niveis(q[0, 0] for q in cantos)
    ys = {bool(q[:, 1].mean() > 0) for q in cantos}
    altura, cabe = _r(np.ptp(cantos[0][:, 2])), p.h - 2 * p.tf
    v = {"espessura": f.chapas[0].espessura, "aco": f.chapas[0].aco, "lado": lm.DOIS_LADOS if len(ys) == 2 else lm.UM_LADO if ys == {True} else lm.OUTRO_LADO,
         "posicao": _r(xs[0]), "largura": _r(np.ptp(cantos[0][:, 1])), "chanfro": _chanfro(cantos[0], 1, 2), "quantidade": len(xs),
         **({} if abs(altura - math.floor(cabe)) < 0.6 else {"altura": min(altura, _r(cabe))}), **_da_solda(f, obra.x.pecas, [c.id for c in f.chapas], True)}
    if len(xs) > 1:
        v["passo"] = _r((xs[-1] - xs[0]) / (len(xs) - 1))
    return v


_MEDIR = {lm.TOPO: _topo, lm.VIGA_SOLDADA: _soldada, lm.SIMPLES: _simples, lm.TALAS: _talas, lm.EMENDA_TOPO: _emenda_de_topo, lm.BASE: _base,
          lm.ENRIJECEDORES: _enrijecedores}
