"""MET.25k: os cordões da chapa cortada no esquadro que chega inclinada à outra peça e só a toca numa quina, como a mesa da mísula (D-3928). Sem Qt.

Com φ entre a borda da chapa e a face da outra peça, o diedro é de 90° − φ do lado da quina, 90° + φ do lado oposto, onde sobra a fresta t·tan φ, e φ na
frente da borda. Com a borda em bisel (MET.25m, D-4001), ela encosta inteira na face e a fresta some; os ângulos são os mesmos. O filete só vale entre 60° e 120° (AWS D1.1; D-3350): perto do esquadro ele cabe dos dois lados da chapa; com a chapa quase deitada na
outra peça, só na frente da borda."""
from __future__ import annotations

import math
from dataclasses import dataclass, replace

import numpy as np

from estructo.aco import cordoes as cd
from estructo.aco import ligacoes as lig
from estructo.geometria import pecas_de_aco as pa
from estructo.modelo import pecas_soldadas as ps
from estructo.modelo import perfis_metalicos as pf

NO_ESQUADRO = 0.8                # graus: até aqui as faces são paralelas, e o contato é o de `cordoes.regioes`
FOLGA = 0.5                      # graus, do arredondamento das medidas
FILETE_DE = 60.0                 # graus, do diedro mais fechado em que o filete vale
AO_LADO = 0.004                  # m: do canto ao ponto em que se vê se outra peça ocupa o lugar do cordão
SO_PENETRACAO = "as peças se encontram a {:.0f}°, e fora de 60° a 120° o filete não vale: use penetração total"
DE_QUE_LADO = "solda de um lado só na ponta inclinada: do lado de fora a fresta na raiz não deixa o filete valer; corte a ponta em bisel ou solde os dois lados"
SEM_O_DE_FORA = "só o cordão do lado da quina conta: do outro, a ponta no esquadro deixa uma fresta de {:.1f} mm; se faltar solda, corte a ponta em bisel, aumente a perna ou use penetração total"
NA_FRENTE = "só o cordão da frente da chapa conta: do lado de dentro o ângulo é fechado demais para o filete"
MAIOR_QUE_A_BORDA = "a perna conta só até {:.1f} mm, o que cabe na borda da chapa"


@dataclass(frozen=True)
class Quina:
    """A linha em que a chapa toca a face."""
    trechos: tuple                                   # ((ponta, ponta) no edifício, m)
    chapa: object                                    # os prismas
    alvo: object
    n: np.ndarray                                    # a normal da borda, para fora da chapa
    m: np.ndarray                                    # a da face, para o lado da chapa
    x: np.ndarray                                    # na espessura, da quina que toca à outra
    phi: float                                       # graus entre a borda e a face
    entra: float                                     # mm, quanto a quina passa da face, na peça lançada pelo meio da espessura
    primeira: bool                                   # a chapa é a primeira das duas peças da solda
    em_bisel: bool = False                           # a borda é paralela à face e encosta inteira nela

    @property
    def t(self) -> float:
        return 1000 * (self.chapa.s1 - self.chapa.s0)

    @property
    def outra(self) -> np.ndarray:
        """m, na face, da quina que toca à outra."""
        na_face = self.x - self.m * (self.x @ self.m)
        return self.t / 1000 * na_face / (na_face @ na_face if self.em_bisel else 1.0)


def _trechos(meio: np.ndarray, e: np.ndarray, borda: np.ndarray, m: np.ndarray, faces: list) -> list:
    """O que a linha da quina, de direção `e`, tem em cima das faces do alvo."""
    from shapely.geometry import LineString, Polygon
    from shapely.ops import unary_union
    y = np.cross(m, e)
    plano = unary_union([Polygon([((p - meio) @ e, (p - meio) @ y) for p in g]).buffer(1e-6) for g in faces])
    s = (borda - meio) @ e
    corte = plano.intersection(LineString([(s.min(), 0.0), (s.max(), 0.0)]))
    return [sorted(p[0] for p in g.coords) for g in getattr(corte, "geoms", [corte]) if g.geom_type == "LineString" and g.length > cd.MENOR]


def _para_fora(chapa, meio: np.ndarray, n: np.ndarray) -> np.ndarray:
    """A normal da borda para o lado sem chapa. No rasgo ela aponta para o meio da peça, e a posição do centro não a diz (D-4502)."""
    return n if any(u < -cd.MENOR and abs(v) < cd.MENOR for u, v in chapa.trechos(meio, n)) else -n


