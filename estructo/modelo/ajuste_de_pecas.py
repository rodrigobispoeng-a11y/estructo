"""Ferramentas de ajuste dos perfis e chapas (MET.34, pedido do Eng. Rodrigo de 25/12/2026, «como no Advance Steel»): estender até outra peça,
enrijecer no plano do SCU, espelhar em qualquer plano e copiar com ajuste. Sem Qt.

O recorte no encontro é uma macro de ligação (`geometria.recorte_no_encontro`); dividir, unir, cortar e ajustar a ponta da linha estão em
`edicao_especial`; copiar por distância, em `nos_metalicos`. Aqui o perfil estendido muda só na ponta (MET.32): a linha do pórtico fica onde está.

O SCU, o sistema de coordenadas do usuário, é uma `VistaTrabalho`: a origem, X em `u`, Y em `v` e Z na normal.
"""
from __future__ import annotations

import copy
import math
from dataclasses import replace

import numpy as np

from estructo.modelo import barras_metalicas as bm
from estructo.modelo import cargas_3d as c3
from estructo.modelo import comandos as cm
from estructo.modelo import ligacoes_modelo as lgm
from estructo.modelo import pecas_soldadas as ps
from estructo.modelo import vistas_trabalho as vt

ALCANCE = 5.0                    # m, da ponta da peça até a face procurada
RASANTE = 0.10                   # cosseno: o plano quase paralelo à peça não a corta
SCU = "SCU"
DO_INICIO, DO_FIM, DO_MEIO, DA_MAIS_PERTO = "Do início", "Do fim", "Do meio", "Da ponta mais perto"
REFERENCIAS = (DA_MAIS_PERTO, DO_INICIO, DO_FIM, DO_MEIO)


# --- o SCU --------------------------------------------------------------------------------------------------------------
def scu_na_peca(edificio, ident: str, ponto=None) -> vt.VistaTrabalho:
    """O SCU atravessado na peça, no ponto do eixo mais perto de `ponto` (sem ele, no meio): X na largura da seção, Y na altura e Z ao longo."""
    if ident in {c.id for c in edificio.chapas_metalicas}:
        c = next(c for c in edificio.chapas_metalicas if c.id == ident)
        x, y = c.contorno[0]
        return vt.VistaTrabalho(SCU, tuple(c.ponto(x, y)), tuple(c.u), tuple(c.v))
    trechos = _trechos(edificio, ident)
    p = np.array(ponto if ponto is not None else _meio(trechos[0]), float)

    def no_eixo(q):
        a = q.R[:, 0]
        return q.origem + min(q.s1, max(q.s0, float((p - q.origem) @ a))) * a
    q = min(trechos, key=lambda q: float(np.linalg.norm(no_eixo(q) - p)))
    return vt.VistaTrabalho(SCU, _t(no_eixo(q)), _t(q.R[:, 1]), _t(q.R[:, 2]))


def scu_por_pontos(origem, em_x, do_lado_de_y) -> vt.VistaTrabalho:
    """A origem, um ponto do eixo X e um do lado de Y; o Y sai perpendicular ao X no plano dos três."""
    o, x, y = (np.array(p, float) for p in (origem, em_x, do_lado_de_y))
    if np.linalg.norm(x - o) < 1e-6 or np.linalg.norm(np.cross(x - o, y - o)) < 1e-6 * np.linalg.norm(x - o) * max(np.linalg.norm(y - o), 1e-6):
        raise cm.ComandoRecusado("os três pontos estão na mesma reta")
    u = _uni(x - o)
    return vt.VistaTrabalho(SCU, _t(o), _t(u), _t(_uni(y - o - float((y - o) @ u) * u)))


def girar_scu(scu: vt.VistaTrabalho, eixo: str, angulo: float) -> vt.VistaTrabalho:
    """Girado de `angulo` (rad) em torno do próprio eixo X, Y ou Z, anti-horário para quem olha da ponta do eixo."""
    x, y, z = (np.array(d) for d in (scu.u, scu.v, scu.normal))
    c, s = math.cos(angulo), math.sin(angulo)
    u, v = {"X": (x, c * y + s * z), "Y": (c * x - s * z, y), "Z": (c * x + s * y, c * y - s * x)}[eixo]
    return replace(scu, u=_t(u), v=_t(v))


def mover_scu(scu: vt.VistaTrabalho, dx: float = 0.0, dy: float = 0.0, dz: float = 0.0) -> vt.VistaTrabalho:
    """Nos próprios eixos."""
    return replace(scu, origem=_t(np.array(scu.origem) + dx * np.array(scu.u) + dy * np.array(scu.v) + dz * np.array(scu.normal)))


def _t(p) -> tuple[float, float, float]:
    return tuple(round(float(c), 9) + 0.0 for c in p)


def _trechos(edificio, ident: str) -> list:
    from estructo.geometria.pecas_de_aco import prismas
    qs = [q for q in prismas(edificio, {ident}, inteiras=True)]
    if not qs:
        raise cm.ComandoRecusado("escolha um perfil de aço reto")
    return qs


def _meio(q) -> np.ndarray:
    return q.origem + (q.s0 + q.s1) / 2 * q.R[:, 0]


# --- enrijecedor no SCU -------------------------------------------------------------------------------------------------
def enrijecer_no_scu(edificio, ids, scu: vt.VistaTrabalho, parametros: dict | None = None, no_esquadro: bool = False, puladas: list | None = None):
    """Enrijecedores no plano XY do SCU em cada perfil que ele atravessa. `no_esquadro`: no mesmo ponto do eixo, perpendicular à peça."""
    from estructo.geometria import ligacoes_metalicas as gl
    pecas = ps.pecas(edificio)
    ids = [i for i in dict.fromkeys(ids) if i in pecas and pecas[i][0] != ps.CHAPA]
    if not ids:
        raise cm.ComandoRecusado("escolha os perfis a enrijecer")
    n, o, novas, nomes, motivos = np.array(scu.normal), np.array(scu.origem), [], [], []
    for i in ids:
        x = lgm.LigacaoMetalica(tipo=lgm.ENRIJECEDORES, pecas=[i])
        try:
            linhas = gl._linhas(gl._Obra(edificio, x), i)  # noqa: SLF001
            trechos, inicio, eixo = min(linhas, key=lambda t: float(np.linalg.norm((o - t[1]) - ((o - t[1]) @ t[2]) * t[2])))
            c = float(n @ eixo)
            if abs(c) < RASANTE:
                raise lgm.LigacaoInvalida(f"o plano do SCU corre ao longo de {pecas[i][1].nome}: gire o SCU para ele atravessar a peça")
            por_largura, por_altura = (math.atan(-float(n @ trechos[0].R[:, k]) / c) for k in (1, 2))
            if not no_esquadro and max(abs(por_largura), abs(por_altura)) > math.radians(60) + 1e-9:
                raise lgm.LigacaoInvalida(f"o plano do SCU está inclinado mais de 60° em {pecas[i][1].nome}")
            s = float((o - inicio) @ n) / c
            comprimento = max(float((q.origem + q.s1 * eixo - inicio) @ eixo) for q in trechos)
            if not 0.0 <= s <= comprimento:
                raise lgm.LigacaoInvalida(f"o plano do SCU não passa por {pecas[i][1].nome}")
            v = {**(parametros or {}), "posicao": round(1000 * s, 3), "inclina_largura": 0.0 if no_esquadro else round(por_largura, 9) + 0.0,
                 "inclina_altura": 0.0 if no_esquadro else round(por_altura, 9) + 0.0}
            x.nome, x.parametros = lgm.proximo_nome(edificio, lgm.ENRIJECEDORES, nomes), v
            gl.gerar(edificio, x)
        except lgm.LigacaoInvalida as erro:
            motivos.append(str(erro))
            continue
        nomes.append(x.nome)
        novas.append(x)
    if puladas is not None:
        puladas += motivos
    if not novas:
        raise cm.ComandoRecusado(motivos[0])
    return lgm.lancar(edificio, novas, "Enrijecer no plano do SCU")


