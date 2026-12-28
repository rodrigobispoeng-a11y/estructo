"""MET.22b4: as chapas de nó típicas dos contraventamentos com os esforços do pórtico (D-3404). Sem Qt.

A chapa verificada é a que a prancha detalha: sai do mesmo `nos_tipicos.completar`. A ponta presa por uma ligação lançada, ou sem lugar para a chapa,
fica numa lista à parte."""
from __future__ import annotations

import math
from dataclasses import replace

import numpy as np

from estructo.aco import cabo
from estructo.aco import chapa_de_no as cn
from estructo.aco import barras as ba
from estructo.aco import ligacoes as lg
from estructo.aco.apoio_marinheiro import misturar
from estructo.aco.barra_carregada import Verificacao
from estructo.aco.barras import Passo
from estructo.aco.materiais import GAMA_A1, GAMA_A2
from estructo.aco.materiais import aco as buscar_aco
from estructo.aco.secoes import secao
from estructo.geometria import ligacoes_metalicas as gl
from estructo.modelo import barras_metalicas as bm
from estructo.modelo import cabos
from estructo.modelo import perfis_metalicos as pf

TIPO = "Chapa de nó"
NO_CONTORNO = 0.6                        # mm, do canto da chapa à face do perfil
DESPREZIVEL = 0.05                       # kN


def verificar(v, projeto, edificio) -> tuple[list, list[str]]:
    """([`PerfilVerificado` de cada chapa, na ordem do projeto], os nomes das barras com ponta sem verificação). `v`: o `Verificador`."""
    from estructo.aco import conjuntos_soldados as cs
    das_pecas = {p.elemento.id: k for k, p in enumerate(v.pecas) if p.tipo in bm.PASSAM}
    if not das_pecas:
        return [], []
    tipicos = v.tipicos
    nomes = {x.id: x.nome for x in (*edificio.pilares, *(q for p in edificio.pavimentos for q in p.vigas), *edificio.barras_metalicas)}
    saida, feitas, perfis = [], set(), _perfis(tipicos.edificio)
    pilares = _pilares_com_excentricidade(v, tipicos.excentricos, das_pecas, nomes)
    for feito in tipicos.contraventamentos:
        for no in feito.nos:
            c = feito.chapas[no.chave]
            contorno = tuple((1000 * x, 1000 * y) for x, y in c.contorno)
            onde = apoios_da_chapa(no, contorno)
            if not onde or not all(b.ident in das_pecas for b in no.barras):
                continue
            v.checar()
            do_no = list({id(x): x for b in no.barras for x in pilares.get((b.ident, b.ponta), ())}.values())
            saida.append(_chapa(v, perfis, cs.chapa_exata(tipicos.edificio, c), feito, no, contorno, onde, {b.ident: das_pecas[b.ident] for b in no.barras}, nomes, do_no))
            feitas |= {(b.ident, b.ponta) for b in no.barras}
    for feito in tipicos.cruzamentos:
        no = feito.nos[0]
        if {no.apoios[0][0], no.barras[0].ident} <= set(das_pecas):
            v.checar()
            saida.append(_cruzamento(v, perfis, {q.id: q for q in tipicos.edificio.barras_metalicas}, cs.chapa_exata(tipicos.edificio, feito.chapas[no.chave]), feito, no, das_pecas, nomes))
    return saida, sorted({nomes[i] for i in das_pecas if not {(i, 0), (i, 1)} <= feitas})


def apoios_da_chapa(no, contorno) -> list[tuple]:
    """Os trechos do contorno da chapa que encostam na face de cada perfil: [(id, (a, b))]."""
    saida = []
    for i, g, face in no.apoios:
        for a, b in zip(contorno, (*contorno[1:], contorno[0])):
            if not all(abs(p[0] * g[0] + p[1] * g[1] - face) < NO_CONTORNO for p in (a, b)):
                continue
            if i == gl.NA_BASE:
                a, b = _ate(a, b, *no.na_base)
            if math.dist(a, b) > 1.0:
                saida.append((i, (a, b)))
    return saida