def regioes(a, b) -> list[cd.Regiao]:
    """Onde a quina da borda de uma chapa toca uma face da outra peça, sem encostar a borda inteira, ou onde a borda em bisel encosta."""
    from shapely.geometry import box
    if np.any(a.caixa[0] > b.caixa[1] + pa.CONTATO) or np.any(b.caixa[0] > a.caixa[1] + pa.CONTATO):
        return []
    saida = []
    for chapa, alvo, vira in ((a, b, False), (b, a, True)):
        if chapa.nome:
            continue
        x, t = chapa.R[:, 0], chapa.s1 - chapa.s0
        for f in chapa.faces[2:]:
            n, meio = cd._normal(f), f.mean(0)  # noqa: SLF001
            e, para_fora = np.cross(x, n), _para_fora(chapa, meio, n)
            e = e / np.linalg.norm(e)
            em_bisel = abs(float(x @ n)) > math.sin(math.radians(NO_ESQUADRO))
            planos: list[list] = []                  # [normal para o lado da chapa, ponto, faces]
            for g in alvo.faces[2:] if alvo.nome else alvo.faces[:2]:
                m = cd._normal(g)  # noqa: SLF001
                m = m if para_fora @ m < 0 else -m
                if abs(float(m @ e)) > 0.01:         # inclinada também ao longo da borda
                    continue
                if (q := next((q for q in planos if q[0] @ m > 0.99999 and abs(float((g[0] - q[1]) @ m)) < 1e-4), None)) is None:
                    planos.append(q := [m, g[0], []])
                q[2].append(g)
            for m, ponto, faces in planos:
                phi = math.degrees(math.acos(min(max(float(-para_fora @ m), -1.0), 1.0)))
                if em_bisel:
                    if phi > NO_ESQUADRO:            # o bisel é de outro ângulo que o da face
                        continue
                    phi = math.degrees(math.asin(min(abs(float(x @ m)), 1.0)))
                elif not NO_ESQUADRO < phi < 90.0 - NO_ESQUADRO:
                    continue
                toca = x if x @ m < 0 else -x        # da outra quina para a que toca
                quina = meio + t / 2 * ((d := toca - m * (toca @ m)) / (d @ d) if em_bisel else toca)
                alto = float((quina - ponto) @ m)
                if not -t / 2 * math.sin(math.radians(phi)) - pa.CONTATO <= alto <= pa.CONTATO:
                    continue
                na_face = quina - alto * m
                if not (trechos := _trechos(na_face, e, f, m, faces)):
                    continue
                y = np.cross(m, e)
                k = Quina(tuple((na_face + s0 * e, na_face + s1 * e) for s0, s1 in trechos), chapa, alvo, para_fora, m, -toca, phi, max(-1000 * alto, 0.0), not vira, em_bisel)
                lado = 1.0 if y @ -toca > 0 else -1.0
                fundo = max(float(np.linalg.norm(k.outra)), cd.MENOR)
                for s0, s1 in trechos:
                    p = box(s0, min(0.0, lado * fundo), s1, max(0.0, lado * fundo))
                    saida.append(cd.Regiao(na_face, e, y, p, (p, p), (False, False), quina=k))
                    k = None                         # a linha inteira vai com a primeira
    return saida


def no_lugar_de(rs: list[cd.Regiao], quinas: list[cd.Regiao]) -> bool:
    """Se o contato é o das quinas: nenhum outro ou, no perfil, só o dos lados das duas peças, à mesma face, onde a chapa entra um pouco nele. No perfil, vale para a
    chapa que passa dos dois lados da alma, como a mesa da mísula, e para a que chega à face da alma ou à do tubo retangular; o enrijecedor diagonal, de um lado só dela, fica como estava."""
    def falso(r: cd.Regiao) -> bool:
        k = quinas[0].quina
        dentro = r.ponto(r.poligono.representative_point().coords[0])
        n = r.normal if (np.concatenate(k.chapa.faces[:2]).mean(0) - dentro) @ r.normal > 0 else -r.normal
        return any(u < 0 < v for u, v in k.alvo.trechos(dentro + 0.001 * n, n))              # os dois do mesmo lado do plano
    if not quinas:
        return False
    k = quinas[0].quina
    if k.em_bisel:
        return True
    if not k.alvo.nome:
        return not rs
    forma = pf.perfil(k.alvo.nome).forma
    if forma == "TR" or forma in ("I", "U") and abs(k.m @ k.alvo.R[:, 1]) > 0.7:                # na alma e na parede do tubo, a chapa está toda de um lado dela (MET.25n e MET.25r)
        return all(falso(r) for r in rs)
    y = k.alvo.local(np.concatenate(k.chapa.faces[:2]))[:, 1]
    return y.min() < -pa.CONTATO and y.max() > pa.CONTATO and all(falso(r) for r in rs)


def _livres(p: np.ndarray, q: np.ndarray, desvio: np.ndarray, vizinhos) -> list:
    """Os pedaços da linha p-q que nenhuma peça vizinha ocupa ao lado dela, a `desvio`."""
    L = float(np.linalg.norm(q - p))
    d = (q - p) / L
    ocupado = sorted((max(u, 0.0), min(v, L)) for z in vizinhos for u, v in z.trechos(p + desvio, d) if u < L and v > 0)
    saida, de = [], 0.0
    for u, v in ocupado:
        if u - de > cd.MENOR:
            saida.append((p + de * d, p + u * d))
        de = max(de, v)
    return saida + ([(p + de * d, q)] if L - de > cd.MENOR else [])


