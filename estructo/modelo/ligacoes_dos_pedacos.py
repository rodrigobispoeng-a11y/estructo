"""As ligações e as soldas de uma viga ou barra metálica que se divide, se corta ou se une (MET.42c, D-4402). Sem Qt.

A ligação fica no pedaço em que as chapas e os parafusos dela estão, e se refaz ali; a que ficou no trecho que o corte tirou sai com ele. O corte que
passa por dentro de uma ligação é recusado, menos na emenda, que passa a prender os dois pedaços, e no suporte de terça, que recebe os dois. Na união, a
emenda entre as duas peças sai; a ligação que prende as duas de outro modo impede. Tudo sai numa `Diferenca` só.
"""
from __future__ import annotations

import copy
import math
from dataclasses import replace

import numpy as np

from estructo.modelo import barras_metalicas as bm
from estructo.modelo import comandos as cm
from estructo.modelo import ligacoes_modelo as lm
from estructo.modelo import pecas_soldadas as ps
from estructo.modelo.elementos import _novo_id

TOL = 0.001                      # m
NA_EMENDA = 0.02                 # m: o corte a até isto do meio da emenda é o dela
FORA_DO_LUGAR = 0.002            # m que uma chapa pode andar quando a ligação se refaz no pedaço
COM_POSICAO = (lm.ENRIJECEDORES, *lm.DE_EMENDA, lm.MONTADA)          # as que se medem do começo da peça


# --- a peça e os pedaços ------------------------------------------------------------------------------------------------
def _linha(objeto) -> list[np.ndarray]:
    """O eixo lançado; o da viga, em planta: a mesma viga pode estar em vários pisos."""
    pontos = (objeto.inicio, objeto.fim) if isinstance(objeto, bm.BarraMetalica) else [p[:2] for p in objeto.pontos]
    return [np.array(p, float) for p in pontos]


def _abscissa(linha, ponto) -> float:
    """m ao longo do eixo até o pé do ponto; antes do começo é zero, e depois do fim, o comprimento."""
    p, melhor, andado = np.asarray(ponto, float)[:len(linha[0])], None, 0.0
    for a, b in zip(linha, linha[1:]):
        c = float(np.linalg.norm(b - a))
        if c < 1e-9:
            continue
        s = min(max(float((p - a) @ (b - a)) / c, 0.0), c)
        longe = float(np.linalg.norm(a + s * (b - a) / c - p))
        if melhor is None or longe < melhor[0] - 1e-9:
            melhor = (longe, andado + s)
        andado += c
    return melhor[1] if melhor else 0.0


class _Peca:
    """Uma peça que se partiu: `pedacos`, [(id, de, até)] nas abscissas do eixo de antes, em ordem."""

    def __init__(self, objeto, pedacos: list) -> None:
        self.id, self.nome, self.linha = objeto.id, objeto.nome, _linha(objeto)
        meios = []
        for q in pedacos:
            de, ate = sorted(_abscissa(self.linha, p) for p in (_linha(q)[0], _linha(q)[-1]))
            meios.append((q.id, de, ate))
        self.pedacos = sorted(meios, key=lambda t: t[1])

    def cortes(self) -> list[tuple[float, str, str]]:
        """[(abscissa, id de antes, id de depois)] dos cortes em que os dois lados ficaram."""
        return [(a[2], a[0], b[0]) for a, b in zip(self.pedacos, self.pedacos[1:]) if b[1] - a[2] < TOL]

    def onde(self, pontos, nome: str) -> str | None:
        """O pedaço em que está tudo isto; None quando está no trecho que saiu."""
        s = [_abscissa(self.linha, p) for p in pontos]
        de, ate = min(s), max(s)
        meio = (de + ate) / 2
        dentro = [(abs(meio - (a + b) / 2), i) for i, a, b in self.pedacos if a - TOL <= de and ate <= b + TOL]
        if dentro:
            return min(dentro)[1]
        if all(ate <= a + TOL or de >= b - TOL for _i, a, b in self.pedacos):
            return None
        raise cm.ComandoRecusado(f"o corte passa por {nome}, que está em {self.nome}: corte noutro lugar ou apague-a antes")


