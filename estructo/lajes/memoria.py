"""Memória do dimensionamento de uma laje maciça, passo a passo (fatia 4 de lajes, 22/11/2026). Sem Qt.

Pedido do Eng. Rodrigo: o dimensionamento tem que mostrar com transparência de onde vem cada esforço e como ele é
tratado até a armadura. Para cada camada: as faixas da grelha consideradas, o pico (barra, estação, combinação,
M da barra e largura), o agrupamento das faixas (%M1/%M2, D-444), o Md adotado, a altura útil, As calculada e mínima
(com a regra), a bitola e o espaçamento escolhidos e a As efetiva. Momentos na unidade de apresentação do projeto.
"""
from __future__ import annotations

from dataclasses import dataclass, field

from estructo import unidades as un
from estructo.lajes import dimensionamento as dm
from estructo.lajes import faixas as fx
from estructo.lajes import macica_recortada as mr
from estructo.lajes.painel import oposto


# os papéis das camadas da protendida (`lajes.passiva_rpus`), como saem na memória
NOME_PASSIVA = {dm.INFERIOR: "Positiva", dm.NEGATIVA_PILAR: "Negativa sobre o pilar", "complementar da faixa maciça": "Complementar da faixa maciça",
                "negativo distribuído da protendida": "Negativa distribuída", "negativo de borda da protendida": "Negativa de borda"}


@dataclass
class ItemMemoria:
    titulo: str
    linhas: list = field(default_factory=list)
    ok: bool = True
    papel: str = ""
    direcao: str = ""
    lado: str = ""


def _n(v: float, casas: int = 2) -> str:
    return f"{v:.{casas}f}".replace(".", ",")


class _Fmt:
    def __init__(self):
        self.um = un.unidade_de_apresentacao("momento")

    def m(self, v_kn: float, por_metro: bool = True) -> str:
        return f"{_n(un.de_interna(v_kn, 'momento', self.um))} {self.um}" + ("/m" if por_metro else "")


def _faixas_txt(faixas, eixo: str) -> str:
    if not faixas:
        return "nenhuma faixa"
    a, b = faixas[0], faixas[-1]
    larg = sorted({round(f.largura, 3) for f in faixas})
    lt = " a ".join(_n(x) for x in (larg[0], larg[-1])) if len(larg) > 1 else _n(larg[0])
    return f"{len(faixas)} alinhamento(s) da malha, {eixo} = {_n(a.coord)} a {_n(b.coord)} m, b = {lt} m"


def _pico_txt(f, fmt: _Fmt, eixo: str) -> str:
    if f.torcao:                                      # D-2466: Wood–Armer
        return (f"pico na faixa {eixo} = {_n(f.coord)} m: m* = (|M| + |Mxy|)/b, com M = {fmt.m(f.m_barra, False)} e "
                f"Mxy = {fmt.m(f.torcao, False)} (torção da grelha, Wood–Armer), b = {_n(f.base or f.largura)} m: {fmt.m(f.m)} "
                f"(barra {f.barra_id}, ponto ({_n(f.ponto[0])}; {_n(f.ponto[1])}) m, {f.combinacao})")
    return (f"pico na faixa {eixo} = {_n(f.coord)} m: m = M/b = {fmt.m(f.m_barra, False)} / {_n(f.base or f.largura)} m = "
            f"{fmt.m(abs(f.m_barra) / (f.base or f.largura))} (barra {f.barra_id}, ponto ({_n(f.ponto[0])}; {_n(f.ponto[1])}) m, "
            f"{f.combinacao})")


def _armadura(cam: dm.Camada, fmt: _Fmt, h: float, cob: float, posicao: str) -> list[str]:
    s = [f"Md = {fmt.m(cam.md)}",
         f"d = {_n(cam.d * 100, 1)} cm (h = {_n(h * 100, 0)} cm, c = {_n(cob * 100, 1)} cm, {posicao})",
         f"As,calc = {_n(cam.as_calc)} cm²/m (flexão simples, NBR 6118:2023 17.2, faixa de 1 m)",
         f"As,mín = {_n(cam.as_min)} cm²/m ({cam.regra_min})",
         f"As,nec = {_n(cam.as_necessaria)} cm²/m ({'cálculo' if cam.as_calc >= cam.as_min else 'mínima'} governa)",
         f"adotado ø{cam.bitola:g} c/{round(cam.espacamento * 100)}: As,ef = {_n(cam.as_efetiva)} cm²/m "
         f"(s ≤ {round(cam.s_max * 100)} cm, NBR 6118:2023 20.1) "
         + ("OK" if cam.ok else "INSUFICIENTE")]
    return s + [f"aviso: {a}" for a in cam.avisos]


def _memoria_alveolar(lp) -> list[ItemMemoria]:
    """PRE.8b: um item por grupo de painéis de mesmo vão e sobrecarga."""
    from estructo.modelo.pecas_alveolares import kgf, texto_da_falta, texto_do_apoio, textos_da_concentrada
    v = lp.alveolar
    if v.motivo or not v.paineis:
        return [ItemMemoria(lp.nome, [lp.erro or "laje sem painéis"], ok=False)]
    grupos: dict[tuple, list] = {}
    for k, p in enumerate(v.paineis, 1):
        grupos.setdefault((round(p.vao, 3), round(p.sobrecarga, 3), p.limite, p.motivo, p.apoio_curto, round(p.concentradas, 3)), []).append((k, p))
    saida = []
    for lista in grupos.values():
        p = lista[0][1]
        quais = f"{len(lista)} painéis" if len(lista) > 1 else "1 painel"
        linhas = [f"vão = distância entre as faces dos apoios + 0,3·h de cada lado = {_n(p.vao)} m (NBR 6118:2023, 14.6.2.4)"]
        if p.motivo:
            linhas.append(f"NÃO VERIFICADO: {p.motivo}")
        else:
            linhas.append(f"sobrecarga, sem o painel nem a capa da tabela = {kgf(p.sobrecarga)} kgf/m² ({_n(p.sobrecarga)} kN/m²), "
                          "soma dos valores característicos, como na tabela")
            linhas += textos_da_concentrada(p)
            linhas.append(texto_da_falta(p) if not p.ok else f"limite do fabricante nesse vão = {kgf(p.limite)} kgf/m² com {v.armacao}: "
                          f"{_n(100 * p.aproveitamento, 0)} % OK")
            linhas.append(f"apoio de {_n(min(x.apoio for _k, x in lista) * 100, 1)} cm; pela NBR 14861:2022, 7.9.2, mínimo de {_n(p.apoio_norma * 100, 1)} cm; metade da "
                          f"altura do painel, recomendada: {_n(p.apoio_recomendado * 100, 1)} cm")
        if p.apoio_curto:
            linhas.append(f"aviso: {texto_do_apoio(p)}")
        saida.append(ItemMemoria(f"{lp.nome}: {quais} com vão de {_n(p.vao)} m", linhas, ok=p.ok))
    return saida


