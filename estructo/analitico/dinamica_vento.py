"""Dinâmica do vento no edifício (DIN.1 a DIN.3, NBR 6123:2023, seção 9; 24/12/2026). Sem Qt; m, t, s, Hz, kN.

1. Modos do pórtico espacial (`modos_do_edificio`): a rigidez é a dos deslocamentos de serviço (conjunto ELS, inércia
   bruta, com o módulo de `els_fator_modulo`), e a massa a das cargas verticais, cada tipo de caso com o seu fator de
   conversão (peso próprio, permanentes e variáveis; critérios `vento_dinamica_massa_*`), concentrada nos nós.
2. Leitura dos modos (`ler_modos`): por piso, a massa e a amplitude média (ponderada pela massa) em X e Y. A participação
   é a massa efetiva do modo sobre a total, em X, em Y e na torção em torno do centro de massa de cada piso (Clough e
   Penzien, *Dynamics of Structures*, 2ª ed., 1993, 13-2); a maior das três dá o tipo do modo.
3. Por caso de vento, o modo de flexão fundamental na direção dele (o de maior massa efetiva nessa direção) no modelo
   discreto de 9.4 (`cargas.vento_dinamico`), como o TQS: um modo por direção. As acelerações (9.6) usam o vento de um
   ano (S3 = 0,54); as forças, o S3 do edifício. Nas forças, o Ca·A de cada piso sai da força estática dele, com z desde
   o piso mais baixo, como o TQS (DIN.6, `area_pela_forca_estatica`), ou da fachada acima do terreno, como nas
   acelerações (`vento_dinamica_area`).
4. Forças (`do_projeto`, critério `vento_analise_dinamica`): a força do piso no caso de vento passa a ser
   X̄i + X̂i, na direção do vento estático e com a mesma distribuição entre os pilares e a mesma excentricidade.

5. Vento sintético (DIN.4, critério `vento_sintetico`): a mesma direção no tempo, com todos os modos calculados.

Limites da seção 9 (9.1): frequência abaixo de 0,2 Hz, altura acima de 200 m, dois modos de flexão a menos de 10 % um do
outro com até 0,4 Hz, ou modo de torção abaixo do de flexão. O resultado sai mesmo assim, com o aviso.
"""
from __future__ import annotations

import math
from dataclasses import dataclass, replace

from scipy.sparse.linalg import ArpackError

from estructo.analitico import contrato as ct
from estructo.analitico import vento as vt
from estructo.analitico.solver import snapshot as ss
from estructo.cargas import forcas_vento as fv
from estructo.cargas import vento_dinamico as vd
from estructo.cargas import vento_sintetico as vs
from estructo.fundacoes.blocos import cargas as cb

NAO, ACELERACOES, FORCAS = "não", "modos e acelerações", "modos, acelerações e forças"
CASO_MASSA = "Massa"
PARTICIPACAO_MINIMA = 0.10          # massa efetiva na direção do vento abaixo disto: o caso fica sem modo
COMERCIAIS = ("Comercial (lojas)", "Escritórios")


@dataclass(frozen=True)
class Modo:
    numero: int
    frequencia: float                       # Hz
    participacao: tuple[float, float, float]    # massa efetiva ÷ total em X, em Y e na torção (0 a 1)
    pisos: tuple[tuple[float, float], ...]  # amplitude média (X, Y) de cada piso, da massa = 1

    @property
    def tipo(self) -> str:
        x, y, t = self.participacao
        if max(x, y, t) < 1e-3:
            return "local"
        return "torção" if t > max(x, y) else ("flexão em X" if x >= y else "flexão em Y")

    @property
    def flexao(self) -> bool:
        return self.tipo.startswith("flexão")


@dataclass(frozen=True)
class ModosDoEdificio:
    cotas: tuple[float, ...]                # de cada piso
    massas: tuple[float, ...]               # t, de cada piso
    modos: tuple[Modo, ...]
    formas: tuple[dict, ...]                # nó → 6 GL, por modo (para o desenho)
    avisos: tuple[str, ...] = ()

    @property
    def massa_total(self) -> float:
        return sum(self.massas)


