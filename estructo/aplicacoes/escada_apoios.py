"""P.6g3a: os apoios da escada no corte A-A (pedido do Eng. Rodrigo, 15/11/2026: «os apoios devem ser representados,
seja viga, pilar ou laje»). Sem Qt.

O corte A-A (`escada_desenho`) é a vista ao longo da linha de subida, em (s, z): s em projeção a partir do pé
(`Escada.pontos[0]`) e z a partir do pé da escada (`escadas.perfil_da_lisa(e, 0)`). Cada apoio entra como um retângulo
(s0, s1, z_topo, altura) nessas coordenadas:

- s0 e s1: o trecho da linha de subida (a reta pelos dois pontos da escada) dentro do elemento em planta: a faixa da
  viga (`solidos.faixa_viga`, com o alinhamento e a excentricidade), a seção do pilar (`solidos.contorno_do_pilar`) ou
  o contorno da laje. Vale o trecho mais perto da ponta do apoio;
- z: o topo da viga e da laje fica no piso estrutural da ponta, descido do `dfs` da viga ou do rebaixo da laje. O piso
  estrutural do pé fica em z = −(camada de partida − camada dos degraus) (`escadas.deslocamento_do_concreto`) e o do
  topo, a subida (desnível do início − desnível do fim) acima dele. É a hipótese da D-354: o apoio está no piso da
  ponta que ele apoia, ainda que o pavimento dele tenha outra cota (o exemplo tem o Térreo com 3,00 m de altura e a
  escada do Tipo com 2,88 m de subida);
- apoio no patamar: o topo fica na face de cima do perfil no meio do trecho;
- pilar: a seção desce 0,80 m do piso da ponta e é interrompida (D-354), porque o corte é do lance;
- laje: as lajes do piso de cada ponta que continuam para fora da escada também entram (a do patamar de chegada, no
  topo, e a do piso de partida, no pé), da ponta até 0,30 m além da face de fora do apoio mais afastado (0,50 m sem
  apoio), sem passar do contorno da laje (D-354). Laje declarada como apoio entra do mesmo jeito.

Muro como apoio não é desenhado (vai o aviso): a seção do muro no corte da escada fica para o P.6g4.

No desenho (`escada_desenho`), os retângulos de cada ponta são unidos e o perfil da escada é tirado deles (pyclipper,
já no projeto), para as linhas do apoio não cruzarem o lance.
"""
from __future__ import annotations

import math
from dataclasses import dataclass

from estructo.geometria import solidos
from estructo.modelo import escadas as es

ALTURA_PILAR = 0.80             # m mostrados do pilar abaixo do piso da ponta (D-354)
ALEM_DO_APOIO = 0.30            # m de laje além da face de fora do apoio mais afastado (D-354)
LAJE_SEM_APOIO = 0.50           # m de laje além da ponta quando a ponta não tem apoio (D-354)
SONDA = 0.05                    # m para fora da ponta, para achar a laje do piso
TOL = 1e-9


@dataclass(frozen=True)
class ApoioNoCorte:
    tipo: str                   # "Viga", "Pilar" ou "Laje"
    nome: str
    extremo: str                # "Início", "Fim" ou "Patamar"
    s0: float                   # m, em projeção a partir do pé
    s1: float
    z_topo: float               # m, a partir do pé da escada
    altura: float               # m

    def retangulo(self) -> list[tuple[float, float]]:
        zb = self.z_topo - self.altura
        return [(self.s0, zb), (self.s1, zb), (self.s1, self.z_topo), (self.s0, self.z_topo)]


def intervalos_na_reta(poligono, origem, direcao) -> list[tuple[float, float]]:
    """Trechos [s0, s1] da reta origem + s·direcao (direcao unitária) dentro do polígono, em ordem."""
    ox, oy = origem
    ux, uy = direcao
    pts = list(poligono)
    cortes = []
    for (ax, ay), (bx, by) in zip(pts, pts[1:] + pts[:1]):
        ex, ey = bx - ax, by - ay
        den = ux * ey - uy * ex
        if abs(den) < TOL:
            continue                                   # aresta paralela à reta
        wx, wy = ax - ox, ay - oy
        t = (wx * ey - wy * ex) / den                  # posição na reta
        k = (wx * uy - wy * ux) / den                  # posição na aresta
        if -TOL <= k <= 1 + TOL:
            cortes.append(t)
    cortes = sorted(set(round(c, 9) for c in cortes))
    trechos = []
    for a, b in zip(cortes, cortes[1:]):
        m = (a + b) / 2
        if b - a > TOL and _dentro((ox + ux * m, oy + uy * m), pts):
            trechos.append((a, b))
    return trechos


