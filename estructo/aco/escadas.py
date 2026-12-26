"""AS.5: o degrau da escada metálica e o guarda-corpo, que não são barras do pórtico (D-3632, D-3633 e D-3635).

O degrau vai de longarina a longarina, simplesmente apoiado, com a carga distribuída da macro ou com a força concentrada de 2,5 kN no meio do
vão (NBR 6120:2019, Tabela 10, nota t), as duas sem se somar. O montante é um balanço a partir do apoio e o corrimão vence o vão entre montantes,
os dois com a força horizontal da NBR 6120, Tabela 12. Os coeficientes e a flecha são os dos critérios das
metálicas."""
from __future__ import annotations

import math

from estructo.aco import barras as ba
from estructo.aco.barra_carregada import Verificacao
from estructo.aco.materiais import E, GAMA_A1, Aco
from estructo.aco.materiais import aco as buscar_aco
from estructo.aco.secoes import secao
from estructo.modelo import conjuntos_metalicos as cj
from estructo.modelo import pecas_soldadas as ps
from estructo.modelo.macros_escada import peso

CONCENTRADA = 2.5                        # kN
CRITERIOS = {"gama_peso_proprio": 1.25, "gama_permanente": 1.50, "gama_variavel": 1.50, "flecha_viga": 350.0}        # os valores de partida
DA_FRENTE = 0.125                        # m: a faixa de grade, da borda para trás, que ajuda a frente com a força concentrada (D-3632)
DEGRAU, GUARDA_CORPO = "Degrau de escada", "Guarda-corpo"


def degrau_de_chapa(largura: float, t: float, frente: float, aco: Aco) -> tuple[float, float, list[ba.Passo]]:
    """(I em m⁴, W em m³) do U emborcado, com a largura efetiva do piso comprimido (NBR 8800:2024, 5.3.4, parede apoiada nas duas bordas), em m."""
    livre = largura - 2 * t
    b = ba.Elemento("piso", livre, t, 1, 1.49 * math.sqrt(E / aco.fy), *ba._AA).largura_efetiva(1.0, aco.fy)  # noqa: SLF001
    mesa, alma = (b + 2 * t) * t, 2 * t * (frente - t)
    y = (mesa * t / 2 + alma * (t + frente) / 2) / (mesa + alma)                 # da face de cima
    i = (b + 2 * t) * t ** 3 / 12 + mesa * (y - t / 2) ** 2 + 2 * t * (frente - t) ** 3 / 12 + alma * ((t + frente) / 2 - y) ** 2
    w = i / max(y, frente - y)
    return i, w, [ba.Passo("bef do piso", 1000 * b, "mm", "5.3.4.2"), ba.Passo("I", i * 1e8, "cm⁴"), ba.Passo("W", w * 1e6, "cm³")]


def degrau_de_grade(largura: float, t: float, frente: float, grade: str) -> tuple[float, float, list[ba.Passo]]:
    """As duas frentes e as barras portantes de uma `largura` de grade, que descem juntas: cada uma leva a parte da sua rigidez."""
    h, tb, passo, _ligacao = ps.medidas_da_grade(grade)
    chapas = 2 if largura > DA_FRENTE + 1e-9 else 1                              # com a força na borda, só a da frente
    n = math.floor(largura * 1000 / passo + 1e-6)
    i = chapas * t * frente ** 3 / 12 + n * (tb / 1000) * (h / 1000) ** 3 / 12
    w = i / (max(frente, h / 1000) / 2)
    return i, w, [ba.Passo("barras portantes", n), ba.Passo("I", i * 1e8, "cm⁴"), ba.Passo("W", w * 1e6, "cm³")]


