"""MET.37g: as chapas de nó das treliças de banzos em U e o canto em meia-esquadria do apoio, com os esforços do pórtico (D-4603 a D-4605). Sem Qt.

As chapas são as que a prancha detalha, pela opção da tesoura, e as montadas na biblioteca de ligações. As duas no alinhamento das abas levam metade da força de
cada barra."""
from __future__ import annotations

import math
from dataclasses import replace

import numpy as np

from estructo.aco import chapa_de_no as cn
from estructo.aco import ligacoes as lg
from estructo.aco import no_da_trelica as nt
from estructo.aco import verificacao_chapas_de_no as vc
from estructo.aco.apoio_marinheiro import misturar
from estructo.aco.barra_carregada import Verificacao
from estructo.aco.materiais import GAMA_A1
from estructo.aco.secoes import secao
from estructo.geometria import ligacoes_metalicas as gl
from estructo.modelo import barras_metalicas as bm
from estructo.modelo import ligacoes_modelo as lm
from estructo.modelo import perfis_metalicos as pf

CANTO = "Solda do canto"
DAS_DUAS = ("2L", "2LU")
CONTA_COM = "Conta com "                # o começo da nota de `verificacao_edificio._ligacoes_do_composto`
PERTO_DO_NO = 0.10                       # m, onde se lê a compressão do banzo


def verificar(v, edificio) -> tuple[list, list[str]]:
    """([`PerfilVerificado` de cada chapa e de cada canto], os nós com chapa e sem a conta). `v`: o `Verificador`."""
    nomes, saida, faltam = {b.id: b.nome for b in edificio.barras_metalicas}, [], []
    prismas = {}
    from estructo.geometria.pecas_de_aco import prismas as ler
    lancadas = [x for x in edificio.ligacoes_metalicas if _de_trelica(edificio, x)]
    tipicos = v.tipicos
    faltam += [_escrito(nomes, q) for q in tipicos.trelicas_sem_conta]
    if not (lancadas or tipicos.das_trelicas or tipicos.cantos):
        return [], faltam
    for q in ler(edificio, inteiras=True):
        prismas.setdefault(q.id, []).append(q)
    feitos = list(tipicos.das_trelicas)
    for x in lancadas:
        f = _como_no_modelo(edificio, x)
        if f is None:
            faltam.append(_escrito(nomes, x.pecas))
        else:
            feitos.append(f)
    for f in feitos:
        for no in f.nos[:1]:                                 # a segunda chapa, na outra aba, é igual e leva a mesma metade
            v.checar()
            if all(v.da_peca(i) for i in (*(b.ident for b in no.barras), *(a[0] for a in no.apoios))) and (x := _chapa(v, prismas, f, no, nomes)) is not None:
                saida.append(x)
            else:
                faltam.append(_escrito(nomes, [no.apoios[0][0], *(b.ident for b in no.barras)]))
    for montante, banzo, normal in tipicos.cantos:
        if v.da_peca(montante[0]) and v.da_peca(banzo[0]):
            v.checar()
            saida.append(_canto(v, prismas, montante, banzo, np.array(normal), nomes))
    return saida, faltam


def _escrito(nomes: dict, pecas) -> str:
    return f"{nomes.get(pecas[0], 'perfil apagado ou de outro tipo')} com {'/'.join(nomes[i] for i in pecas[1:] if i in nomes)}"


def com_as_presilhas(v, pecas: list) -> list:
    """A nota do que a conta da barra de duas cantoneiras supõe entre elas, comparada com as presilhas que a prancha traz."""
    postas, com_chapa = v.tipicos.presilhas, {b.ident for f in v.tipicos.das_trelicas for b in f.nos[0].barras}
    saida = []
    for x in pecas:
        quantas = postas.get(x.elemento_id, 0)
        pede = [a for a in x.avisos if a.startswith(CONTA_COM)]
        if not pede or not quantas and x.elemento_id not in com_chapa:
            saida.append(x)
            continue
        n = int(pede[0][len(CONTA_COM):].split()[0])
        nota = f"Conta com {n} chapa{'s' if n > 1 else ''} entre as cantoneiras ao longo da barra; a prancha traz {quantas} presilhas soldadas." if quantas >= n else \
            f"{pede[0]} {f'A prancha traz só {quantas}' if quantas else 'A prancha não traz nenhuma, porque a barra é curta demais para elas'}: lance as que faltam ou use outro perfil."
        saida.append(replace(x, avisos=tuple(nota if a == pede[0] else a for a in x.avisos)))
    return saida


