"""Exportar para CNC (MET.31): das marcas da fabricação aos arquivos das máquinas, uma peça simples por arquivo. Sem Qt.

Saem o NC (DSTV, `.nc1`) dos perfis e das chapas e o DXF das chapas, com a marca no nome do arquivo e a quantidade da obra dentro dele. O que
não sai aparece na lista com o motivo: nunca se grava uma peça com medida que não é a de fabricação.
"""
from __future__ import annotations

import math
import re
from collections.abc import Collection
from dataclasses import dataclass, field, replace
from pathlib import Path

import numpy as np

from estructo.aco import cnc_dstv as nc
from estructo.aco import cnc_dxf
from estructo.aco import cnc_pecas as cp
from estructo.aco import conjuntos_soldados as cs
from estructo.aco import fabricacao as fb
from estructo.aco import pecas_exatas as px
from estructo.modelo import pecas_detalhadas as pd

NC, DXF = "nc", "dxf"
PASTAS = {(NC, False): "NC perfis", (NC, True): "NC chapas", (DXF, True): "DXF chapas"}
EIXO_A_EIXO = "o comprimento é o de eixo a eixo, não o de fabricação"
CALANDRAR = "barra reta, cortada e furada antes de calandrar: raio de {} mm no eixo do perfil; some a sobra que a calandra pede nas pontas (D-3506)"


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


def _mm(v: float) -> str:
    from estructo.unidades import formatar_numero
    return formatar_numero(v, 1 if abs(v - round(v)) > 0.05 else 0)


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
    """[(marca, perfil, aço, comprimento, (faces, furos, vazios, kg/m), raio do perfil curvo)] de uma peça da marca."""
    x = m.peca
    if isinstance(x, fb.Conjunto):
        eixos = {"s": (1.0, 0.0, 0.0), "u": (0.0, 1.0, 0.0), "v": (0.0, 0.0, 1.0)}
        furos = [((f.s, f.u, f.v), eixos[f.eixo], f.d) for f in x.furos]
        soltos = cs.faces_dos_componentes(x)                                      # AS.4a: a máquina corta cada perfil do composto
        if soltos:
            return [(f"{m.marca}-P1", nome, x.aco, x.comprimento, (faces, [f for f in furos if f[0][1] * lado > 0]), 0.0) for nome, faces, lado in soltos]
        faces, vazios = cs.corpo_do_perfil(x)
        if x.curva is not None:
            return [(m.marca, x.perfil, x.aco, x.comprimento, _antes_da_calandra(x.curva, faces, furos, vazios), x.curva.raio)]
        return [(m.marca, x.perfil, x.aco, x.comprimento, (faces, furos, vazios), 0.0)]
    saida = []
    for k, (parte, p) in enumerate(x.geometria.perfis, 1):
        nome = parte.marca or (m.marca if k == 1 else f"{m.marca}-P{k}")
        corpo, raio = (parte.faces, [(f[:3], f[3:6], *f[6:]) for f in parte.furos], parte.vazios), 0.0
        if id(parte) in x.geometria.curvas:
            curva, *eixos = x.geometria.curvas[id(parte)]
            corpo, raio = _antes_da_calandra(curva, *corpo, *eixos), curva.raio
        saida.append((nome, p.nome, p.aco, p.comprimento, (*corpo, p.massa), raio))
    return saida


