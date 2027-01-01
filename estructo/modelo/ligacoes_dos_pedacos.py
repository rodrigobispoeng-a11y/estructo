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
from estructo.modelo import ligacoes_projeto as lgp
from estructo.modelo import pecas_soldadas as ps
from estructo.modelo.elementos import _novo_id

TOL = 0.001                      # m
NA_EMENDA = 0.02                 # m: o corte a até isto do meio da emenda é o dela
RASANTE = 0.01                    # seno ao quadrado: abaixo disto, e com menos de LADO_A_LADO de desvio no trecho comum, os dois eixos são paralelos
LADO_A_LADO = 0.02               # m
FORA_DO_LUGAR = 0.002            # m que uma chapa pode andar quando a ligação se refaz no pedaço
REPETEM = (lm.ENRIJECEDORES, lm.ABERTURA)                 # as que têm vários iguais num espaçamento
NAS_PONTAS = (lm.NA_PONTA, lm.TAMPA)                       # as que dizem em que ponta da peça estão
COM_POSICAO = (*REPETEM, *lm.DE_EMENDA, lm.MONTADA)          # as que se medem do começo da peça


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

    def no_contato(self, de: float, ate: float) -> list[str]:
        """Os pedaços que ficam com o trecho de contato; no ponto do corte, os dois."""
        if ate - de > TOL:
            return [i for i, a, b in self.pedacos if min(ate, b) - max(de, a) > TOL]
        return [i for i, a, b in self.pedacos if a - TOL <= de <= b + TOL]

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


def _da_ligacao(conta, x, ident: str) -> list:
    todos = conta.todos
    pontos = [p for i in x.criadas.values() if i in todos and not isinstance(todos[i], ps.SoldaMetalica) for p in _pontos_de(todos[i])]
    pontos += [a for i, a, *_resto in (*x.cortes, *x.recortes, *x.rasgos, *x.bocas) if i == ident]
    if not pontos:
        # a viga soldada no apoio não tem chapa: vale a ponta da outra peça que chega nesta
        eixo = _linha(todos[ident])
        pontos = [_ponto(eixo, s) for i in x.pecas if i != ident and i in todos and not isinstance(todos[i], ps.ChapaMetalica)
                  for s in conta.contato(ident, i)]
    if not pontos:
        raise cm.ComandoRecusado(f"{x.nome} está sem peças: refaça-a ou apague-a antes")
    return pontos


class _Eixos:
    """O eixo de cada peça no espaço, em trechos (a, b, abscissa de a, abscissa de b). A viga e o pilar do pavimento têm um por tramo e por piso; as
    abscissas da viga são as da linha em planta."""

    def __init__(self, edificio) -> None:
        self.edificio, self.prontos, self.do_pavimento = edificio, {}, None

    def de(self, objeto) -> list:
        if objeto.id not in self.prontos:
            self.prontos[objeto.id] = self._trechos(objeto)
        return self.prontos[objeto.id]

    def _trechos(self, objeto) -> list:
        if isinstance(objeto, bm.BarraMetalica):
            a, b = _linha(objeto)
            return [(a, b, 0.0, float(np.linalg.norm(b - a)))]
        if self.do_pavimento is None:
            from estructo.aplicacoes.vista_de_trabalho import pecas
            self.do_pavimento = {}
            for x in pecas(self.edificio):
                self.do_pavimento.setdefault(x.id, []).append((np.array(x.a, float), np.array(x.b, float)))
        achados = self.do_pavimento.get(objeto.id, [])
        if hasattr(objeto, "lances"):                        # o inclinado não está na vista: vale o prumo dele
            pe = np.array((objeto.x, objeto.y, 0.0), float)
            return [(a, b, 0.0, 0.0) for a, b in achados] or [(pe - (0.0, 0.0, 1000.0), pe + (0.0, 0.0, 1000.0), 0.0, 0.0)]
        q = _linha(objeto)
        linha = [p for k, p in enumerate(q) if not k or float(np.linalg.norm(p - q[k - 1])) > 1e-6]
        andado = np.concatenate([[0.0], np.cumsum([float(np.linalg.norm(b - a)) for a, b in zip(linha, linha[1:])])])
        n = len(linha) - 1
        return [(a, b, float(andado[k % n]), float(andado[k % n + 1])) for k, (a, b) in enumerate(achados)]