def _memoria_do_pi(lp) -> list[ItemMemoria]:
    """PRE.23: um item por peça da laje."""
    from estructo.lajes import paineis_pi as lpi
    v, saida = lp.pi, []
    if not v.paineis:
        return [ItemMemoria(lp.nome, [lp.erro or "laje sem painéis"], ok=False)]
    for motivo in dict.fromkeys(p.motivo for p in v.paineis if p.motivo):
        nomes = ", ".join(dict.fromkeys(p.peca.nome for p in v.paineis if p.motivo == motivo))
        saida.append(ItemMemoria(f"{lp.nome}: {nomes}", [f"NÃO VERIFICADO: {motivo}"], ok=False))
    for peca in v.pecas:
        meus = [p for p in v.paineis if p.peca is peca and not p.motivo]
        if not meus:
            continue
        titulo = f"{lp.nome}: {len(meus)} {'painéis' if len(meus) > 1 else 'painel'} {peca.nome}"
        saida.append(ItemMemoria(titulo, lpi.linhas_da_memoria(peca) if peca.armado else [f"não atende: {peca.falha}"], ok=peca.ok))
    return saida


def memoria_laje(lp, vizinhas: dict | None = None) -> list[ItemMemoria]:
    """Os itens da memória da laje processada `lp` (`lajes.processamento.LajeProcessada`). `vizinhas`: laje_id →
    LajeProcessada, para o negativo de continuidade (o momento da outra laje)."""
    if getattr(lp, "alveolar", None) is not None:
        return _memoria_alveolar(lp)
    if getattr(lp, "pi", None) is not None:
        return _memoria_do_pi(lp)
    if lp.dimensionamento is None:
        return [ItemMemoria(lp.nome, [lp.erro or "laje sem dimensionamento"], ok=False)]
    if getattr(lp, "trelicada", None) is not None:
        return memoria_trelicada(lp)
    if getattr(lp, "nervurada", None) is not None:
        return memoria_nervurada(lp)
    if getattr(lp, "passiva_rpus", None) is not None:
        return memoria_protendida(lp)
    fmt = _Fmt()
    pa, mom, dim = lp.painel, lp.momentos, lp.dimensionamento
    cob = dim.parametros.cobrimento
    recortada = bool(getattr(lp, "partes", None))
    cort = getattr(lp, "cortante", None)                         # D-4174
    saida = [ItemMemoria(f"{lp.nome}: dados", [
        f"contorno recortado (D-2914): dentro de {_n(pa.vao_x)} × {_n(pa.vao_y)} m, menor vão {_n(pa.lx)} m, em tiras de lado a "
        f"lado: {'armada em uma direção' if pa.uma_direcao else 'armada em duas direções'}" if recortada else
        f"vãos entre eixos {_n(pa.vao_x)} × {_n(pa.vao_y)} m, λ = {_n(pa.lam)}: "
        + (f"armada em uma direção (λ > {_n(pa.lambda_lim)})" if pa.uma_direcao else "armada em duas direções"),
        f"h = {_n(pa.h * 100, 0)} cm, fck = {_n(dim.parametros.fck, 0)} MPa, c = {_n(cob * 100, 1)} cm",
        f"esforços: grelha do pavimento, envoltória das combinações de ELU, por metro (M da barra / largura "
        f"tributária); {mom.barras} barras da laje",
        *([f"laje em balanço com h < 19 cm: γn = {_n(lp.gama_n)} (NBR 6118:2023 13.2.4.1), já nos momentos e no Md,mín"]
          if getattr(lp, "gama_n", 1.0) > 1.0 else []),
        *([f"cortante (19.4.1, por metro, sem armadura transversal, ρ1 = 0, d = {_n(cort.d * 100, 1)} cm): VSd = {_n(cort.v)} kN/m "
           + (f"≤ VRd1 = {_n(cort.vrd1)} kN/m OK" if cort.ok else f"> VRd1 = {_n(cort.vrd1)} kN/m NÃO ATENDE")
           + f" ({cort.combinacao}, barras em {cort.direcao})"] if cort is not None else [])], ok=cort is None or cort.ok)]
    d_baixo = max((c.d for c in dim.camadas if c.face == dm.INFERIOR), default=0.0)
    regs = fx.desenho_da_laje(lp, 0.0, vizinhas) if getattr(lp, "faixas_editadas", None) else []
    for cam in dim.camadas:
        parte = mr.parte_da_camada(lp, cam)
        pa, mom = parte.painel, parte.momentos
        it = ItemMemoria("", ok=cam.ok, papel=cam.papel, direcao=cam.direcao, lado=cam.lado)
        if cam.face == dm.INFERIOR:
            eixo = "y" if cam.direcao == "x" else "x"
            it.titulo = f"{cam.papel.capitalize()}: barras em {cam.direcao}, face inferior"
            g = mom.agrupamentos.get(cam.direcao)
            if g is not None and g.faixas:
                it.linhas.append("faixas: " + _faixas_txt(g.faixas, eixo))
                it.linhas.append(_pico_txt(g.pico, fmt, eixo))
                z0, z1 = g.faixa_zona()
                it.linhas.append(
                    f"agrupamento (TQS, %M1 = {_n(g.pm1)}, %M2 = {_n(g.pm2)}; D-444): Mmáx = {fmt.m(g.m_max)}, "
                    f"média ponderada{' (cada faixa ≥ Md,mín = ' + fmt.m(g.piso) + '; D-2464)' if g.piso else ''} = "
                    f"{fmt.m(g.media)}, M̄ = maior(%M1·Mmáx; média) = {fmt.m(g.m_barra_media)}, "
                    f"Mlim = M̄·(1 + %M2) = {fmt.m(g.m_lim)}")
                it.linhas.append(f"zona do máximo: {eixo} = {_n(z0)} a {_n(z1)} m ({len(g.zona_max)} faixa(s)), "
                                 + ((f"armadura única da laje, Md = maior M̄ entre as {len(g.divisoes)} faixas divididas pelas bordas "
                                     f"dos furos e capitéis, como o TQS (D-2465) = {fmt.m(g.md_zona_max)}" if g.divisoes else
                                     f"faixa única da laje, Md = M̄ como o TQS (D-2463) = {fmt.m(g.md_zona_max)}")
                                    if g.media_na_zona_unica and g.unica else f"Md = Mmáx = {fmt.m(g.md_zona_max)}"))
                if g.demais:
                    como = "por M̄, como o TQS" if g.regra_demais == fx.DEMAIS_MEDIA else \
                        "pelo maior momento entre elas (critério «maior das demais»)"
                    acima = [f for f in g.demais if f.m > g.md_demais + 1e-9]
                    it.linhas.append(f"demais {len(g.demais)} faixa(s): igualadas {como}, {fmt.m(g.md_demais)}"
                                     + (f"; {len(acima)} delas com m até {fmt.m(max(f.m for f in acima))} "
                                        f"(dentro da tolerância %M2)" if acima else ""))
                hom = fx.homogeneizar(g, cam, pa, dim.parametros)
                if hom.separar:
                    it.linhas.append(f"homogeneização: {hom.motivo}; demais faixas com ø{hom.bitola:g} "
                                     f"c/{round(hom.espacamento * 100)} (As,ef = {_n(dm.area_barra(hom.bitola) / hom.espacamento)} cm²/m)")
                else:
                    it.linhas.append(f"homogeneização: uma faixa só na laje, com o Md do máximo ({hom.motivo})")
                it.linhas.append("o detalhamento arma cada região com a sua armadura (zona do máximo e demais "
                                 "separadas)" if hom.separar else "o detalhamento usa a armadura do máximo na laje inteira")
            else:
                it.linhas.append("sem momento positivo na grelha nesta direção: só a armadura mínima")
        elif cam.papel == dm.NEGATIVA_PILAR:
            # L.7c1 (D-1031): faixa do negativo sobre um pilar interno da laje lisa maciça
            fp = next((f for f in getattr(lp, "faixas_pilar", ()) if f.camada is cam), None)
            eixo = "y" if cam.direcao == "x" else "x"
            if fp is None:
                it.titulo = f"{cam.papel.capitalize()}: barras em {cam.direcao}"
            else:
                it.titulo = (f"{cam.papel.capitalize()} {fp.pilar}: barras em {cam.direcao}, faixa {eixo} = "
                             f"{_n(fp.t0)} a {_n(fp.t1)} m ({'sobre o pilar' if fp.zona == 'pilar' else 'lateral'})")
                if fp.alinhamentos:
                    it.linhas.append("picos de m− a até meia dimensão do pilar + uma malha do eixo dele: "
                                     + _faixas_txt(fp.alinhamentos, eixo))
                if fp.apoio and (fp.apoio[0] < fp.u0 - 1e-6 or fp.apoio[1] > fp.u1 + 1e-6):
                    it.linhas.append(f"os picos e o trecho de m− são procurados também na seção dos pilares vizinhos da fila, de "
                                     f"{cam.direcao} = {_n(fp.apoio[0])} a {_n(fp.apoio[1])} m (hipótese da D-3023)")
                if fp.alinhamentos and cam.md < max(f.m for f in fp.alinhamentos) - 1e-6:
                    it.linhas.append(f"Md da faixa = {fmt.m(cam.md)}, o que pede mais aço: a altura da seção muda na borda do "
                                     "capitel (dentro, a do capitel; fora, a da laje; D-2900)")
                else:
                    it.linhas.append(f"Md da faixa = o maior pico dos seus alinhamentos = {fmt.m(cam.md)} (uma faixa "
                                     "por arranjo, largura mínima pelo critério; hipótese da D-1031)")
                it.linhas.append(f"m− médio da faixa > 0 de {_n(fp.zona_negativa[0])} a {_n(fp.zona_negativa[1])} m; "
                                 f"barra de {_n(fp.de[0])} a {_n(fp.de[1])} m: momento nulo + al = d "
                                 f"(18.3.2.3.1) + ℓb,nec = {_n(fp.lb_nec * 100, 0)} cm (9.4.2.5) de cada lado, "
                                 "no comprimento padrão (D-441)")
        elif cam.papel == dm.NEGATIVA_INTERNA:
            it.titulo = f"Negativo interno em {cam.direcao}: {cam.regra_min.split('; ')[-1]}"
            it.linhas.append(f"Md = {fmt.m(cam.md)}, o maior momento negativo da grelha onde os negativos dos lados não chegam (D-2914)")
        elif cam.papel == dm.MALHA_SUPERIOR:
            # FR.5c1 (procedimento França 9501, D-1240): malha de cima da casa de máquinas
            it.titulo = f"{cam.papel.capitalize()}: barras em {cam.direcao}, face superior, corrida de viga a viga"
            it.linhas.append("casa de máquinas: malha em cima e embaixo nas duas direções com a mínima do critério "
                             "(procedimento França 9501, D-1240); o negativo de borda que ela atende sai")
        elif cam.papel == dm.NEGATIVA_CONTINUIDADE:
            eixo = "y" if cam.direcao == "x" else "x"
            ap = pa.apoios[cam.lado]
            it.titulo = f"{cam.papel.capitalize()}: sobre {ap.viga}, entre {lp.nome} e {ap.vizinha}"
            ma = mom.negativo.get(cam.lado, 0.0)
            outra = (vizinhas or {}).get(ap.vizinha_id)
            mb = outra.momentos.negativo.get(oposto(cam.lado), 0.0) if outra is not None and outra.momentos else None
            fs = mom.faixas.get(cam.lado, [])
            if fs:
                it.linhas.append(f"faixas junto de {ap.viga} em {lp.nome}: " + _faixas_txt(fs, eixo))
                it.linhas.append(_pico_txt(max(fs, key=lambda f: f.m), fmt, eixo))
            if cam.na_viga_de_desnivel:
                it.linhas.append(f"{lp.nome}: {fmt.m(ma)}"
                                 + ("" if cam.lado in mom.apoios else " → Md da barra desta laje")
                                 + f"; a de {ap.vizinha} tem o momento e a altura dela (D-4170)")
            else:
                it.linhas.append(f"{lp.nome}: {fmt.m(ma)}; {ap.vizinha}: "
                                 + (fmt.m(mb) if mb is not None else "—")
                                 + ("" if cam.lado in mom.apoios else " → Md = o maior (hipótese conservadora da D-443)"))
            if cam.lado in mom.apoios:
                it.linhas += _apoio_txt(mom.apoios[cam.lado], fmt, eixo, "só desta laje, D-4175" if cam.na_viga_de_desnivel else "")
            if cam.na_viga_de_desnivel:
                it.linhas.append(f"viga de desnível: o negativo são duas barras, uma em cada laje, com o maior entre a "
                                 f"regra da continuidade e ℓx/4 para dentro dela e ancoradas em {ap.viga} (reta até a "
                                 "face de fora e dobra com o resto de ℓb,nec em má aderência, 9.4.2.5 e 9.3.1); "
                                 "procedimento França 9504, HIPÓTESE CONSERVADORA da D-1166")
        else:
            eixo = "y" if cam.direcao == "x" else "x"
            ap = pa.apoios[cam.lado]
            it.titulo = f"{cam.papel.capitalize()} {cam.lado}: sobre {ap.viga}, barras em {cam.direcao}"
            fs = mom.faixas.get(cam.lado, [])
            if fs:
                it.linhas.append(f"faixas a até b/2 + uma malha do eixo de {ap.viga}: " + _faixas_txt(fs, eixo))
                it.linhas.append(_pico_txt(max(fs, key=lambda f: f.m), fmt, eixo))
            else:
                it.linhas.append(f"sem momento negativo na grelha junto de {ap.viga}: só a armadura mínima")
        h = pa.h
        if cam.papel == dm.NEGATIVA_CONTINUIDADE and not cam.na_viga_de_desnivel:
            h = min(h, (vizinhas or {}).get(pa.apoios[cam.lado].vizinha_id, lp).painel.h)
        if cam.face == dm.INFERIOR:
            posicao = "camada de baixo, d = h − c − ø/2" if cam.d >= d_baixo - 1e-9 else \
                "camada de cima, d = h − c − ø de baixo − ø/2"
        else:
            posicao = "face superior, d = h − c − ø/2"
        it.linhas += _armadura(cam, fmt, h, cob, posicao)
        chave = cam.direcao if cam.face == dm.INFERIOR else cam.lado
        editadas = [r for r in regs if r.editada and r.chave == chave and r.laje_id == lp.laje_id]
        if editadas:
            it.linhas += _editadas_txt(editadas, fmt, "y" if cam.direcao == "x" else "x")
            it.ok = it.ok and all(r.as_efetiva >= r.as_ - 1e-6 for r in editadas)
        if recortada and cam.papel != dm.NEGATIVA_INTERNA:
            it.titulo += _onde_txt(parte, cam)
        saida.append(it)
    return saida


