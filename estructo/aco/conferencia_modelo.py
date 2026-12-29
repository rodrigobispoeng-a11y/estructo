"""Conferência do próprio modelo de aço (AS.1): choques, peças repetidas, peças sem ligação e parafusos que não se montam. Sem Qt.

Confere os sólidos que a vista 3D mostra: perfis com os cortes e recortes das ligações, chapas com os furos e parafusos com cabeça, haste e
porca. Duas peças que só se encostam não se chocam: conta a parte em comum com espessura média (2·V/A) a partir de `TOLERANCIA`.

As distâncias dos furos são as da NBR 8800:2024, 6.3.9 (entre centros) e 6.3.11 (à borda). O espaço da chave não está na norma: é a hipótese
D-3480. O encontro sem ligação lançada não é erro de cálculo, e por isso tem grupo próprio (D-3481). Nada aqui verifica resistência.
"""
from __future__ import annotations

import math
from collections import Counter, defaultdict
from collections.abc import Iterable
from dataclasses import dataclass, field, replace

import numpy as np

from estructo.aco import ligacoes as lg
from estructo.geometria import pecas_de_aco as pa
from estructo.modelo import ligacoes_modelo as lgm
from estructo.modelo import pecas_soldadas as ps
from estructo.modelo import perfis_metalicos as pf
from estructo.modelo.pecas_detalhadas import CHUMBADOR

CHOQUE, REPETIDA = "Choque", "Peça repetida"
SOLTA, SEM_LIGACAO, SEM_CONTATO = "Peça solta", "Encontro sem ligação", "Solda sem contato"
PEGA, BORDA, ESPACAMENTO, CHAVE = "Parafuso sem pega", "Furo perto da borda", "Furos próximos", "Sem espaço para montar"
TIPOS = (REPETIDA, CHOQUE, PEGA, BORDA, ESPACAMENTO, CHAVE, SEM_CONTATO, SOLTA, SEM_LIGACAO)
PLURAL = {CHOQUE: "Choques", REPETIDA: "Peças repetidas", PEGA: "Parafusos sem pega", BORDA: "Furos perto da borda", ESPACAMENTO: "Pares de furos próximos",
          CHAVE: "Parafusos sem espaço para montar", SEM_CONTATO: "Soldas sem contato", SOLTA: "Peças soltas", SEM_LIGACAO: "Encontros sem ligação"}
EXPLICA = {
    CHOQUE: "Duas peças ocupam o mesmo lugar.",
    REPETIDA: "Peças iguais, uma em cima da outra: a lista de material conta as duas.",
    PEGA: "O parafuso não prende duas peças, ou é curto para a espessura, ou o furo ficou fora das peças.",
    BORDA: "O centro do furo está a menos da borda que a NBR 8800, 6.3.11, permite.",
    ESPACAMENTO: "Centros a menos de 2,7 diâmetros, o mínimo da NBR 8800, 6.3.9.",
    CHAVE: "O parafuso não entra ou a chave não gira em nenhum dos lados.",
    SEM_CONTATO: "As peças soldadas não se encostam.",
    SOLTA: "Nada solda nem parafusa a peça, e ela não encosta em nenhuma outra.",
    SEM_LIGACAO: "As peças se encontram sem solda nem parafuso no modelo. A prancha usa a ligação típica dos critérios, quando há uma para o encontro.",
}
TOLERANCIA = 1.0                 # mm, espessura média do que duas peças têm em comum
DA_CHAPA_FINA = 0.45             # ou esta parte da espessura média da mais fina, quando dá menos
IGUAL = 0.90                     # parte do volume em comum a partir da qual as peças são a mesma
FOLGA_DO_ENCONTRO = 0.05         # m, da ponta do perfil à peça em que ele chega
LAJE = "Laje"
INCLINADA = (0.17, 0.95)          # seno do ângulo com a horizontal, de 10° a 72°: a barra que cruza a laje (D-3482)
PE_DO_PILAR = 0.10               # m, a placa e o graute do pilar lido de um arquivo, dentro da fundação (D-3482)
ENCOSTA = 0.005                  # m
ALCANCE = 0.35                   # m, da ponta do perfil às chapas e parafusos da ligação dela (ou 1,5 vez a altura do perfil)
MESMO_FURO = 0.002               # m
CHAPA_NO_CASO = 1.5              # m: a peça lida até este tamanho se desenha com o parafuso
NA_COSTURA = 2e-4                # m, entre os cantos de duas faces vizinhas do arquivo que são o mesmo
EM_VOLTA = 12                    # retas em volta do parafuso lido de um arquivo: a pega é o que elas atravessam, fora do furo (D-3483)
NO_ANEL = 0.80                   # diâmetros, do eixo a elas: o furo redondo e a largura do oblongo ficam dentro, a borda mínima, fora
ANTES_DA_CABECA = 0.003          # m, até onde a peça pode passar da face de apoio da cabeça e ainda ser presa


def raio_da_chave(d: float) -> float:
    """mm, do eixo do parafuso ao obstáculo mais próximo (D-3480): soquete de três diâmetros e 3 mm de folga."""
    return 1.5 * d + 3.0


@dataclass(frozen=True)
class Caso:
    tipo: str
    pecas: tuple[str, ...]                           # ids
    nomes: tuple[str, ...]
    texto: str                                       # o que foi medido
    ponto: tuple[float, float, float]                # m
    medida: float = 0.0                              # mm, quanto passa do limite; serve para ordenar e para saber se piorou
    linhas: tuple = field(default=(), compare=False)         # m, as arestas do que as peças têm em comum: ((x, y, z), (x, y, z))
    todos: tuple = field(default=(), compare=False)          # mm, por lugar: (medida, distância do ponto à referência de cada peça...)
    lugares: int = 1                                 # em quantos pontos as mesmas peças têm o mesmo problema
    ignorado: str = field(default="", compare=False)         # o id do `CasoIgnorado` que o aceita


@dataclass
class _Corpo:
    id: str
    solido: object                                   # Manifold, em m
    lo: np.ndarray
    hi: np.ndarray
    volume: float
    espessura: float                                 # mm, a média: 2·V/A
    furos: np.ndarray | None = None                  # lido de um arquivo: (ponto, direção, ø) em m; o sólido vem sem os redondos


@dataclass
class _Parafuso:
    grupo: ps.ParafusosMetalicos
    d: float                                         # mm
    cabeca: np.ndarray
    dir: np.ndarray
    espessura: float                                 # m
    haste: float                                     # m
    trechos: tuple
    lido: bool = False                               # de um arquivo: a cabeça está onde ele diz, e o furo é o do sólido

    @property
    def fora(self) -> tuple[np.ndarray, np.ndarray]:
        """(ponto, direção para fora) da face onde se aperta: a da porca ou, no chumbador, a de cima da placa."""
        return (self.cabeca, -self.dir) if self.grupo.chumbador else (self.cabeca + self.espessura * self.dir, self.dir)


def conferir(edificio, ids: Iterable[str] | None = None) -> list[Caso]:
    """Os casos do edifício, do pior para o melhor dentro de cada tipo. `ids`: só os que envolvem estas peças."""
    return conferir_tudo(edificio, ids)[0]


def conferir_tudo(edificio, ids: Iterable[str] | None = None) -> tuple[list[Caso], tuple[str, ...]]:
    """(os casos, os nomes das peças cujo sólido não fecha e que por isso ficaram de fora)."""
    with pa.lendo(edificio):
        c = _Conferencia(edificio)
        casos = c.casos()
    if ids is not None:
        ids = set(ids)
        casos = [c for c in casos if ids.intersection(c.pecas)]
    return marcar(edificio, casos), tuple(sorted(c.nao_fecham))


def abertos(casos: Iterable[Caso]) -> str:
    """«5 choques e 1 peça repetida»: os erros que ninguém ignorou, sem os encontros por ligar (D-3481); vazio quando não há."""
    n = Counter(c.tipo for c in casos if not c.ignorado and c.tipo != SEM_LIGACAO)
    um = {ESPACAMENTO: "par de furos próximos"}
    partes = [f"{n[t]} {(um.get(t, t) if n[t] == 1 else PLURAL[t]).lower()}" for t in TIPOS if n[t]]
    return " e ".join([", ".join(partes[:-1]), partes[-1]] if len(partes) > 1 else partes)


NOMES = 4                                            # peças escritas; das outras, só quantas são


def resumo_dos_nomes(nomes) -> str:
    return ", ".join(nomes[:NOMES]) + (f" e mais {len(nomes) - NOMES}" if len(nomes) > NOMES else "")


def fora_da_conferencia(nomes) -> str:
    """«2 peças ficaram fora da conferência, por terem o sólido aberto: ES1 (…), P73»; vazio quando não há."""
    return f"{_conta(len(nomes), 'peça ficou', 'peças ficaram')} fora da conferência, por ter{'' if len(nomes) == 1 else 'em'} o sólido aberto: " \
        f"{resumo_dos_nomes(nomes)}" if nomes else ""


_FALHAS = (ValueError, RuntimeError, LookupError, ArithmeticError, TypeError)      # de um elemento com a geometria incompleta


_da_central: dict[str, tuple[bytes, list]] = {}       # edifício → (o modelo conferido, os avisos): a Central se refaz sem o modelo mudar
_FORA_DO_MODELO = {"folhas", "documentos", "processamento", "desenhos", "anotacoes"}


def avisos_da_central(_projeto, edificio) -> list:
    """AS.1b: uma linha na Central com os casos abertos. Um erro da conferência vira aviso: ela não pode parar o processamento."""
    import hashlib
    import pickle

    from estructo.avisos import AVISO, CONFERENCIA_DO_ACO, Aviso
    if not (edificio.barras_metalicas or edificio.chapas_metalicas or edificio.parafusos_metalicos or edificio.detalhamentos_metalicos
            or any(lc.perfil for p in edificio.pilares for lc in p.lances) or any(v.perfil for pv in edificio.pavimentos for v in pv.vigas)):
        return []
    modelo = hashlib.sha256(pickle.dumps({k: v for k, v in vars(edificio).items() if k not in _FORA_DO_MODELO})).digest()
    if (guardado := _da_central.get(edificio.id)) and guardado[0] == modelo:
        return list(guardado[1])
    try:
        casos, fora = conferir_tudo(edificio)
        partes = [f"{texto} no modelo de aço"] if (texto := abertos(casos)) else []
        partes += [fora_da_conferencia(fora)] if fora else []
        texto = "; ".join(partes) + ". Veja em «Conferir modelo»." if partes else ""
    except Exception as erro:  # noqa: BLE001
        texto = f"A conferência do modelo de aço não terminou ({type(erro).__name__}: {erro})."
    saida = [Aviso("ACO-10", AVISO, texto, None, CONFERENCIA_DO_ACO)] if texto else []
    _da_central[edificio.id] = modelo, saida
    return list(saida)