# --- onde a ligação está ------------------------------------------------------------------------------------------------
def _pontos_de(objeto) -> list:
    """Os da chapa e os do grupo de parafusos, no espaço; os da barra ou da viga, as pontas."""
    if isinstance(objeto, ps.ChapaMetalica):
        return [objeto.ponto(*p, z) for p in objeto.contorno for z in objeto.faixa]
    if isinstance(objeto, ps.ParafusosMetalicos):
        return list(objeto.lugares)
    return _linha(objeto)


def _da_ligacao(x, ident: str, todos: dict) -> list:
    pontos = [p for i in x.criadas.values() if i in todos and not isinstance(todos[i], ps.SoldaMetalica) for p in _pontos_de(todos[i])]
    pontos += [a for i, a, *_resto in (*x.cortes, *x.recortes, *x.rasgos, *x.bocas) if i == ident]
    if not pontos:
        # a viga soldada no apoio não tem chapa: vale a ponta da outra peça que chega nesta
        outras = [todos[i] for i in x.pecas if i != ident and i in todos and hasattr(todos[i], "perfil") and not isinstance(todos[i], ps.ChapaMetalica)]
        pontos = [_mais_perto(todos[ident], q) for q in outras if hasattr(q, "inicio") or hasattr(q, "pontos")]
    if not pontos:
        raise cm.ComandoRecusado(f"{x.nome} está sem peças: refaça-a ou apague-a antes")
    return pontos


def _mais_perto(objeto, outro) -> np.ndarray:
    """A ponta de `outro` mais perto do eixo de `objeto`, ou a de `objeto`, quando é ela que chega no outro."""
    linha, da_outra = _linha(objeto), _linha(outro)
    n = min(len(linha[0]), len(da_outra[0]))
    linha, da_outra = [p[:n] for p in linha], [p[:n] for p in da_outra]

    def longe(eixo, p) -> float:
        s, andado = _abscissa(eixo, p), 0.0
        for a, b in zip(eixo, eixo[1:]):
            c = float(np.linalg.norm(b - a))
            if s <= andado + c + 1e-9 and c > 1e-9:
                return float(np.linalg.norm(a + (b - a) * (s - andado) / c - p))
            andado += c
        return math.inf
    casos = [(longe(linha, p), k, p) for k, p in enumerate((da_outra[0], da_outra[-1]))]
    casos += [(longe(da_outra, p), k + 2, p) for k, p in enumerate((linha[0], linha[-1]))]
    return min(casos, key=lambda t: t[:2])[2]


def _comeco(edificio, x, ident: str):
    """(começo do perfil, direção dele): de onde se mede a posição da ligação."""
    from estructo.geometria import ligacoes_metalicas as gl
    _trechos, inicio, eixo = gl._linhas(gl._Obra(edificio, replace(x, pecas=[ident]), so_ler=True), ident)[0]  # noqa: SLF001
    return inicio, eixo


def _posicoes(edificio, x) -> list[np.ndarray]:
    """Os pontos do eixo em que estão os enrijecedores, a emenda ou o conjunto montado à mão; vazio quando a ligação não se mede assim."""
    if x.tipo not in COM_POSICAO or len(x.pecas) > 1:
        return []
    from estructo.geometria import ligacoes_metalicas as gl
    v = lm.completos(x)
    if x.tipo == lm.MONTADA and v["ponta"] != lm.AUTOMATICO:
        return []
    inicio, eixo = _comeco(edificio, x, x.pecas[0])
    try:
        meio = gl.gerar(edificio, copy.deepcopy(x)).auto.get("posicao")
    except lm.LigacaoInvalida as erro:
        raise cm.ComandoRecusado(f"{x.nome}: {erro}") from None
    s = v["posicao"] if v["posicao"] is not None else meio
    if s is None:
        return []
    n, passo = (v["quantidade"], v["passo"]) if x.tipo == lm.ENRIJECEDORES else (1, 0.0)
    if v["posicao"] is None:
        s -= (n - 1) / 2 * passo
    return [inicio + (s + k * passo) / 1000 * eixo for k in range(n)]