@dataclass(frozen=True)
class RespostaDoCaso:
    """Um caso de vento (direção) no modelo dinâmico."""
    caso: str
    angulo: float                           # rad
    modo: int
    frequencia: float
    pisos: tuple[int, ...]                  # índice do piso de cada nível
    conforto: vd.RespostaDinamica           # vento de um ano
    projeto: vd.RespostaDinamica            # S3 do edifício
    aceleracao_x: float                     # m/s², a maior dos pisos
    aceleracao_y: float
    limite: float                           # m/s², 9.6.2
    estatica: float                         # kN, força total do vento estático do caso
    cotas: tuple[float, ...]                # m, de todos os pisos
    larguras: tuple[float, ...]             # m, ℓ1 de cada piso (a da faixa de cima; no topo, a de baixo)
    avisos: tuple[str, ...] = ()
    sintetico: vs.RespostaSintetica | None = None      # DIN.4, com o critério `vento_sintetico`: vento de um ano

    @property
    def aceleracao(self) -> float:
        return math.hypot(self.aceleracao_x, self.aceleracao_y)

    @property
    def percepcao(self) -> str:
        return vd.percepcao(self.aceleracao)

    @property
    def ok(self) -> bool:
        return self.aceleracao <= self.limite


@dataclass(frozen=True)
class DinamicaDoVento:
    modos: ModosDoEdificio
    casos: tuple[RespostaDoCaso, ...]
    amortecimento: float                    # fração
    uso: str                                # "residencial" ou "comercial"
    avisos: tuple[str, ...] = ()


def _v(projeto, edificio, chave):
    return vt._valor(projeto, edificio, chave)


def nivel_de_analise(projeto, edificio) -> str:
    return str(_v(projeto, edificio, "vento_analise_dinamica"))


def snapshot_da_massa(snap: ct.AnalysisSnapshot, fatores: dict[str, float], fator_e: float) -> ct.AnalysisSnapshot:
    """O pórtico com um caso só: as cargas verticais × o fator de massa de cada caso, no conjunto ELS (inércia bruta) e o
    módulo E = fator_e·Ecs. `fatores`: caso → fator."""
    usados = {k: f for k, f in fatores.items() if f > 0.0}

    def so_z(v, f):
        return (0.0, 0.0, f * v[2])
    cargas = tuple(replace(c, caso=CASO_MASSA, q=so_z(c.q, usados[c.caso])) for c in snap.cargas if c.caso in usados)
    conc = tuple(replace(c, caso=CASO_MASSA, forca=so_z(c.forca, usados[c.caso]), momento=(0.0, 0.0, 0.0))
                 for c in snap.cargas_concentradas if c.caso in usados)
    nodais = tuple(replace(c, caso=CASO_MASSA, forca=so_z(c.forca, usados[c.caso]), momento=(0.0, 0.0, 0.0))
                   for c in snap.cargas_nodais if c.caso in usados)
    return replace(snap, casos=(ct.CasoAnalise(CASO_MASSA, "ELS", "massas da análise modal"),), cargas=cargas,
                   cargas_concentradas=conc, cargas_nodais=nodais, engastamentos=(), deformacoes_impostas=(),
                   materiais=tuple(replace(m, fator_e=float(fator_e)) for m in snap.materiais), hash="")


def fatores_de_massa(projeto, edificio, snap: ct.AnalysisSnapshot) -> dict[str, float]:
    """Caso vertical → fator de conversão em massa: peso próprio, permanentes e variáveis (critérios)."""
    from estructo.analitico import estabilidade as es
    pp, perm, var = (float(_v(projeto, edificio, f"vento_dinamica_massa_{k}")) for k in ("pp", "permanente", "variavel"))
    tipos = {k.id: es.tipo_do_caso(k) for k in snap.casos}
    return {c: pp if c == "PP" else perm if tipos[c] in (cb.PERMANENTE, cb.MISTO) else var for c in es.casos_verticais(snap)}