def linhas(rs: list[cd.Regiao], lados: str) -> list[tuple]:
    """Para o desenho: a linha em que a borda inclinada toca e, em bisel, a do outro lado da espessura."""
    return [(p + d, q + d) for r in rs if (k := r.quina) is not None for d in ((0.0 * k.outra, k.outra) if k.em_bisel and lados != ps.UM_LADO else (0.0 * k.outra,)) for p, q in k.trechos]


def _cordoes(k: Quina, tipo: str, lados: str, perna: float, vizinhos, na_quina: bool) -> tuple[list[list[cd.Cordao]], list[str]]:
    """As leituras possíveis da solda, e vale a pior, com os avisos."""
    t, phi = k.t, k.phi
    outra = k.outra                                   # debaixo da borda
    por_dentro = outra / np.linalg.norm(outra)

    def cordao(p, q, parede: float, abertura=0.0, fresta=0.0, limite=0.0) -> cd.Cordao:
        onde = p + (q - p) / 4 + 0.001 * por_dentro   # longe do meio, onde a alma do pilar está atrás da mesa
        fundo = cd._fundo(k.alvo, onde, k.m)  # noqa: SLF001
        return cd.Cordao(p, q, k.n, parede, (0.0, fundo) if k.primeira else (fundo, 0.0), False, abertura, fresta, limite)
    if tipo == ps.TOTAL:
        if phi > 45.0 and not k.em_bisel:
            return [[cordao(p, q, t) for p, q in k.trechos]], []
        return [[c for p, q in k.trechos for c in (cordao(p, q, t / 2), cordao(p + outra, q + outra, t / 2))]], []
    if phi >= FILETE_DE - FOLGA and not k.em_bisel:
        cabe = lig.perna_maxima_na_borda(t - k.entra / math.sin(math.radians(phi)))
        return [[cordao(p, q, t, limite=cabe) for p, q in k.trechos]], [NA_FRENTE, *([MAIOR_QUE_A_BORDA.format(cabe).replace(".", ",")] if perna > cabe + 1e-6 else [])]
    if 90.0 - phi < FILETE_DE - FOLGA:
        raise cd.SemConta(SO_PENETRACAO.format(90.0 - phi))
    da_quina = [x for p, q in k.trechos for x in _livres(p, q, AO_LADO * (k.m - por_dentro), vizinhos)]
    fresta = 0.0 if k.em_bisel else t * math.tan(math.radians(phi))
    dentro = [cordao(p, q, t / 2) for p, q in da_quina]
    fora = [cordao(p + outra, q + outra, t / 2, phi, fresta) for u, w in k.trechos for p, q in _livres(u, w, outra + AO_LADO * (k.m + por_dentro), vizinhos)]
    a, b = perna * math.cos(math.radians(45.0)), fora[0].garganta(perna) if fora and fresta <= cd.FRESTA_MAXIMA else 0.0
    if lados == ps.UM_LADO and not na_quina:         # o modelo não diz qual dos dois
        if b <= 0.0 or not dentro:
            raise cd.SemConta(DE_QUE_LADO)
        return [[replace(c, parede=t) for c in x] for x in (dentro, fora)], []
    comprimento = lambda cs: sum(c.comprimento for c in cs)  # noqa: E731
    # a força por metro é igual em todos: com o de fora fraco demais, os dois juntos resistem menos que o de dentro
    if lados != ps.UM_LADO and min(a, b) * comprimento(dentro + fora) > a * comprimento(dentro):
        return [dentro + fora], []
    if not dentro:
        raise cd.SemConta(cd.SEM_CANTO)
    return [[replace(c, parede=t) for c in dentro]], [] if lados == ps.UM_LADO else [SEM_O_DE_FORA.format(fresta).replace(".", ",")]


def grupos(rs: list[cd.Regiao], tipo: str, lados: str, perna: float, vizinhos, na_quina: bool = False) -> list[cd.Grupo]:
    """Os cordões das quinas de `regioes`. `vizinhos`: os prismas das outras peças soldadas na chapa, que interrompem o cordão do lado da quina. `na_quina`: a solda de um
    lado só é a do lado que toca."""
    opcoes: list[list[cd.Cordao]] = [[]]
    avisos: list[str] = []
    for k in (r.quina for r in rs if r.quina is not None):
        leituras, deles = _cordoes(k, tipo, lados, perna, vizinhos, na_quina)
        opcoes = [op + n for op in opcoes for n in leituras]
        avisos += deles
    return [cd.Grupo(op, True, "; ".join(dict.fromkeys(avisos))) for op in opcoes]