def _contato(desta: list, outra: list) -> tuple[float, float]:
    """Onde a outra peça toca esta, em abscissas desta: o cruzamento dos eixos, ou a ponta que chega, dá um ponto; duas peças lado a lado, o trecho comum."""
    achados = []
    for a, b, sa, sb in desta:
        c = float(np.linalg.norm(b - a))
        if c < 1e-9:
            continue
        u, k = (b - a) / c, (sb - sa) / c
        for p, q, *_ in outra:
            d = float(np.linalg.norm(q - p))
            v = (q - p) / d if d > 1e-9 else np.zeros(3)

            def longe(x: float) -> float:
                t = min(max(float((a + x * u - p) @ v), 0.0), d)
                return float(np.linalg.norm(p + t * v - a - x * u))
            de, ate = sorted((float((p - a) @ u), float((q - a) @ u)))
            seno2 = 1.0 - float(u @ v) ** 2
            s0, s1 = max(de, 0.0), min(ate, c)
            if seno2 < RASANTE and s1 - s0 > TOL and (s1 - s0) * seno2 ** 0.5 < LADO_A_LADO:
                achados.append((min(longe(s0), longe(s1)), sa + k * s0, sa + k * s1))
                continue
            pontos = [min(max(x, 0.0), c) for x in (de, ate)] + [0.0, c]                 # as pontas da outra e as deste trecho
            if d > 1e-9 and seno2 > 1e-9:                    # o cruzamento dos dois eixos
                w = p - a
                pontos.append(min(max((float(w @ u) - float(u @ v) * float(w @ v)) / seno2, 0.0), c))
            achados += [(longe(x), sa + k * x, sa + k * x) for x in pontos]
    perto = min(t[0] for t in achados)
    juntos = [t for t in achados if t[0] <= perto + TOL]
    if lados := [t for t in juntos if t[2] - t[1] > TOL]:
        return min(t[1] for t in lados), max(t[2] for t in lados)
    return min(juntos)[1:]


def _ponto(linha, s: float) -> np.ndarray:
    for a, b in zip(linha, linha[1:]):
        c = float(np.linalg.norm(b - a))
        if s <= c + 1e-9 and c > 1e-9:
            return a + (b - a) * s / c
        s -= c
    return linha[-1]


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
        feito = gl.gerar(edificio, copy.deepcopy(x))
    except lm.LigacaoInvalida as erro:
        raise cm.ComandoRecusado(f"{x.nome}: {erro}") from None
    if x.tipo == lm.ABERTURA:                                # as da primeira repetição do pavimento
        return [(np.array(a) + np.array(b)) / 2 for _i, a, b, *_r in feito.vazios[:v["quantidade"]]]
    s = v["posicao"] if v["posicao"] is not None else feito.auto.get("posicao")
    if s is None:
        return []
    n, passo = (v["quantidade"], v["passo"]) if x.tipo == lm.ENRIJECEDORES else (1, 0.0)
    if v["posicao"] is None:
        s -= (n - 1) / 2 * passo
    return [inicio + (s + k * passo) / 1000 * eixo for k in range(n)]


# --- a conta ------------------------------------------------------------------------------------------------------------
JUNTOS = 0.10                     # m lado a lado: menos do que isso não se traveja


