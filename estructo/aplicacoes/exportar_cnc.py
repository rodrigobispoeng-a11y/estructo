"""Exportar para CNC (MET.31): das marcas da fabricação aos arquivos das máquinas, uma peça simples por arquivo. Sem Qt.

Saem o NC (DSTV, `.nc1`) dos perfis e das chapas, o DXF das chapas e o do gabarito das pontas de tubo (MET.34c), com a marca no nome do arquivo e a
quantidade da obra dentro dele, e a lista dos conjuntos com as peças de cada um (`.xsr`) para o programa de produção. O que
não sai aparece na lista com o motivo: nunca se grava uma peça com medida que não é a de fabricação.
"""
from __future__ import annotations

import math
import re
from collections import Counter
from collections.abc import Collection
from dataclasses import dataclass, field, replace
from datetime import date
from pathlib import Path

import numpy as np

from estructo.aco import cnc_dstv as nc
from estructo.aco import cnc_dxf
from estructo.aco import cnc_pecas as cp
from estructo.aco import conjuntos_soldados as cs
from estructo.aco import fabricacao as fb
from estructo.aco import gabarito_tubo as gt
from estructo.aco import lista_mis as lm
from estructo.aco import pecas_exatas as px
from estructo.modelo import ligacoes_modelo as lgm
from estructo.modelo import pecas_detalhadas as pd
from estructo.modelo import perfis_metalicos as pf

NC, DXF, LISTA = "nc", "dxf", "lista"
PASTAS = {(NC, False): "NC perfis", (NC, True): "NC chapas", (DXF, True): "DXF chapas"}
GABARITOS = "DXF gabaritos"
EIXO_A_EIXO = "o comprimento é o de eixo a eixo, não o de fabricação"
SEM_RASGO = "falta o rasgo da chapa de nó: abra a ligação deste tubo no modelo e confirme, para ela ser refeita"
TRELICA = "as barras da treliça ainda não têm marca própria; o corte de cada uma está no quadro de posições da prancha dela"
CALANDRAR = "barra reta, cortada e furada antes de calandrar: raio de {} mm no eixo do perfil; some a sobra que a calandra pede nas pontas (D-3506)"


@dataclass(frozen=True)
class NoConjunto:
    """Uma peça simples num conjunto da obra."""
    marca: str                                       # a do conjunto
    conjuntos: int                                   # quantos há na obra
    n: int = 1                                       # quantas peças vão em cada um
    principal: bool = False                          # a peça em que as outras se soldam
    texto: str = ""                                  # o que o conjunto é
    medidas: tuple[float, float, float] = (0.0, 0.0, 0.0)      # do conjunto pronto, em mm
    numero: int = 0                                  # o lugar dele na fabricação: dois detalhes lidos podem repetir a marca


@dataclass
class Linha:
    """Uma peça simples da obra: o que vai no arquivo, ou por que não vai."""
    marca: str
    chapa: bool
    descricao: str
    aco: str
    quantidade: int
    peca: nc.PecaCNC | None = None
    avisos: list[str] = field(default_factory=list)
    conjuntos: list[str] = field(default_factory=list)
    massa: float = 0.0                               # kg de uma peça, como na lista de peças da prancha
    pintura: float = 0.0                             # m² de uma peça
    lugares: list[NoConjunto] = field(default_factory=list)
    gabaritos: list[gt.Gabarito] = field(default_factory=list)       # das pontas de tubo cortadas fora do esquadro

    @property
    def sai(self) -> bool:
        return self.peca is not None or bool(self.gabaritos)

    def arquivos(self, formatos: Collection[str]) -> int:
        return (sum((f, self.chapa) in PASTAS for f in formatos) if self.peca is not None else 0) + (DXF in formatos and bool(self.gabaritos))


def _mm(v: float, casas: int = 1) -> str:
    from estructo.unidades import formatar_numero
    return formatar_numero(v, casas if abs(v - round(v)) > 0.05 else 0)


def _antes_da_calandra(curva, faces, furos, vazios, M=None, t=(0.0, 0.0, 0.0)) -> tuple:
    """AS.4f: o corpo e os furos do perfil curvo na barra reta. `M` e `t` levam os pontos da peça aos eixos da curva."""
    M = np.eye(3) if M is None else M

    def reta(f):
        return curva.na_reta(np.asarray(f, float) @ M.T + t)
    novos = []
    for p, d, *resto in furos:
        q, e = curva.na_reta(M @ np.asarray(p, float) + t, M @ np.asarray(d, float))
        novos.append((tuple(q[0].tolist()), tuple(e[0].tolist()), *resto))
    return [reta(f) for f in faces], novos, [(k, reta(a)) for k, a in vazios]