# --- cortar no SCU (MET.42) ----------------------------------------------------------------------------------------------
def dividir_em(edificio, ids, alvo: str = "", plano: vt.VistaTrabalho | None = None, puladas: list | None = None, nomear=None):
    """MET.42c: divide cada perfil onde ele cruza a peça `alvo` ou o plano. Na outra peça, no eixo dela; na chapa, no meio da espessura."""
    from estructo.aplicacoes.vista_de_trabalho import pecas as eixos
    from estructo.modelo import edicao_especial as ee
    todas, em, motivos = ps.pecas(edificio), {}, []
    ids = [i for i in dict.fromkeys(ids) if i in todas and i != alvo and todas[i][0] in (ps.VIGA, ps.BARRA)]
    if not ids:
        raise cm.ComandoRecusado("escolha as vigas ou as barras a dividir; o pilar vai de pavimento a pavimento")
    chapa = todas[alvo][1] if alvo and todas[alvo][0] == ps.CHAPA else None
    if chapa is not None:
        c = todas[alvo][1]
        plano, alvo = vt.VistaTrabalho("Chapa", c.ponto(0.0, 0.0, sum(c.faixa) / 2), c.u, c.v), ""
    do_alvo = [x for x in eixos(edificio) if x.id == alvo] if alvo else []
    for i in ids:
        tipo, obj = todas[i]
        if getattr(obj, "flecha", 0.0) or len(getattr(obj, "pontos", (0, 0))) != 2:
            motivos.append(f"{obj.nome} não é reta")
            continue
        total, achados = ee.comprimento(obj), []
        for a, b in [(obj.inicio, obj.fim)] if isinstance(obj, bm.BarraMetalica) else [(x.a, x.b) for x in eixos(edificio) if x.id == i]:
            L = math.dist(a, b)
            if plano is not None:
                n, d = np.array(plano.normal), (np.array(b) - np.array(a)) / L
                if abs(float(n @ d)) > RASANTE:
                    s = float(n @ (np.array(plano.origem) - np.array(a))) / float(n @ d)
                    if chapa is None or _longe_da_chapa(chapa, np.array(a) + s * d) <= _meia_altura(tipo, obj) + 0.05:
                        achados.append((0.0, s * total / L))
                continue
            passa = _meia_altura(tipo, obj) + (_meia_altura(*todas[alvo]) if alvo else 0.0) + 0.05
            for x in do_alvo:
                perto = ee._mais_perto(a, b, x.a, x.b)  # noqa: SLF001
                if perto is not None and perto[0] <= passa:
                    achados.append((perto[0], perto[1] * total / L))
        achados = [t for t in achados if ee.MINIMO <= t[1] <= total - ee.MINIMO]
        if achados:
            em[i] = [round(min(achados)[1], 6)]
        else:
            motivos.append(f"{obj.nome} não atravessa {todas[alvo][1].nome if alvo else chapa.nome if chapa is not None else 'esse plano'}")
    if not em or motivos and puladas is None:
        raise cm.ComandoRecusado(motivos[0])
    if puladas is not None:
        puladas += motivos
    return ee.dividir(edificio, list(em), em=em, nomear=nomear)


def _longe_da_chapa(chapa, ponto) -> float:
    """m, no plano da chapa, do ponto ao contorno dela; zero dentro."""
    from shapely.geometry import Point, Polygon
    r = np.array(ponto) - np.array(chapa.origem)
    return Polygon(chapa.contorno).distance(Point(float(r @ np.array(chapa.u)), float(r @ np.array(chapa.v))))


def _meia_altura(tipo: str, obj) -> float:
    """m; serve para saber se duas peças se tocam."""
    from estructo.modelo.perfis_metalicos import perfil
    return max((perfil(n).h for n in ps.perfis_da_peca(tipo, obj)), default=0.0) / 2000


def cortar_no_scu(edificio, ids, scu: vt.VistaTrabalho, puladas: list | None = None):
    """Corta cada perfil no plano XY do SCU, também inclinado: sai o lado mais curto. A barra que acaba antes do plano cresce até ele. O corte fica como um
    «Recorte na ponta», que se abre e se muda depois; a ponta que já tem um fica com o dente dela e o corte novo."""
    from estructo.geometria import ligacoes_metalicas as gl
    from estructo.geometria import recorte_na_ponta as rp
    pecas = ps.pecas(edificio)
    ids = [i for i in dict.fromkeys(ids) if i in pecas and pecas[i][0] != ps.CHAPA]
    if not ids:
        raise cm.ComandoRecusado("escolha os perfis a cortar")
    n, o, novas, nomes, motivos = np.array(scu.normal), np.array(scu.origem), [], [], []
    for i in ids:
        nome = pecas[i][1].nome
        try:
            obra = gl._Obra(edificio, lgm.LigacaoMetalica(tipo=lgm.NA_PONTA, pecas=[i]))  # noqa: SLF001
            # das repetições do pavimento, a que passa mais perto da origem do SCU
            pontas = min(rp.das_linhas(obra, i), key=lambda t: float(np.linalg.norm(np.cross(o - t[0][1], t[0][2]))))
            q, inicio, _fora = pontas[0]
            c = float(n @ q.R[:, 0])
            if abs(c) < RASANTE:
                raise lgm.LigacaoInvalida(f"o plano do SCU corre ao longo de {nome}: gire o SCU para ele atravessar a peça")
            onde = inicio + float((o - inicio) @ n) / c * q.R[:, 0]
            hoje = [corte[1] if (corte := rp.quem_corta(edificio, i, p, d, as_do_tipo=True)) is not None else p for _q, p, d in pontas]
            k = min((0, 1), key=lambda j: float(np.linalg.norm(hoje[j] - onde)))
            q, ponta, fora = pontas[k]
            por_largura, por_altura = (math.atan(-float(n @ q.R[:, j]) / float(n @ fora)) for j in (1, 2))
            if max(abs(por_largura), abs(por_altura)) > math.radians(60) + 1e-9:
                raise lgm.LigacaoInvalida(f"o plano do SCU está inclinado mais de 60° em {nome}")
            qual = (lgm.NO_INICIO, lgm.NO_FIM)[k]
            ja = next((x for x in edificio.ligacoes_metalicas if x.tipo == lgm.NA_PONTA and x.pecas == [i] and x.parametros["ponta"] in (qual, lgm.NAS_DUAS_PONTAS)), None)
            if ja is not None and ja.parametros["ponta"] == lgm.NAS_DUAS_PONTAS:
                raise lgm.LigacaoInvalida(f"{ja.nome} corta as duas pontas de {nome} por igual: separe uma da outra antes")
            outra = rp.quem_corta(edificio, i, ponta, fora)
            daqui = ponta if outra is None else outra[1]
            v = {**(ja.parametros if ja is not None else {"recorte_cima": 0.0}), "ponta": qual, "recuo": round(1000 * float((daqui - onde) @ fora), 3) + 0.0,
                 "inclina_largura": round(por_largura, 9) + 0.0, "inclina_altura": round(por_altura, 9) + 0.0}
            if ja is None and not (abs(v["recuo"]) > 0.05 or v["inclina_largura"] or v["inclina_altura"]):
                raise lgm.LigacaoInvalida(f"{nome} já acaba no plano do SCU")
            x = replace(ja, parametros=v) if ja is not None else \
                lgm.LigacaoMetalica(lgm.proximo_nome(edificio, lgm.NA_PONTA, nomes), lgm.NA_PONTA, [i], v)
            gl.gerar(edificio, x)
        except lgm.LigacaoInvalida as erro:
            motivos.append(str(erro))
            continue
        nomes.append(x.nome)
        novas.append(x)
    if puladas is not None:
        puladas += motivos
    if not novas:
        raise cm.ComandoRecusado(motivos[0])
    return lgm.lancar(edificio, novas, "Cortar no plano do SCU")