def ler_modos(r: ss.ResultadoModal, cotas) -> ModosDoEdificio:
    """Por piso e por modo, do resultado modal com a massa nos nós. O nó vai ao piso de cota mais próxima."""
    nos = [(i, x, y, min(range(len(cotas)), key=lambda k, z=z: abs(cotas[k] - z)), m)
           for i, (x, y, z), m in r.massas if m > 0.0]                       # (id, x, y, piso, massa)
    massas, cg = [0.0] * len(cotas), [[0.0, 0.0] for _ in cotas]
    for _i, x, y, k, m in nos:
        massas[k] += m
        cg[k][0] += m * x
        cg[k][1] += m * y
    cg = [(sx / m, sy / m) if m > 0.0 else (0.0, 0.0) for (sx, sy), m in zip(cg, massas)]
    total = sum(massas)
    polar = sum(m * ((x - cg[k][0]) ** 2 + (y - cg[k][1]) ** 2) for _i, x, y, k, m in nos)
    modos = []
    for j, (f, forma) in enumerate(zip(r.frequencias, r.formas), 1):
        soma, giro = [[0.0, 0.0] for _ in cotas], 0.0
        for i, x, y, k, m in nos:
            ux, uy = forma[i][:2]
            soma[k][0] += m * ux
            soma[k][1] += m * uy
            giro += m * ((x - cg[k][0]) * uy - (y - cg[k][1]) * ux)
        lx, ly = sum(s[0] for s in soma), sum(s[1] for s in soma)
        modos.append(Modo(j, f, (lx ** 2 / total, ly ** 2 / total, giro ** 2 / polar if polar > 1e-9 else 0.0),
                          tuple((sx / m, sy / m) if m > 0.0 else (0.0, 0.0) for (sx, sy), m in zip(soma, massas))))
    return ModosDoEdificio(tuple(cotas), tuple(massas), tuple(modos), r.formas,
                           tuple(a.mensagem for a in r.avisos if getattr(a, "codigo", "").startswith("S10")))


def modos_do_edificio(projeto, edificio, snap: ct.AnalysisSnapshot) -> ModosDoEdificio:
    """DIN.1: os modos do pórtico (carregado e com a transferência das grelhas) com as massas e a rigidez dos critérios."""
    from estructo.lajes.hiperestatico import fator_modulo_servico
    fator_e = float(_v(projeto, edificio, "els_fator_modulo")) / fator_modulo_servico(projeto, edificio)
    s = snapshot_da_massa(snap, fatores_de_massa(projeto, edificio, snap), fator_e)
    n = int(round(float(_v(projeto, edificio, "vento_dinamica_modos"))))
    r = ss.modos_snapshot(s, CASO_MASSA, n, concentrada=True)
    return ler_modos(r, [i.cota for i in edificio.instancias()])


def modo_da_direcao(m: ModosDoEdificio, angulo: float) -> tuple[Modo, float] | None:
    """O modo de maior massa efetiva na direção do vento e essa fração; None se nenhum passa do mínimo."""
    c, s = math.cos(angulo), math.sin(angulo)

    def fracao(modo):
        return sum(ma * (c * x + s * y) for ma, (x, y) in zip(m.massas, modo.pisos)) ** 2 / m.massa_total
    if not m.modos or m.massa_total <= 0.0:
        return None
    melhor = max(m.modos, key=fracao)
    return (melhor, fracao(melhor)) if fracao(melhor) >= PARTICIPACAO_MINIMA else None


def areas_dos_pisos(cotas, larguras, base: float) -> tuple[list[float], float]:
    """(área de fachada de cada piso, altura média z da área do piso mais baixo que recebe vento): meia faixa de cada
    lado, como o vento estático; a parte abaixo da cota inicial não conta."""
    areas, z0 = [0.0] * len(cotas), 0.0
    for k, (a, b) in enumerate(zip(cotas, cotas[1:])):
        lo = max(a, base)
        if b <= lo + 1e-12:
            continue
        areas[k] += 0.5 * larguras[k] * (b - lo)
        areas[k + 1] += 0.5 * larguras[k] * (b - lo)
        if z0 == 0.0:
            z0 = 0.25 * (b - lo)
    return areas, z0


def area_pela_forca_estatica(forca: float, z: float, vento) -> float:
    """Ca·A (m²) do piso, como o TQS (DIN.6, rodada EST-OP-DIN-16F): a força estática do piso (kN) sobre a pressão de rajada
    na cota dele, q = 0,613·(V0·S1·S2·S3)² (NBR 6123:2023, 4.2), com S2 = bm·Fr·(z/10)^p (5.3.3) sem o patamar de 5 m
    (10 m na categoria V; abaixo dele o TQS não foi medido; sem o patamar o Ca·A sai maior, a favor da segurança). `z` > 0."""
    zg, classes = fv.TABELA_1[vento.categoria]
    bm, p = classes[vento.classe]
    s2 = bm * fv.TABELA_2_FR[vento.classe] * (min(z, zg) / 10.0) ** p
    return forca / fv.q(fv.vk(vento.v0, vento.s1, s2, vento.s3))


