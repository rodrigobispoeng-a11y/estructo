"""SE.4b: o que o radier calculado (`fundacoes.radier.Radier`) mostra: a lista de verificações, os avisos da Central, a memória de cálculo e os
campos dos mapas em cores. Só lê o resultado, não calcula esforço nem armadura. Sem Qt; kN, m, kPa por dentro."""
from __future__ import annotations

import math
from dataclasses import dataclass, replace

from estructo import memoria as me
from estructo.fundacoes import radier as ra
from estructo.geometria import poligonos as pg

ORIGEM = "radier"
KN_POR_TF = 9.80665
NBR = "NBR 6118:2023"
NOME_DIRECAO = {"x": "em x", "y": "em y"}
# mapas da janela: chave → (título, grandeza, o resto da unidade, fator)
MAPAS = {"tensao": ("Tensão no solo", "pressao", "", 1.0), "recalque": ("Recalque", "", "mm", 1000.0),
         "inferior_x": ("Momento inferior em x", "momento", "/m", 1.0), "inferior_y": ("Momento inferior em y", "momento", "/m", 1.0),
         "superior_x": ("Momento superior em x", "momento", "/m", 1.0), "superior_y": ("Momento superior em y", "momento", "/m", 1.0)}
POR_COMBINACAO = ("tensao", "recalque")


@dataclass(frozen=True)
class Verificacao:
    """`atende` None: não verificada. A unidade é a de apresentação da `grandeza` (se houver) seguida da `unidade`."""
    grupo: str
    nome: str
    solicitante: float | None
    limite: float | None
    grandeza: str
    unidade: str
    referencia: str
    atende: bool | None
    combinacao: str = ""
    observacao: str = ""

    @property
    def razao(self) -> float | None:
        return None if self.solicitante is None or not self.limite else self.solicitante / self.limite


def _br(v: float, casas: int = 2) -> str:
    return f"{v:.{casas}f}".replace(".", ",")


def _bitola(v: float) -> str:
    return f"{v:g}".replace(".", ",")


def barras(b) -> str:
    """A malha ou o reforço por extenso: «ø 16 c/20»."""
    return f"ø {_bitola(b.bitola)} c/{_br(b.espacamento * 100.0, 1).replace(',0', '')}"


def _armadura(r, face: str, direcao: str) -> Verificacao:
    """A seção mais solicitada: o reforço com a pior As necessária ÷ adotada; sem reforço, a malha e o momento máximo."""
    malha = r.malha(face, direcao)
    refs = [z for z in r.reforcos if (z.face, z.direcao) == (face, direcao)]
    nome = f"Armadura {face} {NOME_DIRECAO[direcao]}"
    ref = f"{NBR}, 17.2.2 e 17.3.5.2.1"
    if not refs:
        return Verificacao("Flexão", nome, malha.md, malha.m_resistente, "momento", "/m", ref, malha.md <= malha.m_resistente * (1.0 + 1e-9), "ELU",
                           f"malha {barras(malha)}, As = {_br(malha.as_efetiva)} cm²/m (mínima {_br(malha.as_min)})")
    pior = max(refs, key=lambda z: (bool(z.avisos), z.as_total / (malha.as_efetiva + z.as_efetiva)))
    adotada = malha.as_efetiva + pior.as_efetiva
    ok = not any(z.avisos for z in refs) and pior.as_total <= adotada * (1.0 + 1e-9)
    texto = f"malha {barras(malha)} + reforço {barras(pior)}, Md = {_br(pior.md / KN_POR_TF)} tf·m/m; {len(refs)} reforço(s)"
    return Verificacao("Flexão", nome, pior.as_total, adotada, "", "cm²/m", ref, ok, "ELU", "; ".join([texto, *dict.fromkeys(a for z in refs for a in z.avisos)]))


def _dos_furos(r) -> list[Verificacao]:
    """D-2852: o lado de furo com menos folga, a As reposta contra a cortada."""
    if not r.reforcos_furos:
        return []
    pior = max(r.reforcos_furos, key=lambda z: (bool(z.avisos), z.as_total / z.as_adotada if z.quantidade else 0.0))
    ok = not any(z.avisos for z in r.reforcos_furos) and pior.as_total <= pior.as_adotada * (1.0 + 1e-9)
    texto = f"furo {_furo(pior)}, armadura {pior.face} {NOME_DIRECAO[pior.direcao]}, As de um lado"
    return [Verificacao("Flexão", "Reforço em volta dos furos", pior.as_total, pior.as_adotada, "", "cm²", f"{NBR}, 13.2.5.2 e 20.2", ok, "",
                        "; ".join([texto, *dict.fromkeys(a for z in r.reforcos_furos for a in z.avisos)]))]