def _do_degrau(c, chapas, v_) -> tuple | None:
    """O degrau comum da escada: o segundo, que não tem o canto recortado."""
    from estructo.modelo.macros_escada import _frente
    v = cj.conferir(cj.ESCADA, c.parametros)
    chave = next((k for k in ("DG2", "DG1") if c.criadas.get(k) in chapas), None)
    if chave is None:
        return None
    pecas = [chapas[i] for k, i in c.criadas.items() if i in chapas and (k == chave or k[:-1] == chave and k[-1] in "FTED")]
    piso = chapas[c.criadas[chave]]
    xs, ys = zip(*piso.contorno)
    t = v["espessura"] / 1000
    grade = v["degrau"] == cj.DE_GRADE
    largura, vao = max(ys) - min(ys) + (2 * t if grade else 0.0), v["largura"]
    aco, frente = buscar_aco(v["aco"]), _frente(v) / 1000
    proprio, fixa = peso(pecas) / vao, v["permanente"] * largura                # kN/m
    casos = []
    for nome, q, p in (("Distribuída", v["variavel"] * largura, 0.0), ("Concentrada de 2,5 kN", 0.0, CONCENTRADA)):
        faixa = min(DA_FRENTE, largura) if p and grade else largura
        i, w, passos = degrau_de_grade(faixa, t, frente, v["grade"]) if grade else degrau_de_chapa(largura, t, frente, aco)
        md = (v_["gama_peso_proprio"] * proprio + v_["gama_permanente"] * fixa) * vao ** 2 / 8 + v_["gama_variavel"] * (q * vao ** 2 / 8 + p * vao / 4)
        rd = w * aco.fy * 1000 / GAMA_A1
        ei = E * 1000 * i
        flecha = 1000 * (5 * (proprio + fixa + q) * vao ** 4 / 384 + p * vao ** 3 / 48) / ei
        casos.append(Verificacao("Flexão do degrau", md, rd, "kN·m", md / rd, nome, "", vao / 2, "5.4.2", (*passos, ba.Passo("fy", aco.fy, "MPa"))))
        casos.append(Verificacao("Flecha do degrau", flecha, 1000 * vao / v_["flecha_viga"], "mm", flecha * v_["flecha_viga"] / (1000 * vao), nome, "", vao / 2, "Tabela B.1"))
    return piso, chave, vao, aco, casos


def _piores(casos: list[Verificacao]) -> tuple[Verificacao, ...]:
    """O pior caso de cada verificação, da mais à menos solicitada."""
    por: dict[str, Verificacao] = {}
    for v in casos:
        if v.nome not in por or v.aproveitamento > por[v.nome].aproveitamento:
            por[v.nome] = v
    return tuple(sorted(por.values(), key=lambda v: -v.aproveitamento))


def _do_guarda_corpo(c, barras, cortes, aco_do_perfil, gama: float) -> list[tuple]:
    """[(barra, verificações, motivo)] do pior montante e do corrimão."""
    from estructo.geometria.solidos_metalicos import trechos_da_barra
    from estructo.modelo.macros_guarda_corpo import e_corrimao, e_montante
    v = cj.conferir(cj.GUARDA_CORPO, c.parametros)
    minhas = {k: barras[i] for k, i in c.barras.items() if i in barras}
    postes: dict[str, list] = {}
    for k, b in minhas.items():
        if e_montante(k):
            pano, _m, n = k.rpartition("M")
            postes.setdefault(pano, []).append((int(n), b))
    h, pior, vao, do_vao = v["horizontal"], None, 0.0, ""
    for pano, lista in postes.items():
        lista = [b for _n, b in sorted(lista, key=lambda x: x[0])]
        # a força é por metro de corrimão: o vão é o inclinado, entre os topos dos montantes
        vaos = [math.dist(a.fim, b.fim) for a, b in zip(lista, lista[1:])]
        for k, b in enumerate(lista):
            trechos = trechos_da_barra(b, cortes.get(b.id))
            braco = b.fim[2] - min(t.a[2] for t in trechos) if trechos else b.comprimento
            # o da ponta leva meio vão e, para o lado de fora, outro tanto ou a sobra do corrimão até o canto, a maior
            meios = [max(vaos[0] / 2, v["ponta"]), *(x / 2 for x in vaos), max(vaos[-1] / 2, v["ponta"])] if vaos else [v["ponta"]] * 2
            leva = meios[k] + meios[k + 1]
            if pior is None or leva * braco > pior[1] * pior[2]:
                pior = (b, leva, braco)
        if vaos and max(vaos) > vao:
            vao, do_vao = max(vaos), pano
    saida = []
    if pior is not None and h > 0.0:
        b, leva, braco = pior
        saida.append((b, braco, *_flexao(b.perfil, aco_do_perfil(b.perfil), gama * h * leva * braco, braco, "Flexão no pé do montante", 0.0, (
            ba.Passo("força no corrimão", h, "kN/m", "NBR 6120, Tabela 12"), ba.Passo("comprimento que o montante leva", leva, "m"), ba.Passo("altura da força", braco, "m")))))
    corrimao = next((b for k, b in minhas.items() if e_corrimao(k) and k.rpartition("CM")[0] == do_vao), None)
    if corrimao is not None and vao > 0.0 and h > 0.0:
        saida.append((corrimao, vao, *_flexao(corrimao.perfil, aco_do_perfil(corrimao.perfil), gama * h * vao ** 2 / 8, vao, "Flexão do corrimão", vao / 2, (
            ba.Passo("força no corrimão", h, "kN/m", "NBR 6120, Tabela 12"), ba.Passo("vão entre montantes", vao, "m")))))
    return saida