def area_da_estatica(projeto, edificio) -> bool:
    """As forças tiram o Ca·A da força estática do piso (critério `vento_dinamica_area`)?"""
    return str(_v(projeto, edificio, "vento_dinamica_area")) == "força estática"


def resposta_do_caso(edificio, m: ModosDoEdificio, caso: vt.CasoDeVento, cota_inicial, zeta: float,
                     s3_conforto: float, uso: str, xi_linha: bool = False,
                     pela_estatica: bool = True) -> RespostaDoCaso | None:
    achado = modo_da_direcao(m, caso.angulo)
    if achado is None:
        return None
    modo, _fracao = achado
    v, cotas = edificio.vento, m.cotas
    base = cotas[0] if cota_inicial is None else float(cota_inicial)
    larguras = vt.larguras_das_faixas(edificio, caso.angulo)
    areas, z0 = areas_dos_pisos(cotas, larguras, base)
    c, s = math.cos(caso.angulo), math.sin(caso.angulo)
    pisos = [k for k in range(len(cotas)) if areas[k] > 0.0 or m.massas[k] > 0.0]

    def niveis_de(z, ca_a):
        return [vd.Nivel(z[k], ca_a[k], m.massas[k], c * modo.pisos[k][0] + s * modo.pisos[k][1]) for k in pisos]
    niveis = niveis_de({k: max(cotas[k] - base, z0 if areas[k] > 0.0 else 0.0) for k in pisos},
                       {k: caso.forcas.ca * areas[k] for k in pisos})
    das_forcas = niveis
    if pela_estatica:
        # z desde o piso mais baixo (ou do terreno, se ele estiver abaixo: não medido no TQS, a favor da segurança); a meia
        # faixa da base com a cota do 1º piso, onde o pórtico a aplica (`vento_base_no_primeiro_piso`)
        estaticas = {p.indice: p.forca for p in caso.forcas.pisos} | {0: caso.forcas.na_base}
        z = {k: cotas[max(k, 1)] - min(cotas[0], base) for k in pisos}
        das_forcas = niveis_de(z, {k: area_pela_forca_estatica(estaticas.get(k, 0.0), z[k], v) for k in pisos})
    h = cotas[-1] - base
    # D-2761: o ξ do edifício como linha (ℓ1/h = 0) e com a altura desde a base, ou com a fachada e a altura acima do terreno
    h_xi, l1 = ((cotas[-1] - cotas[0], 0.0) if xi_linha
                else (h, sum(areas) / h))
    # DIN.6: as acelerações seguem 9.4.3 com a fachada (decisão do Eng. Rodrigo, 24/12/2026: as da norma)
    conforto, projeto = (vd.resposta(n, modo.frequencia, vd.velocidade_de_projeto(v.v0, v.s1, s3), v.categoria,
                                     zeta, h_xi, l1) for n, s3 in ((niveis, s3_conforto), (das_forcas, v.s3)))
    # aceleração do piso nas duas direções globais: a do modo × a forma em X e em Y. No vento oblíquo ao modo a massa
    # generalizada é a do modo inteiro, Σm·(φx² + φy²), e não só a projeção na direção do vento (a mesma no vento alinhado)
    maior = max(range(len(niveis)), key=lambda i: abs(niveis[i].x))
    inteira = sum(m.massas[i] * (modo.pisos[i][0] ** 2 + modo.pisos[i][1] ** 2) for i in pisos)
    k = conforto.aceleracoes[maior] / niveis[maior].x * sum(q.massa * q.x ** 2 for q in niveis) / inteira
    acels = [(abs(k * modo.pisos[i][0]), abs(k * modo.pisos[i][1])) for i in pisos if areas[i] > 0.0]
    avisos = [f"DIN-LIMITE: {t}: a seção 9 da NBR 6123 não se aplica" for t in vd.limites_de_aplicacao(modo.frequencia, h_xi)]
    avisos += list(conforto.avisos) + [a for a in projeto.avisos if a not in conforto.avisos]
    return RespostaDoCaso(vt.nome_do_caso(caso.angulo, 0), caso.angulo, modo.numero, modo.frequencia, tuple(pisos),
                          conforto, projeto, max(a for a, _b in acels), max(b for _a, b in acels),
                          vd.aceleracao_limite(modo.frequencia, uso), caso.forcas.total, tuple(cotas),
                          tuple(larguras) + (larguras[-1],), tuple(avisos))