def marcar(edificio, casos: Iterable[Caso]) -> list[Caso]:
    """Os mesmos casos, com o aceite de cada um pelo que está guardado agora no edifício."""
    aceitos = edificio.casos_ignorados
    return [replace(c, ignorado=next((x.id for x in aceitos if x.vale(c)), "")) for c in casos]


# --- aceitar um caso ----------------------------------------------------------------------------------------------------
def ignorar(edificio, casos: Iterable[Caso]):
    """A diferença que aceita os casos. O aceite antigo das mesmas peças, que já não vale, sai."""
    from estructo.modelo import comandos as cm
    from estructo.modelo.casos_ignorados import CasoIgnorado
    casos = [c for c in casos if not c.ignorado]
    if not casos:
        raise cm.ComandoRecusado("escolha um caso que ainda não foi ignorado")
    listas = [x for dono in (edificio, *edificio.pavimentos) for x in vars(dono).values() if isinstance(x, list)]
    if {i.split("/")[0] for c in casos for i in c.pecas} - {getattr(x, "id", "") for lista in listas for x in lista}:
        raise cm.ComandoRecusado("uma das peças não existe mais; confira de novo")
    chaves = {(c.tipo, frozenset(c.pecas)) for c in casos}
    velhos = tuple(cm.Entrada(x.id, "CasoIgnorado", "", k, x) for k, x in enumerate(edificio.casos_ignorados)
                   if (x.tipo, frozenset(x.pecas)) in chaves)
    n = len(edificio.casos_ignorados) - len(velhos)
    novos = [CasoIgnorado(c.tipo, list(c.pecas), [list(x) for x in c.todos]) for c in casos]
    return cm.Diferenca(f"Ignorar {_conta(len(novos), 'caso', 'casos')} da conferência do aço", edificio.id,
                        tuple(cm.Entrada(x.id, "CasoIgnorado", "", n + k, x) for k, x in enumerate(novos)), (), velhos)


def reconsiderar(edificio, casos: Iterable[Caso]):
    """A diferença que tira o aceite dos casos."""
    from estructo.modelo import comandos as cm
    ids = {c.ignorado for c in casos} - {""}
    saem = tuple(cm.Entrada(x.id, "CasoIgnorado", "", k, x) for k, x in enumerate(edificio.casos_ignorados) if x.id in ids)
    if not saem:
        raise cm.ComandoRecusado("nenhum dos casos escolhidos está ignorado")
    return cm.Diferenca(f"Voltar a considerar {_conta(len(saem), 'caso', 'casos')} da conferência do aço", edificio.id, (), (), saem)


# --- sólidos ------------------------------------------------------------------------------------------------------------
def _varrido(contorno, ponto, z0: float, z1: float, furos=()):
    from estructo.geometria.booleanas import solido_da_malha
    return solido_da_malha(*pa._malha([(list(contorno), [list(f) for f in furos], ponto, z0, z1)])[:2])  # noqa: SLF001


def _prisma(s):
    """O prisma de concreto. Furo na borda, fora do contorno ou sobre outro furo, e contorno que se cruza, continuam dando um sólido."""
    import manifold3d as m3

    from estructo.geometria.booleanas import solido_da_malha
    if hasattr(s, "vertices"):
        return solido_da_malha(s.vertices, s.triangulos)

    def cheia(contorno):
        p = np.array(contorno, float).reshape(-1, 2)                 # o kernel só enche a volta anti-horária; o contorno que se cruza tem as duas
        return m3.CrossSection(p) + m3.CrossSection(p[::-1])
    if s.z1 - s.z0 <= 0.0:
        raise ValueError("sem espessura")
    planta = cheia(s.contorno)
    for f in s.furos:
        planta = planta - cheia(f)
    return planta.extrude(s.z1 - s.z0).translate((0.0, 0.0, s.z0))


MESMO_CANTO, ARREDONDADO = 0.2, 0.03          # mm


def _corpo(i: str, s) -> _Corpo:
    return _Corpo(i, s, *_caixa(s), s.volume(), 2000.0 * s.volume() / s.surface_area())


def _soldados(pontos: np.ndarray) -> np.ndarray:
    """Os cantos a menos de `MESMO_CANTO` um do outro passam a ser o mesmo: o arredondamento do arquivo e o plano da face inclinada os separam. Os lados
    miúdos de um arco, em fila, não são um canto só: neles vale só o arredondamento."""
    from scipy.sparse import coo_matrix
    from scipy.sparse.csgraph import connected_components
    from scipy.spatial import cKDTree
    unicos, de = np.unique(np.round(pontos, 2), axis=0, return_inverse=True)
    n, saida, falta = len(unicos), unicos.copy(), np.ones(len(unicos), bool)
    for limite in (MESMO_CANTO, ARREDONDADO):
        pares = cKDTree(unicos).query_pairs(limite, output_type="ndarray")
        grupo = connected_components(coo_matrix((np.ones(len(pares)), pares.T), shape=(n, n)), directed=False)[1]
        lo, hi = np.full((n, 3), np.inf), np.full((n, 3), -np.inf)
        np.minimum.at(lo, grupo, unicos)
        np.maximum.at(hi, grupo, unicos)
        junta = falta & ((hi - lo).max(1)[grupo] <= MESMO_CANTO)
        saida[junta] = unicos[np.unique(grupo, return_index=True)[1]][grupo][junta]
        falta &= ~junta
    return saida[de.reshape(-1)]


def _das_faces(faces, vazios):
    """O sólido (m) de um corpo de faces planas (mm), com cada triângulo virado para o lado da face dele."""
    from estructo.geometria.booleanas import solido_da_malha
    from estructo.geometria.linhas_ocultas import triangulos
    por_face: dict[int, list] = defaultdict(list)
    for k, contorno in vazios:
        por_face[k].append(contorno)
    todos = []
    for k, f in enumerate(faces):
        t = triangulos([f], {0: por_face[k]} if k in por_face else None)
        f = np.asarray(f, float)
        n = np.cross(f - f[0], np.roll(f, -1, axis=0) - f[0]).sum(axis=0)
        virados = np.cross(t[:, 1] - t[:, 0], t[:, 2] - t[:, 0]) @ n < 0
        t[virados] = t[virados][:, ::-1]
        todos.append(t)
    t = np.concatenate(todos)
    t = (_soldados(t.reshape(-1, 3)) / 1000.0).reshape(-1, 3, 3)
    try:
        s = solido_da_malha(t.reshape(-1, 3), np.arange(3 * len(t)).reshape(-1, 3))
    except ValueError:
        s = solido_da_malha(*_costurada(t))
    if s.is_empty() or s.volume() <= 0:
        raise ValueError("o sólido não fecha")
    return s


def _costurada(t: np.ndarray) -> tuple[np.ndarray, np.ndarray]:
    """(vértices, triângulos) com as faces vizinhas presas pelas arestas: o arquivo traz o mesmo canto duas vezes, a `NA_COSTURA` um do outro, ou
    um vértice no meio da aresta da face ao lado. O que nem assim fecha é recusado por quem monta o sólido."""
    from scipy.sparse import coo_matrix
    from scipy.sparse.csgraph import connected_components
    from scipy.spatial import cKDTree
    p = t.reshape(-1, 3)
    pares = cKDTree(p).query_pairs(NA_COSTURA, output_type="ndarray")
    n, grupo = connected_components(coo_matrix((np.ones(len(pares)), pares.T), shape=(len(p), len(p))), directed=False)
    v = np.array([p[grupo == k].mean(axis=0) for k in range(n)])
    k = grupo.reshape(-1, 3)
    lado = np.linalg.norm(v[k] - v[np.roll(k, -1, axis=1)], axis=2).max(axis=1)
    alto = np.linalg.norm(np.cross(v[k[:, 1]] - v[k[:, 0]], v[k[:, 2]] - v[k[:, 0]]), axis=1) / np.maximum(lado, 1e-12)
    tris = [tuple(x) for x in k[alto > NA_COSTURA].tolist()]             # o achatado, de três pontos em linha, sai: os vizinhos se partem no ponto do meio
    for _vez in range(200):                              # cada volta parte um triângulo por aresta solta
        lados = Counter(q for a, b, c in tris for q in ((a, b), (b, c), (c, a)))
        soltas = {q for q, k in lados.items() if k != lados.get(q[::-1], 0)}
        pontas, partiu, novos = np.array(sorted({i for q in soltas for i in q}), int), False, []
        for tri in tris:
            for k in range(3):
                a, b, c = tri[k], tri[(k + 1) % 3], tri[(k + 2) % 3]
                if (a, b) not in soltas:
                    continue
                d = v[b] - v[a]
                ao = (v[pontas] - v[a]) @ d / (d @ d)
                fora = np.linalg.norm(v[pontas] - v[a] - ao[:, None] * d, axis=1)
                serve = [(x, i) for x, y, i in zip(ao, fora, pontas.tolist()) if y < NA_COSTURA and 0 < x < 1 and i not in tri]
                if serve:
                    m = min(serve)[1]
                    novos += [(a, m, c), (m, b, c)]
                    partiu = True
                    break
            else:
                novos.append(tri)
        tris = novos
        if not partiu:
            break
    return v, np.array(tris, int)


@dataclass(frozen=True)
class _Lida:
    """O trecho de uma peça lida de um arquivo, com a cara que `pecas_de_aco.pega` espera de um prisma."""
    id: str
    trecho: tuple[float, float]

    def trechos(self, _p, _d) -> list[tuple[float, float]]:
        return [self.trecho]


