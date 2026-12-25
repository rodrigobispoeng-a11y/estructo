"""PRE.14 (D-2973): o cálice de cada pilar pré-moldado que nasce em bloco ou em sapata, dimensionado com as ações do pórtico na base
dele e desenhado. Sem Qt.

O cálice não acrescenta geometria ao modelo: o topo dele é o nível da planta, o colarinho é o desnível do topo da fundação, o pilar desce
a «Altura da fundação» e o que sobra embaixo é o fundo. As ações são as do pórtico no apoio, no nível da planta: o topo do colarinho.
Unidades: kN, m; fck em MPa."""
from __future__ import annotations

import math
from dataclasses import dataclass, replace

from estructo.concreto import calice as ca
from estructo.modelo import sapatas as sm
from estructo.modelo.pecas_pre_moldadas import _pre_moldada
from estructo.modelo.pre_moldado import _criterio, e_pre_moldado, fck_do_pilar

TIPO, PASTA = "armadura_calice", "pre_moldados"
FORA = ((99.0, 99.0),)                       # bloco de vários pilares: nenhuma estaca alivia a punção do fundo


@dataclass
class CaliceCalculado:
    pavimento_id: str
    pilar: object                               # `modelo.elementos.Pilar`
    fundacao: object = None                     # `BlocoEstacas` ou `Sapata`
    dados: ca.DadosCalice | None = None
    resultado: ca.ResultadoCalice | None = None
    motivo: str = ""                            # por que não dimensiona
    aviso: str = ""                             # por que não foi calculado
    falta: float = 0.0                          # m, do topo plano da sapata chanfrada à face do colarinho


def bases_dos_pilares(edificio, combinacoes, acoes) -> dict[str, list]:
    """{id do pilar: [(combinação, Esforcos nos eixos da planta)]} do ELU, só dos pilares pré-moldados: o que o cálice lê do
    pórtico, guardado com as fundações."""
    if not e_pre_moldado(edificio):
        return {}
    ids = {p.id for p in edificio.pilares if _pre_moldada(p)}
    saida: dict[str, list] = {}
    for c in combinacoes:
        if c.finalidade == "ELU":
            for i, e in (acoes.get(c.nome) or {}).items():
                if i in ids:
                    saida.setdefault(i, []).append((c.nome, e))
    return saida


def _secao(edificio, pilar, pav) -> tuple[tuple[float, float], float, float]:
    """(centro na planta, hx, hy nos eixos do pilar); ValueError na seção que não é retangular."""
    from estructo.modelo.blocos import secao_do_pilar
    contorno = [_nos_eixos(p, (0.0, 0.0), pilar.angulo) for p in secao_do_pilar(edificio, pilar, pav.id)]
    xs, ys = sorted(x for x, _ in contorno), sorted(y for _, y in contorno)
    if len(contorno) != 4 or max(xs[1] - xs[0], xs[3] - xs[2], ys[1] - ys[0], ys[3] - ys[2]) > 1e-6:
        raise ValueError("o cálice é calculado só para o pilar retangular")
    cx, cy = (xs[0] + xs[3]) / 2, (ys[0] + ys[3]) / 2
    c, s = math.cos(pilar.angulo), math.sin(pilar.angulo)
    return (c * cx - s * cy, s * cx + c * cy), xs[3] - xs[0], ys[3] - ys[0]


def _nos_eixos(p, centro, angulo: float) -> tuple[float, float]:
    c, s = math.cos(angulo), math.sin(angulo)
    x, y = p[0] - centro[0], p[1] - centro[1]
    return c * x + s * y, -s * x + c * y


def _alcance(contorno, ux: float, uy: float) -> float:
    """m, do pilar (origem) à borda do contorno na direção unitária (ux, uy)."""
    maior = 0.0
    for (ax, ay), (bx, by) in zip(contorno, [*contorno[1:], contorno[0]]):
        dx, dy = bx - ax, by - ay
        det = ux * dy - uy * dx
        if abs(det) < 1e-12:
            continue
        t, k = (ax * dy - ay * dx) / det, (ax * uy - ay * ux) / det
        if -1e-9 <= k <= 1 + 1e-9:
            maior = max(maior, t)
    return maior