# --- estender -----------------------------------------------------------------------------------------------------------
def pontas(edificio, ident: str) -> list[tuple]:
    """O que se estende, para a tela achar o lado clicado: as duas pontas do perfil ou o meio de cada lado da chapa."""
    tipo, obj = _peca(edificio, ident)
    if tipo == ps.CHAPA:
        c = obj.contorno
        return [obj.ponto((a[0] + b[0]) / 2, (a[1] + b[1]) / 2) for a, b in zip(c, [*c[1:], c[0]])]
    if tipo == ps.BARRA:
        return list(bm.eixo_montado(obj))
    from estructo.aplicacoes.vista_de_trabalho import pecas
    x = next(x for x in pecas(edificio) if x.id == ident)
    return [x.a, x.b]


def estender(edificio, ident: str, lado: int, alvo: str = "", plano: vt.VistaTrabalho | None = None, distancia: float | None = None,
             folga: float = 0.0):
    """Leva a ponta (0 ou 1) do perfil ou o lado da chapa até a face da peça `alvo`, até o plano ou por `distancia` (m, negativa encurta).
    `folga` (m) fica entre os dois. O que passa do alvo é aparado."""
    if ident == alvo:
        raise cm.ComandoRecusado("escolha outra peça para ser o limite")
    tipo, obj = _peca(edificio, ident)
    if tipo == ps.CHAPA and obj.perfil:                      # MET.28d: o contorno dela é a seção do perfil
        raise cm.ComandoRecusado("a cantoneira de ligação muda pelas medidas da ligação dela")
    if tipo == ps.CHAPA:
        return _estender_chapa(edificio, obj, lado, alvo, plano, distancia, folga)
    if tipo == ps.PILAR:
        raise cm.ComandoRecusado("o pilar vai de pavimento a pavimento: mude os níveis dele")
    from estructo.modelo import edicao_especial as ee
    if tipo == ps.VIGA:
        if alvo:
            raise cm.ComandoRecusado("a viga do pavimento já acaba na face do apoio: use «Ajustar ponta» para levar a linha dela até a outra peça")
        pontos = [np.array([*p[:2], 0.0], float) for p in (obj.pontos if lado else obj.pontos[::-1])]
        ponta, fora = pontos[-1], _uni(pontos[-1] - pontos[-2])
        if plano is not None:
            z = next(x.a[2] for x in _das_pecas(edificio, ident))
            anda = _ate_o_plano(ponta + (0.0, 0.0, z), fora, plano)
        else:
            anda = distancia or 0.0
        destino = ponta + (anda - folga) * fora
        dif = ee.mover_ponta(edificio, ident, lado, tuple(destino[:2]))
        return cm.Diferenca(f"Estender {obj.nome}", edificio.id, criados=dif.criados, alterados=dif.alterados, apagados=dif.apagados)
    if obj.flecha and (alvo or plano is not None):           # AS.4c: a ponta corre no arco, e não na reta até o limite
        raise cm.ComandoRecusado(f"{obj.nome} é um perfil curvo: estenda-o por uma distância, que é medida no arco")
    a, b = (np.array(p, float) for p in bm.eixo_montado(obj))
    ponta, fora = (b, _uni(b - a)) if lado else (a, _uni(a - b))
    if alvo:
        recuo = min(ALCANCE, float(np.linalg.norm(b - a)) / 2)
        anda = _ate_a_peca(edificio, ponta - recuo * fora, fora, alvo, recuo)
    elif plano is not None:
        anda = _ate_o_plano(ponta, fora, plano)
    else:
        anda = distancia or 0.0
    campo = ("ponta_inicio", "ponta_fim")[lado]
    novo = round(getattr(obj, campo) + anda - folga, 9) + 0.0
    if abs(novo - getattr(obj, campo)) < 1e-6:
        raise cm.ComandoRecusado(f"{obj.nome} já acaba aí")
    if abs(novo) > bm.DESLOCAMENTO_MAXIMO:
        raise cm.ComandoRecusado("a ponta andaria mais de 5 m: mova a linha da barra com «Ajustar ponta»")
    ee._livre_de_macro(edificio, obj)  # noqa: SLF001
    dif = cm.alterar(edificio, obj.id, **{campo: novo})
    return cm.Diferenca(f"Estender {obj.nome}", edificio.id, criados=dif.criados, alterados=dif.alterados, apagados=dif.apagados)


def estender_varias(edificio, ids, lados: dict | None = None, alvo: str = "", plano: vt.VistaTrabalho | None = None, distancia: float | None = None,
                    folga: float = 0.0, puladas: list | None = None):
    """Várias peças ao mesmo limite, num só desfazer. `lados`: id → ponta ou lado; a que falta vai pela ponta mais perto do limite."""
    ids, entradas, motivos = [i for i in dict.fromkeys(ids) if i != alvo], [], []
    if not ids:
        raise cm.ComandoRecusado("escolha as peças a estender")
    for i in ids:
        try:
            lado = (lados or {}).get(i)
            if lado is None and not alvo and plano is None:
                raise cm.ComandoRecusado("clique perto da ponta que vai andar")
            for k in [lado] if lado is not None else _mais_perto(edificio, i, alvo, plano):
                try:
                    dif = estender(edificio, i, k, alvo, plano, distancia, folga)
                    break
                except cm.ComandoRecusado as recusa:
                    dif = recusa
            if isinstance(dif, cm.ComandoRecusado):
                raise dif
        except cm.ComandoRecusado as recusa:
            motivos.append(str(recusa))
            continue
        ja = {e.id for e in entradas}
        if not dif.criados and not dif.apagados and not ja.intersection(e.id for e in dif.alterados):
            entradas += dif.alterados
    if puladas is not None:
        puladas += motivos
    if not entradas:
        raise cm.ComandoRecusado(motivos[0] if motivos else "nada mudou")
    return cm.Diferenca(f"Estender {len(ids) - len(motivos)} peça(s)", edificio.id, alterados=tuple(entradas))