def _tem_furo(c: _Corpo, q: _Parafuso) -> bool:
    """O corpo lido tem um furo redondo em que a haste cabe, no eixo do parafuso."""
    if c.furos is None or not len(c.furos):
        return False
    w = c.furos[:, :3] - q.cabeca
    fora = np.linalg.norm(w - (w @ q.dir)[:, None] * q.dir, axis=1)
    return bool(np.any((np.abs(c.furos[:, 3:6] @ q.dir) > 0.99) & (fora <= np.maximum(c.furos[:, 6] - q.d / 1000.0, 0.0) / 2 + MESMO_FURO)))


def _reta(pontos) -> bool:
    p = np.array([q[:2] for q in pontos], float)
    d = p[-1] - p[0] if len(p) > 1 else np.zeros(2)
    return bool(np.linalg.norm(d) > 1e-6) and bool(np.all(np.abs((p - p[0]) @ np.array([-d[1], d[0]])) <= 1e-4 * np.linalg.norm(d)))


def _base(w: np.ndarray) -> tuple[np.ndarray, np.ndarray]:
    x, y, z = map(float, w)                              # o `np.cross` de um vetor só custa mais que a conta
    k = min(range(3), key=lambda k: abs((x, y, z)[k]))
    a = ((0.0, -z, y), (z, 0.0, -x), (-y, x, 0.0))[k]
    n = math.hypot(*a)
    a = (a[0] / n, a[1] / n, a[2] / n)
    return np.array(a), np.array((y * a[2] - z * a[1], z * a[0] - x * a[2], x * a[1] - y * a[0]))


def _cilindro(o, w, raio: float, z0: float, z1: float, n: int = 24):
    """De raio `raio` em torno da reta o + z·w; com n = 6, a cabeça e a porca."""
    import manifold3d as m3
    return m3.Manifold.cylinder(z1 - z0, raio, raio, n).transform(np.column_stack([*_base(w), w, o + z0 * np.asarray(w)]))


def _vazio_do_arco(barra, ligada, vazio):
    """AS.4c: o oco do tubo curvo, nos mesmos trechos do sólido da vista 3D, passando um pouco das pontas."""
    from manifold3d import Manifold, OpType

    from estructo.aco.peca_curva import da_barra
    from estructo.geometria.solidos_metalicos import pedacos_do_arco
    curva, (origem, *eixos) = da_barra(barra, ligada)
    m = pedacos_do_arco(curva.abertura, curva.raio / 1000.0)
    aneis = [(curva.seccao(1000.0 * np.array(vazio), t) @ np.array(eixos) + origem) / 1000.0 for t in (-0.01, *(k / m for k in range(m + 1)), 1.01)]
    return Manifold.batch_boolean([Manifold.hull_points(np.vstack(par)) for par in zip(aneis, aneis[1:])], OpType.Add)


def _caixa(solido) -> tuple[np.ndarray, np.ndarray]:
    c = np.array(solido.bounding_box(), float)
    return c[:3], c[3:]


def _em_comum(a, b) -> tuple[float, object]:
    """(mm, sólido): a espessura média da maior parte em comum, 2·V/A; zero quando as peças só se encostam."""
    x = a ^ b
    if x.is_empty() or x.volume() < 1e-11:
        return 0.0, None
    x = max(x.decompose(), key=lambda s: s.volume())
    area = x.surface_area()
    return (2000.0 * x.volume() / area if area > 0 else 0.0), x


def _limite(*corpos) -> float:
    return min(TOLERANCIA, *(DA_CHAPA_FINA * c.espessura for c in corpos))


def _arestas(solido) -> tuple:
    """As arestas vivas: as que separam triângulos de planos diferentes."""
    m = solido.to_mesh64()
    v, t = np.asarray(m.vert_properties)[:, :3], np.asarray(m.tri_verts, int)
    n = np.cross(v[t[:, 1]] - v[t[:, 0]], v[t[:, 2]] - v[t[:, 0]])
    n = n / np.maximum(np.linalg.norm(n, axis=1), 1e-18)[:, None]
    lados: dict[tuple, list] = defaultdict(list)
    for k, tri in enumerate(t):
        for i in range(3):
            lados[tuple(sorted((int(tri[i]), int(tri[(i + 1) % 3]))))].append(k)
    return tuple((tuple(v[a].tolist()), tuple(v[b].tolist())) for (a, b), ks in lados.items() if len(ks) != 2 or n[ks[0]] @ n[ks[1]] < 0.98)


def _conta(n: int, um: str, varios: str) -> str:
    return f"{n} {um if n == 1 else varios}"


def _mm(v: float) -> str:
    from estructo.unidades import formatar_numero
    return formatar_numero(v, 0 if v >= 10 else 1) + " mm"


class _PorId(dict):
    """Os corpos de cada peça. A que não tem nenhum, como a chapa cujo sólido não fecha, não entra na lista só por ser procurada."""

    def __missing__(self, _i) -> list:
        return []