def dados_do_calice(projeto, edificio, pav, pilar, fundacao, acoes, n_montagem: float = 0.0, phi_pilar: float = 0.0) -> ca.DadosCalice:
    """`acoes`: [(combinação, Esforcos na planta)]. ValueError com o motivo quando o modelo não dá um cálice."""
    from estructo.fundacoes.sapatas.cargas import para_local
    from estructo.geometria.poligonos import area
    from estructo.modelo import blocos as bm
    from estructo.modelo.elementos import nome_exibido

    def v(chave: str):
        return _criterio("pre_moldados_calice_" + chave, edificio, projeto.criterios)
    if not pilar.altura_fundacao:
        raise ValueError("informe o comprimento embutido no campo «Altura da fundação» do pilar")
    centro, hx, hy = _secao(edificio, pilar, pav)
    bloco = hasattr(fundacao, "estacas")
    planta = (bm if bloco else sm).contorno_na_planta(fundacao)
    contorno = [_nos_eixos(p, centro, pilar.angulo) for p in planta]
    estacas = ()
    if bloco:
        estacas = tuple(_nos_eixos(c, centro, pilar.angulo) for _e, c in bm.estacas_na_planta(fundacao)) if len(fundacao.pilares) == 1 else FORA
    cargas = []
    for nome, e in acoes:
        q = para_local(e, pilar.angulo)
        cargas.append(ca.Carga(q.N, q.My, q.Vx, q.Mx, q.Vy, nome))
    externo = float(v("cobrimento"))
    if fundacao.desnivel_topo < 0:
        raise ValueError(f"o topo da fundação está {ca.texto(-100 * fundacao.desnivel_topo)} cm acima do nível da planta: rebaixe a fundação")

    def lados(poligono) -> tuple[float, ...]:
        return tuple(_alcance(poligono, ux, uy) for ux, uy in ((-1, 0), (1, 0), (0, -1), (0, 1)))
    topo_plano, bordas = None if bloco else sm.plataforma(edificio, pav.id, fundacao), lados(contorno)
    plano = {}
    if topo_plano is not None:
        u0, u1, v0, v1 = topo_plano
        local = replace(fundacao, contorno=[(u0, v0), (u1, v0), (u1, v1), (u0, v1)])
        topo_local = [_nos_eixos(p, centro, pilar.angulo) for p in sm.contorno_na_planta(local)]
        plano = dict(altura_borda=float(fundacao.altura_borda), planos=lados(topo_local))
    return ca.DadosCalice(
        nome=nome_exibido(pilar), hx=hx, hy=hy, lemb=float(pilar.altura_fundacao), interface=pilar.calice_interface or str(v("interface")),
        parede=float(pilar.calice_parede or v("parede")), folga=float(v("folga")), colarinho=float(fundacao.desnivel_topo),
        altura=float(fundacao.altura), lado_x=2 * min(bordas[:2]), lado_y=2 * min(bordas[2:]), bordas=bordas, area=abs(area(planta)), estacas=estacas,
        fck=float(fundacao.fck) if fundacao.fck is not None else float(edificio.fck_fundacoes), fck_pilar=float(fck_do_pilar(edificio, pilar, pav)),
        phi_pilar=phi_pilar, cobrimento=externo, cobrimento_int=max(externo - 0.01, 0.01),
        cobrimento_fundo=max(bm.cobrimento_do_bloco(edificio, fundacao), fundacao.embutimento if bloco else 0.0), n_montagem=n_montagem, alfa=float(v("alfa")),
        gama_n=float(v("gama_n")), somar_direcoes=bool(v("somar_direcoes")), cargas=tuple(cargas), **plano)


def _na_montagem(projeto, edificio) -> dict[str, float]:
    """{nome do pilar: kN de cálculo} do peso dele e das vigas que assentam nele, antes de o enchimento endurecer."""
    from estructo.modelo import pecas_pre_moldadas as pc
    from estructo.modelo.reacoes_montagem import reacoes
    gama = float(_criterio("pre_moldados_gama_f_montagem", edificio, projeto.criterios))
    vigas = reacoes(edificio, projeto.criterios)
    nomes = {p.id: p.nome for p in edificio.pilares}
    return {nomes[x.elemento_id]: gama * (x.peso + sum(r for *_onde, r in vigas.get(nomes[x.elemento_id], ())))
            for x in pc.pecas(edificio, projeto.criterios) if x.elemento == pc.PILAR}