def nome_da_passiva(cam: dm.Camada) -> str:
    return NOME_PASSIVA.get(cam.papel, cam.papel.capitalize()) + (f" em {cam.lado}" if cam.lado else "")


def memoria_protendida(lp) -> list[ItemMemoria]:
    """VI.10e9 (D-3100): a passiva da laje protendida, uma linha por barra (a faixa mais solicitada das que a usam)."""
    pa, dim = lp.painel, lp.dimensionamento
    saida = [ItemMemoria(f"{lp.nome}: dados", [
        f"laje protendida, contorno dentro de {_n(pa.vao_x)} × {_n(pa.vao_y)} m, h = {_n(pa.h * 100, 0)} cm, fck = "
        f"{_n(dim.parametros.fck, 0)} MPa, c = {_n(dim.parametros.cobrimento * 100, 1)} cm",
        "passiva de cada RPU em cada estação: ELU com a protensão e o hiperestático dela, total na faixa ÷ largura da faixa; a direção "
        "sem RPU é calculada como faixa sem protensão. O momento e o Np de cada estação estão na elevação da RPU"])]
    for cam in dim.camadas:
        saida.append(ItemMemoria(
            f"{nome_da_passiva(cam)}: barras em {cam.direcao}",
            [f"As,calc = {_n(cam.as_calc)} cm²/m, As,mín = {_n(cam.as_min)} cm²/m ({cam.regra_min}); adotado ø{cam.bitola:g} "
             f"c/{round(cam.espacamento * 100)}: As,ef = {_n(cam.as_efetiva)} cm²/m "
             f"{'OK' if cam.ok else 'o momento não cabe na seção: NÃO ATENDE' if cam.nao_coube else 'INSUFICIENTE'}",
             *(f"aviso: {a}" for a in cam.avisos)],
            ok=cam.ok, papel=cam.papel, direcao=cam.direcao, lado=cam.lado))
    return saida