# --- a conta ------------------------------------------------------------------------------------------------------------
class _Conta:
    """As ligações, as soldas e os parafusos que mudam; no fim, a diferença com tudo refeito."""

    def __init__(self, edificio, dif) -> None:
        self.antes, self.dif = edificio, dif
        self.depois = lm._depois(edificio, dif)  # noqa: SLF001
        self.todos = {o.id: o for c in ps.CAMPOS for o in getattr(edificio, c)}
        self.todos |= {i: o for i, (_t, o) in ps.pecas(edificio).items()}
        self.ligacoes = {x.id: copy.deepcopy(x) for x in edificio.ligacoes_metalicas}
        self.soldas = {s.id: copy.deepcopy(s) for s in edificio.soldas_metalicas}
        self.parafusos = {p.id: copy.deepcopy(p) for p in edificio.parafusos_metalicos if p.oblongos}
        self.das_macros = {i for x in edificio.ligacoes_metalicas for i in x.criadas.values()}
        self.saem: list[str] = []                    # ids das ligações
        self.sem_solda: set[str] = set()
        self.a_refazer: set[str] = set()
        self.lugares: dict[str, tuple[str, list]] = {}         # ligação → (a peça de que se mede, os pontos dela no eixo)

    def nome_novo(self, tipo: str) -> str:
        return lm.proximo_nome(self.antes, tipo, [x.nome for x in self.ligacoes.values()])

    def trocar(self, x, de: str, para: str | None) -> None:
        x.pecas = list(dict.fromkeys(para if i == de else i for i in x.pecas))
        for campo in ("cortes", "recortes", "desvios", "rasgos", "bocas"):
            setattr(x, campo, [(para if i == de else i, *resto) for i, *resto in getattr(x, campo)])
        self.a_refazer.add(x.id)

    def outra(self, x):
        """Mais uma ligação igual, sem peças ainda."""
        nova = copy.deepcopy(x)
        nova.id, nova.nome, nova.revisao, nova.criadas, nova.comuns, nova.mestre = _novo_id(), self.nome_novo(x.tipo), 0, {}, [], ""
        self.ligacoes[nova.id] = nova
        self.a_refazer.add(nova.id)
        return nova

    def fechar(self):
        from estructo.geometria.ligacoes_metalicas import muitas
        edificio, saem = self.antes, set(self.saem)
        velhas = {x.id: x for x in edificio.ligacoes_metalicas}
        for i, (peca, pontos) in self.lugares.items():
            x = self.ligacoes[i]
            inicio, eixo = _comeco(self.depois, x, peca)
            s = sorted(1000 * float((p - inicio) @ eixo) for p in pontos)
            x.parametros = {**x.parametros, "posicao": round(s[0], 3), **({"quantidade": len(s)} if x.tipo == lm.ENRIJECEDORES else {})}
        criados, alterados = [], []

        def entradas(tipo: str, campo: str, novos: dict) -> None:
            lista = getattr(edificio, campo)
            havia = {o.id: o for o in lista}
            n = len(lista)
            for i, o in novos.items():
                if i not in havia:
                    criados.append(cm.Entrada(i, tipo, "", n, o))
                    n += 1
                elif o != havia[i]:
                    alterados.append(cm.Entrada(i, tipo, "", antes=copy.deepcopy(havia[i]), depois=o))
        entradas("LigacaoMetalica", "ligacoes_metalicas", {i: x for i, x in self.ligacoes.items() if i not in saem})
        entradas("SoldaMetalica", "soldas_metalicas", {i: s for i, s in self.soldas.items() if i not in self.sem_solda})
        entradas("ParafusosMetalicos", "parafusos_metalicos", self.parafusos)
        dif = self._mais(self.dif, criados, alterados, [])
        fora = [*saem, *(i for x in saem for i in velhas[x].criadas.values() if i in self.todos), *self.sem_solda]
        if fora:
            sai = cm.apagar(lm._depois(edificio, dif), fora)  # noqa: SLF001
            dif = self._mais(dif, sai.criados, sai.alterados, sai.apagados)
        refazer = self.a_refazer - saem
        if refazer:
            aqui = lm._depois(edificio, dif)  # noqa: SLF001
            with muitas(aqui, len(refazer)):
                feitas = lm._refeitas(aqui, [x for x in aqui.ligacoes_metalicas if x.id in refazer])  # noqa: SLF001
            self._conferir(feitas, velhas)
            dif = self._mais(dif, *feitas)
        return replace(dif, descricao=dif.descricao + self._o_que_saiu(velhas))

    def _mais(self, dif, criados, alterados, apagados):
        return cm.Diferenca(dif.descricao, dif.edificio_id, *lm._somar(self.antes, dif, criados, alterados, apagados))  # noqa: SLF001

    def _conferir(self, feitas, velhas: dict) -> None:
        """A ligação que não cabe no pedaço, ou que sairia do lugar, recusa o comando: o que estava bom não se perde calado."""
        for e in feitas[1]:
            x = e.depois
            if e.tipo == "LigacaoMetalica" and x.problema and not (x.id in velhas and velhas[x.id].problema):
                raise cm.ComandoRecusado(f"{x.nome} não se refaz: {x.problema}")
        donas = {i: x for x in velhas.values() if x.tipo not in lm.SUPORTES for i in x.criadas.values()}
        for e in feitas[1]:
            if e.tipo == "ChapaMetalica" and e.id in donas and e.id in self.todos:
                a, b = (np.mean(_pontos_de(o), axis=0) for o in (self.todos[e.id], e.depois))
                if float(np.linalg.norm(a - b)) > FORA_DO_LUGAR:
                    raise cm.ComandoRecusado(f"{donas[e.id].nome} mudaria de lugar: apague-a antes e lance de novo depois")

    def _o_que_saiu(self, velhas: dict) -> str:
        nomes = [velhas[i].nome for i in self.saem]
        if not nomes:
            return ""
        return f"; {'saiu a ligação' if len(nomes) == 1 else 'saíram as ligações'} {lm._nomes(nomes)}"  # noqa: SLF001