def _mais_perto(edificio, ident: str, alvo: str, plano) -> list[int]:
    """As pontas do perfil ou os lados da chapa, do mais perto do limite para o mais longe."""
    def distancia(p) -> float:
        p = np.array(p, float)
        if plano is not None:
            return abs(float((p - plano.origem) @ np.array(plano.normal)))
        menor = math.inf
        for w in _trechos_ou_chapa(edificio, alvo):
            eixo = w.R[:, 0]
            q = w.origem + min(w.s1, max(w.s0, float((p - w.origem) @ eixo))) * eixo
            menor = min(menor, float(np.linalg.norm(p - q)))
        return menor
    ps_ = pontas(edificio, ident)
    return sorted(range(len(ps_)), key=lambda k: distancia(ps_[k]))[:2]


def _das_pecas(edificio, ident: str) -> list:
    from estructo.aplicacoes.vista_de_trabalho import pecas
    return [x for x in pecas(edificio) if x.id == ident]


def _peca(edificio, ident: str) -> tuple:
    achada = ps.pecas(edificio).get(ident)
    if achada is None:
        raise cm.ComandoRecusado("escolha um perfil ou uma chapa de aço")
    return achada


def _uni(v) -> np.ndarray:
    return np.asarray(v, float) / float(np.linalg.norm(v))


def _ate_o_plano(ponto, direcao, plano) -> float:
    n = np.array(plano.normal)
    c = float(n @ direcao)
    if abs(c) < RASANTE:
        raise cm.ComandoRecusado("a peça corre ao longo do plano e não chega a ele")
    return float((np.array(plano.origem) - ponto) @ n) / c


def _ate_a_peca(edificio, de, fora, alvo: str, ate_a_ponta: float) -> float:
    """m que a ponta anda até a primeira face da peça `alvo`, procurada de dentro da peça para fora."""
    batidas = [t[0] for w in _trechos_ou_chapa(edificio, alvo) for t in w.trechos(de, fora) if t[0] > 1e-6]
    if not batidas or min(batidas) > ate_a_ponta + ALCANCE:
        raise cm.ComandoRecusado(f"na direção dela, a peça não encontra {_peca(edificio, alvo)[1].nome}")
    return min(batidas) - ate_a_ponta


def _trechos_ou_chapa(edificio, ident: str) -> list:
    from estructo.geometria.pecas_de_aco import trechos_da_chapa
    tipo, obj = _peca(edificio, ident)
    return trechos_da_chapa(obj) if tipo == ps.CHAPA else _trechos(edificio, ident)


def _estender_chapa(edificio, c, lado: int, alvo: str, plano, distancia, folga: float):
    macro = lgm.da_peca(edificio, c.id)
    if macro is not None:
        raise cm.ComandoRecusado(f"{c.nome} é da ligação {macro.nome}: mude a medida no painel dela")
    n = len(c.contorno)
    pts = [np.array(p, float) for p in c.contorno]
    if ps._area(c.contorno) < 0:  # noqa: SLF001
        raise cm.ComandoRecusado("o contorno da chapa está invertido")
    a, b = pts[lado % n], pts[(lado + 1) % n]
    fora = _uni((b[1] - a[1], a[0] - b[0]))                       # contorno anti-horário
    # a reta nova, no plano da chapa: normal e distância
    if alvo or plano is not None:
        if alvo:
            meio, dentro = (a + b) / 2, _para_dentro(pts, (a + b) / 2, fora)
            de, no_espaco = np.array(c.ponto(*(meio - dentro * fora))), fora[0] * np.array(c.u) + fora[1] * np.array(c.v)
            anda = _ate_a_peca(edificio, de, no_espaco, alvo, dentro)
            ponto = de + (dentro + anda) * no_espaco
            w = min(_trechos_ou_chapa(edificio, alvo), key=lambda w: min((abs(t[0] - dentro - anda) for t in w.trechos(de, no_espaco)), default=1e9))
            normal = _face(w, ponto, no_espaco)
        else:
            ponto, normal = np.array(plano.origem), np.array(plano.normal)
        k = np.array([float(normal @ np.array(c.u)), float(normal @ np.array(c.v))])
        if float(np.linalg.norm(k)) < RASANTE or abs(float(_uni(k) @ fora)) < RASANTE:
            raise cm.ComandoRecusado("esse lado da chapa corre ao longo do limite e não chega a ele")
        reta, onde = _uni(k), float((ponto - np.array(c.origem)) @ normal) / float(np.linalg.norm(k))
        reta, onde = (reta, onde) if reta @ fora > 0 else (-reta, -onde)
        onde -= folga
    else:
        reta, onde = fora, float(a @ fora) + (distancia or 0.0) - folga
    novos = _lado_ate(c.contorno, lado, fora, reta, onde)
    if all(math.dist(p, q) < 1e-6 for p, q in zip(novos, c.contorno)):
        raise cm.ComandoRecusado(f"{c.nome} já acaba aí")
    _conferir_chapa(replace(c, contorno=novos))
    dif = cm.alterar(edificio, c.id, contorno=novos)
    return cm.Diferenca(f"Estender {c.nome}", edificio.id, criados=dif.criados, alterados=dif.alterados, apagados=dif.apagados)


def _lado_ate(contorno, lado: int, fora, reta, onde: float) -> list[tuple[float, float]]:
    """O contorno (anti-horário) com o lado levado à reta `reta` · p = `onde`; `fora`: a normal do lado."""
    n, pts = len(contorno), [np.array(p, float) for p in contorno]
    a, b = pts[lado % n], pts[(lado + 1) % n]
    antes, depois = pts[(lado - 1) % n], pts[(lado + 2) % n]
    novos = list(contorno)
    for k, (fixo, p) in ((lado % n, (antes, a)), ((lado + 1) % n, (depois, b))):
        d = p - fixo                                             # corre no lado vizinho; no que fecha para fora, sai reto
        if float(np.linalg.norm(d)) < 1e-9 or float(_uni(d) @ fora) < 0.2:
            d = fora
        t = (onde - float(p @ reta)) / float(d @ reta)
        q = p + t * d
        if (q - fixo) @ d <= 1e-6 and d is not fora:
            raise cm.ComandoRecusado("o limite passa antes do lado vizinho da chapa")
        novos[k] = (round(float(q[0]), 9) + 0.0, round(float(q[1]), 9) + 0.0)
    return novos