def _flexao(perfil: str, aco: Aco, md: float, lb: float, nome: str, x: float, passos) -> tuple[Aco, tuple[Verificacao, ...], str]:
    from estructo.modelo import perfis_metalicos as pf
    from estructo.aco import dobrados as do
    s = secao(perfil)
    try:
        r = do.flexao_x(s, aco, lb, 1.0) if pf.perfil(perfil).familia in (pf.U_DOBRADO, pf.UE_DOBRADO) else ba.flexao_x(s, aco, lb)
    except ba.NaoPrevisto as erro:
        return aco, (), str(erro)
    return aco, (Verificacao(nome, md, r.rd, "kN·m", md / r.rd, "Força horizontal", r.modo, x, "5.4.2", (*passos, *r.passos)),), ""


def verificar(edificio, aco_do_perfil, criterios: dict | None = None) -> list:
    """`PerfilVerificado` do degrau de cada escada e do pior montante e do corrimão de cada guarda-corpo, e da peça mais solicitada
    de cada piso."""
    from estructo.aco.verificacao_edificio import PerfilVerificado
    from estructo.modelo.ligacoes_modelo import dos_perfis
    from estructo.aco import pisos
    v_ = {**CRITERIOS, **(criterios or {})}
    saida = pisos.verificar(edificio, v_, aco_do_perfil)                                                   # AS.6
    macros = [c for c in edificio.conjuntos_metalicos if c.tipo in (cj.ESCADA, cj.GUARDA_CORPO)]
    if not macros:
        return saida
    chapas, barras = {c.id: c for c in edificio.chapas_metalicas}, {b.id: b for b in edificio.barras_metalicas}
    cortes = dos_perfis(edificio)
    for c in macros:
        if c.tipo == cj.ESCADA:
            feito = _do_degrau(c, chapas, v_)
            if feito is not None:
                piso, chave, vao, aco, casos = feito
                saida.append(PerfilVerificado(piso.id, f"{c.nome}-{chave}", DEGRAU, piso.descricao if piso.grade else f"Chapa {piso.descricao}", aco.nome, vao, (0.0, 0.0), 0.0, (), verificacoes=_piores(casos)))
            continue
        for b, comp, aco, casos, motivo in _do_guarda_corpo(c, barras, cortes, aco_do_perfil, v_["gama_variavel"]):
            saida.append(PerfilVerificado(b.id, b.nome, GUARDA_CORPO, b.perfil, aco.nome, comp, (comp, comp), comp, (), verificacoes=casos, motivo=motivo))
    return saida