def vento_sintetico(edificio, m: ModosDoEdificio, caso: vt.CasoDeVento, r: RespostaDoCaso, zeta: float, s3: float,
                    modo_s2: str, tipo: str) -> vs.RespostaSintetica:
    """DIN.4: a resposta do caso no tempo pelo vento de Franco, com as acelerações do vento de um ano (`s3`). A rajada de 3 s é a
    pressão estática da classe A (NBR 6123:2023, 5.3.2); a média, a de 9.4.3 (10 min)."""
    v = edificio.vento
    cota = next((k.cota_inicial for k in v.casos if abs(k.angulo - caso.angulo) < 1e-9), None)
    rajada = fv.forcas_por_piso(m.cotas, list(r.larguras[:-1]), caso.forcas.ca, v.v0, v.s1, s3, v.categoria, "A",
                                modo=modo_s2, cota_inicial=cota)
    pico = {p.indice: p.forca for p in rajada.pisos}
    pico[0] = rajada.na_base
    base = m.cotas[0] if cota is None else float(cota)
    z = [max(m.cotas[k] - base, 0.0) for k in r.pisos]
    flut = [max(pico.get(k, 0.0) - media, 0.0) for k, media in zip(r.pisos, r.conforto.medias)]
    # as formas do núcleo têm massa modal 1 (com a rotação dos pisos); os modos com torção entram, porque o da direção pode ser um
    modos = [(x.frequencia, 1.0, [x.pisos[k] for k in r.pisos]) for x in m.modos]
    fundamental = next(i for i, x in enumerate(m.modos) if x.numero == r.modo)
    return vs.resposta(z, flut, (math.cos(caso.angulo), math.sin(caso.angulo)), modos, zeta, r.conforto.vp, fundamental, tipo)


def _hz(modo: Modo) -> str:
    return f"{modo.frequencia:.3f}".replace(".", ",")


def avisos_dos_modos(m: ModosDoEdificio) -> list[str]:
    """9.1: flexões próximas com até 0,4 Hz e torção abaixo da flexão."""
    flex = {}
    for modo in m.modos:
        if modo.flexao:
            flex.setdefault(modo.tipo, modo)
    avisos, dois = [], sorted(flex.values(), key=lambda x: x.frequencia)
    if len(dois) == 2 and dois[1].frequencia <= 0.4 and dois[1].frequencia - dois[0].frequencia < 0.1 * dois[1].frequencia:
        avisos.append(f"DIN-FLEXOES: modos de flexão próximos ({_hz(dois[0])} e {_hz(dois[1])} Hz, "
                      f"até 0,4 Hz): fora da seção 9 da NBR 6123")
    torcao = next((x for x in m.modos if x.tipo == "torção"), None)
    if torcao is not None and dois and torcao.frequencia < 1.1 * dois[-1].frequencia:
        avisos.append(f"DIN-TORCAO: modo de torção ({_hz(torcao)} Hz) abaixo ou a menos de 10 % do de {dois[-1].tipo} "
                      f"({_hz(dois[-1])} Hz): a resposta da seção 9 da NBR 6123 não inclui a torção")
    return avisos


def calcular(projeto, edificio, snap: ct.AnalysisSnapshot, casos=None) -> DinamicaDoVento:
    """DIN.1 a DIN.3 com o pórtico já carregado e transferido (`snap`). `casos`: os `CasoDeVento` do edifício."""
    if casos is None:
        casos, _av = vt.casos_do_edificio(projeto, edificio)
    zeta = float(_v(projeto, edificio, "vento_dinamica_amortecimento")) / 100.0
    s3 = float(_v(projeto, edificio, "vento_dinamica_s3_conforto"))
    xi_linha = str(_v(projeto, edificio, "vento_dinamica_xi_largura")) == "linha"
    pela_estatica = area_da_estatica(projeto, edificio)
    sintetico = str(_v(projeto, edificio, "vento_sintetico"))
    uso = "comercial" if edificio.uso in COMERCIAIS else "residencial"
    m = modos_do_edificio(projeto, edificio, snap)
    cota = {round(k.angulo, 9): k.cota_inicial for k in edificio.vento.casos}
    saida, avisos, vistos = [], list(m.avisos) + avisos_dos_modos(m), set()
    for caso in casos:
        if caso.angulo in vistos:
            continue
        vistos.add(caso.angulo)
        r = resposta_do_caso(edificio, m, caso, cota.get(round(caso.angulo, 9)), zeta, s3, uso, xi_linha,
                             pela_estatica)
        if r is None:
            avisos.append(f"DIN-SEM-MODO: {vt.nome_do_caso(caso.angulo, 0)}: nenhum dos {len(m.modos)} modos calculados "
                          "tem massa na direção do vento; peça mais modos")
        else:
            if sintetico != NAO:
                r = replace(r, sintetico=vento_sintetico(edificio, m, caso, r, zeta, s3,
                                                         str(_v(projeto, edificio, "vento_cota_s2")), sintetico))
            saida.append(r)
    return DinamicaDoVento(m, tuple(saida), zeta, uso, tuple(avisos))