def _dentro(p, pts) -> bool:
    x, y = p
    dentro = False
    for (ax, ay), (bx, by) in zip(pts, pts[1:] + pts[:1]):
        if (ay > y) != (by > y) and x < ax + (y - ay) * (bx - ax) / (by - ay):
            dentro = not dentro
    return dentro


def _mais_perto(trechos, s_alvo: float):
    if not trechos:
        return None
    return min(trechos, key=lambda t: 0.0 if t[0] <= s_alvo <= t[1] else min(abs(t[0] - s_alvo), abs(t[1] - s_alvo)))


def _faixas_da_viga(viga):
    pts = [tuple(map(float, q)) for q in viga.pontos]
    for a, b in zip(pts, pts[1:]):
        yield solidos.faixa_viga(a, b, float(viga.b), viga.alinhamento, float(viga.excentricidade or 0.0))


def _localizar(edificio, ident):
    from estructo.modelo import comandos as cmd
    try:
        return cmd.localizar(edificio, ident)
    except Exception:                                  # noqa: BLE001 — apoio que não existe mais: fica de fora
        return None


def _topo_do_perfil(perfil, s: float) -> float:
    """z da face de cima do perfil na vertical s (o maior z dos cruzamentos)."""
    zs = []
    for (ax, az), (bx, bz) in zip(perfil, perfil[1:] + perfil[:1]):
        if min(ax, bx) - TOL <= s <= max(ax, bx) + TOL:
            zs.append(max(az, bz) if abs(bx - ax) < TOL else az + (s - ax) * (bz - az) / (bx - ax))
    return max(zs) if zs else 0.0


def apoios_no_corte(edificio, pavimento, escada) -> tuple[tuple[ApoioNoCorte, ...], list[str]]:
    """Os apoios da escada no corte A-A (cabeçalho) e os avisos dos que não são desenhados."""
    (x0, y0), (x1, y1) = (tuple(map(float, q)) for q in escada.pontos[:2])
    L = math.hypot(x1 - x0, y1 - y0)
    if L <= TOL:
        return (), []
    u = ((x1 - x0) / L, (y1 - y0) / L)
    o = (x0, y0)
    desl = es.deslocamento_do_concreto(escada)
    piso = {"Início": -desl, "Fim": es.subida(escada) - desl}
    perfil = es.perfil_da_lisa(escada)
    alvo = {"Início": 0.0, "Fim": L}
    pav_da_ponta: dict[str, str] = {}
    saida: list[ApoioNoCorte] = []
    avisos: list[str] = []
    for a in getattr(escada, "apoios", None) or ():
        achado = _localizar(edificio, a.elemento_id)
        if achado is None:
            avisos.append(f"{escada.nome}: apoio {a.tipo} {a.elemento_id} não existe no modelo; fica fora do corte")
            continue
        tipo, pav_id, _i, el = achado
        if tipo not in ("Viga", "Pilar", "Laje"):
            avisos.append(f"{escada.nome}: apoio {tipo} {getattr(el, 'nome', '')} não é desenhado no corte (P.6g4)")
            continue
        if tipo == "Viga":
            trechos = [t for f in _faixas_da_viga(el) for t in intervalos_na_reta(f, o, u)]
        elif tipo == "Pilar":
            lance = next((la for la in el.lances if la.pavimento_id == pav_id), None) or \
                next((la for la in el.lances if la.pavimento_id == pavimento.id), el.lances[0])
            trechos = intervalos_na_reta(solidos.contorno_do_pilar(el, lance), o, u)
        else:
            trechos = intervalos_na_reta([tuple(map(float, q)) for q in el.contorno], o, u)
        s_alvo = alvo.get(a.extremo, L / 2)
        t = _mais_perto(trechos, s_alvo)
        if t is None:
            avisos.append(f"{escada.nome}: o apoio {getattr(el, 'nome', '')} não cruza a linha de subida; fica fora do "
                          "corte")
            continue
        if a.extremo in piso:
            z = piso[a.extremo]
            if pav_id:
                pav_da_ponta.setdefault(a.extremo, pav_id)
        else:
            z = _topo_do_perfil(perfil, (t[0] + t[1]) / 2)
        if tipo == "Viga":
            saida.append(ApoioNoCorte("Viga", el.nome, a.extremo, t[0], t[1], z - float(el.dfs or 0.0), float(el.h)))
        elif tipo == "Pilar":
            saida.append(ApoioNoCorte("Pilar", el.nome, a.extremo, t[0], t[1], z, ALTURA_PILAR))
        else:
            fora = _fora(t, a.extremo, L, saida)
            if fora is not None:
                saida.append(ApoioNoCorte("Laje", el.nome, a.extremo, *fora, z - float(el.rebaixo or 0.0),
                                          float(el.espessura)))
    # as lajes do piso de cada ponta que continuam para fora da escada
    declaradas = {(x.extremo, x.nome) for x in saida if x.tipo == "Laje"}
    for extremo, sonda in (("Início", -SONDA), ("Fim", L + SONDA)):
        pav_id = pav_da_ponta.get(extremo) or _pavimento_do_piso(edificio, pavimento, escada, extremo)
        pav = next((p for p in edificio.pavimentos if p.id == pav_id), None)
        if pav is None:
            continue
        ponto = (o[0] + u[0] * sonda, o[1] + u[1] * sonda)
        for laje in pav.lajes:
            contorno = [tuple(map(float, q)) for q in laje.contorno]
            if (extremo, laje.nome) in declaradas or not _dentro(ponto, contorno):
                continue
            t = _mais_perto(intervalos_na_reta(contorno, o, u), sonda)
            fora = _fora(t, extremo, L, saida)
            if fora is not None:
                saida.append(ApoioNoCorte("Laje", laje.nome, extremo, *fora,
                                          piso[extremo] - float(laje.rebaixo or 0.0), float(laje.espessura)))
            break
    return tuple(saida), avisos