def _onde_txt(parte, cam) -> str:
    """D-2914: a tira (positivo) ou o trecho do lado (negativo) da laje recortada de onde sai a camada."""
    eixo = "y" if cam.direcao == "x" else "x"
    t0, t1 = parte.painel.eixos(eixo)
    return f", {'tira' if cam.face == dm.INFERIOR else 'trecho'} de {eixo} = {_n(t0)} a {_n(t1)} m"


def _apoio_txt(ap, fmt: _Fmt, eixo: str, linhas_de: str = "") -> list[str]:
    """As faixas do negativo de continuidade ao longo da viga, como o TQS (D-2468)."""
    p = ap.percentuais
    linhas = [f"faixas do apoio ({linhas_de or 'maior momento das duas lajes em cada linha da malha'}; %M1 = {_n(p.m1)}, %M2 = {_n(p.m2)}, %C1 = "
              f"{_n(p.c1)}, %C2 = {_n(p.c2)}, cada linha ≥ Md,mín = {fmt.m(ap.piso)} na média; D-2468): linhas com negativo "
              f"mais comprido que {_n(ap.c_lim)} m em faixa própria"]
    for z in ap.faixas:
        a, b = z.linhas[0], z.linhas[-1]
        linhas.append(f"  {eixo} = {_n(a.coord - a.largura / 2)} a {_n(b.coord + b.largura / 2)} m: "
                      + (f"zona do pico (m > {fmt.m(z.m_lim)}), Md = Mmáx" if z.tipo == "pico" else "Md = M̄")
                      + f" = {fmt.m(z.md)}")
    linhas.append(f"homogeneização: {ap.motivo}")
    for lado, ls, t0, t1 in ap.trechos():
        if lado:
            c = ap.lados[lado]
            linhas.append(f"  lado {eixo} = {_n(t0)} a {_n(t1)} m: Md = {fmt.m(c.md)}, As,nec = {_n(c.as_necessaria)} cm²/m, "
                          f"ø{c.bitola:g} c/{round(c.espacamento * 100)} (As,ef = {_n(c.as_efetiva)} cm²/m) "
                          + ("OK" if c.ok else "INSUFICIENTE")
                          + f"; maior momento de uma linha do lado = {fmt.m(max(f.m for f in ls))}, redistribuído na média")
    return linhas


def _da_peca(par) -> list[str]:
    """PRE.8e (D-3310): os materiais da vigota do edifício pré-moldado, quando não são os da laje."""
    if par.cobrimento_vigota is None:
        return []
    return [f"vigota pré-moldada: cobrimento de {_n(par.cobrimento_vigota * 100, 1)} cm nas barras dela (NBR 9062:2017 9.2.1.1); fck = menor entre "
            f"a vigota e a capa, e armaduras mínimas com o maior, {_n(par.fck_das_minimas, 0)} MPa (D-3310)"]