def _de_trelica(edificio, x) -> bool:
    """A chapa de nó montada na biblioteca com alguma barra de treliça de cantoneiras em dupla. As que não são de banzo em U, ou mudaram de forma, ficam sem a conta, com aviso."""
    if x.tipo != lm.NO:
        return False
    if x.parametros.get("no_banzo") == lm.NAS_ABAS:
        return True
    return any(b.id in x.pecas and b.funcao not in bm.PASSAM and b.perfil in pf.catalogo() and pf.perfil(b.perfil).forma in DAS_DUAS for b in edificio.barras_metalicas)


def _como_no_modelo(edificio, x) -> gl.Feito | None:
    """O que a ligação montada cria, com as chapas e as soldas que estão no modelo; nada quando ela não se refaz igual, quando o projetista mudou a chapa ou quando
    a conta não é desta forma: chapa parafusada, ou fora do vão do U."""
    try:
        f = gl.gerar(edificio, x)
    except lm.LigacaoInvalida:
        return None
    for onde, lista in ((f.chapas, edificio.chapas_metalicas), (f.soldas, edificio.soldas_metalicas)):
        do_modelo = {o.id: o for o in lista}
        for chave, o in list(onde.items()):
            if (posto := do_modelo.get(x.criadas.get(chave, ""))) is None:
                return None
            if onde is f.chapas and (abs(posto.espessura - o.espessura) > 0.05 or len(posto.contorno) != len(o.contorno) or max(math.dist(a, b) for a, b in zip(posto.contorno, o.contorno)) > 5e-4 or math.dist(posto.origem, o.origem) > 5e-4):
                return None
            onde[chave] = posto
    formas = {b.id: pf.perfil(b.perfil).forma for b in edificio.barras_metalicas if b.id in x.pecas and b.perfil in pf.catalogo()}
    if not f.nos or any(b.furos or formas.get(b.ident) not in DAS_DUAS for no in f.nos for b in no.barras) or any(formas.get(i) not in ("U", "Ue") for no in f.nos for i, _g, _f in no.apoios):
        return None
    return f


def _peca(v, ident: str, ponta: int) -> int:
    return v.da_peca(ident)[-1 if ponta else 0]


def _solda(f, no, quem) -> float:
    """mm, a perna lançada na solda da chapa `no` com `quem`: «principal» é o banzo; 0, a mínima da norma."""
    return next((s.perna for s in f.soldas.values() if (no.chave in s.secundarias if quem == "banzo" else s.principal == no.chave)), 0.0)


def _ponta(b, perfil: str, aco, chapa: cn.Chapa, perna: float) -> cn.Ponta:
    p = pf.perfil(perfil)
    uma, s = secao(pf.componente(p).nome) if p.forma == "2LU" else None, secao(perfil)
    cordoes, t = (2, p.tf) if uma else (4, p.tf)
    # das duas de costas, a distância ao centro geométrico na direção em que elas se afastam da chapa
    ec = 1000 * (max(uma.xg, uma.yg) if uma else _fora_da_chapa(p))
    q = cn.Cantoneiras(1e6 * (uma.area if uma else s.area), t, ec, perna or lg.perna_minima(min(chapa.t, t)), cordoes, aco)
    return cn.Ponta(b.inicio, b.direcao, b.comprimento, b.largura, cantoneiras=q)


def _fora_da_chapa(p) -> float:
    """m, das costas da cantoneira ao centro geométrico dela, medido na aba solta."""
    a, h, t = (p.b - p.folga) / 2, p.h, p.tf                 # a aba solta, a presa na chapa e a espessura
    area = a * t + (h - t) * t
    return (a * t * a / 2 + (h - t) * t * t / 2) / area / 1000


def _uso_do_banzo(v, ident: str, ponto) -> np.ndarray | float:
    """A maior compressão da seção do banzo junto do nó, sobre fy/γa1, de todas as combinações: normal com as duas flexões."""
    maior, andado = 0.0, 0.0
    for k in v.da_peca(ident):
        p, aco, _f = v._com(k, "")  # noqa: SLF001
        s, xs, esf = secao(p.perfil), v._estacoes[k][1], v._esforcos(k)  # noqa: SLF001
        aqui = np.abs(np.asarray(xs) + andado - math.dist(p.elemento.inicio, ponto)) < PERTO_DO_NO
        if aqui.any():
            e = esf[:, aqui]
            tensao = (-e[..., 0] / s.area + np.abs(e[..., 4]) / s.wx + np.abs(e[..., 5]) / s.wy) / 1e3
            maior = max(maior, float(tensao.max()) / (aco.fy / GAMA_A1))
        andado += p.L
    return min(maior, 1.0)