class _Conferencia:
    def __init__(self, edificio) -> None:
        self.e = edificio
        self.todas = dict(ps.pecas(edificio))        # perfis e chapas
        self.concreto: dict[str, str] = {}           # id → tipo
        self.pontas_da_viga: dict[str, list[np.ndarray]] = {}        # a de concreto: as pontas do eixo, em planta
        self.detalhadas: set[str] = set()            # as que valem como o arquivo de fabricação as traz
        self.nao_fecham: set[str] = set()
        self.grupos = {g.id: g for g in edificio.parafusos_metalicos}                # os do modelo e, depois, os dos arquivos
        self.abertas: list[tuple[np.ndarray, np.ndarray]] = []                       # as caixas do que foi lido com o sólido aberto
        self.nomes = {i: x.nome for i, (_t, x) in self.todas.items()} | {g.id: g.nome for g in edificio.parafusos_metalicos}
        vigas = [(v, pv) for pv in edificio.pavimentos for v in pv.vigas]
        vezes = Counter(v.nome for v, _pv in vigas)
        self.nomes |= {v.id: f"{v.nome} ({pv.nome})" for v, pv in vigas if vezes[v.nome] > 1}
        self.achados: list[Caso] = []
        self.prismas: dict[str, list[pa.PrismaDeAco]] = defaultdict(list)
        for x in pa.prismas(edificio):
            self.prismas[x.id].append(x)
        self._prismas_inclinados()
        self.corpos = self._corpos()
        self.lo = np.array([c.lo for c in self.corpos]).reshape(-1, 3)
        self.hi = np.array([c.hi for c in self.corpos]).reshape(-1, 3)
        self.por_id: dict[str, list[_Corpo]] = _PorId()
        for c in self.corpos:
            self.por_id.setdefault(c.id, []).append(c)
        inclinadas = [x for i in self.inclinadas for x in self.prismas[i]]
        todos = [x for xs in self.prismas.values() for x in xs] if inclinadas else None
        self.parafusos: list[_Parafuso] = []
        for g in (g for g in edificio.parafusos_metalicos if not g.so_furo):        # AS.7d: o furo sem parafuso não tem o que montar
            try:
                self.parafusos += [self._parafuso(g, p) for p in (self._pegas(g, todos) if g.lugares else ())]
            except _FALHAS:
                self.nao_fecham.add(g.nome)
        self.parafusos += self._lidos()
        self.cabecas = np.array([q.cabeca for q in self.parafusos]).reshape(-1, 3)
        self.tubos = [x for xs in self.prismas.values() for x in xs if x.vazio]
        self._secoes: dict[tuple, list] = {}
        self.ancoradas = {t[0] for q in self.parafusos if q.grupo.chumbador and not q.lido for t in q.trechos}
        self.ancoradas |= {i for x in edificio.ligacoes_metalicas if x.tipo == lgm.BASE for i in x.criadas.values()}          # a barra de cisalhamento (MET.38d)

    # --- o que se confere -----------------------------------------------------------------------------------------------
    def _corpos(self) -> list[_Corpo]:
        from estructo.geometria.booleanas import solido_da_malha
        from estructo.geometria.solidos import PilarDeAco, solidos_do_pilar
        from estructo.geometria.solidos_metalicos import da_barra, das_vigas, do_pilar
        from estructo.modelo.ligacoes_modelo import dos_perfis
        e, ligadas = self.e, dos_perfis(self.e)
        malhas: list[tuple[str, object]] = []

        def juntar(i: str, funcao) -> None:
            try:
                malhas.extend([(i, _varrido(x.contorno, lambda a, b, z: (float(a), float(b), float(z)), x.z0, x.z1) if isinstance(x, PilarDeAco) else
                                solido_da_malha(x.vertices, x.triangulos)) for x in funcao()])
            except _FALHAS:
                self.nao_fecham.add(self.nomes[i])
        for p in e.pilares:
            if any(lc.perfil for lc in p.lances):
                juntar(p.id, lambda p=p: [x for x in do_pilar(e, p, solidos_do_pilar(e, p), ligadas) if isinstance(x, PilarDeAco)])
        for i, xs in das_vigas(e).items():
            juntar(i, lambda xs=xs: xs)
        for b in e.barras_metalicas:
            juntar(b.id, lambda b=b: da_barra(e, b, ligadas))
        for c in e.chapas_metalicas:
            juntar(c.id, lambda c=c: pa.solidos_da_chapa(e, c))
        saida, curvas = [], {b.id: b for b in e.barras_metalicas if b.flecha}
        exatas = self._do_arquivo()
        malhas = [(i, s) for i, s in malhas if i not in self.detalhadas]
        for i, s in malhas:
            if (curva := curvas.get(i)) is not None and (vazio := next((x.vazio for x in self.prismas.get(i, ()) if x.vazio), None)):
                s = s - _vazio_do_arco(curva, ligadas.get(i), vazio)
            for x in self.prismas.get(i, ()) if curva is None else ():             # a vista fecha o tubo na ponta; aqui ele é oco
                if x.vazio:
                    s = s - _varrido(x.vazio, lambda u, v, z, x=x: tuple(float(c) for c in x.origem + x.R @ (z, u, v)),
                                     x.s0 - (0.5 if x.n0 else 0.0), x.s1 + (0.5 if x.n1 else 0.0))
            if not s.is_empty():
                saida.append(_corpo(i, s))
        saida += exatas
        return saida + self._de_concreto(saida)

    def _prismas_inclinados(self) -> None:
        """A viga inclinada não está em `pa.prismas`: a fabricação ainda não a trata. Aqui ela entra para a pega e as pontas."""
        from estructo.geometria.solidos_metalicos import das_vigas
        from estructo.modelo.perfis_metalicos import catalogo, contorno, vazio
        cat = catalogo()
        vigas = {v.id: v for pv in self.e.pavimentos for v in pv.vigas if v.id not in self.prismas and v.perfil in cat and _reta(v.pontos)}
        self.inclinadas = []
        for i, xs in (das_vigas(self.e, set(vigas)) if vigas else {}).items():
            for x in xs:
                v, p = np.array(x.vertices, float), vigas[i]
                d = np.array(p.pontos[-1][:2], float) - np.array(p.pontos[0][:2], float)
                d = d / np.linalg.norm(d)
                s = v[:, :2] @ d
                if np.ptp(s) < 0.05:
                    continue
                a, b = ((q.min(axis=0) + q.max(axis=0)) / 2 for q in (v[s < s.min() + 0.02], v[s > s.max() - 0.02]))
                w = (b - a) / np.linalg.norm(b - a)
                R = np.column_stack([w, (-d[1], d[0], 0.0), np.cross(w, (-d[1], d[0], 0.0))])
                perfil = cat[p.perfil]
                if i not in self.inclinadas:
                    self.inclinadas.append(i)
                self.prismas[i].append(pa.PrismaDeAco(i, a, R, tuple(contorno(perfil)), 0.0, float(np.linalg.norm(b - a)), tuple(vazio(perfil)), p.perfil))

    def _do_arquivo(self) -> list[_Corpo]:
        """As peças lidas de um IFC de fabricação que ainda valem, com as chapas soldadas nelas. O elemento do modelo que ela é sai."""
        from estructo.aco.pecas_exatas import validas
        from estructo.modelo import pecas_detalhadas as pd
        saida = []
        self.nos_arquivos: list[tuple] = []          # (detalhamento, id() dos lugares que saem, os parafusos): de `validas`
        for d in self.e.detalhamentos_metalicos:
            _fora, sai, nos = validas(self.e, d)
            self.nos_arquivos.append((d, sai, nos))
            for k, p in enumerate(d.pecas):
                partes: list = []
                abertas: list = []
                for parte in p.partes:
                    if parte.tipo not in (pd.PERFIL, pd.CHAPA) or not parte.faces:
                        continue
                    try:
                        partes.append((_das_faces(parte.faces, parte.vazios), np.array([f[:7] for f in parte.furos], float).reshape(-1, 7) / 1000.0))
                    except _FALHAS:
                        self.nao_fecham.add(f"{p.marca or d.nome} ({parte.nome or parte.tipo})")
                        abertas.append(np.concatenate([np.asarray(f, float) for f in parte.faces]))
                for n, x in enumerate(p.lugares):
                    if id(x) in sai:
                        continue
                    for q in abertas:
                        q = (q @ np.array([x.es, x.eu, x.ev]) + x.origem) / 1000.0
                        self.abertas.append((q.min(axis=0), q.max(axis=0)))
                    if not partes:
                        continue
                    i = x.elemento_id or f"{d.id}/{k}/{n}"
                    self.detalhadas.update((i, *x.outros))
                    self.nomes.setdefault(i, p.marca or p.partes[0].nome or d.nome)
                    R = np.column_stack([x.es, x.eu, x.ev, np.array(x.origem, float) / 1000.0])
                    for s, f in partes:
                        c = _corpo(i, s.transform(R))
                        c.furos = np.column_stack([f[:, :3] @ R[:, :3].T + R[:, 3], 1000.0 * f[:, 3:6] @ R[:, :3].T, f[:, 6]])
                        saida.append(c)
        return saida

    def _de_concreto(self, aco: list[_Corpo]) -> list[_Corpo]:
        """O concreto que está na caixa de alguma peça de aço."""
        from estructo.geometria import solidos as so
        if not aco:
            return []
        lo, hi = np.array([c.lo for c in aco]), np.array([c.hi for c in aco])
        saida = []

        def juntar(x, funcao, *mais, ident: str = "", nome: str = "") -> None:
            i, nome = ident or x.id, nome or getattr(x, "nome", "")
            try:
                for s in funcao(self.e, x, *mais):
                    c = np.array(s.caixa, float)
                    if isinstance(s, so.PilarDeAco) or not np.any(np.all(lo < c[3:] + FOLGA_DO_ENCONTRO, axis=1) & np.all(hi > c[:3] - FOLGA_DO_ENCONTRO, axis=1)):
                        continue
                    if not (corpo := _prisma(s)).is_empty():
                        self.concreto[i], self.nomes[i] = s.tipo, nome or s.tipo
                        saida.append(_corpo(i, corpo))
            except _FALHAS:
                self.nao_fecham.add(nome or type(x).__name__)
        for p in self.e.pilares:
            if any(not lc.perfil for lc in p.lances):
                misto = p.id in self.todas                         # o lance de concreto do pilar que segue em perfil
                juntar(p, so.solidos_do_pilar, ident=f"{p.id}/concreto" if misto else "", nome=f"{p.nome} (concreto)" if misto else "")
        for pv in self.e.pavimentos:
            for v in pv.vigas:
                if v.id not in self.todas:
                    juntar(v, so.solidos_da_viga, pv.id)
                    self.pontas_da_viga[v.id] = [np.array(q[:2], float) for q in (*v.pontos[:1], *v.pontos[-1:])]
            for lj in pv.lajes:
                juntar(lj, so.solidos_da_laje, pv.id, pv.aberturas)
            for lista, funcao in ((pv.escadas, so.solidos_da_escada), (pv.blocos, so.solidos_do_bloco), (pv.muros, so.solidos_do_muro),
                                  (pv.sapatas, so.solidos_da_sapata), (pv.tubuloes, so.solidos_do_tubulao),
                                  (pv.vigas_alavanca, so.solidos_da_viga_alavanca), (pv.cortinas, so.solidos_da_cortina),
                                  (pv.consolos, so.solidos_do_consolo), (pv.paredes, so.solidos_da_parede), (pv.piscinas, so.solidos_da_tampa)):
                for x in lista:
                    juntar(x, funcao, pv.id)
        return saida

    @staticmethod
    def _parafuso(g, p: pa.Pega) -> _Parafuso:
        from estructo.aco.fabricacao import PARAFUSOS, polegadas
        d = PARAFUSOS[g.diametro][0]
        haste = pa.rosca_do_chumbador(g, 1000 * p.espessura) - g.graute - 1000 * p.espessura if g.chumbador else polegadas(pa.comprimento(g, p.espessura))
        return _Parafuso(g, d, np.array(p.cabeca, float), np.array(g.direcao, float), p.espessura, haste / 1000.0, p.trechos)

    def _pegas(self, g, todos) -> list[pa.Pega]:
        """As do modelo. Junto de peça lida de um arquivo, a dela sai do sólido: as chapas soldadas nela não têm prisma."""
        w, saida, longe = np.array(g.direcao, float), [], max(2 * pa.ALCANCE, pa.alcance(g))
        prontas = pa.pegas(self.e, g, todos)
        for x, pronta in zip(g.lugares, prontas):
            p = np.array(x, float)
            lidas = {c.id for c in self._perto(p - longe, p + longe) if c.id in self.detalhadas}
            if lidas:
                from estructo.aco.fabricacao import PARAFUSOS
                solidos = self._atravessa(p, w, PARAFUSOS[g.diametro][0] / 1000.0, longe, 1.0 if g.chumbador else NO_ANEL, longe, lidas)
                vizinhos = [y for xs in self.prismas.values() for y in xs if y.id not in lidas and np.all(y.caixa[0] < p + longe)
                            and np.all(y.caixa[1] > p - longe)]
                pronta = pa.pega(x, g.direcao, [*vizinhos, *(_Lida(i, (z0, z1)) for i, z0, z1 in solidos)], g.atravessa)
            saida.append(pronta)
        return saida

    def _lidos(self) -> list[_Parafuso]:
        """Os parafusos lidos de um arquivo que ainda valem, com a pega medida nos sólidos (D-3483)."""
        from estructo.aco.fabricacao import PARAFUSOS
        from estructo.aco.pecas_exatas import em_mm
        saida = []
        for d, sai, nos in self.nos_arquivos:
            for k, (b, lugares) in enumerate(nos):
                if not lugares or b.diametro not in PARAFUSOS:
                    self.nao_fecham |= {f"parafusos {b.diametro} do arquivo"} if lugares else set()
                    continue
                g = ps.ParafusosMetalicos(f"Parafuso {b.diametro} × {b.comprimento}", lugares=[tuple(c / 1000.0 for c in x[:3]) for x in lugares],
                                          diametro=b.diametro, comprimento=b.comprimento, classe=b.classe, id=f"{d.id}/P{k}")
                self.grupos[g.id], self.nomes[g.id] = g, g.nome
                ponta = max((q[2] for f in b.faces for q in f), default=0.0)
                # o comprimento do arquivo vem arredondado para 1/4"; o corpo tem a medida, quando traz a haste
                haste = (ponta if abs(ponta - em_mm(b.comprimento)) < 6.35 else em_mm(b.comprimento)) / 1000.0
                for x, p in zip(lugares, g.lugares):
                    w = np.array(x[3:6], float)
                    trechos = self._atravessa(np.array(p), w / np.linalg.norm(w), PARAFUSOS[b.diametro][0] / 1000.0, haste)
                    saida.append(_Parafuso(g, PARAFUSOS[b.diametro][0], np.array(p), w / np.linalg.norm(w), max((t[2] for t in trechos), default=0.0),
                                           haste, tuple(trechos), True))
            for k, p in enumerate(d.pecas):
                for parte in p.partes:
                    lugares = [x for x in p.lugares if id(x) not in sai]
                    if parte.tipo == CHUMBADOR and len(parte.eixo) > 1 and lugares:
                        saida += self._chumbadores_lidos(f"{d.id}/C{k}", parte, lugares)
        return saida

    def _chumbadores_lidos(self, ident: str, parte, lugares) -> list[_Parafuso]:
        """D-3485: a placa é a primeira pilha de chapas que o trecho reto cruza, de cima para baixo; o que passa dela é a rosca."""
        from estructo.aco.fabricacao import PARAFUSOS
        diametro = min(PARAFUSOS, key=lambda n: abs(PARAFUSOS[n][0] - parte.espessura))
        d, saida = PARAFUSOS[diametro][0], []
        if abs(d - parte.espessura) > 1.0:
            self.nao_fecham.add(f"chumbadores de {_mm(parte.espessura)} do arquivo")
            return []
        g = self.grupos.setdefault(ident, ps.ParafusosMetalicos(f"Chumbador {diametro}", lugares=[], diametro=diametro, id=ident, tipo=CHUMBADOR))
        self.nomes[ident] = g.nome
        for x in lugares:
            R = np.column_stack([x.es, x.eu, x.ev])
            a, b = ((R @ np.array(p, float) + x.origem) / 1000.0 for p in parte.eixo[:2])
            w = (b - a) / np.linalg.norm(b - a)
            g.lugares.append(tuple(a.tolist()))
            pilha: list = []
            for t in self._atravessa(a, w, d / 1000.0, float(np.linalg.norm(b - a)), 1.0):
                if pilha and t[1] - max(q[2] for q in pilha) > pa.FOLGA_NA_PEGA:
                    break
                pilha.append(t)
            topo = max(0.0, pilha[0][1]) if pilha else 0.0
            saida.append(_Parafuso(g, d, a + topo * w, w, max((t[2] for t in pilha), default=topo) - topo, topo,
                                   tuple((i, z0 - topo, z1 - topo) for i, z0, z1 in pilha), True))
        return saida

    def _atravessa(self, p, w, d: float, haste: float, anel_em: float = NO_ANEL, antes: float = ANTES_DA_CABECA, so=None) -> list[tuple[str, float, float]]:
        """[(peça, do começo ao fim)], em m a partir da cabeça: o que as retas em volta da haste cruzam. No eixo está o furo."""
        a, b = _base(w)
        anel = [p + anel_em * d * (math.cos(t) * a + math.sin(t) * b) for t in np.arange(EM_VOLTA) * 2 * math.pi / EM_VOLTA]
        pontas = np.array([q + z * w for q in anel for z in (-antes, haste)])
        saida = []
        for c in self._perto(pontas.min(axis=0), pontas.max(axis=0)):
            if c.id in self.concreto or so is not None and c.id not in so:
                continue
            longe = float(np.linalg.norm(np.maximum(np.abs(c.lo - p), np.abs(c.hi - p)))) + 0.01        # as retas começam fora da peça
            cortes = []
            for q in anel:
                zs = [h.distance * 2 * longe - longe for h in c.solido.ray_cast(tuple(q - longe * w), tuple(q + longe * w))]
                cortes += [(z0, z1) for z0, z1 in zip(zs[::2], zs[1::2]) if z1 - z0 > 5e-4]
            pilhas: list[list] = []
            for z in sorted(cortes):
                if pilhas and z[0] < max(x[1] for x in pilhas[-1]):
                    pilhas[-1].append(z)
                else:
                    pilhas.append([z])
            for pilha in pilhas:                         # a mesa inclinada dá medidas diferentes; a nervura ao lado, só uma ou duas retas
                z0, z1 = np.median(np.array(pilha), axis=0)
                if 3 * len(pilha) >= EM_VOLTA and z1 > -antes and z0 < haste:
                    saida.append((c.id, float(z0), float(z1)))
        return sorted(saida, key=lambda t: t[1:])

    def _perto(self, lo, hi) -> list[_Corpo]:
        return [self.corpos[k] for k in np.flatnonzero(np.all(self.lo < hi, axis=1) & np.all(self.hi > lo, axis=1))]

    def _anotar(self, tipo: str, pecas, texto: str, ponto, medida: float = 0.0, linhas=()) -> None:
        pecas = tuple(sorted(set(pecas), key=lambda i: (i in self.grupos, self.nomes.get(i, ""), i)))
        ponto = tuple(float(c) for c in ponto)
        self.achados.append(Caso(tipo, pecas, tuple(self.nomes.get(i, "") for i in pecas), texto, ponto, float(medida), tuple(linhas),
                                 ((float(medida), *(1000 * math.dist(ponto, self._referencia(i)) for i in pecas)),)))

    def _referencia(self, i: str) -> tuple:
        if i in self.prismas:
            x = self.prismas[i][0]
            return tuple(x.origem + x.s0 * x.R[:, 0])
        if i in self.por_id:
            return tuple(self.por_id[i][0].lo)
        return tuple(map(float, self.grupos[i].lugares[0]))

    def casos(self) -> list[Caso]:
        self.choques()
        self.dos_parafusos()
        self.entre_parafusos()
        self.sem_ligacao()
        juntos: dict[tuple, list[Caso]] = defaultdict(list)
        for c in self.achados:
            juntos[c.tipo, c.pecas].append(c)
        saida = []
        for grupo in juntos.values():
            pior = max(grupo, key=lambda c: c.medida)
            saida.append(replace(pior, lugares=len(grupo), todos=tuple(x for c in grupo for x in c.todos), linhas=tuple(x for c in grupo for x in c.linhas)))
        return sorted(saida, key=lambda c: (TIPOS.index(c.tipo), -round(c.medida, 1), c.nomes))

    # --- choques e repetidas --------------------------------------------------------------------------------------------
    def _barras_repetidas(self) -> set[frozenset]:
        """As lançadas nos mesmos pontos, com o mesmo perfil e o mesmo giro. A ligação criada numa delas já não deixa os sólidos iguais."""
        from estructo.modelo import barras_metalicas as bm
        vistas, pares = {}, set()
        for b in self.e.barras_metalicas:
            pontas = [tuple(round(c, 2) + 0.0 for c in p) for p in (b.inicio, b.fim)]
            posicao = (b.pos_plano, b.pos_altura, round(b.desloc_lateral, 3), round(b.desloc_altura, 3))          # MET.32: ao lado da linha
            if posicao == (bm.MEIO, bm.MEIO, 0.0, 0.0):                  # fora dela, o lado depende do sentido da barra
                pontas.sort()
            meio = bm.ponto_em(b, bm.desenvolvimento(b) / 2)
            curva = tuple(round(c, 2) + 0.0 for c in meio) if b.flecha else ()                                     # AS.4c: o arco e a corda dele
            chave = (b.perfil, round(b.angulo, 1), posicao, curva, *pontas)
            if outra := vistas.setdefault(chave, b.id) if b.id in self.por_id else None:
                if outra != b.id:
                    pares.add(frozenset((outra, b.id)))
                    self._repetida(outra, b.id, meio, _arestas(self.por_id[b.id][0].solido))
        return pares

    def _repetida(self, a: str, b: str, ponto, linhas) -> None:
        self._anotar(REPETIDA, (a, b), f"{self._descricao(a)} no mesmo lugar de {self._descricao(b)}", ponto, linhas=linhas)

    def choques(self) -> None:
        repetidas = self._barras_repetidas()
        self.em_choque: dict[str, set[str]] = defaultdict(set)
        self.nas_pontas: list[tuple] = []
        for k, a in enumerate(self.corpos):
            outros = np.flatnonzero(np.all(self.lo[k + 1:] < a.hi - 1e-4, axis=1) & np.all(self.hi[k + 1:] > a.lo + 1e-4, axis=1)) + k + 1
            for b in (self.corpos[j] for j in outros):
                if a.id == b.id or frozenset((a.id, b.id)) in repetidas or not self._comparaveis(a.id, b.id):
                    continue
                t, x = _em_comum(a.solido, b.solido)
                if t < _limite(a, b) or self._rasgado(a.id, b.id):
                    continue
                if x.volume() >= IGUAL * max(a.volume, b.volume) and not self.concreto.keys() & {a.id, b.id}:
                    self._repetida(a.id, b.id, np.mean(_caixa(x), axis=0), _arestas(x))
                elif self._apoio_do_concreto(a.id, b.id, x):
                    continue
                elif self._ponta_no_no(a.id, b.id, x):
                    self.nas_pontas.append((a.id, b.id, t, x))           # choque ou encontro: depende de haver ligação (`sem_ligacao`)
                else:
                    self._choque(a.id, b.id, t, x)

    def _rasgado(self, a: str, b: str) -> bool:
        """O tubo curvo que entra na chapa soldada nele, com o eixo nela e a ponta dentro do contorno: o que há em comum é o rasgo das paredes (D-3520),
        que o 3D só abre no tubo reto. O que recebe a chapa na parede tem as pontas fora dela, e o choque com ele continua a valer."""
        from shapely.geometry import Point, Polygon

        from estructo.geometria.ligacoes_metalicas import FORA_DO_PLANO
        if not {a, b} <= self.todas.keys():                      # o concreto
            return False
        chapa, barra = (a, b) if self.todas[a][0] == ps.CHAPA else (b, a)
        if self.todas[chapa][0] != ps.CHAPA or self.todas[barra][0] != ps.BARRA or not self.todas[barra][1].flecha:
            return False
        if not any({s.principal, i} == {chapa, barra} for s in self.e.soldas_metalicas for i in s.secundarias):
            return False
        c = self.todas[chapa][1]
        n, o, u, v = (np.array(w, float) for w in (c.normal, c.origem, c.u, c.v))
        placa = Polygon(c.contorno)
        for x in self.prismas.get(barra, ()):
            for s in (x.s0, x.s1) if x.vazio and abs(float(x.R[:, 0] @ n)) < FORA_DO_PLANO else ():
                p = x.origem + s * x.R[:, 0] - o
                if abs(float(p @ n)) < 0.002 and placa.contains(Point(float(p @ u), float(p @ v))):
                    return True
        return False

    def _comparaveis(self, a: str, b: str) -> bool:
        """D-3482: a laje do modelo tem o topo da viga de aço e não tem o furo do pilar; com ela só se compara a barra inclinada."""
        c, x = (a, b) if a in self.concreto else (b, a)
        if c not in self.concreto:
            return True
        if x in self.concreto or x in self.ancoradas:
            return False
        if self.concreto[c] != LAJE:
            return True
        return self.todas.get(x, ("",))[0] == ps.BARRA and any(INCLINADA[0] < abs(y.R[2, 0]) < INCLINADA[1] for y in self.prismas.get(x, ()))

    def _apoio_do_concreto(self, a: str, b: str, x) -> bool:
        """D-3482: o que se sobrepõe porque o modelo não corta um no outro: a barra que chega ao nó do piso, na laje; o pé do pilar lido
        de um arquivo, na fundação; a ponta da viga de concreto, no pilar de aço, que é um encontro por ligar."""
        c, y = (a, b) if a in self.concreto else (b, a)
        if c not in self.concreto:
            return False
        if self.concreto[c] == LAJE:
            return self._ponta_no_no(a, b, x)
        lo, hi = _caixa(x)
        if self.todas.get(y, ("",))[0] != ps.PILAR:
            return False
        if y in self.detalhadas and hi[2] <= min(k.lo[2] for k in self.por_id[y]) + PE_DO_PILAR:
            return True
        alcance = float(max(np.ptp(np.array(k.secao), axis=0).max() for k in self.prismas[y])) if self.prismas.get(y) else FOLGA_DO_ENCONTRO
        if any(np.all(p >= lo[:2] - alcance) and np.all(p <= hi[:2] + alcance) for p in self.pontas_da_viga.get(c, ())):
            self._anotar(SEM_LIGACAO, (a, b), "se encontram sem solda nem parafuso", (lo + hi) / 2)
            return True
        return False

    def _choque(self, a: str, b: str, t: float, x) -> None:
        if all(self._redonda(i) for i in (a, b)):            # MET.39: as redondas do X se desviam uma da outra na montagem
            return
        lo, hi = _caixa(x)
        self.em_choque[a].add(b)
        self.em_choque[b].add(a)
        self._anotar(CHOQUE, (a, b), f"parte em comum de {' × '.join(_mm(1000 * c) for c in hi - lo)}", (lo + hi) / 2, t, _arestas(x))

    def _redonda(self, i: str) -> bool:
        return self.todas.get(i, ("",))[0] == ps.BARRA and pf.flexivel(self.todas[i][1].perfil)

    def _descricao(self, i: str) -> str:
        return f"{self.nomes[i]} ({ps.descricao(*self.todas[i])})" if i in self.todas else self.nomes[i]

    def _ponta_no_no(self, a: str, b: str, x) -> bool:
        """A parte em comum de dois perfis fica junto da ponta de um deles. As pontas da peça lida de um arquivo já estão resolvidas nele."""
        if any(self.todas.get(i, ("",))[0] == ps.CHAPA for i in (a, b)):
            return False
        livres = [i for i in (a, b) if i not in self.detalhadas]
        lo, hi = _caixa(x)
        # a cantoneira do par em U fica fora do eixo da barra: conta a distância a ele, e não só o tamanho dela
        alcance = max((float(max(np.ptp(y.secao, axis=0).max(), np.abs(y.secao).max())) for i in (a, b) for y in self.prismas.get(i, ())), default=0.0)
        return any(np.all(p >= lo - alcance) and np.all(p <= hi + alcance) for i in livres for p, _h in self._pontas(i))

    def _pontas(self, i: str) -> list[tuple[np.ndarray, float]]:
        """[(ponta, altura do perfil)], em m."""
        pontas = [(x, s) for x in self.prismas.get(i, ()) for s in (x.s0, x.s1)]
        if pontas and i in self.todas and getattr(self.todas[i][1], "flecha", 0.0):         # AS.4c: os trechos do arco são uma peça só
            pontas = [pontas[0], pontas[-1]]
        return [(x.origem + s * x.R[:, 0], float(np.ptp(np.array(x.secao)[:, 1]))) for x, s in pontas]

    # --- parafusos ------------------------------------------------------------------------------------------------------
    def dos_parafusos(self) -> None:
        from estructo.aco.fabricacao import PARAFUSOS
        sem_prisma = [c for c in self.corpos if c.id not in self.prismas]          # a viga de eixo quebrado e o concreto: a pega não os vê
        self.presos: dict[str, set[str]] = defaultdict(set)                         # grupo → as peças que ele prende
        for g in (g for g in self.e.parafusos_metalicos if g.so_furo and g.lugares):          # AS.7d
            for x in self._pegas(g, None):
                if not x.trechos:
                    self._anotar(PEGA, (g.id,), "o furo não atravessa peça nenhuma", x.cabeca)
        for q in self.parafusos:
            g, ids = q.grupo, tuple(dict.fromkeys(t[0] for t in q.trechos))
            self.presos[g.id] |= set(ids)
            if q.lido:
                self._pega_lida(q, ids)
                if not ids:
                    continue
            elif len(ids) < (1 if g.chumbador else 2):
                if not any(np.all(q.cabeca > c.lo - pa.ALCANCE) and np.all(q.cabeca < c.hi + pa.ALCANCE) for c in sem_prisma):
                    self._anotar(PEGA, (g.id, *ids), f"prende só {self.nomes[ids[0]]}" if ids else "não atravessa peça nenhuma", q.cabeca)
                if not ids:
                    continue
            elif not g.chumbador and (falta := 1000 * (q.espessura - q.haste) + PARAFUSOS[g.diametro][2]) > 0.5:
                self._anotar(PEGA, (g.id, *ids), f"{g.comprimento} é curto para {_mm(1000 * q.espessura)} de pega: faltam {_mm(falta)}", q.cabeca, falta)
            if not q.lido and self.detalhadas.intersection(ids):
                self._sem_furo(q)
            self._bordas(q)
            if not self._choca(q):
                self._montagem(q)

    def _pega_lida(self, q: _Parafuso, ids: tuple[str, ...]) -> None:
        """A do parafuso que veio pronto: a cabeça encosta, as peças se tocam, a haste passa da porca e cada peça tem o furo (D-3483)."""
        from estructo.aco.fabricacao import PARAFUSOS
        g, ponta = q.grupo, q.cabeca + (q.espessura if q.grupo.chumbador else q.haste) * q.dir
        lo, hi = np.minimum(q.cabeca, ponta) - q.d / 1000.0, np.maximum(q.cabeca, ponta) + q.d / 1000.0
        ao_lado = any(np.all(lo < b) and np.all(hi > a) for a, b in self.abertas)          # a peça que falta na pilha pode ser a do sólido aberto
        vaos, fim = [], 0.0
        for _i, a, b in q.trechos:
            vaos.append(a - fim)
            fim = max(fim, b)
        if g.chumbador:
            if not ids and not ao_lado:
                self._anotar(PEGA, (g.id,), "não atravessa placa nenhuma", q.cabeca, linhas=self._desenho(q))
            elif ids and (falta := PARAFUSOS[g.diametro][2] - 1000 * q.haste) > 0.5:
                self._anotar(PEGA, (g.id, *ids), f"passa {_mm(1000 * q.haste)} da placa; arruela e porca pedem {_mm(PARAFUSOS[g.diametro][2])}", q.cabeca, falta,
                             self._desenho(q))
        elif len(q.trechos) < 2:                     # duas partes soldadas da mesma peça também são duas chapas apertadas
            if not ao_lado:
                self._anotar(PEGA, (g.id, *ids), f"prende só {self.nomes[ids[0]]}" if ids else "não atravessa peça nenhuma", q.cabeca,
                             linhas=self._desenho(q))
        elif max(vaos) > pa.FOLGA_NA_PEGA:
            if not ao_lado:
                onde = "entre a cabeça e a primeira peça" if vaos[0] == max(vaos) else "entre as peças que ele prende"
                self._anotar(PEGA, (g.id, *ids), f"vão de {_mm(1000 * max(vaos))} {onde}", q.cabeca, 1000 * max(vaos), self._desenho(q))
        elif (falta := 1000 * (q.espessura - q.haste) + PARAFUSOS[g.diametro][2]) > 0.5:
            self._anotar(PEGA, (g.id, *ids), f"{g.comprimento} é curto para {_mm(1000 * q.espessura)} de pega: faltam {_mm(falta)}", q.cabeca, falta, self._desenho(q))
        self._sem_furo(q)

    def _sem_furo(self, q: _Parafuso) -> None:
        """A peça lida de um arquivo no caminho da haste, sem o furo dela."""
        g = q.grupo
        for i, a, b in q.trechos:
            haste = _cilindro(q.cabeca, q.dir, 0.45 * q.d / 1000.0, a, b if g.chumbador else min(b, max(q.haste, a + 0.001)), 12)
            lo, hi = _caixa(haste)
            for c in self.por_id[i]:
                if c.furos is None and not q.lido or not (np.all(c.lo < hi) and np.all(c.hi > lo)) or _tem_furo(c, q):
                    continue
                t, x = _em_comum(haste, c.solido)
                if t >= _limite(c):
                    self._anotar(CHOQUE, (g.id, i), "a peça não tem o furo do parafuso", np.mean(_caixa(x), axis=0), t, self._desenho(q))

    def _desenho(self, q: _Parafuso) -> tuple:
        """As arestas do parafuso lido e das chapas que ele fura, que a vista de trabalho não mostra; o do modelo já está nela."""
        if not q.lido:
            return ()
        linhas = _arestas(self._inteiro(q))
        for i, a, b in q.trechos:
            p = q.cabeca + q.dir * (a + b) / 2
            for c in self.por_id[i]:
                if c.furos is not None and np.all(p > c.lo - 1e-3) and np.all(p < c.hi + 1e-3) and np.max(c.hi - c.lo) < CHAPA_NO_CASO:
                    linhas += _arestas(c.solido)
        return linhas

    def _bordas(self, q: _Parafuso) -> None:
        from shapely.geometry import Point, Polygon
        minima = lg.borda_minima(q.d)
        for i, a, b in q.trechos:
            p = q.cabeca + q.dir * (a + b) / 2
            vazio = math.inf                                 # MET.42b: até a abertura da chapa, no trecho plano em que o furo está
            for w in (w for c in self.e.chapas_metalicas if c.id == i and c.aberturas for w in pa.trechos_da_chapa(c) if w.aberturas):
                z, *s = w.local(p)
                if w.s0 - 1e-3 < z < w.s1 + 1e-3 and Polygon(w.secao).contains(Point(s)):
                    vazio = min(vazio, *(Polygon(x).distance(Point(s)) for x in w.aberturas))
            for corpo in self.por_id[i]:
                if not (np.all(p > corpo.lo - 1e-3) and np.all(p < corpo.hi + 1e-3)):
                    continue
                w, partes = self._secao(corpo, q.dir, p)
                aqui = Point(*w)
                e = max((x.exterior.distance(aqui) for x in partes if x.contains(aqui)), default=None)
                if e is not None and 1000 * e < minima - 0.5 and self._dobrado(corpo.id):
                    e = max(e, self._sem_a_dobra(corpo, q.dir, p, [q.cabeca + q.dir * z for z in (a + 1e-4, b - 1e-4)]))
                e = e if e is None else min(e, vazio)
                if e is not None and 1000 * e < minima - 0.5:
                    self._anotar(BORDA, (q.grupo.id, i), f"furo a {_mm(1000 * e)} da borda; mínimo {_mm(minima)}", p, minima - 1000 * e, self._desenho(q))

    def _dobrado(self, i: str) -> bool:
        from estructo.modelo.perfis_metalicos import DOBRADOS, catalogo
        return i in self.prismas and i not in self.detalhadas and any((p := catalogo().get(x.nome)) is not None and p.familia in DOBRADOS for x in self.prismas[i])

    def _sem_a_dobra(self, corpo: _Corpo, direcao, p, faces) -> float:
        """A distância do furo à borda no perfil dobrado (D-4431). O canto arredondado, que corre ao longo da barra, não é borda: na face de dentro da parede ele já quase
        chegou à de fora da outra, e daquele lado vale a maior das medidas. O que atravessa a barra, como o corte da ponta, vale na meia espessura."""
        from shapely.geometry import LineString, Point
        w = direcao if tuple(np.round(direcao, 6)) >= tuple(np.round(-direcao, 6)) else -direcao
        rumo = np.array(_base(w)) @ self.prismas[corpo.id][0].R[:, 0]

        def medir(ponto) -> tuple[float, float]:
            """Até o que corre ao longo da barra e até o que a atravessa."""
            xy, partes = self._secao(corpo, direcao, ponto)
            aqui, ao_longo, atraves = Point(*xy), [math.inf], [math.inf]
            for z in partes:
                for (x0, y0), (x1, y1) in zip(z.exterior.coords, z.exterior.coords[1:]) if z.contains(aqui) else ():
                    paralela = abs((x1 - x0) * rumo[1] - (y1 - y0) * rumo[0]) < 1e-3 * math.hypot(x1 - x0, y1 - y0)
                    (ao_longo if paralela else atraves).append(LineString([(x0, y0), (x1, y1)]).distance(aqui))
            return min(ao_longo), min(atraves)
        longo, corte = medir(p)
        return min(corte, max(longo, *(m for m, _c in map(medir, faces) if m < math.inf)))

    def _secao(self, corpo: _Corpo, direcao, p) -> tuple[tuple[float, float], list]:
        """(o ponto no plano, os contornos cheios) do corte da peça no plano do furo."""
        from shapely.geometry import Polygon
        w = direcao if tuple(np.round(direcao, 6)) >= tuple(np.round(-direcao, 6)) else -direcao
        R = np.array([*_base(w), w])
        z = float(R[2] @ p)
        chave = (id(corpo), tuple(np.round(w, 5)), round(z, 4))
        if chave not in self._secoes:
            corte = corpo.solido.transform(np.column_stack([R, np.zeros(3)])).slice(z)
            aneis = [Polygon(a) for a in corte.to_polygons() if len(a) > 2]
            self._secoes[chave] = [a for a in aneis if a.exterior.is_ccw]
        return (float(R[0] @ p), float(R[1] @ p)), self._secoes[chave]

    def _no_parafuso(self, s) -> list[_Corpo]:
        """As peças perto de um cilindro do parafuso, fora a laje (D-3482)."""
        return [c for c in self._perto(*_caixa(s)) if self.concreto.get(c.id) != LAJE]

    def _choca(self, q: _Parafuso) -> bool:
        """A cabeça, a porca ou a ponta da haste entra numa peça."""
        d, (o, w) = q.d / 1000.0, q.fora
        nut = 1.6 * d + 0.0095 if q.grupo.chumbador else 0.98 * d
        partes = [_cilindro(o, w, 0.92 * d, 5e-4, nut, 6), _cilindro(o, w, d / 2, 5e-4, max(q.haste - (0 if q.grupo.chumbador else q.espessura), nut), 12)]
        if not q.grupo.chumbador:
            partes.append(_cilindro(q.cabeca, -q.dir, 0.92 * d, 5e-4, 0.63 * d, 6))
        achou = False
        for s in partes:
            for c in self._no_parafuso(s):
                t, x = _em_comum(s, c.solido)
                if t >= _limite(c):
                    achou = True
                    self._anotar(CHOQUE, (q.grupo.id, c.id), f"{'chumbador' if q.grupo.chumbador else 'parafuso'} dentro da peça", np.mean(_caixa(x), axis=0), t, _arestas(x))
        return achou

    def _montagem(self, q: _Parafuso) -> None:
        """O parafuso tem de entrar por um dos lados e a chave tem de girar em um deles, a porca ou a cabeça (D-3480)."""
        d, r = q.d / 1000.0, raio_da_chave(q.d) / 1000.0
        lados = [q.fora] if q.grupo.chumbador else [q.fora, (q.cabeca, -q.dir)]
        dentro = next((x for o, w in lados for x in self.tubos if _no_vazio(x, o + 0.5 * d * w)), None)
        if dentro is not None:
            self._anotar(CHAVE, (q.grupo.id, dentro.id), "a porca ou a cabeça fica dentro do perfil fechado", q.cabeca, raio_da_chave(q.d), self._desenho(q))
            return
        sobra = q.haste - q.espessura if not q.grupo.chumbador else q.haste

        def todos(raio: float, alto: float, outros: bool = True) -> list:
            """O que atrapalha em cada lado; vazio quando um deles está livre, sem olhar o outro."""
            saida = []
            for o, w in lados:
                if (x := self._obstaculos(q, o, w, raio, alto, outros)) is None:
                    return []
                saida.append(x)
            return saida
        if chave := todos(r, max(sobra, d) + d):
            melhor = min(chave, key=lambda x: x[0])
            self._anotar(CHAVE, (q.grupo.id, *melhor[1]), f"a chave precisa de {_mm(1000 * r)} livres do eixo do parafuso", lados[0][0], melhor[0], self._desenho(q))
        elif not q.grupo.chumbador:
            if entrada := todos(0.92 * d, q.haste + 0.63 * d, False):
                self._anotar(CHAVE, (q.grupo.id, *entrada[0][1]), f"o parafuso de {_mm(1000 * q.haste)} não entra por nenhum dos lados", lados[0][0],
                             min(x[0] for x in entrada), self._desenho(q))

    def _obstaculos(self, q: _Parafuso, o, w, raio: float, alto: float, outros: bool = True) -> tuple[float, set[str]] | None:
        """(mm invadidos, peças) no cilindro que tem de estar livre; None quando está."""
        s, pior, quais = _cilindro(o, w, raio, 1e-3, alto), 0.0, set()
        for c in self._no_parafuso(s):
            t, _x = _em_comum(s, c.solido)
            if t >= _limite(c):
                pior, quais = max(pior, t), quais | {c.id}
        for x in (self.parafusos[k] for k in np.flatnonzero(np.abs(self.cabecas - o).max(axis=1) < alto + 0.3)) if outros else ():
            if x is not q and abs(x.dir @ w) > pa.DIRETO:
                for p in (x.cabeca, x.cabeca + x.espessura * x.dir):
                    v = p - o
                    if abs(v @ w) < alto and (longe := float(np.linalg.norm(v - (v @ w) * w))) > MESMO_FURO:
                        if (falta := raio + 0.8 * x.d / 1000.0 - longe) > TOLERANCIA / 1000.0:
                            pior, quais = max(pior, 1000 * falta), quais | ({x.grupo.id} - {q.grupo.id})
        return (pior, quais) if pior else None

    def entre_parafusos(self) -> None:
        qs = self.parafusos
        if len(qs) < 2:
            return
        # do meio da pega: dois parafusos que se tocam estão a menos da soma das hastes
        meio = np.array([q.cabeca + q.dir * q.espessura / 2 for q in qs])
        alcance = np.array([q.haste + 0.03 for q in qs])
        for k, a in enumerate(qs):
            for j in np.flatnonzero(np.linalg.norm(meio[k + 1:] - meio[k], axis=1) < np.maximum(alcance[k + 1:] + alcance[k], 3 * a.d / 1000)) + k + 1:
                b = qs[j]
                ids = (a.grupo.id, b.grupo.id)
                if abs(a.dir @ b.dir) > pa.DIRETO:
                    v = b.cabeca - a.cabeca
                    longe = float(np.linalg.norm(v - (v @ a.dir) * a.dir))
                    juntas = self._na_mesma_parede(a, b)
                    minimo = 2.7 * max(a.d, b.d)
                    if juntas and longe < MESMO_FURO:
                        self._anotar(REPETIDA, (*ids, *juntas) if a.lido and b.lido else ids, "dois parafusos no mesmo furo", meio[k], linhas=self._desenho(a))
                    elif juntas and 1000 * longe < minimo - 0.5:
                        self._anotar(ESPACAMENTO, (*ids, *juntas), f"furos a {_mm(1000 * longe)} entre centros; mínimo {_mm(minimo)}", (meio[k] + meio[j]) / 2,
                                     minimo - 1000 * longe, self._desenho(a) + self._desenho(b))
                elif (t := _em_comum(self._inteiro(a), self._inteiro(b)))[0] >= TOLERANCIA:
                    self._anotar(CHOQUE, ids, "um parafuso atravessa o outro", np.mean(_caixa(t[1]), axis=0), t[0], _arestas(t[1]))

    @staticmethod
    def _na_mesma_parede(a: _Parafuso, b: _Parafuso) -> list[str]:
        def paredes(q):
            return [(i, float((q.cabeca + q.dir * (x + y) / 2) @ a.dir)) for i, x, y in q.trechos]
        return list(dict.fromkeys(i for i, z in paredes(a) for j, w in paredes(b) if i == j and abs(z - w) < 0.005))

    @staticmethod
    def _inteiro(q: _Parafuso):
        d, (o, w) = q.d / 1000.0, q.fora
        return _cilindro(q.cabeca, q.dir, d / 2, -0.001, max(q.haste, q.espessura), 12) + _cilindro(o, w, 0.92 * d, 0.0, 0.98 * d, 6) + \
            _cilindro(q.cabeca, -q.dir, 0.92 * d, 0.0, 0.63 * d, 6)

    # --- ligações -------------------------------------------------------------------------------------------------------
    def sem_ligacao(self) -> None:
        from estructo.modelo.conjunto_de_pecas import trelicas
        vizinhos: dict[str, set[str]] = defaultdict(set)              # peça → as que se soldam ou se parafusam nela
        for s in self.e.soldas_metalicas:
            for i in s.secundarias:
                if s.principal in self.por_id and i in self.por_id:
                    vizinhos[s.principal].add(i)
                    vizinhos[i].add(s.principal)
                    self._contato(s.principal, i)
        ancoradas = self.ancoradas
        for presas in self.presos.values():
            for i in presas:
                vizinhos[i] |= presas - {i}
        treli = {i: k for k, t in enumerate(trelicas(self.e)) for i in t}
        da_treli = defaultdict(set)
        for i, k in treli.items():
            da_treli[k].add(i)
        perfis = {i for i, (t, _x) in self.todas.items() if t != ps.CHAPA and i in self.por_id and i not in self.detalhadas}
        soltas: set[frozenset] = set()
        nos: list[tuple[np.ndarray, set[str]]] = []
        for i in self.por_id:
            if i in perfis:
                for p, chega in self._pontas_sem_ligacao(i, vizinhos, ancoradas, da_treli.get(treli.get(i, -1), {i})):
                    if chega:
                        nos.append((p, {i, *chega}))
                    else:
                        self._anotar(SEM_LIGACAO, (i,), "sem placa de base nem chumbador", p)
        nos = _juntos(nos)
        # a macro já parou uma peça na outra: o que sobra em comum não é o encontro no nó, é a mesa que não cabe entre as do apoio (D-4060)
        cortadas = {frozenset(x.pecas[:2]) for x in self.e.ligacoes_metalicas if x.tipo in lgm.DE_PONTA and not x.problema}
        for a, b, t, x in self.nas_pontas:
            meio = np.mean(_caixa(x), axis=0)
            if frozenset((a, b)) in cortadas or not (a in treli and treli[a] == treli.get(b) or any({a, b} <= ids and float(np.linalg.norm(meio - p)) <= 2 * ALCANCE for p, ids in nos)):
                self._choque(a, b, t, x)
        for p, ids in nos:
            self._anotar(SEM_LIGACAO, ids, "se encontram sem solda nem parafuso", p)
        em_no = {i for _p, ids in nos for i in ids}
        for i in [i for i in self.por_id if i not in self.detalhadas and i not in self.concreto]:
            grupo = frozenset(self._componente(i, vizinhos, treli, da_treli))
            if grupo in soltas or grupo & em_no or grupo & ancoradas:
                continue
            soltas.add(grupo)
            if not grupo & perfis:
                self._anotar(SOLTA, grupo, "nenhum perfil recebe " + ("esta chapa" if len(grupo) == 1 else "estas chapas"), self._meio(i))
            elif not any(vizinhos[j] or self.em_choque[j] for j in grupo) and len(perfis) > 1:
                if encosta := self._encosta(grupo):
                    quem = "encostam" if len(grupo) == 1 else "a treliça encosta"
                    self._anotar(SEM_LIGACAO, (*grupo, *encosta), f"{quem} sem solda nem parafuso", self._meio(i))
                else:
                    self._anotar(SOLTA, grupo, "nada encosta " + ("nela" if len(grupo) == 1 else "na treliça"), self._meio(i))

    def _meio(self, i: str) -> np.ndarray:
        c = self.por_id[i][0]
        return (c.lo + c.hi) / 2

    def _contato(self, a: str, b: str) -> None:
        folga = min(x.solido.min_gap(y.solido, 1.0) for x in self.por_id[a] for y in self.por_id[b])
        if folga > pa.CONTATO:
            quanto = "a mais de 1 m uma da outra" if folga >= 0.999 else f"{_mm(1000 * folga)} entre elas"
            self._anotar(SEM_CONTATO, (a, b), quanto, self._meio(b), 1000 * folga)

    @staticmethod
    def _componente(i: str, vizinhos, treli, da_treli) -> set[str]:
        """Tudo o que está ligado à peça, direta ou indiretamente."""
        grupo, fila = {i}, [i]
        while fila:
            j = fila.pop()
            for k in (vizinhos.get(j, set()) | da_treli.get(treli.get(j, -1), set())) - grupo:
                grupo.add(k)
                fila.append(k)
        return grupo

    def _encosta(self, grupo: set[str]) -> set[str]:
        saida = set()
        for i in grupo:
            for a in self.por_id[i]:
                for b in self._perto(a.lo - ENCOSTA, a.hi + ENCOSTA):
                    if b.id not in grupo and b.id not in saida and a.solido.min_gap(b.solido, 2 * ENCOSTA) <= ENCOSTA:
                        saida.add(b.id)
        return saida

    def _pontas_sem_ligacao(self, i: str, vizinhos, ancoradas, iguais: set[str]) -> list[tuple[np.ndarray, set[str]]]:
        """[(ponta, em quem ela chega)] das que nenhuma solda ou parafuso prende. No pé do pilar sem nada embaixo, o conjunto é vazio."""
        pe = self.todas[i][0] == ps.PILAR
        pontas = self._pontas(i)
        if pe:                                       # o topo do pilar é de quem chega nele
            pontas = sorted(pontas, key=lambda q: q[0][2])[:1]
        saida = []
        for p, altura in pontas:
            if self._ligada(i, p, max(ALCANCE, 1.5 * altura), vizinhos, ancoradas):
                continue
            perto = {c.id for c in self._perto(p - FOLGA_DO_ENCONTRO, p + FOLGA_DO_ENCONTRO)} - iguais
            chega = {j for j in perto if self._recebe(i, j, p, so=len(iguais) == 1)}
            if chega or pe:
                saida.append((p, chega))
        return saida

    def _recebe(self, i: str, j: str, p, so: bool) -> bool:
        """A ponta p da peça i chega em j: num perfil (a treliça, fora as barras) ou no concreto que não é laje."""
        if j in self.concreto:
            return self.concreto[j] != LAJE and any(x.solido.min_gap(y.solido, 2 * ENCOSTA) <= ENCOSTA for x in self.por_id[i] for y in self.por_id[j])
        tipo = self.todas.get(j, (ps.CHAPA,))[0]
        if tipo == ps.CHAPA or tipo == ps.BARRA and not so:
            return False
        return j not in self.prismas or any(_na_peca(y, p) for y in self.prismas[j])

    def _ligada(self, i: str, p, alcance: float, vizinhos, ancoradas) -> bool:
        """Da ponta se chega, pelas chapas junto dela, a outro perfil ou a um chumbador."""
        def perto(j: str) -> bool:
            return any(float(np.linalg.norm(np.maximum(0.0, np.maximum(c.lo - p, p - c.hi)))) <= alcance for c in self.por_id[j])
        vistos, fila = {i}, [i]
        while fila:
            j = fila.pop()
            for k in vizinhos.get(j, set()) - vistos:
                vistos.add(k)
                if not perto(k):
                    continue
                if self.todas[k][0] != ps.CHAPA or k in ancoradas:
                    return True
                fila.append(k)
        return i in ancoradas