def memoria_trelicada(lp) -> list[ItemMemoria]:
    """Fatia 5 (22/11/2026): memória da laje treliçada: seção T da vigota, treliça, cada tipo de vigota com o pico
    da grelha, As calculada e mínima, adicional e cortante; os negativos da capa como na maciça."""
    fmt = _Fmt()
    tr, pa, mom = lp.trelicada, lp.painel, lp.momentos
    par = lp.dimensionamento.parametros
    s, t = tr.secao, tr.trelica
    eixo = "y" if tr.direcao == "x" else "x"
    saida = [ItemMemoria(f"{lp.nome}: dados da treliçada", [
        f"vigotas em {tr.direcao}, vão entre eixos {_n(pa.vao_x if tr.direcao == 'x' else pa.vao_y)} m; "
        f"h = {_n(s.h * 100, 0)} cm (capa {_n(s.hf * 100, 0)} cm), intereixo {_n(s.intereixo * 100, 1)} cm, "
        f"fck = {_n(par.fck, 0)} MPa, c = {_n(par.cobrimento * 100, 1)} cm",
        *_da_peca(par),
        f"seção T (NBR 6118:2023 14.6.2.2): bw = {_n(s.bw * 100, 1)} cm (nervura em cima), "
        f"bf = {_n(s.bf * 100, 1)} cm, hf = {_n(s.hf * 100, 0)} cm",
        f"treliça {t.nome} (NBR 14862): altura {_n(t.altura * 100, 0)} cm, banzo superior ø{t.phi_superior:g}, "
        f"diagonal ø{t.phi_diagonal:g}, banzo inferior 2 ø{t.phi_inferior:g} = {_n(t.as_inferior, 3)} cm² "
        "(CA-60, contado com fyd = 600/1,15; D-1394)",
        f"esforços: grelha do pavimento, uma linha por vigota; Md por vigota = m·intereixo; {mom.barras} barras"])]
    for tipo in tr.tipos:
        vs = [v for v in tr.vigotas if v.coord in tipo.coords]
        pior = max(vs, key=lambda v: v.as_necessaria)
        vmax = max(vs, key=lambda v: v.v)
        n, phi = tipo.adicional
        it = ItemMemoria(f"Vigota {tipo.nome}: {tipo.quantidade} vigota(s), {eixo} = "
                         + ", ".join(_n(c) for c in tipo.coords) + " m", ok=all(v.ok for v in vs), papel="vigota")
        it.linhas += [
            f"Md = {fmt.m(pior.md, False)} por vigota (alinhamento {eixo} = {_n(pior.coord)} m, {pior.combinacao})",
            f"d = {_n((s.h - par.cobrimento_da_vigota - t.phi_inferior / 2000) * 100, 2)} cm",
            f"As,calc = {_n(pior.as_calc, 3)} cm² (17.2, seção T), As,mín = {_n(pior.as_min, 3)} cm² (17.3.5.2.1)",
            f"treliça: {_n(pior.as_trelica, 3)} cm² de CA-60 = {_n(pior.as_trelica_ca50, 3)} cm² de CA-50; adicional: "
            + (f"{n} ø{phi:g} = {_n(pior.as_adicional, 3)} cm², com dobra de {tipo.prolongamento} cm (10φ) em "
               "cada ponta da vigota" if n else "não precisa"),
            f"vigota: apoio {tipo.lap_e} + vão livre {tipo.liv} + apoio {tipo.lap_d} = {tipo.ltot} cm",
            f"cortante (13.2.4.2 e 19.4.1): VSd = {_n(vmax.v)} kN ≤ VRd1 = {_n(vmax.vrd1)} kN "
            + ("OK" if vmax.v <= vmax.vrd1 + 1e-9 else "não atende; estribos junto do shaft (D-2546)" if vmax.estribada
               else "NÃO ATENDE")]
        it.linhas += [f"aviso: {a}" for v in vs for a in v.avisos]
        saida.append(it)
    for cam in lp.dimensionamento.camadas:
        it = ItemMemoria(f"{cam.papel.capitalize()} {cam.lado}: barras em {cam.direcao}, na capa", ok=cam.ok,
                         papel=cam.papel, direcao=cam.direcao, lado=cam.lado)
        it.linhas.append(f"seção resistente: nervura com a mesa tracionada, {_n(s.bw_inferior * 100, 1)} × "
                         f"{_n(s.h * 100, 0)} cm por intereixo (D-448); As por metro = As da nervura / intereixo")
        it.linhas += _armadura(cam, fmt, s.h, par.cobrimento, "barra na capa")
        saida.append(it)
    if tr.montagem is not None:
        from estructo.lajes import vigota_montagem as vm
        linhas, ok = vm.memoria(lp)
        saida.append(ItemMemoria(f"{lp.nome}: saque, montagem e escoramento das vigotas", linhas, ok=ok, papel="montagem"))
    if lp.estribos_do_shaft:
        it = ItemMemoria(f"{lp.nome}: estribos junto do shaft (D-2546)", ok=all(f.estribo.ok for f in lp.estribos_do_shaft),
                         papel="estribo")
        for f in lp.estribos_do_shaft:
            it.linhas.append(f"peça em {f.direcao}, {'y' if f.direcao == 'x' else 'x'} = {_n(f.coords[0], 3)} m, "
                             f"b = {_n(f.faixa * 100, 1)} cm, VRd1 = {_n(f.estribo.vrd1)} kN")
            it.linhas += _estribo_txt(f.estribo, pa, f.direcao, True)
        saida.append(it)
    return saida


def _grupo_txt(n, fmt: _Fmt, eixo: str) -> list[str]:
    """D-2641: de onde sai o Md da nervura igualada com as vizinhas."""
    g = n.grupo
    if g is None or len(g.faixas) < 2:
        return []
    return [f"faixa de {len(g.faixas)} nervuras, {eixo} = {_n(g.faixas[0].coord)} a {_n(g.faixas[-1].coord)} m (D-2641): momento desta "
            f"nervura {fmt.m(n.md_proprio, False)}; Mmáx = {fmt.m(g.m_max, False)}; média com cada uma ≥ Md,mín ({fmt.m(g.piso, False)}) = "
            f"{fmt.m(g.media, False)}; M̄ = maior({_n(g.pm1)}·Mmáx; média) = {fmt.m(g.m_barra_media, False)}, até Mmáx"
            + ("" if g.unica else f"; acima de {fmt.m(g.m_lim, False)}, Md = Mmáx")]