def _ate(a, b, e, limite: float) -> tuple:
    """O trecho de a a b que não passa de `limite` na direção `e`."""
    s = [p[0] * e[0] + p[1] * e[1] for p in (a, b)]
    if max(s) <= limite:
        return a, b
    if min(s) >= limite:
        return a, a
    k = (limite - s[0]) / (s[1] - s[0])
    m = tuple(x + (y - x) * k for x, y in zip(a, b))
    return (a, m) if s[0] < limite else (m, b)


def da_conta(perfis: dict[str, str], feito, no, contorno, onde) -> cn.Chapa:
    """A chapa como `chapa_de_no` a lê. `perfis`: id → perfil de quem a recebe; `onde`: de `apoios_da_chapa`."""
    c = feito.chapas[no.chave]
    lancada = next((s.perna for s in feito.soldas.values() if no.chave in s.secundarias), 0.0)
    # a mesma da prancha: `conjuntos_soldados.perna_minima` conta a parede mais grossa do perfil
    paredes = [max(q.tw, q.tf) for i, _t in onde if perfis.get(i) in pf.catalogo() for q in (pf.perfil(perfis[i]),)]
    return cn.Chapa(contorno, c.espessura, buscar_aco(c.aco), tuple(t for _i, t in onde), lancada or lg.perna_minima(min(c.espessura, *paredes)))


def _ate_a_minima(n: np.ndarray) -> float:
    """NBR 8800, 6.1.5.2: a ligação se dimensiona para 45 kN pelo menos, no sentido da força que atua (D-3406). Aqui, por quanto multiplicar as da barra."""
    maior = float(np.abs(n).max())
    return cn.FORCA_MINIMA / maior if DESPREZIVEL < maior < cn.FORCA_MINIMA else 1.0


def momento_da_excentricidade(forca, direcao, braco) -> np.ndarray:
    """kN·m, no edifício: a força `forca` (tração positiva) da barra que sai do nó em `direcao`, no ponto de trabalho a `braco` (m) do cruzamento dos eixos."""
    return np.asarray(forca, float)[..., None] * np.cross(braco, direcao)