def _furo(z) -> str:
    x0, y0, x1, y1 = z.furo
    return f"{_br(x1 - x0)} × {_br(y1 - y0)} m em ({_br((x0 + x1) / 2.0)}; {_br((y0 + y1) / 2.0)})"


def verificacoes(r) -> list[Verificacao]:
    """Todas as verificações de `Radier.ok`, na ordem do cálculo."""
    s = r.solo
    solo = "NBR 6122:2022, 7.6"
    v = [Verificacao("Solo", "Tensão no solo", s.tensao_taxa or s.maxima, s.limite_taxa or None, "pressao", "", solo,
                     None if s.taxa is None else s.taxa <= 1.0 + 1e-9, s.comb_taxa or s.comb_maxima,
                     f"admissível {s.origem}" if s.origem else "tensão admissível não informada"),
         Verificacao("Solo", "Área com tração na mola", s.descolada * 100.0, 0.0, "", "%", solo, s.descolada <= 1e-9, "",
                     "a análise é linear: o contato não pode abrir"),
         Verificacao("Solo", "Distorção entre pilares", s.distorcao * 1000.0, ra.DISTORCAO_LIMITE * 1000.0, "", "‰", "Skempton e MacDonald, 1956",
                     s.distorcao <= ra.DISTORCAO_LIMITE, "",
                     " e ".join(z for z in s.par_distorcao if z) + f"; recalque de {_br(s.recalque_min * 1000, 1)} a {_br(s.recalque_max * 1000, 1)} mm")]
    v += _das_estacas(r)
    v += [_armadura(r, face, d) for face in ra.FACES for d in ("x", "y")]
    v += _dos_furos(r)
    v.append(Verificacao("Fissuração", "Abertura de fissuras", r.wk, r.wk_lim, "", "mm", f"{NBR}, 17.3.3.2 e Tabela 13.4", r.wk <= r.wk_lim + 1e-9,
                         "frequente", "" if r.wk else "sem fissuras: momento abaixo do de fissuração"))
    if r.cortante is not None:
        c = r.cortante
        v.append(Verificacao("Força cortante", "Cortante sem armadura", c.v, c.vrd1, "forca_por_comprimento", "", f"{NBR}, 19.4.1", c.taxa <= 1.0 + 1e-9, "ELU",
                             f"em x = {_br(c.x)} m, y = {_br(c.y)} m, fora da região de punção"))
    v += [verificacao_da_puncao(p) for p in r.puncao]
    v += [verificacao_da_puncao(e.puncao, "estaca ") for e in _puncao_que_conta(r)]
    v += [Verificacao("Não verificado", me.limpar(t), None, None, "", "", "", None) for t in r.nao_verificado]
    return v


def _puncao_que_conta(r) -> list:
    """As estacas que não passam na punção ou, passando todas, a mais solicitada: a tabela das estacas traz a razão de cada uma."""
    com = [e for e in r.estacas if e.puncao is not None]
    return [e for e in com if not e.puncao.ok] or com and [max(com, key=lambda e: verificacao_da_puncao(e.puncao).razao)]


def _das_estacas(r) -> list[Verificacao]:
    """SE.5: a estaca mais carregada e, quando há, a mais tracionada, cada uma contra a admissível dela."""
    com = [e for e in r.estacas if e.taxa is not None]
    if not com:
        return []
    pior = max(com, key=lambda e: e.taxa)
    carga = pior.cargas[pior.comb_taxa]
    parcela = max(r.parcela_estacas.values(), default=0.0)
    texto = f"{pior.nome}{', tracionada' if carga < 0.0 else ''}; as {len(r.estacas)} estacas levam até {_br(parcela * 100.0, 0)}% da carga"
    return [Verificacao("Estacas", "Carga na estaca", abs(carga), abs(carga) / pior.taxa if pior.taxa else pior.mola.admissivel, "forca", "",
                        "NBR 6122:2022", pior.ok, pior.comb_taxa, texto)]