def _conferir_chapa(c) -> None:
    for _campo, erro in ps._erros_da_chapa(c):  # noqa: SLF001
        raise cm.ComandoRecusado(erro.rstrip("."))


def _para_dentro(pts, meio, fora) -> float:
    """Metade do que a chapa tem, do lado clicado para dentro."""
    from shapely.geometry import LineString, Polygon
    corte = Polygon(pts).intersection(LineString([meio, meio - 1e3 * fora]))
    partes = [g for g in getattr(corte, "geoms", [corte]) if g.length > 1e-9]
    return min(ALCANCE, min((g.length for g in partes if g.distance(LineString([meio, meio - 1e-6 * fora])) < 1e-6), default=0.02) / 2)


def _face(w, ponto, direcao) -> np.ndarray:
    """A normal da face em que a reta bateu: um dos topos ou um lado da seção."""
    s = float((ponto - w.origem) @ w.R[:, 0])
    x = w.R[:, 0]
    if min(abs(s - w.s0), abs(s - w.s1)) < 1e-6 and abs(float(x @ direcao)) > 0.05:
        return x
    melhor = (1e9, x)
    _s, u, v = w.local(ponto)
    for a, b in zip(w.secao, (*w.secao[1:], w.secao[0])):
        d = (b[0] - a[0], b[1] - a[1])
        L = math.hypot(*d)
        k = min(1.0, max(0.0, ((u - a[0]) * d[0] + (v - a[1]) * d[1]) / L ** 2)) if L else 0.0
        longe = math.hypot(u - a[0] - k * d[0], v - a[1] - k * d[1])
        if longe < melhor[0] - 1e-9 and L:
            melhor = (longe, (d[1] / L) * w.R[:, 1] - (d[0] / L) * w.R[:, 2])
    return melhor[1]


# --- o que vai junto ----------------------------------------------------------------------------------------------------
def com_o_que_vai_junto(edificio, ids) -> list[str]:
    """As peças com as chapas soldadas nelas, os parafusos, as soldas e as ligações que só dependem delas."""
    ids = list(dict.fromkeys(ids))
    ids += [i for i in ps.acompanham(edificio, ids) if i not in ids]
    ids += [i for i in lgm.inteiras(edificio, ids) if i not in ids]
    return ids + ps.soldas_entre(edificio, ids)


def nomeador(edificio, padroes=(), de=None):
    """Nomes seguidos para as cópias, também das chapas, dos parafusos, das soldas e das ligações. `edificio` já tem as cópias anteriores."""
    from estructo.modelo.nos_metalicos import _nomeador
    outros, novos = _nomeador(edificio, de or edificio, padroes), {}

    def nomear(obj, usados) -> str:
        campo = lgm._LISTA_DO_TIPO.get(type(obj).__name__)  # noqa: SLF001
        if campo is None and not isinstance(obj, lgm.LigacaoMetalica):
            return outros(obj, usados)
        prefixo = lgm.PREFIXOS[obj.tipo] if campo is None else ps.PREFIXOS[campo]
        lista = getattr(edificio, campo or "ligacoes_metalicas")
        ja, k = {*usados, *(o.nome for o in lista), *novos.setdefault(prefixo, set())}, 1
        while f"{prefixo}{k}" in ja:
            k += 1
        novos[prefixo].add(f"{prefixo}{k}")
        return f"{prefixo}{k}"
    return nomear


def nomes_das_macros(dif) -> None:
    """O que a ligação copiada criou leva o nome dela, como quando se lança."""
    novos = {e.id: e.objeto for e in dif.criados}
    for x in [o for o in novos.values() if isinstance(o, lgm.LigacaoMetalica)]:
        for chave, i in x.criadas.items():
            if i in novos:
                novos[i].nome = f"{x.nome}.{chave}"


# --- espelhar -----------------------------------------------------------------------------------------------------------
def espelhar(edificio, ids, plano: vt.VistaTrabalho, apagar_originais: bool = False, padroes=()):
    """As peças do outro lado do plano, com o que está soldado e ligado nelas. No plano de pé valem todos os tipos; no inclinado, as peças
    de aço que não são do pavimento."""
    n = np.array(plano.normal)
    ids = com_o_que_vai_junto(edificio, ids)
    if not ids:
        raise cm.ComandoRecusado("escolha as peças a espelhar")
    if abs(n[2]) < 1e-9:
        a = np.array(plano.origem[:2])
        dif = cm.espelhar(edificio, ids, tuple(a.tolist()), tuple((a + (-n[1], n[0])).tolist()), apagar_originais, nomeador(edificio, padroes))
        nomes_das_macros(dif)
        return dif
    fora = [i for i in ids if cm.localizar(edificio, i)[0] not in ("BarraMetalica", "ChapaMetalica", "ParafusosMetalicos", "SoldaMetalica", "LigacaoMetalica")]
    if fora:
        nome = cm.localizar(edificio, fora[0])[3].nome
        raise cm.ComandoRecusado(f"{nome} não se espelha num plano que não está de pé")

    def ponto(p):
        p = np.array(p, float)
        return _t(p - 2 * float((p - plano.origem) @ n) * n)

    def vetor(v):
        v = np.array(v, float)
        return _t(v - 2 * float(v @ n) * n)
    if apagar_originais:
        from estructo.modelo import conjuntos_metalicos as cjm
        for i in ids:
            macro = cjm.da_barra(edificio, i)
            if macro is not None:
                raise cm.ComandoRecusado(f"{cm.localizar(edificio, i)[3].nome} é da macro {macro.nome}: solte a macro antes")
        alterados = []
        for i in ids:
            tipo, pav, _k, obj = cm.localizar(edificio, i)
            depois = copy.deepcopy(obj)
            _refletir(depois, ponto, vetor)
            if depois != obj:
                alterados.append(cm.Entrada(i, tipo, pav, antes=copy.deepcopy(obj), depois=depois))
        dif = cm.Diferenca(f"Espelhar {len(alterados)} elemento(s)", edificio.id, alterados=tuple(alterados))
        lgm.virar_recortes([e.depois for e in alterados])
        return dif
    dif = cm.copiar(edificio, ids, 0.0, 0.0, nomeador(edificio, padroes), assentar=False)
    for e in dif.criados:
        _refletir(e.objeto, ponto, vetor)
    lgm.virar_recortes([e.objeto for e in dif.criados])
    nomes_das_macros(dif)
    return cm.Diferenca(f"Espelhar {len(dif.criados)} elemento(s)", edificio.id, criados=dif.criados)


def _lados_da_curva(b) -> dict[str, tuple]:
    """Para onde a barra se curva em cada opção, no quadro da posição dela."""
    direita, cima, _q = bm.quadro_da_posicao(b.inicio, b.fim, b.angulo)
    return {bm.ACIMA: cima, bm.ABAIXO: tuple(-c for c in cima), bm.DIREITA: direita, bm.ESQUERDA: tuple(-c for c in direita)}


def _lado_da_curva(b, para) -> str:
    lados = _lados_da_curva(b)
    return max(lados, key=lambda k: float(np.dot(lados[k], para)))