def calcular(projeto, edificio, sapatas=None, blocos=None, pilares=None) -> list[CaliceCalculado]:
    """Um por pilar pré-moldado que nasce em bloco ou sapata. `sapatas`, `blocos` e `pilares`: os processamentos do global; sem o da
    fundação, as ações saem do pórtico aqui."""
    from estructo.aplicacoes import pilares_do_modelo as pm
    from estructo.fundacoes.sapatas.processamento import bitola_do_arranque
    if not e_pre_moldado(edificio):
        return []
    lista = []
    for pav in edificio.pavimentos:
        for p in edificio.pilares:
            if p.nasce_pavimento_id == pav.id and _pre_moldada(p) and p.detalhar and not (p.estaca_broca or p.apoio_na_planta or p.ficticio):
                f = sm.fundacao_do_pilar(pav, p.id)
                if f is not None or p.altura_fundacao:
                    lista.append(CaliceCalculado(pav.id, p, f))
    if not lista:
        return []
    bases = {}
    for x in lista:                                  # cada pilar com o processamento da fundação dele
        lidas = getattr(blocos if hasattr(x.fundacao, "estacas") else sapatas, "bases", None) or {}
        if x.pilar.id in lidas:
            bases[x.pilar.id] = lidas[x.pilar.id]
    faltam = [x for x in lista if x.pilar.id not in bases and hasattr(x.fundacao, "altura") and
              (blocos if hasattr(x.fundacao, "estacas") else sapatas) is None]
    if faltam:
        portico = pm.portico_resolvido(projeto, edificio, "cálices")
        lidas = pm.acoes_nas_fundacoes(projeto, edificio, portico, (("ELU",),))
        bases = {**bases_dos_pilares(edificio, lidas.combinacoes, lidas.acoes), **bases}
    montagem = _na_montagem(projeto, edificio)
    pavs = {p.id: p for p in edificio.pavimentos}
    for x in lista:
        if x.fundacao is None:
            x.aviso = "o pilar não nasce em bloco nem em sapata"
            continue
        if type(x.fundacao).__name__ == "Tubulao":
            x.aviso = "o cálice em tubulão ainda não é calculado"
            continue
        if x.pilar.inclinado:
            x.aviso = "o cálice do pilar inclinado não é calculado"
            continue
        acoes = bases.get(x.pilar.id)
        if not acoes:
            x.aviso = "sem as ações do pórtico na base"
            continue
        try:
            x.dados = dados_do_calice(projeto, edificio, pavs[x.pavimento_id], x.pilar, x.fundacao, acoes, montagem.get(x.pilar.nome, 0.0),
                                      bitola_do_arranque(pilares, [x.pilar.id]) or 0.0)
        except ValueError as erro:
            x.aviso = str(erro)
            continue
    _conferir_plantas(edificio, pavs, lista)
    for x in lista:
        if x.aviso or x.motivo:
            continue
        try:
            x.resultado = r = ca.calcular(x.dados)
        except ValueError as erro:
            x.motivo = str(erro)
            continue
        x.motivo = "; ".join(f"{q.nome}: {ca.texto(q.solicitante, 2)} contra {ca.texto(q.limite, 2)} {q.unidade}" for q in r.verificacoes if not q.ok
                             and not q.nome.startswith(ca.ANCORAGEM))       # a da barra do pilar sai nos avisos: o colarinho está dimensionado
    return lista