def verificacao_da_puncao(p, quem: str = "") -> Verificacao:
    """O contorno que decide: C (compressão), C′ sem armadura ou o C″ além da armadura."""
    x = p.resultado
    pares = [("contorno C", x.c.tau_sd, x.tau_rd2, "19.5.3.1")]
    if not x.precisa_armadura:
        pares.append(("contorno C′", x.c1.tau_sd, x.tau_rd1, "19.5.3.2"))
    elif x.armadura is not None:
        it = x.armadura.iteracoes[-1]
        pares.append(("contorno C′ armado", it.tau_sd, it.tau_rd3, "19.5.3.3"))
        if x.armadura.contornos:
            pares.append(("contorno C″", x.armadura.contornos[-1].tau_sd, x.tau_rd1, "19.5.3.4"))
    onde, sd, rd, item = max(pares, key=lambda z: z[1] / z[2])
    texto = [onde, "com armadura de punção" if p.detalhamento is not None else "sem armadura"] + [str(e) for e in p.erros]
    return Verificacao("Punção", f"Punção {quem}{p.nome}", sd, rd, "", "MPa", f"{NBR}, {item}", p.ok, "ELU", "; ".join(texto))


def minuscula(nome: str) -> str:
    """O nome no meio da frase, sem mexer no nome do pilar."""
    return nome[:1].lower() + nome[1:]


# --- Central de avisos -------------------------------------------------------------------------------------------------
def avisos_de_radiers(projeto, edificio, proc) -> list:
    """`proc`: `radier.ProcessamentoRadiers` → a lista da Central (assinatura comum das frentes com resultado)."""
    from estructo import avisos as av
    saida = []

    def por(codigo, gravidade, texto, laje_id, pav_id, ponto=None):
        saida.append(av.Aviso(codigo, gravidade, texto, laje_id, ORIGEM, pav_id, ponto))
    for laje_id, (nome, pav_id, erro) in (proc.erros if proc is not None else {}).items():
        por("RAD-01", av.ERRO, f"{nome}: radier sem dimensionamento ({erro}).", laje_id, pav_id)
    for r in (proc.radiers if proc is not None else {}).values():
        centro = pg.centroide(r.contornos[0])
        for v in verificacoes(r):
            if v.atende is False:
                por("RAD-02", av.ERRO, f"{r.nome}: não atende: {minuscula(v.nome)}" + (f" ({v.observacao})" if v.observacao else "") + ".", r.laje_id,
                    r.pavimento_id, _ponto(r, v) or centro)
            elif v.atende is None:
                por("RAD-03", av.AVISO, f"{r.nome}: {v.nome} (não verificado).", r.laje_id, r.pavimento_id, centro)
        for a in dict.fromkeys(r.avisos):
            por("RAD-04", av.AVISO, f"{r.nome}: {a}.", r.laje_id, r.pavimento_id, centro)
    return saida


def _ponto(r, v):
    if v.grupo == "Punção":
        return next((p.centro for q, ps in (("", r.puncao), ("estaca ", [e.puncao for e in r.estacas if e.puncao is not None])) for p in ps
                     if f"Punção {q}{p.nome}" == v.nome), None)
    if v.grupo == "Estacas":
        return next(((e.mola.x, e.mola.y) for e in r.estacas if v.observacao.startswith((f"{e.nome};", f"{e.nome},"))), None)
    return (r.cortante.x, r.cortante.y) if v.grupo == "Força cortante" else None


# --- memória de cálculo ------------------------------------------------------------------------------------------------
_CONTA = {"pressao": (KN_POR_TF, "tf/m²"), "momento": (KN_POR_TF, "tf·m/m"), "forca_por_comprimento": (KN_POR_TF, "tf/m"),
          "forca": (KN_POR_TF, "tf")}
_EXPRESSAO = {"Tensão no solo": "σk = reação da mola/área do nó ≤ σadm (1,15·σadm com vento)", "Área com tração na mola": "nenhuma mola tracionada",
              "Distorção entre pilares": "δ/L ≤ 1/500", "Abertura de fissuras": "wk ≤ wk,lim", "Cortante sem armadura": "vSd ≤ vRd1",
              "Carga na estaca": "Pk ≤ Padm"}