def _pilares_com_excentricidade(v, excentricos: dict, das_pecas, nomes) -> dict[tuple, list]:
    """(barra, ponta) → a verificação dos lances de pilar do nó dela com o momento de todas as excentricidades dele (D-3751). A viga é rotulada: o pilar leva
    tudo. Cada lance que chega ao nó conta com o momento inteiro ali e a metade na outra ponta, sempre no sentido do momento que já existe.
    O pilar cuja flexão não está prevista dá um texto no lugar."""
    from estructo.aco import verificacao_edificio as ve
    nos: dict[tuple, list] = {}
    for (i, k), (pilar, braco) in excentricos.items():
        if i in das_pecas:
            e = v.pecas[das_pecas[i]].elemento
            p, q = (np.array(x, float) for x in ((e.inicio, e.fim) if k == 0 else (e.fim, e.inicio)))
            nos.setdefault((pilar, round(float(p[2]), 2)), []).append(((i, k), (q - p) / np.linalg.norm(q - p), braco))
    saida: dict[tuple, list] = {}
    for (pilar, z), chegam in nos.items():
        lances = [n for n, p in enumerate(v.pecas) if p.elemento.id == pilar and (alturas := v.alturas(n)) and alturas[0] - 0.05 <= z <= alturas[1] + 0.05]
        juntas = [das_pecas[i] for (i, _k), _d, _b in chegam] + lances
        alinhados = v.alinhados(juntas)
        cada = [momento_da_excentricidade(esf[:, 0 if k == 0 else -1, 0], d, braco) for ((_i, k), d, braco), (_n, esf) in zip(chegam, alinhados)]
        m, com_escada = sum(cada), any(k in v._da_escada for k in juntas)  # noqa: SLF001
        if np.abs(m).max() < 1e-3:
            continue
        piores, avisos = {}, []
        for n, (nomes_n, esf) in zip(lances, alinhados[len(chegam):]):
            p, alturas = v.pecas[n], v.alturas(n)
            esf, xs = esf.copy(), v._estacoes[n][1]  # noqa: SLF001
            no_eixo = np.abs(m @ v.eixos_da_secao(n).T)      # em torno do x e do y da seção
            if com_escada:                                   # ela pode comprimir uma diagonal e tracionar a outra: as partes não se aliviam
                q = len(m) // 3
                dela = sum(np.maximum(*(np.abs(x[f:f + q] @ v.eixos_da_secao(n).T) for f in (q, 2 * q))) for x in cada)
                no_eixo[q:] = np.concatenate([dela, dela])
            if len(no_eixo) != len(esf):
                no_eixo = np.broadcast_to(no_eixo.max(0), (len(esf), 2))
            em = np.interp(xs, (0.0, p.L), (1.0, 0.5) if abs(alturas[0] - z) < abs(alturas[1] - z) else (0.5, 1.0))
            for c in (0, 1):
                esf[..., 4 + c] += np.where(esf[..., 4 + c] < 0, -1.0, 1.0) * no_eixo[:, c, None] * em
            pp, aco, _f = v._com(n, "")  # noqa: SLF001
            try:
                pior, _notas = ve._verificar_peca(pp, aco, nomes_n, xs, esf)  # noqa: SLF001
            except ba.NaoPrevisto as erro:
                avisos.append(f"O pilar {nomes[pilar]} não foi verificado com a excentricidade do nó ({erro}). Use o ponto de trabalho no eixo da viga.")
                continue
            for x in pior.values():
                if x.nome == "Axial com flexão" and x.aproveitamento > getattr(piores.get(x.nome), "aproveitamento", 0.0):
                    piores[x.nome] = replace(x, nome=f"{x.nome} do pilar {nomes[pilar]}, com a excentricidade do nó", passos=(
                        Passo("Do eixo da viga ao ponto de trabalho", 1000 * max(float(np.linalg.norm(b)) for _q, _d, b in chegam), "mm"),
                        Passo("Momento da excentricidade, o maior", float(np.linalg.norm(m, axis=-1).max()), "kN·m")) + tuple(x.passos))
        for quem, _d, _b in chegam:
            saida[quem] = [*piores.values(), *dict.fromkeys(avisos)]
    return saida


def _chapa(v, perfis, cortada, feito, no, contorno, onde, pecas, nomes, do_no=()):
    c = feito.chapas[no.chave]
    chapa = da_conta(perfis, feito, no, contorno, onde)
    achados, forcas, pontos, minimas = [], [], [], ()
    # as combinações são as mesmas em todas as barras do nó: a sucção local, que repete algumas, só existe nas terças
    alinhados = v.alinhados([pecas[b.ident] for b in no.barras])
    for j, (b, (nomes_c, esf)) in enumerate(zip(no.barras, alinhados), 1):
        k = pecas[b.ident]
        p, aco_da_barra, _fator = v._com(k, "")  # noqa: SLF001
        n, minima = _forcas(esf, not pf.flexivel(p.perfil))
        ponta = ponta_na_conta(b, p.perfil, aco_da_barra, chapa, feito.parafusos.get(f"PF{j}{no.chave[2:]}"))
        t, q = int(n.argmax()), int(n.argmin())
        for x in cn.da_barra(chapa, ponta, max(0.0, float(n[t])), max(0.0, -float(n[q]))):
            achados.append((replace(x, passos=minima + x.passos), nomes[b.ident], nomes_c[q if x.titulo.startswith("Flambagem") or -n[q] > n[t] and x.titulo not in cn.SO_TRACAO else t]))
        forcas.append(n[:, None] * np.array(b.direcao))
        pontos.append(b.eixo)
        minimas = minimas or minima
    f = np.stack(forcas, 1)
    if any(pecas[b.ident] in v._da_escada for b in no.barras):  # noqa: SLF001
        f, nomes_c = misturar(f, nomes_c)
    achados += [(replace(x, passos=minimas + x.passos), "", nomes_c[k]) for x, k in filter(None, (*cn.nos_apoios(chapa, f, pontos), cn.no_recorte(chapa, f, pontos)))]
    usadas = [Verificacao(x.titulo + (f", {quem}" if quem and len(no.barras) > 1 else ""), x.sd, x.rd, x.unidade, x.aproveitamento, combo, "", None, x.item,
                          x.passos) for x, quem, combo in achados if x.sd > (DESPREZIVEL if x.unidade == "kN" else 1e-4)]
    usadas += [x for x in do_no if not isinstance(x, str)]
    p = v.pecas[pecas[no.barras[0].ident]]
    ponto = p.elemento.inicio if no.barras[0].ponta == 0 else p.elemento.fim
    apoio = "/".join(dict.fromkeys(nomes.get(i, i) for i, _g, _f in no.apoios))
    cota = f"{ponto[2]:+.2f}".replace(".", ",")
    return _verificado(v, cortada, c, f"{'/'.join(nomes[b.ident] for b in no.barras)} em {apoio}, {cota}", no.barras[0].ident, [pecas[b.ident] for b in no.barras], usadas,
                        tuple(x for x in do_no if isinstance(x, str)))