class _Conta:
    """As ligações, as soldas e os parafusos que mudam; no fim, a diferença com tudo refeito."""

    def __init__(self, edificio, dif) -> None:
        self.antes, self.dif = edificio, dif
        self.depois = lm._depois(edificio, dif)  # noqa: SLF001
        self.todos = {o.id: o for c in ps.CAMPOS for o in getattr(edificio, c)}
        self.todos |= {i: o for i, (_t, o) in ps.pecas(edificio).items()}
        self.eixos = _Eixos(edificio)
        self.ligacoes = {x.id: copy.deepcopy(x) for x in edificio.ligacoes_metalicas}
        self.soldas = {s.id: copy.deepcopy(s) for s in edificio.soldas_metalicas}
        self.parafusos = {p.id: copy.deepcopy(p) for p in edificio.parafusos_metalicos if p.oblongos or p.pecas}
        self.das_macros = {i for x in edificio.ligacoes_metalicas for i in x.criadas.values()}
        self.saem: list[str] = []                    # ids das ligações
        self.sem_solda: set[str] = set()
        self.repetidas: set[str] = set()             # das que saem, as que ficaram iguais a outra
        self.a_refazer: set[str] = set()
        self.projeto = copy.deepcopy(edificio.ligacoes_projeto)          # as dimensionadas: cada lugar segue as peças dele
        self.podem_andar: set[str] = set()           # as emendas levadas até o corte
        self.lugares: dict[str, tuple[str, list]] = {}         # ligação → (a peça de que se mede, os pontos dela no eixo)
        self.travejadas: dict[str, tuple[int, float]] = {}     # MET.14l2h: travejamento → (a quantidade digitada, o trecho lado a lado de antes, m)

    def contato(self, ident: str, outra: str) -> tuple[float, float]:
        return _contato(self.eixos.de(self.todos[ident]), self.eixos.de(self.todos[outra]))

    def partida(self, objetos) -> None:
        """Daqui em diante valem os pedaços."""
        self.todos |= {o.id: o for o in objetos}
        depois = _Eixos(self.depois)
        self.eixos.prontos |= {o.id: depois.de(o) for o in objetos}

    def nome_novo(self, tipo: str) -> str:
        return lm.proximo_nome(self.antes, tipo, [x.nome for x in self.ligacoes.values()])

    def trocar(self, x, de: str, para: str | None) -> None:
        for campo in ("pecas", *lm.DO_ESPELHO):
            setattr(x, campo, list(dict.fromkeys(para if i == de else i for i in getattr(x, campo))))
        for campo in lm.CAMPOS_DO_PERFIL:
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
        _repartir_travejamentos(self)
        edificio, saem = self.antes, set(self.saem)
        velhas = {x.id: x for x in edificio.ligacoes_metalicas}
        for i, (peca, pontos) in self.lugares.items():
            x = self.ligacoes[i]
            inicio, eixo = _comeco(self.depois, x, peca)
            s = sorted(1000 * float((p - inicio) @ eixo) for p in pontos)
            x.parametros = {**x.parametros, "posicao": round(s[0], 3), **({"quantidade": len(s)} if x.tipo in REPETEM else {}),
                            **({"de": lm.NO_INICIO} if x.tipo == lm.ABERTURA else {})}
            if x.tipo in REPETEM and len(s) != lm.completos(velhas.get(i, x))["quantidade"]:
                self._soltar(x)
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
        mudaram, vazias = [], []
        for k, (era, x) in enumerate(zip(edificio.ligacoes_projeto, self.projeto)):
            if not x.lugares and era.lugares:
                vazias.append(cm.Entrada(x.id, "LigacaoDeProjeto", "", k, era))
            elif x != era:
                mudaram.append(cm.Entrada(x.id, "LigacaoDeProjeto", "", antes=copy.deepcopy(era), depois=x))
        if mudaram or vazias:
            dif = self._mais(dif, [], mudaram, vazias)
        return replace(dif, descricao=dif.descricao + self._o_que_saiu(velhas))

    def _soltar(self, x) -> None:
        """A que ficou com menos enrijecedores sai do grupo de ligações iguais: a quantidade dela já não é a das outras."""
        seguem = [y for y in self.ligacoes.values() if y.mestre == x.id]
        for y in seguem:
            y.mestre = "" if y is seguem[0] else seguem[0].id
        x.mestre = ""

    def _mais(self, dif, criados, alterados, apagados):
        return cm.Diferenca(dif.descricao, dif.edificio_id, *lm._somar(self.antes, dif, criados, alterados, apagados))  # noqa: SLF001

    def _conferir(self, feitas, velhas: dict) -> None:
        """A ligação que não cabe no pedaço, ou que sairia do lugar, recusa o comando: o que estava bom não se perde calado."""
        for e in feitas[1]:
            x = e.depois
            if e.tipo == "LigacaoMetalica" and x.problema and not (x.id in velhas and velhas[x.id].problema):
                raise cm.ComandoRecusado(f"{x.nome} não se refaz: {x.problema}")
        donas = {i: x for x in velhas.values() if x.tipo not in lm.SUPORTES and x.id not in self.podem_andar for i in x.criadas.values()}
        for e in feitas[1]:
            if e.tipo in ("ChapaMetalica", "ParafusosMetalicos") and e.id in donas and e.id in self.todos:
                a, b = (np.mean(_pontos_de(o), axis=0) for o in (self.todos[e.id], e.depois))
                if float(np.linalg.norm(a - b)) > FORA_DO_LUGAR:
                    raise cm.ComandoRecusado(f"{donas[e.id].nome} mudaria de lugar: apague-a antes e lance de novo depois")

    def _o_que_saiu(self, velhas: dict) -> str:
        texto = ""
        for nomes, um, varios in (([velhas[i].nome for i in self.saem] + [a.nome for a, x in zip(self.antes.ligacoes_projeto, self.projeto) if a.lugares and not x.lugares], "saiu a ligação", "saíram as ligações"),
                                  (sorted(self.soldas[i].nome for i in self.sem_solda - self.repetidas), "saiu a solda", "saíram as soldas")):
            if nomes:
                texto += f"; {um if len(nomes) == 1 else varios} {lm._nomes(nomes)}"  # noqa: SLF001
        return texto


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
            _partir_grupo(p, peca)
        _partir_os_lugares(conta, peca)
        conta.partida([novos[i] for i in (ident, *ids)])
    return conta.fechar()