def _juntos(nos: list[tuple[np.ndarray, set[str]]]) -> list[tuple[np.ndarray, set[str]]]:
    """Um nó por lugar: as pontas próximas que têm uma peça em comum."""
    saida: list[tuple[np.ndarray, set[str]]] = []
    for p, ids in nos:
        ids = set(ids)
        perto = [k for k, (q, outros) in enumerate(saida) if outros & ids and float(np.linalg.norm(p - q)) <= ALCANCE]
        if perto:
            p = saida[perto[0]][0]
            for k in reversed(perto):
                ids |= saida.pop(k)[1]
        saida.append((p, ids))
    return saida


def _na_peca(x: pa.PrismaDeAco, p) -> bool:
    from shapely.geometry import Point
    q = x.local(p)
    if not x.s0 - FOLGA_DO_ENCONTRO <= q[0] <= x.s1 + FOLGA_DO_ENCONTRO:
        return False
    a, b = np.min(x.secao, axis=0) - FOLGA_DO_ENCONTRO, np.max(x.secao, axis=0) + FOLGA_DO_ENCONTRO
    return bool(np.all(q[1:] >= a) and np.all(q[1:] <= b)) and x.poligono.convex_hull.distance(Point(q[1], q[2])) <= FOLGA_DO_ENCONTRO


def _no_vazio(x: pa.PrismaDeAco, p) -> bool:
    from shapely.geometry import Point, Polygon
    q = x.local(p)

    def alem(n, s: float) -> float:                          # m para lá do corte, que passa pelo eixo
        n = (1.0, 0.0, 0.0) if n is None else n
        return (q[0] - s) + (q[1] * n[1] + q[2] * n[2]) / n[0]
    return alem(x.n0, x.s0) >= 0.0 >= alem(x.n1, x.s1) and Polygon(x.vazio).contains(Point(q[1], q[2]))