def _forcas(esf, com_minima: bool = True) -> tuple:
    """kN, a maior força ao longo da barra em cada combinação, com o sinal, e o passo da força mínima, quando ela governa. `esf`: os esforços dela.
    `com_minima`: falso no tirante de barra redonda, que a 6.1.5.2 deixa fora dos 45 kN."""
    n = esf[..., 0]
    n = n[np.arange(len(n)), np.abs(n).argmax(1)]
    fator = _ate_a_minima(n) if com_minima else 1.0
    return fator * n, (Passo("Força do pórtico elevada a", cn.FORCA_MINIMA, "kN", "6.1.5.2"),) if fator > 1 else ()


def apoio_no_tubo(no, contorno, sentido: float) -> tuple:
    """Onde a chapa sai do tubo que passa inteiro, do lado da ponta que vai para `sentido` no x dela: (a, b)."""
    _i, g, face = next(x for x in no.apoios if x[1][0] * sentido > 0)
    return tuple(((face - y * g[1]) / g[0], y) for y in (min(p[1] for p in contorno), max(p[1] for p in contorno)))


def rasgado(tubo: cn.Tubo, t: float, traciona: float, comprime: float) -> list[lg.Conferencia]:
    """O tubo que passa inteiro, na seção dos dois rasgos por onde a chapa de espessura `t` o atravessa (D-3407)."""
    liquida = tubo.area - 2 * tubo.parede * (t + cn.RASGO)
    passos = (Passo("An", liquida, "mm²"), Passo("fy", tubo.aco.fy, "MPa"), Passo("fu", tubo.aco.fu, "MPa"))
    return [lg.Conferencia("Tração no tubo que passa inteiro, no rasgo", "5.2.2", traciona, liquida * tubo.aco.fu / GAMA_A2 / 1e3, passos=passos),
            lg.Conferencia("Compressão no tubo que passa inteiro, no rasgo", "5.3.2", comprime, liquida * tubo.aco.fy / GAMA_A1 / 1e3, passos=passos)]


def segura_a_emenda(n, emendada, partes, partes_da_emendada):
    """kN de compressão com que se confere o tubo que passa inteiro, para ele segurar fora do plano a emenda do outro (D-3408). `n`: a força nele, tração
    positiva; `emendada`: a compressão do outro; `partes`: m, do cruzamento às pontas de cada um.

    A emenda conta como rótula: as duas metades, com a compressão P, empurram o cruzamento com P·(1/a₂ + 1/b₂) por metro que ele sai do plano. O tubo que passa
    resiste como viga biapoiada, 3·E·I·L/(a₁²·b₁²), e o empurrão equivale a uma compressão nele. No meio do vão dos dois, N + (π²/12)·P. A tração alivia só como cabo,
    T·(1/a₁ + 1/b₁), um limite inferior da rigidez que ela dá."""
    (a1, b1), (a2, b2) = partes, partes_da_emendada
    por_empurrao = math.pi ** 2 * (a1 * b1) ** 2 / (3 * (a1 + b1) ** 3)          # Ne/rigidez da viga, com Ne = π²·E·I/L²
    empurra = np.asarray(emendada) * (1 / a2 + 1 / b2) - np.maximum(n, 0.0) * (1 / a1 + 1 / b1)
    return np.maximum(0.0, np.maximum(-np.asarray(n), 0.0) + por_empurrao * empurra)