def _presas(edificio, ids) -> bool:
    ids = set(ids)
    return any(ids.intersection(x.pecas) for x in edificio.ligacoes_metalicas) or any(ids.intersection(s.ids) for s in edificio.soldas_metalicas) \
        or any(ids.intersection((*p.pecas, *(o[0] for o in p.oblongos))) for p in edificio.parafusos_metalicos) or any(ids & x.pecas for x in edificio.ligacoes_projeto)


def _partir_ligacao(conta: _Conta, x, peca: _Peca) -> None:
    if x.tipo in NAS_PONTAS:
        return _partir_na_ponta(conta, x, peca)
    if x.tipo == lm.TRAVEJAMENTO:
        return _partir_travejamento(conta, x, peca)
    lugares = _posicoes(conta.antes, x) if x.pecas == [peca.id] and x.id in {y.id for y in conta.antes.ligacoes_metalicas} else []
    if x.tipo in lm.DE_EMENDA and lugares:
        s = _abscissa(peca.linha, lugares[0])
        if corte := next((c for c in peca.cortes() if abs(c[0] - s) < NA_EMENDA), None):
            # D-4245: na peça que o espelho deixou começando pela outra ponta, a ligação conta as duas de lá para cá
            x.pecas, x.parametros = [corte[2], corte[1]] if peca.id in x.invertidas else [corte[1], corte[2]], {**x.parametros, "posicao": None}
            for campo in lm.DO_ESPELHO:
                setattr(x, campo, list(x.pecas) if peca.id in getattr(x, campo) else [])
            conta.a_refazer.add(x.id)
            conta.podem_andar.add(x.id)
            return None
    if x.tipo in REPETEM:
        return _partir_repetidas(conta, x, peca, lugares)
    pontos = _da_ligacao(conta, x, peca.id)
    if x.tipo in lm.SUPORTES and x.pecas.index(peca.id) > 0 and len(x.pecas) == 2:
        s = [_abscissa(peca.linha, p) for p in pontos]
        if corte := next((c for c in peca.cortes() if min(s) - TOL < c[0] < max(s) + TOL), None):
            x.pecas = [x.pecas[0], corte[1], corte[2]]
            for campo in lm.DO_ESPELHO:
                setattr(x, campo, [k for i in getattr(x, campo) for k in ((corte[1], corte[2]) if i == peca.id else (i,))])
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