def _conferir_plantas(edificio, pavs: dict, lista: list[CaliceCalculado]) -> None:
    """O motivo no colarinho que passa da borda da fundação e nos que se cruzam, como os da junta de dilatação (pedem um cálice só, que não é
    calculado); e o que falta para o topo plano da sapata chanfrada chegar à face do colarinho."""
    from estructo.modelo import blocos as bm
    from shapely.geometry import Polygon
    plantas = []
    for x in lista:
        if x.dados is None:
            continue
        (cx, cy), _hx, _hy = _secao(edificio, x.pilar, pavs[x.pavimento_id])
        c, s, a, b = math.cos(x.pilar.angulo), math.sin(x.pilar.angulo), x.dados.ext_x / 2, x.dados.ext_y / 2
        plantas.append((x, Polygon([(cx + c * u - s * v, cy + s * u + c * v) for u, v in ((-a, -b), (a, -b), (a, b), (-a, b))])))
        bloco = hasattr(x.fundacao, "estacas")
        if not Polygon((bm if bloco else sm).contorno_na_planta(x.fundacao)).buffer(1e-6).covers(plantas[-1][1]):
            x.motivo = f"o colarinho passa da borda da fundação {x.fundacao.nome}: aumente a fundação ou afaste o pilar da borda"
            continue
        topo = None if bloco else sm.plataforma(edificio, x.pavimento_id, x.fundacao)
        if topo is not None:
            cantos = [sm.para_local(x.fundacao, q) for q in plantas[-1][1].exterior.coords]
            x.falta = max(max(topo[0] - u, u - topo[1], topo[2] - v, v - topo[3]) for u, v in cantos)
    for x, poligono in plantas:
        vizinhos = [y.pilar.nome for y, outro in plantas if y is not x and y.pavimento_id == x.pavimento_id
                    and poligono.intersection(outro).area > 1e-6]
        if vizinhos and not x.motivo:
            x.motivo = f"o colarinho cruza o de {', '.join(vizinhos)}: afaste os pilares ou faça um cálice só para eles, que não é calculado aqui"


def _forma(x: CaliceCalculado) -> tuple:
    """O que o desenho mostra do concreto; cálices com a mesma forma e a mesma armadura saem num detalhe."""
    d = x.dados
    return (x.pavimento_id, d.interface, d.fck, d.cobrimento, d.cobrimento_int,
            *(round(v, 4) for v in (d.hx, d.hy, d.lemb, d.hc, d.folga, d.colarinho, d.altura, *d.bordas, d.altura_borda, *d.planos, d.cobrimento_fundo)))


def documentos(projeto, edificio, sapatas=None, blocos=None, pilares=None) -> tuple[list, list[str]]:
    """Um desenho por cálice diferente («P1=P2» nos iguais); o que não dimensiona sai com a fôrma e a tarja «IMPOSSÍVEL DIMENSIONAR»."""
    from estructo.aplicacoes import calice_desenho as cd
    from estructo.aplicacoes import impossivel_dimensionar as imp
    from estructo.aplicacoes.indicacoes import marcar_multiplicador
    from estructo.desenho.montagem import chave_natural
    grupos: dict[tuple, list[CaliceCalculado]] = {}
    avisos = []
    for x in sorted(calcular(projeto, edificio, sapatas, blocos, pilares), key=lambda x: chave_natural(x.pilar.nome)):
        if x.aviso:
            avisos.append(f"{x.pilar.nome}: cálice não detalhado: {x.aviso}")
            continue
        if x.motivo:
            avisos.append(f"{x.pilar.nome}: impossível dimensionar o cálice ({x.motivo})")
            grupos.setdefault((*_forma(x), x.motivo), []).append(x)
            continue
        avisos += [f"{x.pilar.nome}, cálice: {a}" for a in x.resultado.avisos]
        if x.falta > 1e-6:
            avisos.append(f"{x.pilar.nome}, cálice: o topo plano da sapata chanfrada {x.fundacao.nome} não chega à face do colarinho. O desenho leva a "
                          f"rampa até ela; aumente a folga da sapata em {ca.texto(100 * x.falta, 0)} cm.")
        grupos.setdefault((*_forma(x), tuple(cd.itens(x.resultado)), x.resultado.niveis), []).append(x)
    docs = []
    for membros in grupos.values():
        x, vezes = membros[0], len(membros)
        nome = "=".join(m.dados.nome for m in membros)
        if x.motivo:
            doc = imp.de_calice(x.dados, nome, x.motivo, x.pilar.id, x.pavimento_id)
        else:
            doc = cd.documento(replace(x.resultado, dados=replace(x.dados, nome=nome)), vezes)
            doc.tipo = TIPO
            doc.aplicacao = {**doc.aplicacao, "tipo": "calice", "elemento_id": x.pilar.id, "pilares": [m.pilar.nome for m in membros],
                             "fundacoes": [m.fundacao.nome for m in membros],
                             "aco": [["50A", i.phi, i.n, i.comprimento] for i in cd.itens(x.resultado)], "objetos": [o.id for o in doc.objetos]}
        doc.pavimento_id, doc.pasta = x.pavimento_id, PASTA
        doc.multiplicador = vezes
        marcar_multiplicador(doc)
        docs.append(doc)
    return docs, avisos