def memoria_nervurada(lp) -> list[ItemMemoria]:
    """Fatia 6 (22/11/2026, D-500): memória da nervurada: seção T de cada direção, cada nervura com o pico da grelha, o
    Md da nervura, As calculada e mínima, o arranjo adotado e o cortante; os negativos da capa como na treliçada."""
    fmt = _Fmt()
    nd, pa, mom = lp.nervurada, lp.painel, lp.momentos
    par = lp.dimensionamento.parametros
    saida = [ItemMemoria(f"{lp.nome}: dados da nervurada", [
        f"vãos entre eixos {_n(pa.vao_x)} m (x) × {_n(pa.vao_y)} m (y); fck = {_n(par.fck, 0)} MPa, "
        f"c = {_n(par.cobrimento * 100, 1)} cm; barras de {nd.ordem[0]} embaixo "
        f"({'direção das nervuras' if nd.unidirecional else 'como o TQS, D-2645' if par.camadas_tqs else 'menor vão'})",
        *[f"nervuras em {d}: retângulo bw × h, sem a mesa (D-2552), {_n(s.bw * 100, 1)} × {_n(s.h * 100, 0)} cm, "
          f"intereixo {_n(s.intereixo * 100, 1)} cm" if nd.unidirecional else
          f"nervuras em {d}: seção T (NBR 6118:2023 14.6.2.2) bw = {_n(s.bw * 100, 1)} cm (a menor"
          + (f"; As,mín com a média, {_n(s.bw_minima * 100, 1)} cm, D-2617" if s.bw_minima > s.bw else "") + "), "
          f"bf = {_n(s.bf * 100, 1)} cm, hf = {_n(s.hf * 100, 0)} cm, h = {_n(s.h * 100, 0)} cm, intereixo "
          f"{_n(s.intereixo * 100, 1)} cm" for d, s in sorted(nd.secoes.items())],
        f"esforços: grelha do pavimento com as linhas nas nervuras (K.3d8b); Md da nervura = m·b da linha "
        f"(b = largura tributária); "
        + ("cada nervura com o momento dela" if nd.unidirecional else
           "nervuras vizinhas igualadas por faixa, como o TQS (D-2641)" if any(
               n.grupo is not None for ns in nd.nervuras.values() for n in ns) else
           "cada nervura com o momento dela, sem redistribuir (laje com furo, D-2616)" if nd.com_furo else
           "agrupamento %M1/%M2 (D-444)")
        + f"; {mom.barras} barras"])]
    # D-2618: a linha do pilar onde faltam cubetas; a que não atende aparece também entre as nervuras, com os estribos
    saida[0].linhas += [
        f"tira maciça entre nervuras em {t.direcao}, {'y' if t.direcao == 'x' else 'x'} = {_n(t.coord)} m, b = {_n(t.b * 100, 1)} cm "
        f"(19.4.1, ρ1 = 0): VSd = {_n(t.v)} kN " + (f"≤ VRd1 = {_n(t.vrd1)} kN OK" if t.ok else
                                                     f"> VRd1 = {_n(t.vrd1)} kN: estribos (19.4.2)")
        for t in nd.tiras if t.v > 0.0]
    for d in nd.ordem:
        outra = "y" if d == "x" else "x"
        for n in nd.nervuras[d]:
            a = n.arranjo
            det = n.arranjo_detalhado
            it = ItemMemoria(f"{n.rotulo} em {d}, {outra} = {_n(n.coord)} m{f', {n.trecho}' if n.trecho else ''}", ok=n.ok, papel="nervura", direcao=d)
            it.linhas += [
                f"Md = {fmt.m(n.md, False)} (b = {_n(n.largura)} m, {n.combinacao})",
                *_grupo_txt(n, fmt, outra),
                f"d = {_n(n.d * 100, 2)} cm",
                f"As,calc = {_n(n.as_calc, 3)} cm² (17.2, "
                + (f"retângulo {_n(n.faixa * 100, 1)} × {_n(pa.h * 100, 0)} cm" if n.faixa else
                   "retângulo bw × h" if nd.unidirecional else "seção T") + f"), As,mín = {_n(n.as_min, 3)} cm² (17.3.5.2.1)",
                f"adotado {a.n} ø{a.phi:g}" + (" uma sobre a outra (18.3.2.2)" if a.empilhadas else "")
                + f" = {_n(a.area, 3)} cm² " + ("OK" if a.area >= n.as_necessaria - 1e-9 else "INSUFICIENTE")
                + (f"; detalhado {det.n} ø{det.phi:g} com a faixa vizinha (D-500)" if det is not None else ""),
                f"cortante (13.2.4.2 e 19.4.1): VSd = {_n(n.v)} kN ≤ VRd1 = {_n(n.vrd1)} kN "
                + (f"(faixa maciça de {_n(n.b_cortante * 100, 1)} cm junto da viga) " if n.b_cortante else "")
                + ("OK" if n.v <= n.vrd1 + 1e-9 else "NÃO ATENDE: estribos (19.4.2)")]
            if n.negativo is not None:
                it.linhas.append(f"barras de cima junto do furo (D-2558): Md⁻ = {fmt.m(n.md_neg, False)}; {n.negativo.n} "
                                 f"ø{n.negativo.phi:g} = {_n(n.negativo.area, 3)} cm²")
            for e in n.estribos:
                it.linhas += _estribo_txt(e, pa, d, bool(n.faixa))
            it.linhas += [f"aviso: {x}" for x in n.avisos]
            saida.append(it)
    for cam in lp.dimensionamento.camadas:
        s = nd.secoes.get(cam.direcao)
        it = ItemMemoria(f"{cam.papel.capitalize()} {cam.lado}: barras em {cam.direcao}, na capa", ok=cam.ok,
                         papel=cam.papel, direcao=cam.direcao, lado=cam.lado)
        if cam.regioes:
            outra = "y" if cam.direcao == "x" else "x"
            it.linhas.append(f"só em {outra} = " + "; ".join(f"{_n(t0)} a {_n(t1)}" + (f" ({q} barra{'s' if q > 1 else ''})" if q else "")
                                                             for t0, t1, q in cam.regioes) + " m (negativo por faixa, D-2643)")
        if cam.regioes and "faixa maciça" in cam.regra_min:
            b = cam.regioes[0][1] - cam.regioes[0][0]
            it.linhas.append(f"seção resistente: faixa maciça {_n(b * 100, 1)} × {_n(pa.h * 100, 0)} cm, com Md = {fmt.m(cam.md * b, False)} "
                             "da linha da grelha dela; As por metro de faixa")
        elif s is None or "faixa maciça" in cam.regra_min:
            it.linhas.append("seção resistente: faixa maciça da ponta das nervuras, altura "
                             f"{_n(pa.h * 100, 0)} cm; As por metro de faixa, só na largura dela (D-2552)")
        else:
            na = nd.negativos_faixas.get(cam.lado)
            if cam.regioes and na is not None:
                it.linhas += _apoio_txt(na.nervuras, fmt, outra)
            it.linhas.append(f"seção resistente: nervura com a mesa tracionada, {_n(s.bw_inferior * 100, 1)} × "
                             f"{_n(s.h * 100, 0)} cm por intereixo (D-500); As por metro = As da nervura / intereixo")
        it.linhas += _armadura(cam, fmt, pa.h if s is None else s.h, par.cobrimento, "barra na capa")
        saida.append(it)
    for reg in getattr(nd, "regioes", ()) or ():
        saida.append(_regiao_txt(reg, fmt, par))
    md = getattr(nd, "mesa_dim", None)
    if md is not None:
        from estructo.lajes import nervurada as nv
        it = ItemMemoria("Armadura de mesa (tela soldada)", ok=md.ok, papel="mesa")
        it.linhas += [
            (f"faixa sobre as nervuras, vão = intereixo = {_n(md.lado * 100, 0)} cm, simplesmente apoiada "
             "(conservador, D-2552)") if md.uma_direcao else
            f"placa quadrada de lado = intereixo = {_n(md.lado * 100, 0)} cm, simplesmente apoiada nas nervuras "
            "(conservador, D-500 item 11)",
            f"pd = 1,4·(25·hf + cargas) = {_n(md.pd, 2)} kN/m² (hf = {_n(md.hf * 100, 1)} cm)",
            f"Md = pd·l²/8 = {_n(md.pd, 2)} × {_n(md.lado, 2)}² / 8 = {_n(md.md, 3)} kN·m/m" if md.uma_direcao else
            f"Md = β·pd·l² = {_n(nv.BETA_MESA, 4)} × {_n(md.pd, 2)} × {_n(md.lado, 2)}² = {_n(md.md, 3)} kN·m/m "
            "(Timoshenko §30, ν = 0,2)",
            f"d = hf/2 = {_n(md.d * 100, 1)} cm; CA-60; As = {_n(md.as_calc, 2)} cm²/m (17.2.2)",
            (f"As,mín = máx(0,9; 20 % da armadura das nervuras; 0,5·ρmín·b·hf) = {_n(md.as_min, 2)} cm²/m "
             "(Tabela 19.1, armadura secundária)") if md.uma_direcao else
            f"As,mín = 0,67·ρmín·b·hf = {_n(md.as_min, 2)} cm²/m (Tabela 19.1)",
            f"tela sugerida (menor quadrada que atende): {md.sugerida or '—'}"
            + (f" ({_n(nv.area_tela(md.sugerida), 2)} cm²/m)" if md.sugerida else ""),
            f"tela adotada: {md.tela or '—'}"]
        it.linhas += [f"aviso: {x}" for x in md.avisos]
        saida.append(it)
    return saida