def _fora(t, extremo: str, L: float, apoios) -> tuple[float, float] | None:
    """O trecho da laje para fora da ponta: da ponta até ALEM_DO_APOIO além do apoio mais afastado (LAJE_SEM_APOIO sem
    apoio), sem passar do contorno `t`."""
    if t is None or extremo not in ("Início", "Fim"):
        return None
    da_ponta = [x for x in apoios if x.extremo == extremo and x.tipo != "Laje"]
    if extremo == "Início":
        alcance = min([x.s0 for x in da_ponta], default=0.0) - (ALEM_DO_APOIO if da_ponta else LAJE_SEM_APOIO)
        s0, s1 = max(t[0], min(alcance, 0.0)), min(t[1], 0.0)
    else:
        alcance = max([x.s1 for x in da_ponta], default=L) + (ALEM_DO_APOIO if da_ponta else LAJE_SEM_APOIO)
        s0, s1 = max(t[0], L), min(t[1], max(alcance, L))
    return (s0, s1) if s1 - s0 > 1e-6 else None


def _pavimento_do_piso(edificio, pavimento, escada, extremo: str) -> str | None:
    """O pavimento do piso da ponta: o da escada no topo sem desnível do fim; no pé, o pavimento com uma ocorrência na
    cota do pé (na primeira ocorrência da escada) ou, se a escada se repete com a altura do pavimento igual à subida,
    o próprio pavimento (a ocorrência de baixo)."""
    tol = 0.01
    if extremo == "Fim" and abs(float(escada.desnivel_fim)) <= tol:
        return pavimento.id
    try:
        cota = next(i.cota for i in edificio.instancias_de(pavimento.id) if i.indice == 1)
    except StopIteration:
        return None
    desn = float(escada.desnivel_inicio) if extremo == "Início" else float(escada.desnivel_fim)
    nivel = cota - desn
    for p in edificio.pavimentos:
        if any(abs(i.cota - nivel) <= tol for i in edificio.instancias_de(p.id)):
            return p.id
    if extremo == "Início" and (pavimento.repeticoes or 1) > 1 and abs(float(pavimento.pe_direito) - desn) <= tol:
        return pavimento.id
    return None