def _refletir(x, ponto, vetor, espelho: bool = True) -> None:
    """Leva a peça por uma isometria; `espelho` False: a que só gira."""
    if isinstance(x, bm.BarraMetalica):
        antes = bm.eixos_locais(x.inicio, x.fim, x.angulo)
        altura, d = vetor(antes[2]), vetor(bm.deslocamento(x))
        curva = vetor(_lados_da_curva(x)[x.curva_para]) if x.flecha else None
        x.inicio, x.fim = ponto(x.inicio), ponto(x.fim)
        x.angulo = bm.giro_para(x.inicio, x.fim, altura) + (bm.giro_do_espelho(x.perfil) if espelho else 0.0)
        x.angulo = math.remainder(x.angulo, 2 * math.pi) + 0.0
        if any(d):
            bm._manter_lugar(x, d)  # noqa: SLF001
        if curva is not None:                                # AS.4c: o arco continua para o mesmo lado no espaço
            x.curva_para = _lado_da_curva(x, curva)
        if x.cargas_3d:                                      # MET.35
            c3.transformar_no_espaco(x.cargas_3d, antes, bm.eixos_locais(x.inicio, x.fim, x.angulo), vetor, espelho)
    elif isinstance(x, ps.ChapaMetalica):
        x.origem, x.u, x.v = ponto(x.origem), vetor(x.u), vetor(x.v)
        if espelho:
            ps.virar(x)
    elif isinstance(x, ps.ParafusosMetalicos):
        x.lugares = [ponto(p) for p in x.lugares]
        x.girar_direcoes(vetor)
    elif isinstance(x, lgm.LigacaoMetalica):
        lgm._nos_pontos(x, ponto, vetor)  # noqa: SLF001


# --- girar e copiar em volta de um eixo ---------------------------------------------------------------------------------
DE_ACO = ("BarraMetalica", "NoMetalico", "ChapaMetalica", "ParafusosMetalicos", "SoldaMetalica", "LigacaoMetalica")


def eixo_por_pontos(a, b) -> vt.VistaTrabalho:
    """O eixo de giro de `a` para `b`: a normal de um plano qualquer atravessado nele."""
    d = np.array(b, float) - np.array(a, float)
    if float(np.linalg.norm(d)) < 1e-6:
        raise cm.ComandoRecusado("os dois pontos do eixo são o mesmo")
    d = _uni(d)
    u = _uni(np.cross(np.eye(3)[int(np.argmin(np.abs(d)))], d))
    return vt.VistaTrabalho("Eixo", _t(a), _t(u), _t(np.cross(d, u)))


def girado(eixo: vt.VistaTrabalho, p, angulo: float, avanco: float = 0.0) -> tuple[float, float, float]:
    """O ponto depois do giro de `angulo` em torno da normal de `eixo` e do avanço ao longo dela."""
    n, o = np.array(eixo.normal, float), np.array(eixo.origem, float)
    d, c, s = np.array(p, float) - o, math.cos(angulo), math.sin(angulo)
    return _t(o + c * d + s * np.cross(n, d) + ((1 - c) * float(d @ n) + avanco) * n)


def girar(edificio, ids, eixo: vt.VistaTrabalho, angulo: float, vezes: int = 0, avanco: float = 0.0, padroes=()):
    """Gira as peças, ou faz `vezes` cópias delas, a cada `angulo` (rad) em torno da normal de `eixo`, anti-horário para quem olha da ponta dela.
    `avanco` (m) anda ao longo do eixo a cada giro, como na escada em caracol. O que está soldado e ligado nas peças vai junto."""
    from estructo.modelo import conjuntos_metalicos as cjm
    from estructo.modelo import nos_metalicos as nm
    n, o, vezes = np.array(eixo.normal, float), np.array(eixo.origem, float), int(vezes)
    if vezes < 0 or abs(math.remainder(angulo, 2 * math.pi)) < 1e-9 and abs(avanco) < 1e-9:
        raise cm.ComandoRecusado("informe o ângulo do giro")
    if not ids:
        raise cm.ComandoRecusado("escolha as peças a girar")
    ids = com_o_que_vai_junto(edificio, ids)
    de_pe = abs(n[2]) > 1 - 1e-9
    ids += [i for i in nm.das_barras(edificio, ids) if i not in ids]
    if de_pe:
        ids += [i for i in cjm.inteiros(edificio, ids) if i not in ids]
    if not de_pe or abs(avanco) > 1e-9:
        fora = next((obj for i in ids for tipo, _p, _k, obj in [cm.localizar(edificio, i)] if tipo not in (*DE_ACO, *(("ConjuntoMetalico",) if de_pe else ()))), None)
        if fora is not None:
            raise cm.ComandoRecusado(f"{fora.nome} só gira em planta, em torno de um eixo vertical e sem avanço")
    if vezes == 0 and de_pe and abs(avanco) < 1e-9:
        return cm.girar(edificio, ids, tuple(o[:2].tolist()), angulo * math.copysign(1.0, n[2]))

    def levar(x, k: int) -> None:
        c, s = math.cos(k * angulo), math.sin(k * angulo)

        def vetor(v):
            v = np.array(v, float)
            return _t(c * v + s * np.cross(n, v) + (1 - c) * float(v @ n) * n)

        def ponto(p):
            return girado(eixo, p, k * angulo, k * avanco)
        if de_pe:
            cm._girar_objeto(x, tuple(o[:2].tolist()), k * angulo * math.copysign(1.0, n[2]))  # noqa: SLF001
            if abs(avanco) > 1e-9:
                _subir(x, k * avanco * float(n[2]))
        elif isinstance(x, nm.NoMetalico):                   # as cargas dele ficam nos eixos do edifício
            x.ponto = ponto(x.ponto)
        elif not isinstance(x, ps.SoldaMetalica):
            _refletir(x, ponto, vetor, espelho=False)
    if vezes == 0:
        for i in ids:
            macro = cjm.da_barra(edificio, i)
            if macro is not None and macro.id not in ids:
                raise cm.ComandoRecusado(f"{cm.localizar(edificio, i)[3].nome} é da macro {macro.nome}: solte a macro antes")
        alterados = []
        for i in ids:
            tipo, pav, _k, obj = cm.localizar(edificio, i)
            novo = copy.deepcopy(obj)
            levar(novo, 1)
            if novo != obj:
                alterados.append(cm.Entrada(i, tipo, pav, antes=copy.deepcopy(obj), depois=novo))
        return cm.Diferenca(f"Girar {len(alterados)} elemento(s)", edificio.id, alterados=tuple(alterados))
    from estructo.aplicacoes import vista_de_trabalho as av
    depois, escolhidas = copy.deepcopy(edificio), [x for x in av.pecas(edificio) if x.id in ids]
    for k in range(1, vezes + 1):
        ja = {nm._chave(x.a, x.b) for x in av.pecas(depois)}  # noqa: SLF001
        for x in escolhidas:
            if nm._chave(*(girado(eixo, p, k * angulo, k * avanco) for p in (x.a, x.b))) in ja:  # noqa: SLF001
                raise cm.ComandoRecusado(f"já existe uma peça onde cairia a cópia de {x.nome}")
        dif = cm.copiar(edificio, ids, 0.0, 0.0, nomeador(depois, padroes, edificio), assentar=False)
        nomes_das_macros(dif)
        for e in dif.criados:
            levar(e.objeto, k)
            nm._acrescentar(depois, e, cm)  # noqa: SLF001
    return cm.diferenca_entre(edificio, depois, f"Copiar {len(escolhidas)} peça(s) em volta de um eixo, {vezes} vez(es)")