def _perfis_da(m: fb.Marca) -> list[tuple]:
    """[(marca, perfil, aço, comprimento, (faces, furos, vazios, kg/m, rasgos), raio do perfil curvo)] de uma peça da marca. O principal do conjunto
    soldado tem a marca do perfil (AS.2w)."""
    x, principal = m.peca, getattr(m, "perfil", "") or m.marca
    if isinstance(x, fb.Conjunto):
        furos = [((f.s, f.u, f.v), x.direcao_do_furo(f), f.d) for f in x.furos]
        soltos = cs.faces_dos_componentes(x)                                      # AS.4a: a máquina corta cada perfil do composto
        if soltos:
            return [(f"{principal}-P1", nome, x.aco, x.comprimento, (faces, [f for f in furos if f[0][1] * lado > 0]), 0.0) for nome, faces, lado in soltos]
        faces, vazios = cs.corpo_do_perfil(x)
        if x.curva is not None:
            return [(principal, x.perfil, x.aco, x.comprimento, _antes_da_calandra(x.curva, faces, furos, vazios), x.curva.raio)]
        return [(principal, x.perfil, x.aco, x.comprimento, (faces, furos, vazios, 0.0, x.rasgos), 0.0)]
    saida = []
    for k, (parte, p) in enumerate(x.geometria.perfis, 1):
        nome = gt.marca_do_perfil(principal if k == 1 else m.marca, k, parte)
        corpo, raio = (parte.faces, [(f[:3], f[3:6], *f[6:]) for f in parte.furos], parte.vazios), 0.0
        if id(parte) in x.geometria.curvas:
            curva, *eixos = x.geometria.curvas[id(parte)]
            corpo, raio = _antes_da_calandra(curva, *corpo, *eixos), curva.raio
        saida.append((nome, p.nome, p.aco, p.comprimento, (*corpo, p.massa, () if raio else parte.rasgos), raio))
    return saida


def _do_conjunto(m: fb.Marca, numero: int = 0) -> NoConjunto:
    """O conjunto como a lista o descreve: o que é e as medidas dele pronto, ao longo da peça, na largura e na altura do perfil."""
    x = m.peca
    if isinstance(x, fb.Conjunto):
        cantos = [cs.faces_do_perfil(x), [np.array(p.caixa, float).reshape(3, 2).T for p in x.partes]]
    else:
        cantos = [[np.asarray(f, float) for p in x.geometria.peca.partes for f in p.faces]]
    medidas = np.ptp(np.concatenate([f for fs in cantos for f in fs]), axis=0)
    texto = fb.nome_na_lista(x)
    return NoConjunto(m.marca, m.quantidade, texto=texto, medidas=tuple(round(float(v), 1) for v in medidas), numero=numero)


