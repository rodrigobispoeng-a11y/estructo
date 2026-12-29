"""MET.13: a ligação metálica em 3D (VTK): chapas e perfis com a espessura real, parafusos com cabeça e porca e cordões de solda.

`corpos` monta a geometria (numpy, sem Qt) da malha da ligação, com ou sem os deslocamentos; `VistaLigacao` desenha, com as cores do
aproveitamento por peça ou de um campo por nó, e avisa a peça clicada. A navegação é a da vista de elementos finitos.
"""
from __future__ import annotations

from dataclasses import dataclass

import numpy as np
from PySide6.QtCore import Qt, Signal
from PySide6.QtGui import QImage
from vtkmodules.util.numpy_support import numpy_to_vtk
from vtkmodules.vtkCommonCore import reference
from vtkmodules.vtkRenderingCore import vtkRenderer, vtkTextActor

from estructo.aco import ancoragem as anc
from estructo.aco import base_pilar as bp
from estructo.aco import ligacao_mef as lm
from estructo_ui.janelas import cargas_ligacao as cg
from estructo_ui.janelas import concordancia_3d as c3
from estructo_ui.mef import cena
from estructo_ui.mef.vista import LIVRE, VistaMEF, _letra

PERFIS, CHAPAS, PARAFUSOS, SOLDAS, CHUMBADORES, CHAVE, CONCRETO = GRUPOS = (
    "Perfis", "Chapas", "Parafusos", "Soldas", "Chumbadores", "Placa de cisalhamento", "Concreto")
CORES_GRUPO = {PERFIS: (0.62, 0.69, 0.76), CHAPAS: (0.45, 0.68, 0.66), PARAFUSOS: (0.30, 0.33, 0.38), SOLDAS: (0.90, 0.55, 0.20),
               CHUMBADORES: (0.30, 0.33, 0.38), CHAVE: (0.45, 0.68, 0.66), CONCRETO: (0.70, 0.71, 0.70)}
TRANSPARENTES = {CONCRETO: 0.28}          # deixam ver os chumbadores
# faixas do aproveitamento: com folga, em uso, no limite e reprovado
FAIXAS_USO = ((0.6, (0.72, 0.75, 0.78), "até 60 %"), (0.95, (0.30, 0.69, 0.36), "60 a 95 %"), (1.0, (0.96, 0.58, 0.16), "95 a 100 %"),
              (np.inf, (0.83, 0.12, 0.12), "acima de 100 %"))
FORA_DA_CONTA = (0.86, 0.80, 0.67)        # a peça que só aparece no desenho, como a ponta da barra: não tem aproveitamento
NA_BORDA = 2e-4                           # m, da borda da chapa de nó inteira às linhas que são dela
ALEM_DA_LIGACAO = 0.15                    # m de barra à vista depois da chapa de nó
RECUO_DAS_FACES = (0.75, 0.1)              # o do 3D do modelo (`renderer_vtk`): a aresta sai inteira sem a linha avançar
COR_LETRA = (0.10, 0.13, 0.17)
COR_MALHA, COR_REALCE = (0.12, 0.14, 0.17), (0.05, 0.35, 0.95)
COR_SOB = (0.04, 0.78, 0.69)               # a da seleção nas vistas: o azul do realce é o da normal
OPACIDADE_CARGA = 0.45                     # as cargas não escondem a ligação (Eng. Rodrigo, 26/12/2026); a que está sob o cursor fica inteira
CARGA_PX = 7                               # até onde o clique pega a seta da carga


def cor_da_peca(c: Corpo, uso: dict) -> tuple[float, float, float]:
    """A do aproveitamento; o concreto fora da conta fica com a dele, porque se vê através."""
    v = uso.get((c.grupo, c.nome))
    return cor_do_uso(v) if v is not None else CORES_GRUPO[CONCRETO] if c.grupo == CONCRETO else FORA_DA_CONTA


def cor_do_uso(v: float) -> tuple[float, float, float]:
    return next(c for lim, c, _ in FAIXAS_USO if v <= lim + 1e-9)


@dataclass
class Corpo:
    grupo: str
    nome: str
    p: np.ndarray                                           # (n, 3)
    faces: np.ndarray                                       # (m, 4)
    linhas: np.ndarray                                      # (k, 2), o contorno
    malha: np.ndarray                                       # (k, 2), as arestas dos elementos
    no: np.ndarray | None = None                            # nó da malha de cada ponto, para o campo


def _prisma(a: np.ndarray, b: np.ndarray, contorno: np.ndarray) -> tuple[np.ndarray, np.ndarray, np.ndarray]:
    """`contorno` (n, 3), relativo ao eixo, levado de `a` a `b`; n par, para as tampas saírem em quadriláteros."""
    n = len(contorno)
    k = np.arange(n)
    j = (k + 1) % n
    tampas = np.array([(0, i, i + 1, i + 2) for i in range(1, n - 1, 2)]) if n > 3 else np.array([(0, 1, 2, 2)])
    faces = np.concatenate([np.column_stack([k, j, j + n, k + n]), tampas, tampas + n])
    linhas = np.concatenate([np.column_stack([k, j]), np.column_stack([k, j]) + n, np.column_stack([k, k + n])])
    return np.concatenate([a + contorno, b + contorno]), faces, linhas


def _juntar(partes) -> tuple[np.ndarray, np.ndarray, np.ndarray]:
    p, f, ln, n = [], [], [], 0
    for a, b, c in partes:
        p.append(a)
        f.append(b + n)
        ln.append(c + n)
        n += len(a)
    return np.concatenate(p), np.concatenate(f), np.concatenate(ln)