# --- dividir e cortar ---------------------------------------------------------------------------------------------------
def ao_partir(edificio, dif, filhos: dict[str, list[str]]):
    """`dif` com as ligações e as soldas das peças partidas nos pedaços certos. `filhos`: id da peça → os ids dos pedaços novos."""
    if not _presas(edificio, filhos):
        return dif
    conta = _Conta(edificio, dif)
    novos = {o.id: o for o in (*conta.depois.barras_metalicas, *(v for p in conta.depois.pavimentos for v in p.vigas))}
    for ident, ids in filhos.items():
        peca = _Peca(conta.todos[ident], [novos[i] for i in (ident, *ids)])
        for x in [x for x in conta.ligacoes.values() if ident in x.pecas and x.id not in conta.saem]:
            _partir_ligacao(conta, x, peca)
        for s in [s for s in conta.soldas.values() if ident in s.ids and s.id not in conta.das_macros and s.id not in conta.sem_solda]:
            _partir_solda(conta, s, peca)
        for p in conta.parafusos.values():
            _partir_oblongos(p, peca)
        conta.todos |= {i: novos[i] for i in (ident, *ids)}
    return conta.fechar()


def _presas(edificio, ids) -> bool:
    ids = set(ids)
    return any(ids.intersection(x.pecas) for x in edificio.ligacoes_metalicas) or any(ids.intersection(s.ids) for s in edificio.soldas_metalicas) \
        or any(ids.intersection(o[0] for o in p.oblongos) for p in edificio.parafusos_metalicos)