def linhas(edificio, criterios=(), f: fb.Fabricacao | None = None) -> list[Linha]:
    """As peças simples da obra, perfis e depois chapas. `f`: a fabricação, se quem chama já a tem."""
    f = f or fb.fabricacao(edificio, criterios)
    perfis: dict[str, list[Linha]] = {}
    partes: dict[int, list] = {}
    donos: dict[object, list[NoConjunto]] = {}
    dos_perfis: dict[tuple, list[Linha]] = {}                    # AS.2w: (marca do perfil, sem o rasgo, tipo da peça) → as linhas dele
    faltam = {i for x in edificio.ligacoes_metalicas for i in lgm.sem_os_rasgos(edificio, x)}
    for numero, m in enumerate(f.marcas):
        if isinstance(m.peca, fb.Trelica):
            perfis.setdefault(m.marca, []).append(Linha(m.marca, False, m.peca.tipo, "", m.quantidade, None, [TRELICA], [m.marca]))
            continue
        chapas = [p.chapa.forma for p in m.peca.partes] if isinstance(m.peca, fb.Conjunto) else []
        for parte, c in () if isinstance(m.peca, fb.Conjunto) else m.peca.geometria.chapas:
            chapas.append(c)
            partes.setdefault(id(c), []).append(parte)
        conjunto, barras = _do_conjunto(m, numero), _perfis_da(m)
        gabaritos = {m.perfil if m.perfil and nome == m.marca else nome: feitos for nome, _p, feitos in gt.da_marca(m)}
        # sem perfil, a peça principal é a chapa mais pesada
        maior = None if barras else max(chapas, key=lambda c: c.peso, default=None)
        for c, n in Counter(chapas).items():
            donos.setdefault(c, []).append(replace(conjunto, n=n, principal=c is maior or c == maior))
        sem_rasgo = not faltam.isdisjoint(m.elementos)
        chave = (m.perfil, sem_rasgo, type(m.peca))           # o composto soldado no modelo sai inteiro, e o dos critérios, em cada perfil dele
        for k, (marca, nome, aco, comprimento, corpo, raio) in enumerate(barras):
            lugar = replace(conjunto, principal=not k)
            if not k and (iguais := dos_perfis.get(chave)):      # o mesmo perfil noutro conjunto: a forma já foi conferida ao dar a marca
                for x in iguais:
                    _somar(x, m.quantidade, [lugar] if x.lugares else [], [m.marca])
                continue
            feitas = dos_perfis.setdefault(chave, []) if m.perfil and not k else []
            nova = Linha(marca, False, f"{nome}, {_mm(comprimento)} mm", aco, m.quantidade, conjuntos=[m.marca], lugares=[lugar],
                         gabaritos=gabaritos.get(marca, []))
            if m.peca.eixo_a_eixo:
                nova.avisos.append(EIXO_A_EIXO)
            elif sem_rasgo:
                nova.avisos.append(SEM_RASGO)
            else:
                try:
                    if pf.medidas_do_variavel(nome):         # AS.4e: solda-se de três chapas, e são elas que se cortam
                        for sufixo, p, avisos in cp.do_variavel(marca, nome, aco, *corpo[:3]):
                            parte = "Alma" if sufixo == cp.ALMA_DO_VARIAVEL else "Mesa"
                            feitas += _juntar(perfis.setdefault(p.marca, []), Linha(p.marca, True, f"{parte} de {nome}, {_mm(p.comprimento)} × {_mm(p.medidas[0])} × {_mm(p.medidas[1])}",
                                                                         aco, m.quantidade, p, avisos, [m.marca]))
                        continue
                    nova.peca, nova.avisos = cp.do_perfil(marca, nome, aco, *corpo)
                    if raio:
                        nova.avisos.append(CALANDRAR.format(_mm(raio)))
                except cp.SemNC as e:
                    nova.avisos.append(str(e))
            feitas += _juntar(perfis.setdefault(marca, []), nova)
    saida = _com_nomes(perfis)
    usadas = {x.marca for x in saida}
    for c, marca in f.chapas.items():
        if c.comprada:                                       # a grade de piso (AS.5) e a barra chata (AS.10) não saem do corte de chapa
            continue
        nome = marca if marca not in usadas else f"{marca}-CH"
        nova = Linha(nome, True, f"{c.rotulo}{_mm(c.largura)} × {_mm(c.altura)} × {_mm(c.t, 2 if c.dobras else 1)}", c.aco, f.quantas[c], conjuntos=[d.marca for d in donos.get(c, [])],
                     massa=c.peso, pintura=c.pintura, lugares=donos.get(c, []))
        try:
            iguais = partes.get(id(c)) or _das_avulsas(edificio, c)
            nova.peca, nova.avisos = cp.da_chapa(nome, c, iguais[0] if iguais else None)
            if len({cp._tem_chanfro(p) for p in iguais}) > 1:
                nova.avisos.append("a marca tem chapas com e sem chanfro de solda; o arquivo é o da primeira")
        except cp.SemNC as e:
            nova.avisos.append(str(e))
        saida.append(nova)
    saida += _nao_detalhadas(edificio, f)
    for x in saida:
        if x.peca is not None:
            x.peca = replace(x.peca, marca=x.marca, quantidade=x.quantidade)
            if not x.chapa:
                x.massa, x.pintura = (v * x.peca.comprimento / 1000.0 for v in (x.peca.massa, x.peca.pintura))
    return saida