def _ate_a_face(g: lm.Ligacao, nos: np.ndarray, pecas: list[np.ndarray], menos=frozenset()) -> list[np.ndarray]:
    """Quanto cada nó de cada peça anda, só no desenho, para ela parar na face da outra. Na malha as chapas de um perfil encontram-se nos planos
    médios; com a espessura, a alma entraria meia mesa adentro. A que termina no meio de outra recua até a face dela; na quina, em que as duas
    terminam, uma recua e a outra avança e fecha o canto. `menos`: os pares de peças que ficam como estão."""
    r = [np.zeros((len(no), 3)) for no in pecas]

    def lados(i: int, j: int, x0: np.ndarray) -> float:
        """Para que lado de `j` a peça `i` está: 1, -1 ou 0, quando passa para os dois."""
        z = (nos[pecas[i]] - x0) @ g.pecas[j].normal
        return 1.0 if z.min() > -1e-6 else -1.0 if z.max() < 1e-6 else 0.0
    for i, a in enumerate(g.pecas):
        for j in range(i + 1, len(g.pecas)):
            b, comuns = g.pecas[j], np.intersect1d(pecas[i], pecas[j], assume_unique=True)
            # as faces do tubo redondo já se encontram no plano médio
            if (i, j) in menos or not len(comuns) or abs(a.normal @ b.normal) > (0.5 if a.barra and a.barra == b.barra else 0.95):
                continue
            la, lb = lados(i, j, nos[comuns[0]]), lados(j, i, nos[comuns[0]])
            for k, p, o, lado, avanca in ((i, a, b, la, False), (j, b, a, lb, la != 0)):
                if lado:
                    v = o.normal - (o.normal @ p.normal) * p.normal
                    if avanca:
                        anda = -o.t / 2 * np.isin(pecas[k], comuns)
                    else:                                   # os nós a menos de uma espessura acompanham, para nenhum elemento virar do avesso
                        anda = np.clip((o.t - lado * ((nos[pecas[k]] - nos[comuns[0]]) @ o.normal)) / 2, 0.0, o.t / 2)
                    r[k] += lado * anda[:, None] * v / (v @ v)
    return r


def _faces_do_tubo(g: lm.Ligacao, pecas: list[np.ndarray]) -> dict[int, list[tuple[np.ndarray, np.ndarray]]]:
    """Das faces planas do tubo redondo, [(nós comuns com a vizinha, para onde a superfície sai neles)]: na bissetriz, as duas se fecham sem fresta."""
    r: dict[int, list] = {}
    for barra in g.redondos:
        faces = [i for i, p in enumerate(g.pecas) if p.barra == barra]
        for i in faces:
            for j in faces:
                comuns, ni, nj = np.intersect1d(pecas[i], pecas[j]), g.pecas[i].normal, g.pecas[j].normal
                if i != j and len(comuns):
                    nj = nj if ni @ nj > 0 else -nj
                    r.setdefault(i, []).append((comuns, (ni + nj) / (1 + ni @ nj)))
    return r