def _pontas_livres(prismas, ident: str, c, trecho, vao: float) -> int:
    """Em quantas das pontas da solda a alma ainda continua por meio vão ou mais, o que o leque pede."""
    q = min(prismas[ident], key=lambda q: abs(float(q.local(np.array(c.origem))[1])) + max(0.0, q.s0 - float(q.local(np.array(c.origem))[0]), float(q.local(np.array(c.origem))[0]) - q.s1))
    u, w = np.array(c.u), np.array(c.v)
    ss = sorted(float(q.local(np.array(c.origem) + (x * u + y * w) / 1000)[0]) for x, y in trecho)
    return sum(d >= vao / 2000 - 1e-6 for d in (ss[0] - q.s0, q.s1 - ss[1]))


def _a_pior(contas) -> list[tuple]:
    """[(conferência, combinação)] de cada título, a de maior aproveitamento entre as listas dadas."""
    piores: dict[str, tuple] = {}
    for x, combo in contas:
        if x.titulo not in piores or x.aproveitamento > piores[x.titulo][0].aproveitamento:
            piores[x.titulo] = x, combo
    return list(piores.values())


def _chapa(v, prismas, f, no, nomes):
    """Nada quando a chapa não encosta em nenhum dos perfis."""
    from estructo.aco import conjuntos_soldados as cs
    c = f.chapas[no.chave]
    contorno = tuple((1000 * x, 1000 * y) for x, y in c.contorno)
    onde = vc.apoios_da_chapa(no, contorno)
    if not onde:
        return None
    ks = [_peca(v, b.ident, b.ponta) for b in no.barras]
    banzos = {i: pf.perfil(v.pecas[v.da_peca(i)[0]].perfil) for i, _t in onde}
    nas_abas = pf.perfil(v.pecas[ks[0]].perfil).forma == "2LU"
    parede = min(q.tf if nas_abas else q.tw for q in banzos.values())
    aco_do_banzo = {i: v._com(v.da_peca(i)[0], "")[1] for i in banzos}  # noqa: SLF001
    chapa = cn.Chapa(contorno, c.espessura, vc.buscar_aco(c.aco), tuple(t for _i, t in onde), _solda(f, no, "banzo") or lg.perna_minima(min(c.espessura, parede)))
    parte, perna = 0.5 if nas_abas else 1.0, _solda(f, no, "barras")
    achados, forcas, do_portico, pontos, minimas = [], [], [], [], ()
    for k, b, (combos, esf) in zip(ks, no.barras, v.alinhados(ks)):
        p, aco, _fator = v._com(k, "")  # noqa: SLF001
        cheia = esf[..., 0][np.arange(len(esf)), np.abs(esf[..., 0]).argmax(1)]
        n, minima = vc._forcas(esf)  # noqa: SLF001
        n = parte * n
        t, q = int(n.argmax()), int(n.argmin())
        for x in cn.da_barra(chapa, _ponta(b, p.perfil, aco, chapa, perna), max(0.0, float(n[t])), max(0.0, -float(n[q]))):
            comprimida = x.titulo.startswith("Flambagem") or -n[q] > n[t] and x.titulo not in cn.SO_TRACAO
            achados.append((replace(x, passos=minima + x.passos), nomes[b.ident], combos[q if comprimida else t]))
        forcas.append(n[:, None] * np.array(b.direcao))
        do_portico.append(parte * cheia[:, None] * np.array(b.direcao))
        pontos.append(b.eixo)
        minimas = minimas or minima
    escada = any(k in v._da_escada for k in ks)  # noqa: SLF001
    bruta, _n = misturar(np.stack(do_portico, 1), combos) if escada else (np.stack(do_portico, 1), combos)
    fs, combos = misturar(np.stack(forcas, 1), combos) if escada else (np.stack(forcas, 1), combos)
    # as forças elevadas a 45 kN, barra por barra, podem somar menos que as do pórtico: vale a pior das duas
    duas = [(fs, minimas), *([(bruta, ())] if not np.allclose(fs, bruta) else [])]
    mais_fraco = min(aco_do_banzo.values(), key=lambda a: a.fy)
    achados += [(x, "", combo) for x, combo in _a_pior(
        (replace(x, passos=elevada + x.passos), combos[k]) for g, elevada in duas for x, k in ([nt.de_topo(chapa, parede, mais_fraco, g, pontos)] if nas_abas else cn.nos_apoios(chapa, g, pontos)))]
    if not nas_abas:
        por_apoio = [(nt.por_apoio(chapa, g, pontos), elevada) for g, elevada in duas]
        for j, ((i, trecho), (n, m, _p, comp)) in enumerate(zip(onde, nt.por_apoio(chapa, bruta, pontos))):
            quem, q = nomes[i] if len(banzos) > 1 else "", banzos[i]
            contas = []
            for lista, elevada in por_apoio:
                pontas = lista[j][2]
                k, z = np.unravel_index(int(np.hypot(pontas[..., 0], pontas[..., 1]).argmax()), pontas.shape[:2])
                x = nt.alma_na_solda(float(pontas[k, z, 0]), float(pontas[k, z, 1]), q.tw, aco_do_banzo[i])
                contas.append((replace(x, passos=elevada + x.passos), combos[k]))
            achados += [(x, quem, combo) for x, combo in _a_pior(contas)]
            vao = q.h - 2 * q.tf
            livres = _pontas_livres(prismas, i, c, trecho, vao) if len(onde) == 1 else 2         # no canto, a alma segue no outro perfil, soldado nela
            uso = _uso_do_banzo(v, i, c.origem)
            k = int((np.abs(n) / nt.flexao_da_alma(comp, vao, q.tw, aco_do_banzo[i].fy, livres) + np.abs(m) / nt.momento_da_alma(comp, vao, q.tw, aco_do_banzo[i].fy, livres)).argmax())
            achados.append((nt.na_alma(float(n[k]), float(m[k]), comp, vao, q.tw, aco_do_banzo[i], livres, uso), quem, combos[k]))
    usadas = [Verificacao(x.titulo + (f", {quem}" if quem and (len(no.barras) > 1 or quem not in {nomes[b.ident] for b in no.barras}) else ""), x.sd, x.rd, x.unidade, x.aproveitamento,
                          combo, "", None, x.item, x.passos) for x, quem, combo in achados if x.sd > (vc.DESPREZIVEL if x.unidade == "kN" else 1e-4)]
    onde_fica = "/".join(dict.fromkeys(nomes.get(i, i) for i, _g, _f in no.apoios))
    dela = vc._verificado(v, cs.chapa_exata(v.tipicos.edificio, c), c, f"{'/'.join(nomes[b.ident] for b in no.barras)} em {onde_fica}", no.barras[0].ident, ks, usadas)  # noqa: SLF001
    return replace(dela, perfil=f"2 {dela.perfil}") if nas_abas else dela