def _fora_do_plano(v, k: int, emendada: int, partes, partes_da_emendada, nome: str) -> list[Verificacao]:
    """O tubo que passa inteiro, com a flexão dele e a compressão de `segura_a_emenda`, nas combinações em que o outro está comprimido."""
    from estructo.aco import verificacao_edificio as ve
    (nomes, esf), (_n, dela) = v.alinhados([k, emendada])
    esf, p2 = esf.copy(), np.maximum(-dela[..., 0].min(1), 0.0)
    n = esf[..., 0].min(1)
    total = segura_a_emenda(n, p2, partes, partes_da_emendada)
    fica = np.nonzero((p2 > DESPREZIVEL) & (total > DESPREZIVEL))[0]
    if not len(fica):
        return []
    esf[..., 0] = -total[:, None]
    p, aco_do_tubo, _f = v._com(k, "")  # noqa: SLF001
    pior, _notas = ve._verificar_peca(p, aco_do_tubo, [nomes[c] for c in fica], v._estacoes[k][1], esf[fica])  # noqa: SLF001
    saida = []
    for x in (x for x in pior.values() if x.nome in ("Compressão", "Axial com flexão")):
        c = next(c for c in fica if nomes[c] == x.combinacao)
        passos = (Passo("Força no tubo que passa (tração positiva)", float(n[c]), "kN"), Passo("Compressão no tubo emendado", float(p2[c]), "kN"),
                  Passo("Compressão equivalente, com a emenda como rótula", float(total[c]), "kN"))
        saida.append(replace(x, nome=f"{x.nome} do tubo que passa, segurando a emenda fora do plano, {nome}", passos=passos + x.passos))
    return saida


def _partes(b, centro) -> tuple[float, float]:
    return math.dist(b.inicio, centro), math.dist(b.fim, centro)


def _cruzamento(v, perfis, barras, cortada, feito, no, das_pecas, nomes):
    """MET.22b7: a emenda do tubo que para, pela chapa que atravessa o outro, e o rasgo deste. As forças das duas metades se anulam na chapa, então a solda dela
    no tubo que passa é construtiva (D-3407)."""
    c = feito.chapas[no.chave]
    contorno = tuple((1000 * x, 1000 * y) for x, y in c.contorno)
    b, inteiro = no.barras[1], no.apoios[0][0]
    chapa = da_conta(perfis, feito, no, contorno, [(inteiro, apoio_no_tubo(no, contorno, b.direcao[0]))])
    usadas = []
    for i in (b.ident, inteiro):
        k = das_pecas[i]
        combos, esf = v._nomes_da(k), v._esforcos(k)  # noqa: SLF001
        n, minima = _forcas(esf)
        t, q = int(n.argmax()), int(n.argmin())
        traciona, comprime = max(0.0, float(n[t])), max(0.0, -float(n[q]))
        p, aco_da_barra, _f = v._com(k, "")  # noqa: SLF001
        ponta = ponta_na_conta(b, p.perfil, aco_da_barra, chapa, None)
        for x in cn.da_barra(chapa, ponta, traciona, comprime) if i == b.ident else rasgado(ponta.tubo, c.espessura, traciona, comprime):
            comprimida = x.titulo.startswith(("Flambagem", "Compressão")) or comprime > traciona and x.titulo not in (*cn.SO_TRACAO, "Tração no tubo que passa inteiro, no rasgo")
            if x.sd > DESPREZIVEL:
                usadas.append(Verificacao(f"{x.titulo}, {nomes[i]}", x.sd, x.rd, x.unidade, x.aproveitamento, combos[q if comprimida else t], "", None, x.item, minima + x.passos))
    usadas += _fora_do_plano(v, das_pecas[inteiro], das_pecas[b.ident], _partes(barras[inteiro], c.origem), _partes(barras[b.ident], c.origem), nomes[inteiro])
    return _verificado(v, cortada, c, f"{nomes[b.ident]} no cruzamento com {nomes[inteiro]}", b.ident, [das_pecas[b.ident], das_pecas[inteiro]], usadas)