def corpos(g: lm.Ligacao, nos: np.ndarray, quads: np.ndarray, peca: np.ndarray, u: np.ndarray | None = None, escala: float = 0.0,
           pontas: dict[str, tuple[np.ndarray, np.ndarray]] | None = None) -> list[Corpo]:
    """Tudo o que se vê, em m; `u` (nós, 6) e `escala` dão a deformada; `pontas`, as dos parafusos já achadas, para não repetir a conta."""
    saida = []
    d = np.zeros((len(nos), 6)) if u is None or not escala else escala * u
    biseis = lm.biseis(g)
    encontros, espessuras = c3.achar(g, nos, quads, peca), [p.t for p in g.pecas]
    das_curvas = {tuple(sorted(e.chapas)) for e, _ar in encontros if e.dobra}                 # `c3.recuar` abre o lugar da dobra
    das_pecas = [np.unique(quads[peca == i]) for i in range(len(g.pecas))]
    recuos, dos_tubos = _ate_a_face(g, nos, das_pecas, das_curvas), _faces_do_tubo(g, das_pecas)
    for i, p in enumerate(g.pecas):
        q = quads[peca == i]
        no, inv = np.unique(q, return_inverse=True)
        inv = inv.reshape(q.shape)
        n = len(no)
        h = p.normal * p.t / 2 + lm.no_bisel(nos[no], biseis.get(p.nome, []))      # a ponta inclinada acaba rente à face em que se solda
        for comuns, sai in dos_tubos.get(i, ()):
            h[np.isin(no, comuns)] = sai * p.t / 2
        h = h + np.cross(d[no, 3:], h)
        r = recuos[i] + c3.recuar(encontros, i, no, espessuras)
        x = nos[no] + d[no, :3] + r + np.cross(d[no, 3:], r)
        ar = np.concatenate([inv[:, [k, (k + 1) % 4]] for k in range(4)])
        ar = ar[ar[:, 0] != ar[:, 1]]
        _, idx, cont = np.unique(np.sort(ar, axis=1), axis=0, return_index=True, return_counts=True)
        borda = ar[idx[cont == 1]]
        vistas = borda[~np.any([np.isin(no[borda], comuns).all(axis=1) for comuns, _ in dos_tubos.get(i, ())] or [np.zeros(len(borda), bool)], axis=0)]
        saida.append(Corpo(PERFIS if p.grupo == lm.PERFIL else CHAPAS, p.nome, np.concatenate([x + h, x - h]),
                           np.concatenate([inv, inv[:, ::-1] + n, np.column_stack([borda, borda[:, ::-1] + n])]),
                           np.concatenate([vistas, vistas + n]), np.concatenate([ar[idx], ar[idx] + n]), np.concatenate([no, no])))
        c3.afinar(saida[-1], i, encontros, g, nos, d, n, r)
        c3.arredondar(saida[-1], i, encontros, g, nos, d, n)
    vazio = np.zeros((0, 2), int)
    for b in g.parafusos:
        cabeca, porca = pontas[b.nome] if pontas is not None else lm.pontas_do_parafuso(g, b)
        eixo = (porca - cabeca) / np.linalg.norm(porca - cabeca)
        t1 = np.cross(eixo, np.eye(3)[int(np.argmin(np.abs(eixo)))])
        t1 = t1 / np.linalg.norm(t1)
        t2, db = np.cross(eixo, t1), b.d / 1000

        def contorno(r: float, k: int) -> np.ndarray:
            a = 2 * np.pi * np.arange(k) / k
            return r * (np.cos(a)[:, None] * t1 + np.sin(a)[:, None] * t2)
        perto = [int(np.argmin(((nos - c) ** 2).sum(axis=1))) for c in (cabeca, porca)]
        cabeca, porca = cabeca + d[perto[0], :3], porca + d[perto[1], :3]
        hexagono, fuste = contorno(0.866 * db, 6), contorno(db / 2, 12)
        p, f, ln = _juntar([_prisma(cabeca - eixo * 0.65 * db, cabeca, hexagono), _prisma(porca, porca + eixo * 0.8 * db, hexagono),
                            _prisma(cabeca, porca + eixo * 1.05 * db, fuste)])
        saida.append(Corpo(PARAFUSOS, b.nome, p, f, ln, vazio))
    for c in g.calcos:                                      # não levam força nem têm malha: vão com a chapa que calçam
        fixo = nos[das_pecas[next(i for i, p in enumerate(g.pecas) if p.nome == c.entre[1])]]
        anda = d[das_pecas[next(i for i, p in enumerate(g.pecas) if p.nome == c.entre[1])]]
        contorno, h = c.peca.poligonos[0], c.peca.normal * c.peca.t / 2
        contorno = contorno + anda[[int(np.argmin(((fixo - x) ** 2).sum(axis=1))) for x in contorno], :3]
        p, f, ln = _prisma(-h, h, contorno)
        saida.append(Corpo(CHAPAS, c.peca.nome, p, f, ln, vazio))
    if g.base is not None:
        saida += _corpos_da_base(g.base)
    for s in g.soldas:
        de, na = g.peca(s.de), g.peca(s.na)
        a, b = np.asarray(s.a, float), np.asarray(s.b, float)
        perto = [int(np.argmin(((nos - c) ** 2).sum(axis=1))) for c in (a, b)]
        perna, c = s.perna / 1000, lm.canto(g, s)
        # do meio da borda, no plano da peça, até a face da outra; e pela face até onde a da peça a encontra: a raiz do cordão
        base = c.sai * (na.t / 2 - float(c.fora @ (a - na.poligonos[0][0]))) / float(c.sai @ c.fora)
        o = base + c.ao_lado * (0.0 if lm.de_borda(g, s) else de.t / 2 / np.sin(np.radians(c.diedro)))          # a peça deitada solda-se na ponta
        p, f, ln = _prisma(a + d[perto[0], :3], b + d[perto[1], :3], np.array([o, o + c.ao_lado * perna, o + c.sai * perna]))
        saida.append(Corpo(SOLDAS, s.nome, p, f, ln, vazio))
    if g.inteiras:
        saida = _inteirar(g, saida, nos, d)
    return saida


def _solido(contorno, furos, ponto, z0: float, z1: float) -> tuple[np.ndarray, np.ndarray, np.ndarray]:
    from estructo.geometria.pecas_de_aco import _malha
    p, tri, ar = _malha([(contorno, furos, ponto, z0, z1)])
    tri = np.array(tri)
    return np.array(p, float), tri[:, [0, 1, 2, 2]], np.array(ar)


def _inteirar(g: lm.Ligacao, saida: list[Corpo], nos: np.ndarray, d: np.ndarray) -> list[Corpo]:
    """MET.20r: a chapa de nó como se fabrica, com a ponta das barras. A análise a corta onde a força entra e põe ali uma faixa; no desenho, em vez da faixa, vai o resto da
    chapa, que acompanha a ponta da barra sem se deformar. As bordas do corte saem, e a chapa se vê como uma só."""
    from estructo.modelo.perfis_metalicos import catalogo, contorno, vazio
    cat, faixas = catalogo(), {b.faixa for b in g.presas.values()}
    saida = [c for c in saida if c.grupo != CHAPAS or c.nome not in faixas]
    for nome, inteira in g.inteiras.items():
        c = next(c for c in saida if (c.grupo, c.nome) == (CHAPAS, nome))
        c.faces, c.linhas = _sem_o_corte(inteira, nos[c.no], c.faces, c.linhas)
    for nome, b in g.presas.items():
        fim = next(e for e in g.extremos if e.barra == nome).origem
        m = d[int(np.argmin(((nos - fim) ** 2).sum(axis=1)))]
        leva = lambda x, fim=fim, m=m: x + m[:3] + np.cross(m[3:], x - fim)  # noqa: E731
        inteira = g.inteiras[next(n for n in g.inteiras if b.faixa.startswith(f"{n},"))]
        n, o = inteira.normal, inteira.poligonos[0][0]
        e1 = np.cross(n, [1.0, 0.0, 0.0] if abs(n[0]) < 0.7 else [0.0, 1.0, 0.0])
        e1 /= np.linalg.norm(e1)
        e2 = np.cross(n, e1)
        for q in b.alem:
            p, f, ln = _solido([(float((x - o) @ e1), float((x - o) @ e2)) for x in q], [], lambda x, y, z, o=o, e1=e1, e2=e2, n=n: o + x * e1 + y * e2 + z * n, -inteira.t / 2, inteira.t / 2)
            f, ln = _sem_o_corte(inteira, p, f, ln)
            saida.append(Corpo(CHAPAS, b.faixa, leva(p), f, ln, np.zeros((0, 2), int)))
        if b.perfil in cat:
            furo = vazio(cat[b.perfil])
            p, f, ln = _solido(contorno(cat[b.perfil]), [furo] if furo else [], lambda x, y, z, b=b: b.origem + x * b.u + y * b.v + z * b.d, 0.0, b.presa + ALEM_DA_LIGACAO)
            saida.append(Corpo(PERFIS, nome, leva(p), f, ln, np.zeros((0, 2), int)))
    return saida