def _bloco(v: Verificacao) -> me.Verificacao:
    fator, unidade = _CONTA.get(v.grandeza, (1.0, v.unidade))
    sd, rd = (None if z is None else z / fator for z in (v.solicitante, v.limite))
    situacao = me.NAO_VERIFICADO if v.atende is None else me.ATENDE if v.atende else me.NAO_ATENDE
    expressao = _EXPRESSAO.get(v.nome) or {"Flexão": "Md ≤ MRd" if v.grandeza else "As,nec ≤ As,ef", "Punção": "τSd ≤ τRd"}.get(v.grupo, "")
    calculo = "" if sd is None or rd is None else f"{_br(sd)} {'≤' if v.atende else '>'} {_br(rd)} {unidade}"
    return me.Verificacao(v.nome, sd, rd, unidade, v.referencia, situacao, combinacao=v.combinacao, observacao=v.observacao, expressao=expressao,
                          calculo=calculo)


def _circulo(m, lados: int = 24) -> list:
    return [(m.x + m.diametro / 2.0 * math.cos(2.0 * math.pi * k / lados), m.y + m.diametro / 2.0 * math.sin(2.0 * math.pi * k / lados)) for k in range(lados)]


def _figura(r) -> me.Figura:
    f = me.Figura(f"Radier {r.nome}: contorno, pilares{", estacas" if r.estacas else ""} e reforços da armadura inferior", largura_mm=120.0)
    f.poligonos = [list(c) for c in r.contornos] + [list(poli) for *_i, poli in r.pilares]
    f.poligonos += [_circulo(e.mola) for e in r.estacas]
    f.textos = [(*pg.centroide(poli), nome) for _i, nome, poli in r.pilares] + [(e.mola.x, e.mola.y - 0.9 * e.mola.diametro, e.nome) for e in r.estacas]
    for z in (*r.reforcos, *r.reforcos_furos):
        if z.quantidade and z.face == ra.INFERIOR:
            t = sum(z.t) / 2.0
            f.linhas.append((z.s[0], t, z.s[1], t) if z.direcao == "x" else (t, z.s[0], t, z.s[1]))
    return f