def _das_avulsas(edificio, c) -> list:
    """O corpo da chapa que não está em conjunto nenhum, no detalhe lido ou, com a borda em bisel, no modelo."""
    if getattr(c, "biseis", ()):
        return [cs.detalhada(cs._da_chapa(edificio, x), "") for x in edificio.chapas_metalicas if x.biseis and cs.chapa_exata(edificio, x) == c]  # noqa: SLF001
    marca = getattr(c, "marca", "")
    return [x for d in edificio.detalhamentos_metalicos if marca for p in d.pecas for x in p.partes
            if x.marca == marca and x.tipo == pd.CHAPA and x.faces and px._mesma_chapa(px.chapa(x), c)]


def _nao_detalhadas(edificio, f: fb.Fabricacao) -> list[Linha]:
    """O que tem perfil no modelo e a fabricação não detalha, com o motivo que ela dá."""
    feitas = {i for m in f.marcas for i in m.elementos} | {i for js in f.conjuntos.values() for ids in js for i in ids}
    todas = [*((p.id, p.nome, next(x.perfil for x in p.lances if x.perfil)) for p in edificio.pilares if any(x.perfil for x in p.lances)),
             *((v.id, v.nome, v.perfil) for pav in edificio.pavimentos for v in pav.vigas if v.perfil),
             *((b.id, b.nome, b.perfil) for b in edificio.barras_metalicas if b.perfil)]

    def motivo(nome: str) -> str:
        a = next((a for a in f.avisos if re.search(rf"(?<!\w){re.escape(nome)}(?!\w)", a)), "") if nome else ""
        return a.rstrip(".") or "a fabricação não detalha esta peça; confira o perfil e a posição dela"
    return [Linha(nome, False, perfil, "", 1, None, [motivo(nome)]) for i, nome, perfil in todas if i not in feitas]


def _somar(x: Linha, quantidade: int, lugares: list[NoConjunto], conjuntos: list[str]) -> None:
    x.quantidade += quantidade
    for d in lugares:                                          # duas iguais no mesmo conjunto
        k = next((k for k, y in enumerate(x.lugares) if y.numero == d.numero), None)
        if k is None:
            x.lugares.append(d)
        else:
            x.lugares[k] = replace(x.lugares[k], n=x.lugares[k].n + d.n, principal=x.lugares[k].principal or d.principal)
    x.conjuntos += [c for c in conjuntos if c not in x.conjuntos]


def _juntar(mesmas: list[Linha], nova: Linha) -> list[Linha]:
    """A mesma peça simples em dois conjuntos soma na quantidade. Devolve a linha em que ela ficou."""
    for x in mesmas:
        if x.descricao == nova.descricao and x.avisos == nova.avisos and x.gabaritos == nova.gabaritos and _igual(x.peca, nova.peca):
            _somar(x, nova.quantidade, nova.lugares, nova.conjuntos)
            return [x]
    mesmas.append(nova)
    return [nova]


def _nuvem(p: nc.PecaCNC, giro: tuple[bool, bool]) -> dict[tuple, np.ndarray]:
    """Os vértices e os furos por face, com a peça virada de ponta a ponta: com o alto para baixo, com a frente para trás, ou as duas."""
    deitado, de_costas = giro
    volta = deitado != de_costas
    trocas = {"o": "u", "u": "o"} if deitado else {}
    if p.codigo == "L" and deitado:                           # a de abas iguais: as pontas e as abas trocam, e as alturas são todas da quina
        deitado, trocas = False, {"u": "v", "v": "u"}
    if de_costas and p.codigo == "M":
        trocas |= {"v": "h", "h": "v"}
    saida: dict[tuple, list] = {}

    def por(face: str, tipo: str, x: float, y: float) -> None:
        if volta:
            x = p.comprimento - x
        largura, vira = (p.medidas[0], deitado) if face in "vh" else (p.medidas[1], de_costas)
        saida.setdefault((trocas.get(face, face), tipo), []).append((x, largura - y if vira else y))
    for c in p.contornos:
        cantos = [(q.x, q.y) for q in c.pontos if q.marca == "w"]
        for q in c.pontos:                                    # do canto furado fica só o vértice
            if q.marca == "w" or all(max(abs(q.x - x), abs(q.y - y)) > cp.RAIO_DO_CANTO + 0.02 for x, y in cantos):
                por(c.face, c.bloco, q.x, q.y)
    for f in p.furos:
        a = math.radians(f.angulo)                            # do oblongo, os centros das duas meias-voltas
        for x, y in {(f.x, f.y), (f.x + f.alongado * math.cos(a), f.y + f.alongado * math.sin(a))}:
            por(f.face, "oblongo" if f.alongado else "redondo", x, y)
    return {k: np.array(v) for k, v in saida.items()}