def _sem_o_corte(inteira: lm.Peca, p: np.ndarray, faces: np.ndarray, linhas: np.ndarray) -> tuple[np.ndarray, np.ndarray]:
    """As faces e as linhas de uma parte da chapa, com os pontos `p` ainda sem deformar, sem as laterais e as arestas que não são borda da chapa inteira."""
    C, n = np.asarray(inteira.poligonos[0], float), inteira.normal
    p = p - ((p - C[0]) @ n)[:, None] * n
    lado = np.roll(C, -1, axis=0) - C

    def na_borda(x: np.ndarray) -> np.ndarray:
        s = np.clip(((x[:, None] - C) * lado).sum(axis=2) / (lado * lado).sum(axis=1), 0.0, 1.0)
        return np.linalg.norm(x[:, None] - C - s[..., None] * lado, axis=2).min(axis=1) < NA_BORDA
    q = p[faces]
    lateral = np.linalg.norm(np.cross(q[:, 1] - q[:, 0], q[:, 2] - q[:, 0]), axis=1) + np.linalg.norm(np.cross(q[:, 2] - q[:, 0], q[:, 3] - q[:, 0]), axis=1) < 1e-10
    return faces[~lateral | na_borda((q.min(axis=1) + q.max(axis=1)) / 2)], linhas[na_borda(p[linhas].mean(axis=1))]


def _caixa(lo, hi, grupo: str, nome: str) -> Corpo:
    (x0, y0, z0), (x1, y1, z1) = lo, hi
    p, f, ln = _prisma(np.array([0, 0, z0]), np.array([0, 0, z1]), np.array([(x0, y0, 0), (x1, y0, 0), (x1, y1, 0), (x0, y1, 0)], float))
    return Corpo(grupo, nome, p, f, ln, np.zeros((0, 2), int))


def _gancho(c: bp.Chumbador, z0: float, d: float) -> list:
    """A dobra de 180° do J, virada para o eixo do pilar para não furar a face do bloco, e a ponta reta de 4 diâmetros."""
    r, para = (c.ancoragem.pino / 1000 + d) / 2, -np.array([c.centro[0], c.centro[1], 0.0])
    n = np.linalg.norm(para)
    u, z = para / n if n > 1e-6 else np.array([1.0, 0.0, 0.0]), np.array([0.0, 0.0, 1.0])
    a = np.linspace(0, np.pi, 9)
    eixo = c.centro + z0 * z + r * ((1 - np.cos(a))[:, None] * u - np.sin(a)[:, None] * z)
    pontos = [*eixo, eixo[-1] + 4 * d * z]
    b = 2 * np.pi * np.arange(12) / 12
    saida = []
    for p, q in zip(pontos, pontos[1:]):
        t = (q - p) / np.linalg.norm(q - p)
        v = np.cross(z, u)
        saida.append(_prisma(p, q, d / 2 * (np.cos(b)[:, None] * v + np.sin(b)[:, None] * np.cross(t, v))))
    return saida