def _canto(v, prismas, montante, banzo, normal, nomes):
    """O canto leva a força da ponta do montante se a chapa de nó e as diagonais descarregam todas no banzo, e a da ponta do banzo se descarregam todas no montante. Como as tensões
    variam em linha reta entre os dois, a pior das duas contas cobre qualquer divisão (D-4605)."""
    from estructo.aco.verificacao_edificio import PerfilVerificado
    k = _peca(v, *montante)
    p, aco, _f = v._com(k, "")  # noqa: SLF001
    q, perfil = prismas[montante[0]][-1 if montante[1] else 0], pf.perfil(p.perfil)
    abre = q.R[:, 1]
    u = abre - float(abre @ normal) * normal
    u /= np.linalg.norm(u)
    eixos = np.stack([u, np.cross(normal, u), normal])
    do_mais_fraco = min(aco, v._com(_peca(v, *banzo), "")[1], key=lambda a: a.fy)  # noqa: SLF001
    # a força do pórtico corre no eixo do modelo, que pode não ser o centro geométrico do U: vale a pior das duas posições
    cantos = [nt.Canto(perfil.h, perfil.b, min(perfil.tw, perfil.tf), xg, abs(float(q.R[:, 0] @ normal)), do_mais_fraco)
              for xg in (1000 * secao(p.perfil).xg, -1000 * min(y for y, _z in q.secao))]
    usadas = []
    for ident, ponta in (montante, banzo):
        combos, f = v.na_ponta(ident, bool(ponta))
        for x, combo in _a_pior((x, combos[c]) for canto in cantos for x, c in nt.no_canto(canto, f[:, :3] @ eixos.T, f[:, 3:] @ eixos.T)):
            usadas.append(Verificacao(f"{x.titulo}, com a força de {nomes[ident]}", x.sd, x.rd, x.unidade, x.aproveitamento, combo, "", None, x.item, x.passos))
    ponto = p.elemento.fim if montante[1] else p.elemento.inicio
    cota = f"{ponto[2]:+.2f}".replace(".", ",")
    return PerfilVerificado(
        elemento_id=montante[0], nome=f"{nomes[montante[0]]}/{nomes[banzo[0]]}, {cota}", tipo=CANTO, perfil=p.perfil, aco=do_mais_fraco.nome, comprimento=0.0, flambagem=(0.0, 0.0),
        destravado=0.0, barras=tuple(x.id for x in v.pecas[k].barras), verificacoes=tuple(sorted((x for x in usadas if x.solicitante > 1e-3), key=lambda x: -x.aproveitamento)), avisos=())