def _partir_repetidas(conta: _Conta, x, peca: _Peca, lugares) -> None:
    """Cada pedaço fica com os enrijecedores ou as aberturas dele; o primeiro que tem algum fica com a ligação."""
    chapas = [_pontos_de(conta.todos[i]) for i in x.criadas.values() if isinstance(conta.todos.get(i), ps.ChapaMetalica)]
    chapas += [[a, b] for i, a, b, *_r in x.vazios if i == peca.id]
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


def _partir_travejamento(conta: _Conta, x, peca: _Peca) -> None:
    """MET.14l2h: cada pedaço fica com o seu, distribuído de novo no comprimento dele; a quantidade digitada se reparte."""
    de_onde = copy.deepcopy(x)
    if x.id not in conta.travejadas:
        antes = {i: o for i, (_t, o) in ps.pecas(conta.antes).items()}
        conta.travejadas[x.id] = lm.completos(x)["quantidade"], _lado_a_lado([antes[i] for i in x.pecas])
    conta.podem_andar.add(x.id)
    for k, (ident, _a, _b) in enumerate(peca.pedacos):
        dona = x if k == 0 else conta.outra(de_onde)
        conta.travejadas[dona.id] = conta.travejadas[x.id]
        conta.podem_andar.add(dona.id)
        conta.trocar(dona, peca.id, ident)


def _lado_a_lado(objetos) -> float:
    """m em que as peças correm juntas, ao longo da primeira; de uma só, o comprimento dela."""
    linha = _linha(objetos[0])
    faixas = [sorted(_abscissa(linha, p) for p in (q[0], q[-1])) for q in map(_linha, objetos)]
    return min(b for _a, b in faixas) - max(a for a, _b in faixas)


def _repartir_travejamentos(conta: _Conta) -> None:
    """Com os dois perfis partidos, só ficam os pares de pedaços que correm juntos. A quantidade digitada vai na proporção de cada um, e o recuo digitado que não cabe mais volta
    ao automático."""
    agora = {i: o for i, (_t, o) in ps.pecas(conta.depois).items()} if conta.travejadas else {}
    for ident, (n, era) in conta.travejadas.items():
        x = conta.ligacoes[ident]
        if ident in conta.saem or any(i not in agora for i in x.pecas):
            continue
        comprimento = _lado_a_lado([agora[i] for i in x.pecas])
        if comprimento < JUNTOS:
            if any(y.id == ident for y in conta.antes.ligacoes_metalicas):
                conta.saem.append(ident)
            else:
                conta.ligacoes.pop(ident)
                conta.a_refazer.discard(ident)
            continue
        novos = {"quantidade": math.ceil(n * comprimento / era - 1e-9)} if n else {}
        recuo = lm.completos(x)["recuo"]
        if recuo is not None and recuo > 1000 * comprimento / ((novos.get("quantidade") or 3) + 1):
            novos["recuo"] = None
        x.parametros = {**x.parametros, **novos}


def _nas_pontas_de_agora(x) -> None:
    """A tampa da peça espelhada conta a ponta de antes do espelho (D-4245); passa a contar a de agora."""
    if x.invertidas:
        v = lm.completos(x)
        x.parametros = {**x.parametros, "ponta": {lm.NO_INICIO: lm.NO_FIM, lm.NO_FIM: lm.NO_INICIO}.get(v["ponta"], v["ponta"])}
        x.invertidas = []