# as posições em que a seção volta sobre ela mesma
_GIROS = {"I": ((False, False), (True, False), (False, True), (True, True)), "M": ((False, False), (True, False), (False, True), (True, True)),
          "U": ((False, False), (True, False)), "C": ((False, False), (True, False))}


def _igual(a: nc.PecaCNC | None, b: nc.PecaCNC | None) -> bool:
    """A mesma peça, lida de qualquer das posições em que ela se vira."""
    if a is None or b is None:
        return a is b
    if (a.aco, a.perfil) != (b.aco, b.perfil) or abs(a.comprimento - b.comprimento) >= px.IGUAIS or len(a.furos) != len(b.furos):
        return False
    # os mesmos diâmetros e os mesmos chanfros, em qualquer ordem
    for x, y, folga in (([f.d for f in a.furos], [f.d for f in b.furos], 0.3), (*([abs(v) for c in p.contornos for q in c.pontos for v in q.chanfro if v]
                                                                                 for p in (a, b)), 1.0)):
        if len(x) != len(y) or any(abs(i - j) > folga for i, j in zip(sorted(x), sorted(y))):
            return False
    na = _nuvem(a, (False, False))
    giros = _GIROS.get(a.codigo, ((False, False),))
    if a.codigo == "L" and abs(a.medidas[0] - a.medidas[1]) < 0.1:
        giros = ((False, False), (True, False))
    return any(na.keys() == nb.keys() and all(len(na[k]) == len(nb[k]) and px._perto(na[k], nb[k]) for k in na)
               for nb in (_nuvem(b, g) for g in giros))


def _com_nomes(perfis: dict[str, list[Linha]]) -> list[Linha]:
    """Peças diferentes com a mesma marca ganham uma letra: dois arquivos não podem ter o mesmo nome."""
    saida, usadas = [], set(perfis)
    for marca, xs in perfis.items():
        for k, x in enumerate(xs):
            if k:
                letra = k
                while (nome := f"{marca}-{px._letra(letra + 1)}") in usadas:
                    letra += 1
                usadas.add(nome)
                x.marca = nome
                x.avisos = [*x.avisos, f"o detalhe usa a marca {marca} em peças diferentes"]
            saida.append(x)
    return saida


def _arquivo(marca: str) -> str:
    return re.sub(r'[<>:"/\\|?*\s]+', "_", marca).strip("._") or "peca"


@dataclass
class Gravados:
    arquivos: list[Path] = field(default_factory=list)
    sem_marca: list[str] = field(default_factory=list)          # onde a gravação da marca não coube
    fora_da_lista: list[str] = field(default_factory=list)      # peças dos conjuntos da lista que ela não traz


def _na_lista(x: Linha, texto: str, arquivo: str) -> lm.PecaDaLista:
    p = x.peca
    furos = len(p.furos) + sum(c.bloco == nc.INTERNO and len(c.pontos) == 3 for c in p.contornos)
    perfil = f"CH{cp._medida(p.medidas[1])}" if p.chapa else p.perfil
    comprimento, largura = sorted((p.comprimento, p.medidas[0]), reverse=True) if p.chapa else (p.comprimento, 0.0)
    return lm.PecaDaLista(x.marca, perfil, comprimento, largura, p.aco, x.massa, x.pintura, furos, texto, arquivo)