def _subir(x, dz: float) -> None:
    if isinstance(x, bm.BarraMetalica):
        bm.transladar(x, 0.0, 0.0, dz)
    elif isinstance(x, (ps.ChapaMetalica, ps.ParafusosMetalicos)):
        ps.transladar(x, 0.0, 0.0, dz)
    elif isinstance(x, lgm.LigacaoMetalica):
        lgm.transladar(x, 0.0, 0.0, dz)
    elif hasattr(x, "ponto"):                                # o nó
        x.ponto = _t((*x.ponto[:2], x.ponto[2] + dz))
    elif hasattr(x, "pontos"):                               # a macro da estrutura
        x.pontos = [_t((*p[:2], p[2] + dz)) for p in x.pontos]


# --- copiar com ajuste --------------------------------------------------------------------------------------------------
def copiar_com_ajuste(edificio, ids, de: str, para, medir: str = DA_MAIS_PERTO, puladas: list | None = None, padroes=()):
    """Copia chapas, parafusos, barras e soldas que estão na peça `de` para cada peça de `para`, no mesmo lugar em relação a ela. As chapas se
    ajustam à seção nova: o que encosta na alma ou na mesa continua encostado, e as sobras se mantêm. As macros de uma peça só (placa de base,
    enrijecedores) se refazem no destino."""
    pecas = ps.pecas(edificio)
    para = [i for i in dict.fromkeys(para) if i != de]
    if de not in pecas or pecas[de][0] == ps.CHAPA:
        raise cm.ComandoRecusado("a peça de referência é o perfil em que o detalhe está")
    if not para or any(i not in pecas or pecas[i][0] == ps.CHAPA for i in para):
        raise cm.ComandoRecusado("escolha os perfis que recebem a cópia")
    # a chapa de uma macro vale pela macro inteira
    macros = {x.id: x for i in ids if (x := lgm.da_peca(edificio, i)) is not None}
    macros.update({x.id: x for x in edificio.ligacoes_metalicas if x.id in set(ids)})
    das_macros = {i for x in macros.values() for i in x.criadas.values()}
    for x in macros.values():
        if x.pecas != [de]:
            raise cm.ComandoRecusado(f"{x.nome} liga mais de uma peça: copie com «Copiar ligação»")
    ids = [i for i in dict.fromkeys(ids) if i != de and i not in das_macros and i not in macros and i not in para]
    ids += [i for i in ps.acompanham(edificio, ids) if i not in ids and i != de] if ids else []
    objetos = [cm.localizar(edificio, i)[3] for i in ids]
    soltos = [o for o in objetos if isinstance(o, (ps.ChapaMetalica, ps.ParafusosMetalicos, bm.BarraMetalica))]
    if not soltos and not macros:
        raise cm.ComandoRecusado("escolha as chapas, os parafusos ou as barras a copiar")
    if any(not isinstance(o, (ps.ChapaMetalica, ps.ParafusosMetalicos, bm.BarraMetalica, ps.SoldaMetalica)) for o in objetos):
        raise cm.ComandoRecusado("a cópia com ajuste é das chapas, dos parafusos e das barras")
    dentro = {o.id for o in soltos}
    soldas = [s for s in edificio.soldas_metalicas if s.id not in das_macros and dentro.intersection(s.ids) and dentro.issuperset(set(s.ids) - {de})]
    nomear, criados, motivos = nomeador(edificio, padroes), [], []
    contas = {t: len(getattr(edificio, c)) for t, c in cm.LISTAS.items() if t in (*lgm._LISTA_DO_TIPO, "BarraMetalica", "LigacaoMetalica")}  # noqa: SLF001
    usados = {t: [x.nome for x in getattr(edificio, cm.LISTAS[t])] for t in contas}
    origem = _quadro(edificio, de)

    def novo(obj):
        t = type(obj).__name__
        obj.nome, obj.revisao = nomear(obj, usados[t]), 0
        usados[t].append(obj.nome)
        criados.append(cm.Entrada(obj.id, t, "", contas[t], obj))
        contas[t] += 1
    for alvo in para:
        try:
            destino = _quadro(edificio, alvo)
            mapa, copias = {de: alvo}, []
            for o in soltos:
                x = copy.deepcopy(o)
                x.id = mapa[o.id] = cm.el._novo_id()  # noqa: SLF001
                _ajustar(x, origem, destino, medir)
                copias.append(x)
            for x in copias:                                 # AS.7c
                if isinstance(x, ps.ParafusosMetalicos):
                    x.trocar_ids(mapa)
            for s in soldas:
                x = copy.deepcopy(s)
                x.id, x.principal, x.secundarias = cm.el._novo_id(), mapa[s.principal], [mapa[i] for i in s.secundarias]  # noqa: SLF001
                copias.append(x)
            feitas = []
            for m in macros.values():
                x = lgm.LigacaoMetalica(nomear(m, usados["LigacaoMetalica"]), m.tipo, [alvo], dict(m.parametros))
                lgm.com_o_espelho_de(x, m)
                if x.parametros.get("posicao") is not None:
                    da_outra = de in m.invertidas            # D-4245: a posição se conta da outra ponta, nas duas peças
                    s = x.parametros["posicao"] / 1000
                    s = _levar_s(origem.L - s if da_outra else s, origem, destino, medir)
                    x.parametros["posicao"] = round((destino.L - s if da_outra else s) * 1000, 3)
                usados["LigacaoMetalica"].append(x.nome)
                feitas.append(x)
            das = lgm.lancar(edificio, feitas).criados if feitas else ()
        except (cm.ComandoRecusado, lgm.LigacaoInvalida) as erro:
            motivos.append(f"{pecas[alvo][1].nome}: {erro}")
            continue
        for x in copias:
            novo(x)
        for e in das:
            criados.append(cm.Entrada(e.id, e.tipo, "", contas[e.tipo], e.objeto))
            contas[e.tipo] += 1
    if puladas is not None:
        puladas += motivos
    if not criados:
        raise cm.ComandoRecusado(motivos[0])
    if motivos and puladas is None:
        raise cm.ComandoRecusado(motivos[0])
    return cm.Diferenca(f"Copiar com ajuste para {len(para) - len(motivos)} peça(s)", edificio.id, criados=tuple(criados))