def _partir_ligacao(conta: _Conta, x, peca: _Peca) -> None:
    if x.tipo == lm.NA_PONTA:
        return _partir_na_ponta(conta, x, peca)
    lugares = _posicoes(conta.antes, x) if x.pecas == [peca.id] and x.id in {y.id for y in conta.antes.ligacoes_metalicas} else []
    if x.tipo in lm.DE_EMENDA and lugares:
        s = _abscissa(peca.linha, lugares[0])
        if corte := next((c for c in peca.cortes() if abs(c[0] - s) < NA_EMENDA), None):
            x.pecas, x.parametros = [corte[1], corte[2]], {**x.parametros, "posicao": None}
            conta.a_refazer.add(x.id)
            return None
    if x.tipo == lm.ENRIJECEDORES:
        return _partir_enrijecedores(conta, x, peca, lugares)
    pontos = _da_ligacao(x, peca.id, conta.todos)
    if x.tipo in lm.SUPORTES and x.pecas.index(peca.id) > 0 and len(x.pecas) == 2:
        s = [_abscissa(peca.linha, p) for p in pontos]
        if corte := next((c for c in peca.cortes() if min(s) - TOL < c[0] < max(s) + TOL), None):
            x.pecas = [x.pecas[0], corte[1], corte[2]]
            conta.a_refazer.add(x.id)
            return None
    onde = peca.onde(pontos, x.nome)
    if onde is None:
        conta.saem.append(x.id)
        return None
    if lugares:
        conta.lugares[x.id] = (onde, lugares)
    conta.trocar(x, peca.id, onde)
    return None


def _partir_enrijecedores(conta: _Conta, x, peca: _Peca, lugares) -> None:
    """Cada pedaço fica com os dele; o primeiro que tem algum fica com a ligação."""
    chapas = [_pontos_de(conta.todos[i]) for i in x.criadas.values() if isinstance(conta.todos.get(i), ps.ChapaMetalica)]
    por_pedaco: dict[str, list] = {}
    for p in lugares:
        s = _abscissa(peca.linha, p)
        for pontos in chapas:                                # a chapa em que o corte passa
            andam = [_abscissa(peca.linha, q) for q in pontos]
            if min(andam) - TOL <= s <= max(andam) + TOL:
                peca.onde(pontos, x.nome)
        if (onde := peca.onde([p], x.nome)) is not None:
            por_pedaco.setdefault(onde, []).append(p)
    if not por_pedaco:
        conta.saem.append(x.id)
        return
    dona, de_onde = x, copy.deepcopy(x)
    for onde, pontos in por_pedaco.items():
        if dona is None:
            dona = conta.outra(de_onde)
        conta.lugares[dona.id] = (onde, pontos)
        conta.trocar(dona, peca.id, onde)
        dona = None


def _partir_na_ponta(conta: _Conta, x, peca: _Peca) -> None:
    total = _abscissa(peca.linha, peca.linha[-1])
    v = lm.completos(x)
    pontas = {lm.NO_INICIO: next((i for i, a, _b in peca.pedacos if a < TOL), None), lm.NO_FIM: next((i for i, _a, b in peca.pedacos if b > total - TOL), None)}
    ficam = [(p, i) for p, i in pontas.items() if v["ponta"] in (p, lm.NAS_DUAS) and i is not None]
    if not ficam:
        conta.saem.append(x.id)
        return
    de_onde = copy.deepcopy(x)
    for k, (ponta, ident) in enumerate(ficam):
        dona = x if k == 0 else conta.outra(de_onde)
        if ponta != v["ponta"]:
            dona.parametros = {**dona.parametros, "ponta": ponta}
        conta.trocar(dona, peca.id, ident)


def _partir_solda(conta: _Conta, s, peca: _Peca) -> None:
    def onde(outra: str) -> str | None:
        o = conta.todos[outra]
        return peca.onde(_pontos_de(o) if isinstance(o, ps.ChapaMetalica) else [_mais_perto(conta.todos[peca.id], o)], s.nome)
    if s.principal != peca.id:
        novo = onde(s.principal)
        s.secundarias = [novo if i == peca.id else i for i in s.secundarias if i != peca.id or novo is not None]
        s.manda = novo or "" if s.manda == peca.id else s.manda
        if not s.secundarias:
            conta.sem_solda.add(s.id)
        return
    grupos: dict[str, list[str]] = {}
    for i in s.secundarias:
        if (novo := onde(i)) is not None:
            grupos.setdefault(novo, []).append(i)
    if not grupos:
        conta.sem_solda.add(s.id)
        return
    manda, nomes = s.manda, {q.nome for q in conta.soldas.values()}
    for k, (novo, ids) in enumerate(grupos.items()):
        q = s
        if k:
            q = copy.deepcopy(s)
            q.id, q.revisao, q.nome = _novo_id(), 0, next(f"S{n}" for n in range(1, len(nomes) + 2) if f"S{n}" not in nomes)
            nomes.add(q.nome)
            conta.soldas[q.id] = q
        q.principal, q.secundarias, q.manda = novo, ids, novo if manda == peca.id else manda if manda in ids else ""