def _verificado(v, cortada, c, nome: str, ident: str, pecas, usadas, avisos=()):
    from estructo.aco.verificacao_edificio import PerfilVerificado
    return PerfilVerificado(
        elemento_id=ident, nome=nome, tipo=TIPO, perfil=f"Ch {cortada.largura:.1f} × {cortada.altura:.1f} × {c.espessura:.1f}".replace(".0 ", " ").replace(".", ","),
        aco=c.aco, comprimento=cortada.largura / 1000, flambagem=(0.0, 0.0), destravado=0.0, barras=tuple(x.id for k in pecas for x in v.pecas[k].barras),
        verificacoes=tuple(sorted(usadas, key=lambda x: -x.aproveitamento)), avisos=avisos)


def _perfis(edificio) -> dict[str, str]:
    from estructo.geometria.pecas_de_aco import prismas
    return {q.id: q.nome for q in prismas(edificio)}


def ponta_na_conta(b, perfil: str, aco, chapa, parafusos) -> cn.Ponta:
    p = pf.perfil(perfil)
    if not b.furos:
        fora = p.h + p.b - b.largura                         # a outra medida do tubo retangular, na normal da chapa
        ec = b.largura / math.pi if p.forma == "TC" else (fora ** 2 + 2 * fora * b.largura) / (4 * (fora + b.largura))          # 5.2.5 e)
        tubo = cn.Tubo(1e6 * secao(perfil).area, p.tw, ec, lg.perna_minima(min(chapa.t, p.tw)), aco)
        return cn.Ponta(b.inicio, b.direcao, b.comprimento, b.largura, tubo=tubo)
    from estructo.aco.fabricacao import PARAFUSOS
    d, furo = PARAFUSOS[parafusos.diametro][:2]
    passo = b.comprimento / (b.furos - 1) if b.furos > 1 else math.inf
    if b.chapa:                                              # MET.39b
        from estructo.aco.ligacao_contravento import ponta_usual
        if do_cabo := pf.do_cabo(perfil):                          # MET.39c
            q = cabos.TERMINAIS[do_cabo].olhal
            olhal = cn.Olhal(q.nariz, q.t, q.ponta, b.pino, cabos.furo_do_pino(b.pino), chapa.aco, cabo.resistencia(perfil, aco).rd)
            area = q.largura * q.t
            return cn.Ponta(b.inicio, b.direcao, b.comprimento, 0.0, b.furos, redonda=olhal,
                            parafusada=cn.Parafusada(q.t, q.largura / 2, b.borda, passo, d, furo, lg.classe(parafusos.classe), chapa.aco, area, area, q.t / 2))
        q = ponta_usual(p.b)
        area = q.largura * q.t
        return cn.Ponta(b.inicio, b.direcao, b.comprimento, 0.0, b.furos,
                        parafusada=cn.Parafusada(q.t, q.largura / 2, b.borda, passo, d, furo, lg.classe(parafusos.classe), chapa.aco, area, area, q.t / 2),
                        redonda=cn.Redonda(q.largura, q.t, p.b + gl.FOLGA_DA_REDONDA, q.solda_comprimento, q.solda, chapa.aco, ba.tracao_rosqueada(secao(perfil), aco).rd))
    s = secao(perfil)
    # presa por uma aba da cantoneira ou pela alma do U; nas outras formas, a meia altura fica a favor da segurança
    ec = 1000 * (max(s.xg, s.yg) if p.forma == "L" else s.xg if p.forma in ("U", "Ue") else max(s.h, s.b) / 2000)
    area = 1e6 * s.area
    return cn.Ponta(b.inicio, b.direcao, b.comprimento, 0.0, b.furos,
                    parafusada=cn.Parafusada(p.tw, b.largura / 2, b.borda, passo, d, furo, lg.classe(parafusos.classe), aco, area, min(area, b.largura * p.tw), ec))