class _Quadro:
    """Uma peça com o começo, o comprimento e as faces em que as chapas encostam (m, no centro da seção)."""

    def __init__(self, q, L: float) -> None:
        from estructo.modelo.perfis_metalicos import perfil
        p = perfil(q.nome)
        self.R, self.L = q.R, L
        self.o = q.origem + q.s0 * q.R[:, 0]
        b, h, tw, tf = p.b / 2000, p.h / 2000, p.tw / 1000, p.tf / 1000
        self.vs = [-h, -h + tf, 0.0, h - tf, h]
        if p.forma == "I":
            self.us = [-b, -tw / 2, 0.0, tw / 2, b]
        elif p.forma in ("U", "Ue", "L"):                     # a alma ou a aba de pé fica no lado -u
            self.us = [-b, -b + tw, 0.0, b]
            if p.forma == "L":
                self.vs = [-h, -h + tf, 0.0, h]
        else:
            self.us = [-b, -b + tw, 0.0, b - tw, b]
        self.forma = p.forma

    def local(self, p) -> np.ndarray:
        return (np.array(p, float) - self.o) @ self.R


def _quadro(edificio, ident: str) -> _Quadro:
    trechos = sorted(_trechos(edificio, ident), key=lambda q: float(q.origem[2] + q.s0 * q.R[2, 0]))
    q = trechos[0]
    eixo = q.R[:, 0]
    juntos = [x for x in trechos if abs(float(x.R[:, 0] @ eixo)) > 0.999 and np.linalg.norm(np.cross(x.origem - q.origem, eixo)) < 0.02]
    s = [float((x.origem - q.origem) @ eixo) + y for x in juntos for y in (x.s0, x.s1)]
    return _Quadro(replace(q, s0=min(s)), max(s) - min(s))


def _levar_s(s: float, a: _Quadro, b: _Quadro, medir: str) -> float:
    if medir == DO_FIM or medir == DA_MAIS_PERTO and s > a.L / 2 + 1e-6:
        return b.L - (a.L - s)
    if medir == DO_MEIO or medir == DA_MAIS_PERTO and abs(s - a.L / 2) <= 1e-6:
        return b.L / 2 + s - a.L / 2
    return s


def _da_face(x: float, a: list, b: list) -> float:
    """A coordenada na outra seção: à mesma distância da face mais perto."""
    if len(a) != len(b):
        return x
    k = min(range(len(a)), key=lambda k: abs(x - a[k]))
    return b[k] + x - a[k]


def _ajustar(x, a: _Quadro, b: _Quadro, medir: str) -> None:
    if a.forma != b.forma:
        raise cm.ComandoRecusado(f"o perfil é {_FORMAS.get(b.forma, b.forma)}, e o de referência, {_FORMAS.get(a.forma, a.forma)}")
    if isinstance(x, ps.ChapaMetalica):
        if x.dobras:
            raise cm.ComandoRecusado(f"{x.nome} é dobrada e não se ajusta a outra seção: use «Copiar»")
        pts = [a.local(x.ponto(*p)) for p in x.contorno]
        n = np.array(x.normal) @ a.R
        meio = np.mean(pts, axis=0)
        ds = _levar_s(meio[0], a, b, medir) - meio[0]
        if abs(n[1]) > 0.999 or abs(n[2]) > 0.999:           # deitada na alma ou na mesa: a face que encosta diz o lugar na espessura
            k = 1 if abs(n[1]) > 0.999 else 2
            fa, fb = (a.us, b.us) if k == 1 else (a.vs, b.vs)
            sinal = 1.0 if n[k] > 0 else -1.0
            faces = [meio[k] + sinal * z for z in x.faixa]
            encosta = min(faces, key=lambda c: min(abs(c - f) for f in fa))
            desloca = _da_face(encosta, fa, fb) - encosta
            novos = [np.array([p[0], p[1] + desloca if k == 1 else _da_face(p[1], a.us, b.us), p[2] + desloca if k == 2 else _da_face(p[2], a.vs, b.vs)])
                     for p in pts]
        else:
            novos = [np.array([p[0], _da_face(p[1], a.us, b.us), _da_face(p[2], a.vs, b.vs)]) for p in pts]
            if abs(n[0]) < 0.999:                            # inclinada: o contorno continua no plano dela
                novos = [np.array([meio[0] + p[0] - meio[0] - ((q - p) @ n) / n[0] if abs(n[0]) > 0.1 else p[0], q[1], q[2]]) for p, q in zip(pts, novos)]
        novos = [b.o + b.R @ (p + (ds, 0.0, 0.0)) for p in novos]
        u, v = (_uni(b.R @ (np.array(e) @ a.R)) for e in (x.u, x.v))
        o = np.array(novos[0]) - x.contorno[0][0] * u - x.contorno[0][1] * v
        contorno = [(round(float((p - o) @ u), 7) + 0.0, round(float((p - o) @ v), 7) + 0.0) for p in novos]
        if x.furos or x.oblongos or x.escareados or x.aberturas:                            # os furos guardam o espaçamento e andam com o meio da chapa
            dx, dy = (sum(p[k] for p in contorno) / len(contorno) - sum(p[k] for p in x.contorno) / len(contorno) for k in (0, 1))
            x.furos = [(fx + dx, fy + dy, d) for fx, fy, d in x.furos]
            x.oblongos = [(fx + dx, fy + dy, *resto) for fx, fy, *resto in x.oblongos]
            x.escareados = [(fx + dx, fy + dy, *resto) for fx, fy, *resto in x.escareados]
            x.aberturas = [[(fx + dx, fy + dy) for fx, fy in a] for a in x.aberturas]
        x.origem, x.u, x.v, x.contorno = _t(o), _t(u), _t(v), contorno
        _conferir_chapa(x)
    elif isinstance(x, ps.ParafusosMetalicos):
        pts = [a.local(p) for p in x.lugares]
        anda = _anda(np.mean(pts, axis=0), a, b, medir)
        x.lugares = [_t(b.o + b.R @ (p + anda)) for p in pts]
        x.girar_direcoes(lambda d: _t(b.R @ (np.array(d) @ a.R)))
    else:
        p, q = (a.local(e) for e in (x.inicio, x.fim))
        anda = _anda(min((p, q), key=lambda e: math.hypot(e[1], e[2])), a, b, medir)
        altura, d = (b.R @ (np.array(e) @ a.R) for e in (bm.eixos_locais(x.inicio, x.fim, x.angulo)[2], bm.deslocamento(x)))
        curva = b.R @ (np.array(_lados_da_curva(x)[x.curva_para]) @ a.R) if x.flecha else None
        x.inicio, x.fim = (_t(b.o + b.R @ (e + anda)) for e in (p, q))
        x.angulo = bm.giro_para(x.inicio, x.fim, altura)
        if float(np.linalg.norm(d)) > 0:
            bm._manter_lugar(x, d)  # noqa: SLF001
        if curva is not None:
            x.curva_para = _lado_da_curva(x, curva)


def _anda(p, a: _Quadro, b: _Quadro, medir: str) -> np.ndarray:
    return np.array([_levar_s(p[0], a, b, medir), _da_face(p[1], a.us, b.us), _da_face(p[2], a.vs, b.vs)]) - p


_FORMAS = {"L": "uma cantoneira", "TR": "um tubo retangular", "TC": "um tubo circular"}