def _corpos_da_base(b: bp.Base) -> list[Corpo]:
    """Bloco, argamassa, chumbadores com a ponta do tipo deles e a placa de cisalhamento; não acompanham a deformada."""
    en, z = b.argamassa / 1000, np.array([0.0, 0.0, 1.0])
    visto, vizinhas = b.a_vista()
    x0, x1, y0, y1 = (v / 1000 for v in visto)
    g0, g1, g2, g3 = (v / 1000 for v in b.faces(b.argamassa / 2))
    s = [_caixa((x0, y0, -en - b.altura / 1000), (x1, y1, -en), CONCRETO, "Bloco"), _caixa((g0, g2, -en), (g1, g3, 0.0), CONCRETO, "Argamassa")]
    vazio = np.zeros((0, 2), int)
    for c in b.chumbadores:
        (larg, ta), d = c.arruela, c.d / 1000

        def disco(r: float, k: int, fase: float = 0.0) -> np.ndarray:
            a = 2 * np.pi * np.arange(k) / k + fase
            return r * np.column_stack([np.cos(a), np.sin(a), 0 * a])
        topo, pe, ta = b.t / 1000, -en - c.embutimento / 1000, ta / 1000
        lado = disco(larg / 2000 * 2 ** 0.5, 4, np.pi / 4)
        tipo, fuste = c.ancoragem.tipo if c.ancoragem else anc.NBR8800, disco(d / 2, 12)
        if tipo in (anc.PARABOLT, anc.QUIMICO):
            lado = disco(larg / 2000, 20)
        baixo = pe if tipo != anc.GANCHO else pe + d + c.ancoragem.pino / 2000
        partes = [(topo, topo + ta, lado), (topo + ta, topo + ta + d, disco(0.866 * d, 6)), (baixo, topo + ta + 1.6 * d, fuste)]
        if tipo == anc.NBR8800:
            partes += [(pe + 0.5 * d, pe + 1.5 * d, disco(0.866 * d, 6)), (pe + 1.5 * d, pe + 1.5 * d + ta, lado)]
        elif tipo == anc.QUIMICO:
            partes.append((pe, -en, disco(c.furo / 2000, 20)))                            # o furo cheio de resina
        elif tipo == anc.PARABOLT:
            partes += [(pe + 0.2 * d, pe + 1.8 * d, disco(0.58 * d, 12)), (pe - 0.8 * d, pe + 0.2 * d, disco(0.56 * d, 12))]       # luva de expansão e cone
        prismas = [_prisma(c.centro + a * z, c.centro + e * z, contorno) for a, e, contorno in partes]
        if tipo == anc.GANCHO:
            prismas += _gancho(c, baixo, d)
        p, f, ln = _juntar(prismas)
        s.append(Corpo(CHUMBADORES, c.nome, p, f, ln, vazio))
    for q in vizinhas:                                      # só o lugar delas: a placa e a cabeça dos chumbadores
        chao = lambda pts: np.column_stack([np.asarray(pts) / 1000, np.zeros(len(pts))])  # noqa: E731
        a = 2 * np.pi * np.arange(12) / 12
        cabeca = 0.015 * np.column_stack([np.cos(a), np.sin(a), 0 * a])
        p, f, ln = _juntar([_prisma(-en * z, b.t / 1000 * z, chao(q.placa)), *(_prisma(c + b.t / 1000 * z, c + (b.t / 1000 + 0.05) * z, cabeca) for c in chao(q.chumbadores))])
        s.append(Corpo(CONCRETO, f"Base de {q.nome}, ao lado", p, f, ln, vazio))
    if b.chave is not None:
        t, w = b.chave.t / 2000, b.chave.largura / 2000
        s.append(_caixa((-t, -w, -b.chave.altura / 1000), (t, w, 0.0), CHAVE, bp.CHAVES[0]))
        if b.chave.cruz:
            s.append(_caixa((-w, -t, -b.chave.altura / 1000), (w, t, 0.0), CHAVE, bp.CHAVES[1]))
    return s


def corpo_da_pressao(g: lm.Ligacao, nos: np.ndarray, quads: np.ndarray, peca: np.ndarray) -> Corpo:
    """O pé da placa de base, para pintar nele a pressão no concreto; vai ligeiramente acima da argamassa."""
    q = quads[peca == next(i for i, p in enumerate(g.pecas) if p.nome == g.base.placa)]
    no, inv = np.unique(q, return_inverse=True)
    inv = inv.reshape(q.shape)
    ar = np.sort(np.concatenate([inv[:, [k, (k + 1) % 4]] for k in range(4)]), axis=1)
    ar, cont = np.unique(ar[ar[:, 0] != ar[:, 1]], axis=0, return_counts=True)
    return Corpo(CONCRETO, "Pressão no concreto", nos[no] * [1, 1, 0] + [0, 0, 0.0005], inv, ar[cont == 1], ar, no)


def valores_nos_nos(nos: int, quads: np.ndarray, peca: np.ndarray, v: np.ndarray) -> dict[int, np.ndarray]:
    """Valores dos elementos levados aos nós, peça a peça (a tensão da alma não se mistura com a da mesa)."""
    r = {}
    for i in np.unique(peca):
        q, x = quads[peca == i], v[peca == i]
        soma = np.bincount(q.ravel(), np.repeat(x, 4), nos)
        r[int(i)] = soma / np.maximum(np.bincount(q.ravel(), minlength=nos), 1)
    return r


def com_etiqueta(lista: list[Corpo], textos) -> list[Corpo]:
    """Os parafusos e chumbadores com texto em `textos`. Uma barra pode ter o nome de um deles (B1)."""
    return [c for c in lista if c.grupo in (PARAFUSOS, CHUMBADORES) and c.nome in textos]