def linhas(edificio, criterios=(), f: fb.Fabricacao | None = None) -> list[Linha]:
    """As peças simples da obra, perfis e depois chapas. `f`: a fabricação, se quem chama já a tem."""
    f = f or fb.fabricacao(edificio, criterios)
    perfis: dict[str, list[Linha]] = {}
    partes: dict[int, list] = {}
    donos: dict[object, list[str]] = {}
    for m in f.marcas:
        if isinstance(m.peca, fb.Trelica):
            perfis.setdefault(m.marca, []).append(Linha(m.marca, False, m.peca.tipo, "", m.quantidade, None, [EIXO_A_EIXO], [m.marca]))
            continue
        chapas = [p.chapa.forma for p in m.peca.partes] if isinstance(m.peca, fb.Conjunto) else []
        for parte, c in () if isinstance(m.peca, fb.Conjunto) else m.peca.geometria.chapas:
            chapas.append(c)
            partes.setdefault(id(c), []).append(parte)
        for c in dict.fromkeys(chapas):
            donos.setdefault(c, []).append(m.marca)
        for marca, nome, aco, comprimento, corpo, raio in _perfis_da(m):
            nova = Linha(marca, False, f"{nome}, {_mm(comprimento)} mm", aco, m.quantidade, conjuntos=[m.marca])
            if m.peca.eixo_a_eixo:
                nova.avisos.append(EIXO_A_EIXO)
            else:
                try:
                    nova.peca, nova.avisos = cp.do_perfil(marca, nome, aco, *corpo)
                    if raio:
                        nova.avisos.append(CALANDRAR.format(_mm(raio)))
                except cp.SemNC as e:
                    nova.avisos.append(str(e))
            _juntar(perfis.setdefault(marca, []), nova)
    saida = _com_nomes(perfis)
    usadas = {x.marca for x in saida}
    for c, marca in f.chapas.items():
        nome = marca if marca not in usadas else f"{marca}-CH"
        nova = Linha(nome, True, f"{_mm(c.largura)} × {_mm(c.altura)} × {_mm(c.t)}", c.aco, f.quantas[c], conjuntos=donos.get(c, []))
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
    return saida


def _das_avulsas(edificio, c) -> list:
    """O corpo da chapa que não está em conjunto nenhum, no detalhe lido."""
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


def _juntar(mesmas: list[Linha], nova: Linha) -> None:
    """A mesma peça simples em dois conjuntos soma na quantidade."""
    for x in mesmas:
        if x.descricao == nova.descricao and x.avisos == nova.avisos and _igual(x.peca, nova.peca):
            x.quantidade += nova.quantidade
            x.conjuntos += [c for c in nova.conjuntos if c not in x.conjuntos]
            return
    mesmas.append(nova)


def _nuvem(p: nc.PecaCNC, giro: tuple[bool, bool]) -> dict[tuple, np.ndarray]:
    """Os vértices e os furos por face, com a peça virada de ponta a ponta: com o alto para baixo, com a frente para trás, ou as duas."""
    deitado, de_costas = giro
    trocas = {"o": "u", "u": "o"} if deitado else {}
    if de_costas and p.codigo == "M":
        trocas |= {"v": "h", "h": "v"}
    saida: dict[tuple, list] = {}

    def por(face: str, tipo: str, x: float, y: float) -> None:
        if giro != (False, False) and deitado != de_costas:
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
    return any(na.keys() == nb.keys() and all(len(na[k]) == len(nb[k]) and px._perto(na[k], nb[k]) for k in na)
               for nb in (_nuvem(b, g) for g in _GIROS.get(a.codigo, ((False, False),))))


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


def gravar(escolhidas: Collection[Linha], pasta, formatos: Collection[str] = (NC, DXF), marcar: bool = False, ordem: str = "") -> Gravados:
    """Grava os arquivos em `pasta`, numa subpasta por tipo. `marcar`: a máquina grava a marca na peça. `ordem`: o nome da obra no cabeçalho."""
    r, usados = Gravados(), set()
    for x in escolhidas:
        if x.peca is None:
            continue
        p = replace(x.peca, ordem=ordem, gravacoes=[])
        if marcar and not cp.gravar_marca(p):
            r.sem_marca.append(x.marca)
        nome, k = _arquivo(x.marca), 1
        while nome.lower() in usados:                          # o Windows não distingue maiúsculas
            k += 1
            nome = f"{_arquivo(x.marca)}_{k}"
        usados.add(nome.lower())
        for formato in formatos:
            sub = PASTAS.get((formato, x.chapa))
            if sub is None:
                continue
            destino = Path(pasta) / sub
            destino.mkdir(parents=True, exist_ok=True)
            alvo = destino / (nome + (nc.EXTENSAO if formato == NC else ".dxf"))
            if formato == NC:
                alvo.write_bytes(nc.escrever(p).replace("\n", "\r\n").encode("ascii", "replace"))
            else:
                cnc_dxf.exportar(p, alvo)
            r.arquivos.append(alvo)
    return r