def _regiao_txt(reg, fmt: _Fmt, par) -> ItemMemoria:
    """Fatia 8 (D-502): a região maciça (capitel) dentro da nervurada; L.10n4 (D-503): sobre o pilar."""
    x0, y0, x1, y1 = reg.caixa
    faixa = getattr(reg, "faixa", "")
    it = ItemMemoria(f"Região maciça {reg.indice + 1}{f', faixa {faixa}' if faixa else ''}: x = {_n(x0)} a {_n(x1)} m, "
                     f"y = {_n(y0)} a {_n(y1)} m", ok=reg.ok, papel="região maciça")
    if faixa:
        it.linhas.append(
            f"capitel não retangular (L.10n6, D-505): cortado em faixas ao longo das barras em {faixa[0]}; esta é a "
            f"faixa {faixa[1:]}, com a armadura distribuída na largura dela até a face das cubetas")
    it.linhas.append(f"seção contínua 100 × {_n(reg.h * 100, 0)} cm por metro (como as faixas do TQS sobre área "
                     "maciça); esforços: envoltória de ELU das estações da grelha dentro da região (D-502)")
    for d, r in sorted(reg.direcoes.items()):
        it.linhas += [
            f"barras em {d}: m+ = {fmt.m(r.m_pos)} ({r.combinacao or '—'}), d = {_n(r.d * 100, 1)} cm; "
            f"As,calc = {_n(r.as_calc)} cm²/m (17.2), As,mín = {_n(r.as_min)} cm²/m (Tabela 19.1: ρs ≥ {_n(r.fator_minimo)}·ρmín)",
            f"barras das nervuras que atravessam: {_n(r.as_nervuras)} cm²/m"
            + (f"; complementar ø{r.complementar.bitola:g} c/{round(r.complementar.espacamento * 100)} = "
               f"{_n(r.complementar.as_efetiva)} cm²/m (falta {_n(r.complementar.as_calc)} cm²/m), "
               f"ℓb,nec = {_n(r.lb_nec * 100, 0)} cm ≤ {_n(r.ancoragem_disponivel * 100, 0)} cm (9.4.2.5)"
               if r.complementar else "; sem complementar")
            + f": As,ef = {_n(r.as_efetiva)} cm²/m " + ("OK" if r.as_efetiva >= r.as_necessaria - 1e-9
                                                        else "INSUFICIENTE"),
            f"m− = {fmt.m(r.m_neg)}: " + (
                "junto do apoio vale o negativo de borda" if r.encosta else
                "negativo em faixas (abaixo)" if any(n.linhas for n in r.negativos_pilar) else
                "um negativo por pilar (abaixo)" if r.negativos_pilar else
                f"negativo ø{r.negativo.bitola:g} c/{round(r.negativo.espacamento * 100)} = "
                f"{_n(r.negativo.as_efetiva)} cm²/m (As,nec = {_n(r.negativo.as_necessaria)} cm²/m, ρs ≥ ρmín) "
                + ("OK" if r.negativo.ok else "INSUFICIENTE") if r.negativo else
                "abaixo do limite do critério, sem negativo"),
            (f"cortante: sobre o pilar {r.sobre_pilar}, verificado pela punção (19.5; D-503)" if r.sobre_pilar else
             f"cortante (19.4.1, bw = 1 m): VSd = {_n(r.v)} kN/m ≤ VRd1 = {_n(r.vrd1)} kN/m "
             + ("OK" if r.v <= r.vrd1 + 1e-9 else "NÃO ATENDE"))]
        if r.negativo is not None and r.negativo_de is not None:
            it.linhas += [
                ("sobre o pilar (L.10n4, D-503)" if r.sobre_pilar else
                 "faixa do capitel do pilar, fora dele (L.10n6, D-505; cortante pelo VRd1 fora do C′)")
                + ": m− = momento da faixa na largura da região, médio por metro (como o "
                f"TQS); nervura na face da região: Md = {_n(r.md_nervura_face)} kN·m, compressão embaixo (bw), "
                f"pede {_n(r.as_nervura_face)} cm²/m",
                f"negativo de {_n(r.negativo_de[0])} a {_n(r.negativo_de[1])} m: zona de m− da faixa mais al = d "
                "(18.3.2.3.1) e ℓb,nec (9.4.2.5) de cada lado"]
        em_faixas = [n for n in r.negativos_pilar if n.linhas]
        if em_faixas:
            n0 = em_faixas[0]
            it.linhas.append("negativo sobre o pilar em faixas, cada uma com o maior m− das linhas da grelha dela na região, como as faixas do "
                             "TQS (D-4330); pontas: zona de m− médio mais al = d (18.3.2.3.1) e ℓb,nec (9.4.2.5) de cada lado"
                             + (f"; nervura na face: Md = {_n(n0.md_nervura_face)} kN·m, pede {_n(n0.as_nervura_face)} cm²/m"
                                if n0.md_nervura_face > 1e-9 else ""))
        for n in em_faixas:
            it.linhas.append(
                f"{f'{n.pilar}, ' if n.pilar else ''}{'y' if d == 'x' else 'x'} = {_n(n.faixa[0])} a {_n(n.faixa[1])} m: m− = {fmt.m(n.m_neg)}, "
                f"d = {_n(n.negativo.d * 100, 1)} cm, As,nec = {_n(n.negativo.as_necessaria)} cm²/m; ø{n.negativo.bitola:g} "
                f"c/{round(n.negativo.espacamento * 100)} = {_n(n.negativo.as_efetiva)} cm²/m " + ("OK" if n.negativo.ok else "INSUFICIENTE")
                + f", de {_n(n.de[0])} a {_n(n.de[1])} m")
        if r.negativos_pilar and (not em_faixas or len(reg.pilares) > 1):
            it.linhas.append("faixa maciça com pilares sem viga (L.10n5, D-504): cortante pelo VRd1 só fora dos capitéis "
                             "equivalentes; sobre cada pilar, a punção (19.5)")
        for np_ in (n for n in r.negativos_pilar if not n.linhas):
            c = np_.caixa
            it.linhas.append(
                f"sobre o {np_.pilar}: capitel equivalente x = {_n(c[0])} a {_n(c[2])} m, y = {_n(c[1])} a "
                f"{_n(c[3])} m; m− = {fmt.m(np_.m_neg)} (momento da faixa médio na largura); negativo "
                f"ø{np_.negativo.bitola:g} c/{round(np_.negativo.espacamento * 100)} = "
                f"{_n(np_.negativo.as_efetiva)} cm²/m (As,nec = {_n(np_.negativo.as_necessaria)} cm²/m) "
                + ("OK" if np_.negativo.ok else "INSUFICIENTE")
                + f", de {_n(np_.de[0])} a {_n(np_.de[1])} m (momento nulo + al + ℓb,nec)"
                + (f"; nervura na face: Md = {_n(np_.md_nervura_face)} kN·m, pede {_n(np_.as_nervura_face)} cm²/m"
                   if np_.md_nervura_face > 1e-9 else ""))
        it.linhas += [f"aviso: {a}" for a in r.avisos]
    return it