def lista(todas: Collection[Linha], escolhidas: Collection[Linha], arquivos: dict[str, str] | None = None) -> tuple[list[lm.ConjuntoDaLista], list[str]]:
    """(os conjuntos, inteiros, de que as escolhidas fazem parte, e as chapas soltas; as marcas do que não entra por não ter medida de
    fabricação). `arquivos`: o NC gravado de cada marca."""
    arquivos = arquivos or {}
    queridos = {d.numero for x in escolhidas for d in x.lugares}
    por_conjunto: dict[int, list[tuple[Linha, NoConjunto]]] = {}
    for x in todas:
        for d in x.lugares:
            if d.numero in queridos:
                por_conjunto.setdefault(d.numero, []).append((x, d))
    saida, fora = [], []
    vezes = Counter(xs[0][1].marca for xs in por_conjunto.values())
    usadas, da_vez = set(vezes), Counter()
    for xs in por_conjunto.values():
        marca = base = xs[0][1].marca
        if vezes[base] > 1:                                                       # a segunda ganha a letra, como nas peças
            while da_vez[base] and marca in usadas:
                da_vez[base] += 1
                marca = f"{base}-{px._letra(da_vez[base])}"
            da_vez[base] += not da_vez[base]
            usadas.add(marca)
        fora += [x.marca for x, _d in xs if x.peca is None]
        principal = next(((x, d) for x, d in xs if d.principal), None)
        if principal is None or principal[0].peca is None:                       # sem a principal não há onde prender as outras
            fora.append(marca)
            continue
        x0, d0 = principal
        partes = [(_na_lista(x, "Chapa" if x.chapa else "Perfil", arquivos.get(x.marca, "")), d.n - (x is x0)) for x, d in xs if x.peca is not None]
        saida.append(lm.ConjuntoDaLista(marca, d0.conjuntos, _na_lista(x0, d0.texto, arquivos.get(x0.marca, "")), d0.medidas,
                                        tuple((p, n) for p, n in partes if n > 0)))
    usadas |= {c.marca for c in saida}
    for x in escolhidas:
        soltas = x.quantidade - sum(d.conjuntos * d.n for d in x.lugares)
        if x.peca is not None and x.chapa and soltas > 0:
            marca = x.marca if x.marca not in usadas else f"{x.marca}-S"
            saida.append(lm.ConjuntoDaLista(marca, soltas, _na_lista(x, "Chapa", arquivos.get(x.marca, "")), (x.peca.comprimento, x.peca.medidas[0], x.peca.medidas[1])))
    return saida, list(dict.fromkeys(fora))


def gravar(escolhidas: Collection[Linha], pasta, formatos: Collection[str] = (NC, DXF), marcar: bool = False, ordem: str = "",
           todas: Collection[Linha] = (), quando: date | None = None) -> Gravados:
    """Grava os arquivos em `pasta`, numa subpasta por tipo, e a lista na própria pasta. `marcar`: a máquina grava a marca na peça. `ordem`: o nome
    da obra no cabeçalho. `todas`: as linhas da obra, de onde a lista completa os conjuntos das escolhidas."""
    r, usados, feitos = Gravados(), set(), {}
    for x in escolhidas:
        if not x.arquivos(formatos):
            continue
        nome, k = _arquivo(x.marca), 1
        while nome.lower() in usados:                          # o Windows não distingue maiúsculas
            k += 1
            nome = f"{_arquivo(x.marca)}_{k}"
        usados.add(nome.lower())
        if x.gabaritos and DXF in formatos:
            destino = Path(pasta) / GABARITOS
            destino.mkdir(parents=True, exist_ok=True)
            gt.exportar_dxf(x.marca, x.descricao, x.quantidade, x.gabaritos, destino / f"{nome}.dxf")
            r.arquivos.append(destino / f"{nome}.dxf")
        if x.peca is None:
            continue
        p = replace(x.peca, ordem=ordem, gravacoes=[])
        if marcar and not cp.gravar_marca(p):
            r.sem_marca.append(x.marca)
        for formato in formatos:
            sub = PASTAS.get((formato, x.chapa))
            if sub is None:
                continue
            destino = Path(pasta) / sub
            destino.mkdir(parents=True, exist_ok=True)
            alvo = destino / (nome + (nc.EXTENSAO if formato == NC else ".dxf"))
            if formato == NC:
                alvo.write_bytes(nc.escrever(p).replace("\n", "\r\n").encode("ascii", "replace"))
                feitos[x.marca] = alvo.name
            else:
                cnc_dxf.exportar(p, alvo)
            r.arquivos.append(alvo)
    if LISTA in formatos:
        conjuntos, r.fora_da_lista = lista(todas or escolhidas, escolhidas, feitos)
        if conjuntos:
            alvo = Path(pasta) / f"{_arquivo(nc.simples(ordem) or 'lista')}{lm.EXTENSAO}"
            alvo.parent.mkdir(parents=True, exist_ok=True)
            alvo.write_bytes(lm.escrever(conjuntos, ordem, quando or date.today()).replace("\n", "\r\n").encode("ascii", "replace"))
            r.arquivos.append(alvo)
    return r