def memoria(r) -> me.Memoria:
    """A memória passo a passo do radier: dados, solo, flexão, fissuração, cortante e punção, em tf e m."""
    from estructo.puncao import memoria_puncao as mpu
    m = me.Memoria(r.laje_id, f"Radier {r.nome}", "Fundações", r.pavimento_id)
    s, vs = r.solo, verificacoes(r)
    xs, ys = [q[0] for q in r.contornos[0]], [q[1] for q in r.contornos[0]]
    m.secoes.append(me.Secao("Dados do radier", [me.ChaveValor([
        ("Dimensões em planta", f"{_br(max(xs) - min(xs))} × {_br(max(ys) - min(ys))} m, área {_br(r.volume / r.h)} m²"),
        ("Espessura e cobrimento", f"h = {_br(r.h * 100, 0)} cm; c = {_br(r.cobrimento * 100, 1)} cm nas duas faces"),
        ("Concreto", f"fck = {_br(r.fck, 0)} MPa; volume {_br(r.volume)} m³"),
        ("Coeficiente de mola do solo", f"kv = {_br(r.kv / KN_POR_TF, 0)} tf/m³"),
        ("Tensão admissível σadm", me.NAO_INFORMADO if s.admissivel is None else f"{_br(s.admissivel / KN_POR_TF)} tf/m² ({s.origem})"),
        *([("Estacas", f"{len(r.estacas)}, ø {', '.join(sorted({_br(e.mola.diametro * 100, 0) for e in r.estacas}))} cm")] if r.estacas else []),
        ("Pilares", ", ".join(nome for _i, nome, _p in r.pilares) or "—"),
        ("Aço", f"{_br(r.peso_aco, 0)} kg, {_br(r.peso_aco / r.volume, 1)} kg/m³, sem perdas e sem a armadura de punção"),
        ("Modelo", "malha de barras da laje com uma mola do solo em cada nó, junto com o pórtico" + ("; molas das estacas somadas às do solo" if r.estacas else ""))]), _figura(r)]))
    do_grupo = {g: [_bloco(v) for v in vs if v.grupo == g] for g in dict.fromkeys(v.grupo for v in vs)}
    medias = [[c, _br(max(n.tensao[c] for n in s.nos) / KN_POR_TF), _br(min(n.tensao[c] for n in s.nos) / KN_POR_TF), _br(t / KN_POR_TF),
               _br(max(n.recalque[c] for n in s.nos) * 1000.0, 1)] for c, t in s.media.items()]
    m.secoes.append(me.Secao("Solo (NBR 6122:2022, 7.6)", [
        *do_grupo["Solo"], me.Tabela(["Combinação", "σ máx (tf/m²)", "σ mín (tf/m²)", "σ média (tf/m²)", "Recalque máx (mm)"], medias, completo=True)]))
    if r.estacas:
        m.secoes.append(me.Secao("Estacas (NBR 6122:2022)", [
            me.Paragrafo("Molas das estacas somadas às do solo sob o radier. A carga de cada estaca sai do deslocamento da cabeça dela nas combinações "
                         "características."), *_molas_pela_sondagem(r), *do_grupo.get("Estacas", []), _tabela_parcelas(r), _tabela_estacas(r)]))
    m.secoes.append(me.Secao("Flexão e armaduras (17.2.2 e 17.3.5.2.1)", [
        me.Paragrafo("Momentos na face dos pilares, com a torção pela regra de Wood e Armer. Malha corrida pela armadura mínima nas duas faces e nas duas "
                     "direções; reforços intercalados só onde o momento passa do que a malha resiste."),
        *do_grupo["Flexão"], _tabela_malhas(r), *([_tabela_reforcos(r)] if r.reforcos else []), *_blocos_dos_furos(r)]))
    m.secoes.append(me.Secao("Fissuração (17.3.3.2)", [
        me.Paragrafo("Momento da combinação frequente e tensão no aço no estádio II; sem fissura abaixo do momento de fissuração (17.3.1)."),
        *do_grupo["Fissuração"]]))
    if "Força cortante" in do_grupo:
        m.secoes.append(me.Secao("Força cortante (19.4.1)", do_grupo["Força cortante"]))
    for quem, p in (*(("", p) for p in r.puncao), *(("estaca ", e.puncao) for e in _puncao_que_conta(r))):
        # o mesmo passo a passo da punção das lajes; os esforços são os da base do pilar no pórtico
        for z in mpu.memoria(p).secoes:
            if z.titulo.startswith("Colapso"):
                continue
            titulo = z.titulo if not z.titulo.startswith("Esforços") else "reação na cabeça (ELU)" if quem else "esforços na base (ELU)"
            titulo = titulo.replace("face do pilar", "face da estaca") if quem else titulo
            m.secoes.append(me.Secao(f"Punção {quem}{p.nome}: {titulo}", [_dados_da_estaca(b, r, p) for b in z.blocos] if quem else z.blocos))
        if not p.ok:
            m.secoes[-1].blocos.append(_bloco(verificacao_da_puncao(p, quem)))
        if p.resultado.colapso is not None and not quem:
            # D-2818: o valor sai como informação; o radier apoia no solo e não cai com a ruptura local
            m.secoes[-1].blocos.append(me.Paragrafo(
                f"Armadura contra colapso progressivo ({NBR}, 19.5.4): As,ccp = {_br(p.resultado.colapso.as_nec)} cm². Valor informativo: o "
                "radier apoia no solo em toda a área e a ruptura local não derruba os pavimentos."))
    m.pendencias += [f"Radier {r.nome}: {me.limpar(t)}." for t in r.nao_verificado]
    if s.admissivel is None:
        m.pendencias.append(f"Radier {r.nome}: tensão no solo não verificada, sem tensão admissível.")
    m.secoes[0].blocos += [me.Aviso(me.limpar(a)) for a in dict.fromkeys(r.avisos)]
    return m


def _dados_da_estaca(bloco, r, p):
    """Os «Dados» da punção falam em pilar retangular: na estaca, o diâmetro e o quadrado de mesmo perímetro com que ela entra na conta."""
    if not isinstance(bloco, me.ChaveValor):
        return bloco
    d = next(e.mola.diametro for e in r.estacas if e.puncao is p)
    pares = []
    for chave, texto in bloco.pares:
        if chave == "Pilar":
            chave, texto = "Estaca", f"{p.nome}: ø {_br(d * 100, 0)} cm, na conta o quadrado de mesmo perímetro, {_br(math.pi * d * 25.0, 1)} cm de lado"
        elif chave == "Laje":
            chave = "Radier acima da cabeça"
        pares.append((chave, texto.replace("Pilar", "Estaca").replace("Estaca interno", "Estaca interna")))
    return replace(bloco, pares=pares)