def _partir_oblongos(p, peca: _Peca) -> None:
    novos = []
    for i, comprimento, atravessado in p.oblongos:
        if i != peca.id:
            novos.append((i, comprimento, atravessado))
            continue
        s = [_abscissa(peca.linha, q) for q in p.lugares]
        novos += [(k, comprimento, atravessado) for k, a, b in peca.pedacos if any(a - TOL <= x <= b + TOL for x in s)]
    if novos != p.oblongos:
        p.oblongos = novos


# --- unir ---------------------------------------------------------------------------------------------------------------
def ao_unir(edificio, dif, ids, fica_id: str):
    """`dif` com as ligações e as soldas das peças unidas na que ficou, `fica_id`."""
    ids = list(ids)
    if not _presas(edificio, ids):
        return dif
    conta = _Conta(edificio, dif)
    fica = next(o for o in (*conta.depois.barras_metalicas, *(v for p in conta.depois.pavimentos for v in p.vigas)) if o.id == fica_id)
    linha = _linha(fica)
    for x in list(conta.ligacoes.values()):
        dentro = [i for i in x.pecas if i in ids]
        if not dentro:
            continue
        if len(dentro) > 1 and x.tipo in lm.DE_EMENDA:
            conta.saem.append(x.id)
            continue
        if len(dentro) > 1 and x.tipo not in lm.SUPORTES:
            nomes = [conta.todos[i].nome for i in dentro]
            raise cm.ComandoRecusado(f"{x.nome} prende {lm._nomes(nomes)}: apague-a antes de unir")  # noqa: SLF001
        if x.tipo == lm.NA_PONTA:
            _unir_na_ponta(conta, x, linha, fica)
            continue
        if lugares := _posicoes(edificio, x):
            conta.lugares[x.id] = (fica_id, lugares)
        for i in dentro:
            conta.trocar(x, i, fica_id)
    for s in conta.soldas.values():
        if s.id in conta.das_macros or not set(ids).intersection(s.ids):
            continue
        s.principal = fica_id if s.principal in ids else s.principal
        s.secundarias = list(dict.fromkeys(q for i in s.secundarias if (q := fica_id if i in ids else i) != s.principal))
        s.manda = fica_id if s.manda in ids else s.manda
        if not s.secundarias:
            conta.sem_solda.add(s.id)
    for p in conta.parafusos.values():
        p.oblongos = list(dict.fromkeys((fica_id if i in ids else i, *resto) for i, *resto in p.oblongos))
    return conta.fechar()


def _unir_na_ponta(conta: _Conta, x, linha, fica) -> None:
    """O recorte da ponta livre continua nela; o da ponta que entrou no encontro sai."""
    velha, v = _linha(conta.todos[x.pecas[0]]), lm.completos(x)
    pontas = []
    for nome, p in ((lm.NO_INICIO, velha[0]), (lm.NO_FIM, velha[-1])):
        for nova, q in ((lm.NO_INICIO, linha[0]), (lm.NO_FIM, linha[-1])):
            if v["ponta"] in (nome, lm.NAS_DUAS) and float(np.linalg.norm(p - q)) < TOL:
                pontas.append((nome, nova))
    if not pontas:
        conta.saem.append(x.id)
        return
    if any(a != b for a, b in pontas) and v["inclina_largura"]:
        raise cm.ComandoRecusado(f"{x.nome} inclina a ponta de uma peça lançada no sentido contrário: apague-a antes e lance de novo depois")
    nova = lm.NAS_DUAS if len(pontas) > 1 else pontas[0][1]
    if nova != v["ponta"]:
        x.parametros = {**x.parametros, "ponta": nova}
    conta.trocar(x, x.pecas[0], fica.id)