def para_lista(apoios) -> list[dict]:
    return [{"tipo": a.tipo, "nome": a.nome, "extremo": a.extremo, "s0": a.s0, "s1": a.s1, "z_topo": a.z_topo,
             "altura": a.altura} for a in apoios]


def de_lista(dados) -> tuple[ApoioNoCorte, ...]:
    if not isinstance(dados, list):
        raise ValueError("apoios da escada: esperada lista")
    saida = []
    for d in dados:
        if not isinstance(d, dict) or set(d) != set(ApoioNoCorte.__dataclass_fields__):
            raise ValueError("apoios da escada: campos inválidos")
        saida.append(ApoioNoCorte(str(d["tipo"]), str(d["nome"]), str(d["extremo"]), float(d["s0"]), float(d["s1"]),
                                  float(d["z_topo"]), float(d["altura"])))
    return tuple(saida)


def poligonos(apoios, perfil) -> list[list[tuple[float, float]]]:
    """Os contornos a desenhar: a união dos retângulos de cada ponta, sem o perfil da escada (pyclipper)."""
    import pyclipper
    if not apoios:
        return []
    k = 1e6
    saida = []
    for extremo in dict.fromkeys(a.extremo for a in apoios):
        pc = pyclipper.Pyclipper()
        for a in apoios:
            if a.extremo == extremo:
                pc.AddPath([(round(x * k), round(z * k)) for x, z in a.retangulo()], pyclipper.PT_SUBJECT, True)
        for tri in _ligacoes(apoios, perfil, extremo):
            pc.AddPath([(round(x * k), round(z * k)) for x, z in tri], pyclipper.PT_SUBJECT, True)
        uniao = pc.Execute(pyclipper.CT_UNION, pyclipper.PFT_NONZERO, pyclipper.PFT_NONZERO)
        pc = pyclipper.Pyclipper()
        pc.AddPaths(uniao, pyclipper.PT_SUBJECT, True)
        pc.AddPath([(round(x * k), round(z * k)) for x, z in perfil], pyclipper.PT_CLIP, True)
        for pol in pc.Execute(pyclipper.CT_DIFFERENCE, pyclipper.PFT_NONZERO, pyclipper.PFT_NONZERO):
            saida.append([(x / k, z / k) for x, z in pol])
    return saida


def contorno_unido(apoios, perfil) -> list[list[tuple[float, float]]]:
    """A escada e os apoios como uma peça só (pedido do Eng. Rodrigo, 23/11/2026: «a escada e apoios devem virar algo
    contínuo, sem interrupção»): a união do perfil do lance, dos retângulos dos apoios e das ligações do topo, sem as
    linhas entre o lance e a viga."""
    import pyclipper
    k = 1e6
    pc = pyclipper.Pyclipper()
    pc.AddPath([(round(x * k), round(z * k)) for x, z in perfil], pyclipper.PT_SUBJECT, True)
    for a in apoios:
        pc.AddPath([(round(x * k), round(z * k)) for x, z in a.retangulo()], pyclipper.PT_SUBJECT, True)
    for extremo in dict.fromkeys(a.extremo for a in apoios):
        for tri in _ligacoes(apoios, perfil, extremo):
            pc.AddPath([(round(x * k), round(z * k)) for x, z in tri], pyclipper.PT_SUBJECT, True)
    uniao = pc.Execute(pyclipper.CT_UNION, pyclipper.PFT_NONZERO, pyclipper.PFT_NONZERO)
    return [[(x / k, z / k) for x, z in pol] for pol in uniao]


def _ligacoes(apoios, perfil, extremo: str) -> list[list[tuple[float, float]]]:
    """No topo, o fundo do lance segue reto até o fundo da laje de chegada, como na prancha de escada do escritório:
    o triângulo entre a face do topo do lance (s = L), o fundo da laje e o prolongamento do fundo do lance."""
    if extremo != "Fim":
        return []
    (s0, z0), (s1, z1) = perfil[0], perfil[1]
    if abs(s1 - s0) < TOL or abs(z1 - z0) < TOL:
        return []
    tg = (z1 - z0) / (s1 - s0)
    saida = []
    for a in apoios:
        if a.extremo == "Fim" and a.tipo == "Laje":
            zb = a.z_topo - a.altura
            if zb > z1 + 1e-6:
                saida.append([(s1, z1), (s1 + (zb - z1) / tg, zb), (s1, zb)])
    return saida