def _molas_pela_sondagem(r) -> list:
    """SE.5d (D-2850): a carga com que saíram as molas e quanto a carga final se afasta dela."""
    com = [e for e in r.estacas if e.mola.carga_da_mola]
    if not com:
        return []
    cargas = [e.mola.carga_da_mola / KN_POR_TF for e in com]
    longe = max(com, key=lambda e: abs(e.fora_da_mola))
    return [me.Paragrafo(f"Molas pela sondagem ({', '.join(dict.fromkeys(e.mola.sondagens for e in com))}), com o efeito de grupo das estacas do radier e "
                         f"a carga de cada uma, de {_br(min(cargas), 1)} a {_br(max(cargas), 1)} tf. A carga vertical final difere dela até "
                         f"{_br(abs(longe.fora_da_mola) * 100.0, 1)}% ({longe.nome})."
                         + (f" Radier com {_br(r.inercia, 2)} da inércia bruta no pórtico." if r.inercia else ""))]


def _tabela_parcelas(r) -> me.Tabela:
    s = r.solo
    linhas = []
    for c, parte in r.parcela_estacas.items():
        nas, no_solo = sum(e.cargas[c] for e in r.estacas), s.media[c] * s.area
        linhas.append([c, _br(nas / KN_POR_TF, 1), _br(no_solo / KN_POR_TF, 1), _br(parte * 100.0, 1), _br((1.0 - parte) * 100.0, 1)])
    return me.Tabela(["Combinação", "Nas estacas (tf)", "No solo (tf)", "Estacas (%)", "Solo (%)"], linhas, completo=True)


def _tabela_estacas(r) -> me.Tabela:
    linhas = []
    for e in r.estacas:
        m = e.mola
        linhas.append([e.nome, _br(m.diametro * 100, 0), _br(m.comprimento) if m.comprimento else "—", _br(m.kv / KN_POR_TF, 0), _br(m.kh / KN_POR_TF, 0),
                       _br(e.carga_minima / KN_POR_TF, 1), _br(e.carga_maxima / KN_POR_TF, 1), "—" if m.admissivel is None else _br(m.admissivel / KN_POR_TF, 1),
                       _br(max(e.recalques.values()) * 1000.0, 1), _br(max(e.horizontais.values()) / KN_POR_TF, 2),
                       "—" if e.puncao is None else _br(verificacao_da_puncao(e.puncao).razao)])
    return me.Tabela(["Estaca", "ø (cm)", "L (m)", "CRV (tf/m)", "CRH (tf/m)", "P mín (tf)", "P máx (tf)", "P adm (tf)", "Recalque (mm)", "H (tf)", "Punção τSd/τRd"], linhas,
                     completo=True)


def _tabela_malhas(r) -> me.Tabela:
    return me.Tabela(["Malha", "d (cm)", "As,mín (cm²/m)", "Barras", "As,ef (cm²/m)", "MRd (tf·m/m)", "Emenda (cm)"],
                     [[f"{m.face} {NOME_DIRECAO[m.direcao]}", _br(m.d * 100, 1), _br(m.as_min), barras(m), _br(m.as_efetiva), _br(m.m_resistente / KN_POR_TF),
                       str(m.emenda or "—")] for m in r.malhas])


def _tabela_reforcos(r) -> me.Tabela:
    linhas = [[f"{z.face} {NOME_DIRECAO[z.direcao]}", _br(z.md / KN_POR_TF), "—" if z.as_total == float("inf") else _br(z.as_total), f"{z.quantidade} {barras(z)}",
               _br(r.malha(z.face, z.direcao).as_efetiva + z.as_efetiva), _br(z.comprimento), str(z.emenda or "—"), _br(z.wk, 3)] for z in r.reforcos]
    return me.Tabela(["Reforço", "Md (tf·m/m)", "As,nec (cm²/m)", "Barras", "As,ef com a malha (cm²/m)", "Reta (m)", "Emenda (cm)", "wk (mm)"], linhas)


def _blocos_dos_furos(r) -> list:
    if not r.reforcos_furos:
        return []
    linhas = [[_furo(z), f"{z.face} {NOME_DIRECAO[z.direcao]}", _br(z.interrompida), _br(z.as_total), f"{z.quantidade} {barras(z)}" if z.quantidade else "—",
               _br(z.as_adotada) if z.quantidade else "—", _br(z.comprimento) if z.quantidade else "—"] for z in r.reforcos_furos]
    return [me.Paragrafo("Reforço em volta dos furos (13.2.5.2 e 20.2): a armadura cortada é reposta dos dois lados do furo, ou toda de um lado quando no "
                         "outro não há concreto para ela. As barras passam d + ℓb (e o mínimo do critério) de cada face do furo, com gancho onde a borda chega antes."),
            me.Tabela(["Furo", "Armadura", "As cortada (cm²)", "As do lado (cm²)", "Barras", "As,ef (cm²)", "Reta (m)"], linhas)]