def _partir_na_ponta(conta: _Conta, x, peca: _Peca) -> None:
    _nas_pontas_de_agora(x)
    total = _abscissa(peca.linha, peca.linha[-1])
    v = lm.completos(x)
    pontas = {lm.NO_INICIO: next((i for i, a, _b in peca.pedacos if a < TOL), None), lm.NO_FIM: next((i for i, _a, b in peca.pedacos if b > total - TOL), None)}
    ficam = [(p, i) for p, i in pontas.items() if v["ponta"] in (p, lm.NAS_DUAS_PONTAS) and i is not None]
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
    """A solda da chapa fica no pedaço em que a chapa está; a de outro perfil, em cada pedaço que o toca."""
    def onde(outra: str) -> list[str]:
        o = conta.todos[outra]
        if isinstance(o, ps.ChapaMetalica):
            return [i for i in (peca.onde(_pontos_de(o), s.nome),) if i is not None]
        return peca.no_contato(*conta.contato(peca.id, outra))
    if s.principal != peca.id:
        novos = onde(s.principal)
        s.secundarias = [k for i in s.secundarias for k in (novos if i == peca.id else [i])]
        s.manda = next(iter(novos), "") if s.manda == peca.id else s.manda
        if not s.secundarias:
            conta.sem_solda.add(s.id)
        return
    grupos: dict[str, list[str]] = {}
    for i in s.secundarias:
        for novo in onde(i):
            grupos.setdefault(novo, []).append(i)
    if not grupos:
        conta.sem_solda.add(s.id)
        return
    manda, nomes, de_onde = s.manda, {q.nome for q in conta.soldas.values()}, copy.deepcopy(s)
    for k, (novo, ids) in enumerate(grupos.items()):
        q = s
        if k:
            q = copy.deepcopy(de_onde)
            q.id, q.revisao, q.nome = _novo_id(), 0, next(f"S{n}" for n in range(1, len(nomes) + 2) if f"S{n}" not in nomes)
            nomes.add(q.nome)
            conta.soldas[q.id] = q
        q.principal, q.secundarias, q.manda = novo, ids, novo if manda == peca.id else manda if manda in ids else ""


def _partir_os_lugares(conta: _Conta, peca: _Peca) -> None:
    """Os lugares das ligações dimensionadas: com a macro no 3D, as peças dela; sem ela, o pedaço que chega na outra peça. O que saiu com o corte sai."""
    pedacos = {i for i, _a, _b in peca.pedacos}
    for x in conta.projeto:
        ficam = []
        for q in x.lugares:
            if peca.id in q.pecas:
                macro = conta.ligacoes.get(q.macro)
                if macro is not None:
                    novo = None if macro.id in conta.saem else next((i for i in macro.pecas if i in pedacos), None)
                else:
                    outra = next((conta.todos[i] for i in q.pecas if i != peca.id and i in conta.todos), None)
                    if outra is None:                        # a base: a ponta de baixo
                        s = _abscissa(peca.linha, min((peca.linha[0], peca.linha[-1]), key=lambda p: p[-1]))
                    else:
                        s = sum(conta.contato(peca.id, outra.id)) / 2
                    novo = next(iter(peca.no_contato(s, s)), None)
                if novo is None:
                    continue
                q.pecas = [novo if i == peca.id else i for i in q.pecas]
            ficam.append(q)
        x.lugares = ficam