class VistaLigacao(VistaMEF):
    pecaClicada = Signal(str, str)                          # grupo, nome
    cargaClicada = Signal(object, float, float)             # a `cg.Carga` e o pixel do clique, na janela do VTK

    def __init__(self, parent=None) -> None:
        super().__init__(LIVRE, parent)
        self.ren.SetBackground(0.93, 0.95, 0.97)
        self.ren.SetBackground2(0.80, 0.85, 0.90)
        self.setMinimumSize(380, 300)
        self.setObjectName("vistaLigacao")
        self.lista: list[Corpo] = []
        self._clicaveis: list[Corpo] = []
        self.escolhida: tuple[str, str] | None = None
        self._tri = (np.zeros((0, 3, 3)), np.zeros(0, int))
        self.cargas: list[cg.Carga] = []
        self.sob: cg.Carga | None = None                    # a carga debaixo do cursor ou a que se está mudando
        self.mudando = False                                # com o campo aberto, o destaque não segue o cursor
        self.ren_cargas = vtkRenderer()                     # camada de cima, com a mesma câmera: as setas não somem dentro das chapas
        self.ren_cargas.SetLayer(1)
        self.ren_cargas.InteractiveOff()
        self.ren_cargas.SetActiveCamera(self.ren.GetActiveCamera())
        self.janela.SetNumberOfLayers(max(2, self.janela.GetNumberOfLayers()))
        self.janela.AddRenderer(self.ren_cargas)
        self._titulo_cargas = vtkTextActor()
        _letra(self._titulo_cargas.GetTextProperty(), 15, COR_LETRA)
        self._titulo_cargas.SetPosition(14, 12)
        self._titulo_cargas.VisibilityOff()
        self.ren_cargas.AddViewProp(self._titulo_cargas)

    # ------------------------------------------------------------------ desenho
    def mostrar(self, lista: list[Corpo], uso: dict[tuple[str, str], float] | None = None, campo: dict[str, np.ndarray] | None = None,
                titulo: str = "", malha: bool = False, maximo: float | None = None) -> None:
        """`uso`: aproveitamento por (grupo, nome), em faixas de cor. `campo`: por nome de peça, um valor por nó da malha; a escala
        vai de zero a `maximo` ou ao maior valor."""
        self.lista = lista
        self._xyz = np.concatenate([c.p for c in lista]) if lista else np.zeros((0, 3))
        self._tirar_legenda()
        com_campo = [c for c in lista if campo is not None and c.no is not None and c.nome in campo]
        outros = [c for c in lista if campo is None or c.no is None or c.nome not in campo]
        for grupo in GRUPOS:
            # a chapa fora da análise vai no cinza dos perfis entre as coloridas: o verde das chapas parece um valor da escala
            self._corpos_lisos(grupo, [c for c in outros if (PERFIS if campo is not None and c.grupo == CHAPAS else c.grupo) == grupo], uso)
        self._campo_nas_pecas(com_campo, campo, titulo, maximo)
        if uso is not None:
            self._legenda_do_uso(any(cor_da_peca(c, uso) == FORA_DA_CONTA for c in lista))
        self._linhas("contornos", lista, "linhas", 1.2)
        self._linhas("malha", lista if malha else [], "malha", 1.0)
        lista = [c for c in lista if c.grupo not in TRANSPARENTES] or lista            # o clique passa pelo concreto
        self._clicaveis, q = lista, [c.p[c.faces] for c in lista]
        tri = [np.concatenate([x[:, [0, 1, 2]], x[:, [0, 2, 3]]]) for x in q]
        dono = [np.full(len(x), i) for i, x in enumerate(tri)]
        self._tri = (np.concatenate(tri), np.concatenate(dono)) if tri else (np.zeros((0, 3, 3)), np.zeros(0, int))
        self._realce()
        self.pedir_desenho()

    def _corpos_lisos(self, grupo: str, lista: list[Corpo], uso) -> None:
        if not lista:
            self.ocultar(grupo)
            return
        p, f, _ = _juntar([(c.p, c.faces, c.linhas) for c in lista])
        pd = cena.poli(p, faces=f)
        a = self._ator(grupo, pd, CORES_GRUPO[grupo], opacidade=TRANSPARENTES.get(grupo, 1.0), luz=True)
        m = a.GetMapper()
        m.SetRelativeCoincidentTopologyPolygonOffsetParameters(*RECUO_DAS_FACES)
        m.ScalarVisibilityOff()
        if uso is not None:
            cor = np.concatenate([np.tile(np.array(cor_da_peca(c, uso)) * 255, (len(c.faces), 1)) for c in lista])
            pd.GetCellData().SetScalars(numpy_to_vtk(cor.astype(np.uint8), deep=True))
            m.SetScalarModeToUseCellData()
            m.SetColorModeToDefault()
            m.ScalarVisibilityOn()

    def _campo_nas_pecas(self, lista: list[Corpo], campo, titulo: str, maximo: float | None) -> None:
        if not lista:
            self.ocultar("campo")
            return
        p, f, _ = _juntar([(c.p, c.faces, c.linhas) for c in lista])
        v = np.concatenate([campo[c.nome][c.no] for c in lista])
        pd = cena.poli(p, faces=f)
        cena.por_valores(pd, v)
        a = self._ator("campo", pd, (1, 1, 1), luz=True)
        hi = maximo or max(float(v.max()), 1e-6)
        m = a.GetMapper()
        m.SetRelativeCoincidentTopologyPolygonOffsetParameters(*RECUO_DAS_FACES)
        m.SetScalarModeToUsePointData()
        m.SetColorModeToMapScalars()
        m.InterpolateScalarsBeforeMappingOn()
        m.SetLookupTable(self._lut(0.0, hi))
        m.SetScalarRange(0.0, hi)
        m.ScalarVisibilityOn()
        self._legenda(0.0, hi, titulo, 0 if hi >= 100 else 2 if hi >= 1 else 3)
        self._letras_escuras()

    def _letras_escuras(self) -> None:
        for a in self._legenda_atores:
            if hasattr(a, "GetTextProperty"):
                a.GetTextProperty().SetColor(*COR_LETRA)

    def _legenda_do_uso(self, ha_fora: bool) -> None:
        """As faixas do aproveitamento, embaixo à direita: quadrado da cor e texto; a peça fora da conta, só quando há."""
        from vtkmodules.vtkRenderingCore import vtkActor2D, vtkCoordinate, vtkPolyDataMapper2D, vtkTextActor
        x0, x1, y0, passo = 0.955, 0.98, 0.04, 0.05
        for i, (cor, texto) in enumerate([*([(FORA_DA_CONTA, "fora da conta")] if ha_fora else []), *((cor, texto) for _, cor, texto in FAIXAS_USO)]):
            y = y0 + passo * i
            m = vtkPolyDataMapper2D()
            m.SetInputData(cena.poli(np.array([(x0, y, 0), (x1, y, 0), (x1, y + 0.8 * passo, 0), (x0, y + 0.8 * passo, 0)]), faces=np.array([[0, 1, 2, 3]])))
            c = vtkCoordinate()
            c.SetCoordinateSystemToNormalizedViewport()
            m.SetTransformCoordinate(c)
            q = vtkActor2D()
            q.SetMapper(m)
            q.GetProperty().SetColor(*cor)
            t = vtkTextActor()
            t.SetInput(texto)
            tp = t.GetTextProperty()
            _letra(tp, 13, COR_LETRA)
            tp.SetJustificationToRight()
            tp.SetVerticalJustificationToCentered()
            t.GetPositionCoordinate().SetCoordinateSystemToNormalizedViewport()
            t.SetPosition(x0 - 0.008, y + 0.4 * passo)
            for ator in (q, t):
                self.ren.AddViewProp(ator)
                self._legenda_atores.append(ator)

    def escrever(self, textos: dict[str, str]) -> None:
        """Um texto ao lado de cada parafuso dado. O chumbador diz que é um: a barra do contraventamento também pode se chamar B1."""
        ps = com_etiqueta(self.lista, textos)
        a = self._textos("rotulos", cena.com_textos(np.array([c.p[:12].mean(axis=0) for c in ps]).reshape(-1, 3), [f" {'Chumbador ' if c.grupo == CHUMBADORES else ''}{textos[c.nome]} " for c in ps]),
                         COR_LETRA, 15)
        tp = a.GetMapper().GetLabelTextProperty()
        tp.SetBackgroundColor(1.0, 1.0, 1.0)
        tp.SetBackgroundOpacity(0.85)
        self.pedir_desenho()

    def mostrar_cargas(self, lista: list[cg.Carga], valor=None, titulo: str = "") -> None:
        """As setas e os arcos por cima das peças; `valor(carga)` dá o texto de cada uma, e `titulo` vai no canto, também no memorial."""
        self.cargas = lista
        self._por_sob(next((c for c in lista if self.sob and (c.barra, c.esforco, c.tipo) == (self.sob.barra, self.sob.esforco, self.sob.tipo)), None))
        self._titulo_cargas.SetInput(titulo)
        self._titulo_cargas.SetVisibility(bool(lista and titulo))
        for tipo in cg.TIPOS:
            deste = [c for c in lista if c.tipo == tipo]
            nomes = f"cargas {tipo}", f"cargas {tipo} t"
            if not deste:
                self.ocultar(*nomes)
                continue
            p, f, _ = _juntar([(c.p, c.faces, c.faces[:, :2]) for c in deste])
            self._saem_de[nomes[1]] = np.array([c.corte for c in deste])
            seta = self._ator(nomes[0], cena.poli(p, faces=f), cg.CORES[tipo], opacidade=OPACIDADE_CARGA, luz=True)
            seta.GetProperty().BackfaceCullingOn()          # transparente, o lado de trás do tubo escureceria a seta
            textos = self._textos(nomes[1], cena.com_textos([c.texto for c in deste], [f" {valor(c) if valor else c.esforco} " for c in deste]), cg.CORES[tipo], 13)
            tp = textos.GetMapper().GetLabelTextProperty()
            tp.SetBackgroundColor(1.0, 1.0, 1.0)
            tp.SetBackgroundOpacity(0.6)
            self._por_cima(seta, textos)
        self.pedir_desenho()

    def _por_cima(self, *atores) -> None:
        for a in atores:
            if not self.ren_cargas.HasViewProp(a):
                self.ren.RemoveViewProp(a)
                self.ren_cargas.AddViewProp(a)

    def carga_em(self, x: float, y: float) -> cg.Carga | None:
        """A carga cuja seta, arco ou valor está sob o pixel. As reações não: não são dadas, saem da análise."""
        perto = []
        for tipo in cg.TIPOS:
            deste = [c for c in self.cargas if c.tipo == tipo]
            if tipo == cg.REACAO or not deste:
                continue
            nome = f"cargas {tipo} t"
            onde, (_, textos) = self._atores[nome].GetMapper().GetInput(), self._escritos[nome]
            alto = self._atores[nome].GetMapper().GetLabelTextProperty().GetFontSize()
            for n, k in enumerate(self._ficaram.get(nome, ())):
                if n < onde.GetNumberOfPoints():
                    a, b = self.na_janela(onde.GetPoint(n))[0]
                    if a <= x <= a + 7.2 * len(textos[k]) and b - 4 <= y <= b + alto + 3:
                        return deste[k]
            for c in deste:
                q = self.na_janela(c.p).reshape(-1, cg.LADOS, 2)
                eixo = q.mean(axis=1)
                a, d = eixo[:-1], np.diff(eixo, axis=0)
                t = np.clip(((np.array([x, y]) - a) * d).sum(axis=1) / np.maximum((d * d).sum(axis=1), 1e-12), 0, 1)
                grossura = np.linalg.norm(q - eixo[:, None], axis=2).max(axis=1)
                fora = np.linalg.norm(a + t[:, None] * d - (x, y), axis=1) - (1 - t) * grossura[:-1] - t * grossura[1:]
                perto.append((float(fora.min()), len(perto), c))
        fora, _, c = min(perto, default=(np.inf, 0, None))
        return c if fora <= CARGA_PX else None

    def destacar(self, barra: str = "", esforco: str = "") -> None:
        """A carga que se está mudando; nenhuma, se ela está em zero ou sem argumentos."""
        self.mudando = bool(barra)
        self._por_sob(next((c for c in self.cargas if (c.barra, c.esforco) == (barra, esforco) and c.tipo != cg.REACAO), None))
        self.pedir_desenho()

    def _por_sob(self, c: cg.Carga | None) -> None:
        self.sob = c
        if c is None:
            self.ocultar("carga sob")
        else:
            self._por_cima(self._ator("carga sob", cena.poli(c.p, faces=c.faces), COR_SOB, luz=True))

    TEXTOS_FIXOS = tuple(f"cargas {t} t" for t in cg.TIPOS)
    ORDEM_TEXTOS = (*TEXTOS_FIXOS, *VistaMEF.ORDEM_TEXTOS)

    def _profundidade(self) -> None:
        """As cargas saem das peças: sem elas na conta, a câmera cortaria as pontas."""
        p = np.concatenate([self._xyz, *(c.p for c in self.cargas)])
        if not len(p):
            super()._profundidade()
            return
        lo, hi = p.min(axis=0), p.max(axis=0)
        self.ren.ResetCameraClippingRange([v for k in range(3) for v in (lo[k], hi[k])])

    def _linhas(self, nome: str, lista: list[Corpo], qual: str, largura: float) -> None:
        if not lista:
            self.ocultar(nome)
            return
        p, ln, _ = _juntar([(c.p, getattr(c, qual), c.linhas) for c in lista])
        a = self._ator(nome, cena.poli(p, ln), COR_MALHA, largura, 0.8 if qual == "linhas" else 0.45, frente=True)
        self._so_as_da_frente(a)

    @staticmethod
    def _so_as_da_frente(ator) -> None:
        """Tira da linha o avanço, que cresce com a inclinação dela: com ele, a aresta de trás de uma chapa fina aparecia através da chapa."""
        m = ator.GetMapper()
        fator, unidades = reference(0.0), reference(0.0)
        m.GetResolveCoincidentTopologyLineOffsetParameters(fator, unidades)
        m.SetRelativeCoincidentTopologyLineOffsetParameters(-float(fator), -float(unidades))

    def _realce(self) -> None:
        cs = [(c.p, c.linhas, c.linhas) for c in self.lista if (c.grupo, c.nome) == self.escolhida]
        if not cs:
            self.ocultar("realce")
        else:
            self._ator("realce", cena.poli(*_juntar(cs)[:2]), COR_REALCE, 4.0, frente=True)

    def escolher(self, grupo: str, nome: str) -> None:
        self.escolhida = (grupo, nome) if nome else None
        self._realce()
        self.pedir_desenho()

    # ------------------------------------------------------------------ gestos
    def peca_em(self, x: float, y: float) -> tuple[str, str] | None:
        """A peça mais perto da câmera sob o pixel (Möller e Trumbore)."""
        t, dono = self._tri
        if not len(t):
            return None
        o, d = self.raio(x, y)
        e1, e2 = t[:, 1] - t[:, 0], t[:, 2] - t[:, 0]
        h = np.cross(d, e2)
        det = (e1 * h).sum(axis=1)
        inv = 1 / np.where(np.abs(det) < 1e-14, np.inf, det)
        s = o - t[:, 0]
        a = (s * h).sum(axis=1) * inv
        q = np.cross(s, e1)
        b = (q @ d) * inv
        dist = (e2 * q).sum(axis=1) * inv
        ok = (np.abs(det) > 1e-14) & (a >= 0) & (b >= 0) & (a + b <= 1) & (dist > 0)
        if not ok.any():
            return None
        c = self._clicaveis[dono[np.flatnonzero(ok)[int(np.argmin(dist[ok]))]]]
        return c.grupo, c.nome

    def _clicar(self, x: float, y: float, somar: bool, duplo: bool) -> None:
        if (c := self.carga_em(x, y)) is not None:
            self.cargaClicada.emit(c, x, y)
        else:
            self.pecaClicada.emit(*(self.peca_em(x, y) or ("", "")))

    def _passar(self, x: float, y: float, reto: bool) -> None:
        c = self.sob if self.mudando else self.carga_em(x, y)
        if c is not self.sob:
            self._por_sob(c)
            alvo = self.interator or self
            alvo.setCursor(Qt.CursorShape.IBeamCursor if c else Qt.CursorShape.ArrowCursor)
            self.pedir_desenho()

    def terminar(self) -> None:
        pass

    def enquadrar(self) -> None:
        if not len(self._xyz):
            return
        p = np.concatenate([self._xyz, *(c.p for c in self.cargas)])
        lo, hi = p.min(axis=0), p.max(axis=0)
        self.ren.ResetCamera([v for k in range(3) for v in (lo[k], hi[k])])
        self.ren.GetActiveCamera().Zoom(0.95 if any(c.grupo == CONCRETO for c in self.lista) else 1.08)      # os cantos do bloco cabem na tela
        self.pedir_desenho()

    def olhar_de(self, d: tuple[float, float, float] | None) -> None:
        """A câmera na direção `d` do modelo; sem ela, na de partida."""
        self.vista_inicial()
        if d is not None:
            cam = self.ren.GetActiveCamera()
            cam.SetPosition(*(np.array(cam.GetFocalPoint()) + 10.0 * np.array(d)))
            cam.SetViewUp(0, 0, 1)
            self.enquadrar()

    def cabem(self) -> bool:
        """As cargas e as reações estão inteiras na vista."""
        if not self.cargas:
            return True
        q = self.na_janela(np.concatenate([c.p for c in self.cargas]))
        return bool((q >= 0).all() and (q <= self.janela.GetSize()).all())

    def caber(self) -> None:
        """Afasta a vista só se alguma ficou de fora."""
        if not self.fechada and not self.cabem():
            self.enquadrar()

    def girar(self, graus: float) -> None:
        """A câmera anda em volta da ligação, para a direita da tela."""
        self.ren.GetActiveCamera().Azimuth(graus)

    # ------------------------------------------------------------------ memorial
    def imagem_do_memorial(self, w: int, h: int) -> QImage:
        if self.na_tela:
            return self.imagem()
        antes = self.janela.GetSize()
        self.janela.SetSize(w, h)
        img = self.imagem()
        self.janela.SetSize(*antes)
        return img