def memorias_do_processamento(proc, pavimento_id: str = "") -> list:
    """As memórias dos radiers; o que não fechou sai NÃO VERIFICADO com o motivo."""
    ms = [memoria(r) for r in proc.radiers.values() if pavimento_id in ("", r.pavimento_id)]
    for laje_id, (nome, pav_id, erro) in proc.erros.items():
        if pavimento_id in ("", pav_id):
            m = me.Memoria(laje_id, f"Radier {nome}", "Fundações", pav_id)
            m.secoes.append(me.Secao("Cálculo", [me.Verificacao("Dimensionamento", None, None, "", NBR, me.NAO_VERIFICADO, observacao=me.limpar(erro))]))
            m.pendencias.append(f"Radier {nome} não calculado: {me.limpar(erro)}.")
            ms.append(m)
    return ms


# --- mapas em cores ----------------------------------------------------------------------------------------------------
def pontos_do_mapa(r, chave: str, combinacao: str = "") -> list[tuple[float, float, float]]:
    """[(x, y, valor)] do mapa, na unidade interna (m para o recalque). Tensão e recalque: os nós, na `combinacao` característica (vazia: o
    maior valor de todas). Momentos: o meio de cada trecho de barra, na envoltória de ELU."""
    if chave in POR_COMBINACAO:
        return [(n.x, n.y, d[combinacao] if combinacao else max(d.values())) for n in r.solo.nos for d in (getattr(n, chave),)]
    face, direcao = chave.split("_")
    saida = []
    for t in r.trechos:
        if t.direcao == direcao:
            s = (t.s0 + t.s1) / 2.0
            saida.append((*((s, t.t) if direcao == "x" else (t.t, s)), t.m[face]))
    return saida


def grade_do_mapa(r, chave: str, combinacao: str = "", colunas: int = 240):
    """(x0, y0, passo, valores[linha, coluna]) para pintar: interpolação linear entre os pontos do mapa; na beirada, fora do retângulo dos
    pontos, o valor da borda desse retângulo, e NaN fora do concreto. A linha 0 é a de baixo."""
    import numpy as np
    from scipy.interpolate import LinearNDInterpolator, NearestNDInterpolator
    pts = np.array(pontos_do_mapa(r, chave, combinacao))
    xs, ys = [q[0] for q in r.contornos[0]], [q[1] for q in r.contornos[0]]
    passo = (max(xs) - min(xs)) / colunas
    gx = min(xs) + (np.arange(colunas) + 0.5) * passo
    gy = min(ys) + (np.arange(max(1, round((max(ys) - min(ys)) / passo))) + 0.5) * passo
    x, y = np.meshgrid(gx, gy)
    px, py = (np.clip(g, pts[:, k].min(), pts[:, k].max()) for k, g in enumerate((x, y)))
    z = LinearNDInterpolator(pts[:, :2], pts[:, 2])(px, py) if len(pts) > 3 else np.full(x.shape, np.nan)
    z = np.where(np.isnan(z), NearestNDInterpolator(pts[:, :2], pts[:, 2])(px, py), z)
    if chave not in POR_COMBINACAO:                # o momento da envoltória não é negativo: o que sobra é arredondamento
        z = np.maximum(z, 0.0)
    dentro = np.zeros(x.shape, dtype=bool)
    for c in r.contornos:                          # par-ímpar: o furo dentro do contorno sai
        for (xa, ya), (xb, yb) in zip(c, c[1:] + c[:1]):
            if ya != yb:
                dentro ^= ((ya > y) != (yb > y)) & (x < (xb - xa) * (y - ya) / (yb - ya) + xa)
    return min(xs), min(ys), passo, np.where(dentro, z, np.nan)


__all__ = ["MAPAS", "ORIGEM", "POR_COMBINACAO", "Verificacao", "avisos_de_radiers", "barras", "grade_do_mapa", "memoria", "memorias_do_processamento",
           "pontos_do_mapa", "verificacao_da_puncao", "verificacoes"]