def forcas_dinamicas(caso: vt.CasoDeVento, r: RespostaDoCaso, exc: float) -> fv.ForcasVento:
    """As forças do caso com X̄i + X̂i por piso (9.4.3); a parte da faixa de cima, a excentricidade e a largura de cada
    piso seguem as do vento estático."""
    novas = dict(zip(r.pisos, r.projeto.forcas))
    pisos, estaticos = [], {p.indice for p in caso.forcas.pisos}
    for p in caso.forcas.pisos:
        f = novas.get(p.indice, 0.0)
        pisos.append(replace(p, forca=f, torcao=f * exc * p.largura,
                             de_cima=f * p.de_cima / p.forca if p.forca > 0.0 else 0.0))
    # piso sem força estática (abaixo da cota inicial, por exemplo) também tem massa e leva a parcela flutuante
    for k, f in novas.items():
        if k >= 1 and k not in estaticos and f != 0.0:
            pisos.append(fv.ForcaPiso(k, r.cotas[k], f, r.larguras[k], f * exc * r.larguras[k]))
    pisos.sort(key=lambda p: p.indice)
    return replace(caso.forcas, pisos=tuple(pisos), na_base=novas.get(0, 0.0))


def do_projeto(projeto, edificio, snap: ct.AnalysisSnapshot, casos) -> tuple[DinamicaDoVento | None, list, list[str]]:
    """(a dinâmica do vento, os casos de vento, avisos) pelo critério `vento_analise_dinamica`: desligado, (None, casos,
    []); ligado, a dinâmica e, no nível das forças (DIN.3), os casos com X̄i + X̂i por piso. O que não calcula fica com as
    forças estáticas, avisado."""
    nivel = nivel_de_analise(projeto, edificio)
    if not casos or nivel == NAO:
        return None, casos, []
    try:
        d = calcular(projeto, edificio, snap, casos)
    except (ValueError, ss.Bloqueado, ss.MecanismoLocalizado, ArpackError) as erro:
        return None, casos, [f"DIN-FALHA: análise dinâmica do vento não concluída ({str(erro)[:160]})"
                             + ("; valem as forças estáticas" if nivel == FORCAS else "")]
    avisos = list(d.avisos)
    for r in d.casos:
        avisos += [a for a in r.avisos if a not in avisos]
    if nivel != FORCAS:
        return d, casos, avisos
    por_angulo, exc, saida = {r.angulo: r for r in d.casos}, float(edificio.vento.excentricidade) / 100.0, []
    for k in casos:
        r = por_angulo.get(k.angulo)
        if r is None:
            avisos.append(f"DIN-FORCAS: {k.nome}: sem modo na direção do vento; valem as forças estáticas")
        saida.append(k if r is None else replace(k, forcas=forcas_dinamicas(k, r, exc),
                                                 ca_origem=f"{k.ca_origem}; resposta dinâmica, ξ = {r.projeto.xi:.2f}"))
    return d, saida, avisos


__all__ = ["ACELERACOES", "FORCAS", "NAO", "DinamicaDoVento", "Modo", "ModosDoEdificio", "RespostaDoCaso",
           "area_da_estatica", "area_pela_forca_estatica", "calcular",
           "do_projeto", "forcas_dinamicas", "ler_modos", "modo_da_direcao",
           "modos_do_edificio", "nivel_de_analise", "snapshot_da_massa"]