def _estribo_txt(e, painel, d: str, na_faixa: bool = False) -> list[str]:
    """Fatia 7 (D-501): a memória dos estribos de uma nervura junto de um apoio, ou de um trecho da faixa maciça (D-2610)."""
    u0, u1 = sorted((e.inicio, e.fim)) if na_faixa else (e.inicio, e.fim)
    k = 0 if e.lado == "a" else 1
    onde = ("estribos na faixa" if na_faixa else f"estribos junto de {painel.lados_da_direcao(d)[k]}"
            if not e.afastado else "estribos no trecho afastado do apoio")
    from estructo.lajes import nervurada as nv_
    aberta = e.forma == nv_.FORMA_ABERTA
    forma = (f"1 ramo ({'gancho em U e aba' if aberta else 'grampo'})" if e.ramos == 1
             else f"{e.ramos} ramos ({'aberto, com abas' if aberta else 'fechado'})")
    if e.linhas > 1:
        forma = f"{e.linhas} linhas de {forma}, nas barras de baixo{'' if e.como_tqs else ' (18.3.3.2)'},"
    return [
        f"{onde}: V > VRd1 de {_n(u0)} a {_n(u1)} m (L = {_n(e.comprimento_regiao)} m); "
        f"VSd = {_n(e.vsd)} kN; modelo I (19.4.2 → 17.4.2.2): VRd2 = {_n(e.vrd2)} kN "
        + ("OK" if e.vsd <= e.vrd2 + 1e-9 else "NÃO ATENDE") + f", Vc = {_n(e.vc)} kN",
        f"fywd = {_n(e.fywd, 0)} MPa (19.4.2: 250 MPa até h = 15 cm, 435 MPa acima de 35 cm); "
        f"Asw/s = {_n(e.asw_calc, 2)} cm²/m, mínima {_n(e.asw_min, 2)} cm²/m (17.4.1.1.1)",
        *(["arranjo de um grampo só (D-2549); no cruzamento, VSd é a resultante dos cortantes das duas direções"] if e.simples else []),
        f"adotado {forma} ø {e.phi:g} C/{_n(e.s * 100, 0)} = {_n(e.asw_adotada, 2)} cm²/m "
        + (f"(D-2548, como o TQS: acima de smáx = {_n(e.s_max * 100, 0)} cm da 18.3.3.2"
           + (", e a distância entre ramos não segue o item" if e.ramos * e.linhas > 1 else "") + "; rever pela norma); " if e.como_tqs and e.s > e.s_max + 1e-9 else
           f"(smáx = {_n(e.s_max * 100, 0)} cm, 18.3.3.2); ")
        + f"{e.linhas * e.quantidade} estribos; C = "
        + (f"{' + '.join(map(str, e.lados_cm))} = " if aberta else "") + f"{e.comprimento_cm} cm "
        + ("OK" if e.ok else "NÃO ATENDE")]


def _editadas_txt(regs, fmt: _Fmt, eixo: str) -> list[str]:
    """As faixas editadas pelo engenheiro na planta (Laje.faixas_editadas): elas substituem as automáticas da camada,
    e o Md de cada uma é o maior pico dos alinhamentos da grelha dentro dela."""
    linhas = [f"faixas editadas na planta ({len(regs)}): substituem as automáticas acima no detalhamento"]
    for i, r in enumerate(sorted(regs, key=lambda x: x.intervalos[1][0]), 1):
        (a0, a1), (t0, t1) = r.intervalos
        pk = r.pico
        origem = (f"pico {fmt.m(pk.m)} no alinhamento {eixo} = {_n(pk.coord)} m (barra {pk.barra_id}, {pk.combinacao})"
                  if pk is not None else "sem alinhamento da grelha dentro: Md = 0, armadura mínima")
        escolha = "escolhida no «Usar»" if r.armadura_fixa else "automática"
        linhas.append(f"  {i}) {eixo} = {_n(t0)} a {_n(t1)} m, barras de {_n(a0)} a {_n(a1)} m, "
                      f"{len(r.alinhamentos)} alinhamento(s); {origem}; Md = {fmt.m(r.md)}; "
                      f"As,nec = {_n(r.as_)} cm²/m; ø{r.bitola:g} c/{_n(r.espacamento * 100, 1)} ({escolha}): "
                      f"As,ef = {_n(r.as_efetiva)} cm²/m "
                      + ("OK" if r.as_efetiva >= r.as_ - 1e-6 else "INSUFICIENTE"))
    return linhas


def texto(itens: list[ItemMemoria]) -> str:
    return "\n\n".join(it.titulo + "\n" + "\n".join(f"  {ln}" for ln in it.linhas) for it in itens)