def _partir_grupo(p, peca: _Peca) -> None:
    """Os furos oblongos e, no grupo que só pega as peças dele (AS.7d), a peça passam aos pedaços em que os parafusos estão."""
    s = [_abscissa(peca.linha, q) for q in p.lugares] if peca.id in (*p.pecas, *(o[0] for o in p.oblongos)) else []
    aqui = [k for k, a, b in peca.pedacos if any(a - TOL <= x <= b + TOL for x in s)]
    if s:
        p.pecas = [k for i in p.pecas for k in ((aqui or [i]) if i == peca.id else [i])]    # nunca vazia: vazia pega todas as peças dali
    novos = []
    for i, comprimento, atravessado in p.oblongos:
        if i != peca.id:
            novos.append((i, comprimento, atravessado))
            continue
        novos += [(k, comprimento, atravessado) for k in aqui]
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
    linha, travejadas = _linha(fica), []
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
        if x.tipo in NAS_PONTAS:
            _unir_na_ponta(conta, x, linha, fica)
            continue
        if x.tipo == lm.TRAVEJAMENTO:                        # um só, distribuído de novo na peça inteira; a quantidade digitada se soma
            conta.podem_andar.add(x.id)
            conta.trocar(x, dentro[0], fica_id)
            if igual := next((y for y in travejadas if set(y.pecas) == set(x.pecas)), None):
                n = [lm.completos(y)["quantidade"] for y in (igual, x)]
                igual.parametros = {**igual.parametros, "quantidade": sum(n) if all(n) else 0}
                conta.saem.append(x.id)
            else:
                travejadas.append(x)
            continue
        if lugares := _posicoes(edificio, x):
            conta.lugares[x.id] = (fica_id, lugares)
        for i in dentro:
            conta.trocar(x, i, fica_id)
    iguais: dict[tuple, str] = {}                            # a solda que a divisão tinha repartido volta a ser uma
    for s in conta.soldas.values():
        if s.id in conta.das_macros or not set(ids).intersection(s.ids):
            continue
        s.principal = fica_id if s.principal in ids else s.principal
        s.secundarias = list(dict.fromkeys(q for i in s.secundarias if (q := fica_id if i in ids else i) != s.principal))
        s.manda = fica_id if s.manda in ids else s.manda
        como, havia = (s.uniao, s.tipo, s.perna, s.lados, s.eletrodo), bool(s.secundarias)
        s.secundarias = [i for i in s.secundarias if iguais.setdefault((frozenset((s.principal, i)), *como), s.id) == s.id]
        if not s.secundarias:
            conta.sem_solda.add(s.id)
            if havia:
                conta.repetidas.add(s.id)
    for x in conta.projeto:
        for q in x.lugares:
            q.pecas = list(dict.fromkeys(fica_id if i in ids else i for i in q.pecas))
        x.lugares = [q for q in x.lugares if q.macro not in conta.saem and (len(q.pecas) > 1 or x.no == lgp.BASE)]
    for p in conta.parafusos.values():
        p.oblongos = list(dict.fromkeys((fica_id if i in ids else i, *resto) for i, *resto in p.oblongos))
        p.pecas = list(dict.fromkeys(fica_id if i in ids else i for i in p.pecas))
    return conta.fechar()


def _unir_na_ponta(conta: _Conta, x, linha, fica) -> None:
    """O recorte da ponta livre continua nela; o da ponta que entrou no encontro sai. A tampa, também."""
    _nas_pontas_de_agora(x)
    velha, v = _linha(conta.todos[x.pecas[0]]), lm.completos(x)
    pontas = []
    for nome, p in ((lm.NO_INICIO, velha[0]), (lm.NO_FIM, velha[-1])):
        for nova, q in ((lm.NO_INICIO, linha[0]), (lm.NO_FIM, linha[-1])):
            if v["ponta"] in (nome, lm.NAS_DUAS_PONTAS) and float(np.linalg.norm(p - q)) < TOL:
                pontas.append((nome, nova))
    if not pontas:
        conta.saem.append(x.id)
        return
    if any(a != b for a, b in pontas) and v.get("inclina_largura"):
        raise cm.ComandoRecusado(f"{x.nome} inclina a ponta de uma peça lançada no sentido contrário: apague-a antes e lance de novo depois")
    nova = lm.NAS_DUAS_PONTAS if len(pontas) > 1 else pontas[0][1]
    if nova != v["ponta"]:
        x.parametros = {**x.parametros, "ponta": nova}
    conta.trocar(x, x.pecas[0], fica.id)
