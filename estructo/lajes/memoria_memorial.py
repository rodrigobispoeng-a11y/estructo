"""M.5 (28/11/2026): a laje no memorial de cálculo, passo a passo no modelo das memórias do CYPE 3D, com o passo que
não atende apontado (pedido do Eng. Rodrigo). Sem Qt.

A memória não calcula: escreve o processamento das lajes do pavimento (`lajes.processamento.LajeProcessada`), o mesmo
da tela «Faixas das lajes» e do detalhe. A origem de cada esforço (faixas da grelha, pico, agrupamento %M1/%M2, D-444)
é a da memória da tela (`lajes.memoria`), que entra no Completo como texto; a verificação de cada camada, vigota ou
nervura entra nos três níveis com a conta.

Seções:
1. dados da laje (o primeiro item da memória da tela);
2. maciça: uma seção por camada (positivas em x e y, negativas de borda e de continuidade): Md, d, As,calc
   (17.2.2), As,mín (17.3.5.2.1 e Tabela 19.1) e As,ef do arranjo com s ≤ smáx (20.1);
3. treliçada: uma seção por tipo de vigota (As da treliça + adicional × As,nec; cortante 19.4.1 sem estribos) e as
   negativas da capa;
4. nervurada: uma seção por direção, uma verificação por nervura (a pior que atende fica no Intermediário; as outras
   no Completo), a cortante (19.4.1) e as negativas da capa; a tela da mesa (Tabela 19.1).
Unidades: tf e tf·m na escrita, cm²/m (maciça e capa) e cm² por vigota ou nervura.
"""
from __future__ import annotations

from estructo import memoria as me
from estructo.fundacoes.sapatas.memoria_sapata import texto_do_motor
from estructo.lajes import dimensionamento as dm
from estructo.lajes import memoria as ml
from estructo.memoria import numero_br as _br

NORMA = "NBR 6118:2023"
KN_POR_TF = 9.80665
CATEGORIA = "Lajes"
ORIGEM_DO_PI = "NBR 9062:2017 e NBR 6118:2023; D-3340 a D-3343"


def _tf(kn: float, casas: int = 2) -> str:
    return _br(kn / KN_POR_TF, casas)


def _situacao(ok: bool) -> str:
    return me.ATENDE if ok else me.NAO_ATENDE


def _phi(phi: float) -> str:
    return _br(phi, 1).replace(",0", "")


COLUNAS_CAMADA = ("Camada", "Md (tf·m/m)", "d (cm)", "As,calc (cm²/m)", "As,mín (cm²/m)", "Arranjo", "As,ef (cm²/m)")


def _secao_da_camada(it, cam: dm.Camada) -> me.Secao:
    """RE.1: no «Intermediário», as camadas da laje numa tabela, uma linha por camada."""
    nome = me.limpar(it.titulo).split(", face inferior")[0].replace(": barras em", " em").replace(", barras em", ", em")
    nome = nome.replace("Negativo de borda", "Negativo").replace("Negativo de continuidade: ", "Negativo ")
    return me.Secao(it.titulo, _camada(cam, _origem(it)), resumo=(COLUNAS_CAMADA, [
        nome, _tf(cam.md), _br(cam.d * 100, 1), _br(cam.as_calc), _br(cam.as_min),
        f"Ø{_phi(cam.bitola)} c/{_br(cam.espacamento * 100, 0)}", _br(cam.as_efetiva)], "Armaduras (17.2.2, 17.3.5.2.1 e 20.1)"))


def _camada(cam: dm.Camada, linhas_origem: list[str]) -> list:
    """A verificação de uma camada (maciça ou capa): As,ef do arranjo × máx(As,calc; As,mín), em cm²/m."""
    ok = cam.ok
    calc = (f"Md = {_tf(cam.md)} tf·m/m; d = {_br(cam.d * 100, 1)} cm; As,calc = {_br(cam.as_calc)} cm²/m; "
            f"As,mín = {_br(cam.as_min)} cm²/m ({me.limpar(cam.regra_min)}); Ø{_phi(cam.bitola)} c/"
            f"{_br(cam.espacamento * 100, 0)} (s ≤ {_br(cam.s_max * 100, 0)} cm): As,ef = {_br(cam.as_efetiva)} cm²/m "
            f"{'≥' if ok else '<'} {_br(cam.as_necessaria)} cm²/m")
    blocos: list = [me.Paragrafo(ml_linha, completo=True) for ml_linha in linhas_origem]
    blocos.append(me.Verificacao(
        "Armadura", cam.as_necessaria, cam.as_efetiva, "cm²/m", f"{NORMA}, 17.2.2, 17.3.5.2.1 e 20.1",
        _situacao(ok), combinacao="ELU", expressao="As,ef ≥ máx(As,calc; As,mín)", calculo=calc))
    blocos += [me.Aviso(me.limpar(str(a))) for a in cam.avisos]
    return blocos


def _origem(item: ml.ItemMemoria) -> list[str]:
    """As linhas da memória da tela que explicam de onde vem o Md (as da armadura em si viram a verificação)."""
    corte = ("Md = ", "d = ", "As,calc", "As,mín", "As,nec", "adotado ", "aviso: ")
    return [x for x in item.linhas if not x.startswith(corte)]


def _macica(lp, itens) -> list[me.Secao]:
    secoes = [_secao_da_camada(it, cam)
              for it, cam in zip(itens[1:], lp.dimensionamento.camadas, strict=False)]
    c = getattr(lp, "cortante", None)
    if c is not None:                                            # D-4174
        secoes.append(me.Secao("Força cortante", [me.Verificacao(
            "Cortante por metro (sem armadura transversal)", c.v / KN_POR_TF, c.vrd1 / KN_POR_TF, "tf/m", f"{NORMA}, 19.4.1",
            _situacao(c.ok), combinacao=c.combinacao, expressao="VSd ≤ VRd1",
            calculo=f"d = {_br(c.d * 100, 1)} cm, ρ1 = 0: VSd = {_tf(c.v)} tf/m {'≤' if c.ok else '>'} VRd1 = {_tf(c.vrd1)} tf/m")]))
    return secoes


def _protendida(lp) -> list[me.Secao]:
    """VI.10e9: a passiva da protendida numa tabela, uma linha por barra; o que não cabe sai como verificação."""
    linhas = [[ml.nome_da_passiva(c), c.direcao, _br(c.d * 100, 1),
               _br(c.as_calc), _br(c.as_min), f"Ø{_phi(c.bitola)} c/{_br(c.espacamento * 100, 0)}", _br(c.as_efetiva), _situacao(c.ok)]
              for c in lp.dimensionamento.camadas]
    pior = max(lp.dimensionamento.camadas, key=lambda c: (c.nao_coube, c.as_necessaria / max(c.as_efetiva, 1e-9)))
    return [me.Secao("Armadura passiva", [
        me.Verificacao("Passiva mais solicitada", pior.as_necessaria, pior.as_efetiva, "cm²/m", f"{NORMA}, 17.2.2, 19.3.3.2 e 20.3.2.6",
                       _situacao(pior.ok), combinacao="ELU", expressao="As,ef ≥ máx(As,calc; As,mín)",
                       calculo=f"{linhas[lp.dimensionamento.camadas.index(pior)][0]}, barras em {pior.direcao}"
                                + ("; o momento não cabe na seção com armadura simples" if pior.nao_coube else "")),
        me.Tabela(["Armadura", "Barras em", "d (cm)", "As,calc (cm²/m)", "As,mín (cm²/m)", "Adotado", "As,ef (cm²/m)", "Situação"], linhas)])]


def _trelicada(lp, itens) -> list[me.Secao]:
    tr = lp.trelicada
    s = tr.secao
    saida = []
    for tipo, it in zip(tr.tipos, itens[1:1 + len(tr.tipos)], strict=False):
        vs = [v for v in tr.vigotas if v.coord in tipo.coords]
        pior = max(vs, key=lambda v: v.as_necessaria)
        vmax = max(vs, key=lambda v: v.v / max(v.vrd1, 1e-9))
        n, phi = tipo.adicional
        ef = pior.as_resistente
        ok_a = ef >= pior.as_necessaria - 1e-9
        ok_v = vmax.v <= vmax.vrd1 + 1e-9
        com_estribo = [v for v in vs if v.estribada and v.v > v.vrd1 + 1e-9]         # CT.10
        if com_estribo:                          # as demais do tipo continuam sem estribo
            vmax = max((v for v in vs if v not in com_estribo), key=lambda v: v.v / max(v.vrd1, 1e-9), default=None)
            ok_v = vmax is None or vmax.v <= vmax.vrd1 + 1e-9
        adic = f" + {n} Ø{_phi(phi)} = {_br(pior.as_adicional, 3)} cm²" if n else ""
        blocos = [
            me.Verificacao(
                "Armadura da vigota", pior.as_necessaria, ef, "cm²", f"{NORMA}, 17.2.2 e 17.3.5.2.1",
                _situacao(ok_a), combinacao=pior.combinacao, expressao="As,treliça + As,adicional ≥ máx(As,calc; As,mín)",
                calculo=(f"Md = {_tf(pior.md)} tf·m por vigota (seção T, bf = {_br(s.bf * 100, 1)} cm); As,calc = "
                         f"{_br(pior.as_calc, 3)} cm²; As,mín = {_br(pior.as_min, 3)} cm²; treliça "
                         f"{_br(pior.as_trelica, 3)} cm² de CA-60 = {_br(pior.as_trelica_ca50, 3)} cm² de CA-50{adic}: {_br(ef, 3)} cm² {'≥' if ok_a else '<'} "
                         f"{_br(pior.as_necessaria, 3)} cm²"))]
        if vmax is not None:
            blocos.append(me.Verificacao(
                "Cortante na vigota (sem estribos)", vmax.v / KN_POR_TF, vmax.vrd1 / KN_POR_TF, "tf",
                f"{NORMA}, 19.4.1 e 13.2.4.2", _situacao(ok_v), combinacao=vmax.combinacao, expressao="VSd ≤ VRd1",
                calculo=f"VSd = {_tf(vmax.v)} tf {'≤' if ok_v else '>'} VRd1 = {_tf(vmax.vrd1)} tf por vigota"))
        blocos += [me.Aviso(me.limpar(str(a))) for v in vs for a in v.avisos]
        saida.append(me.Secao(it.titulo, blocos))
    capa = itens[1 + len(tr.tipos):]
    saida += [_secao_da_camada(it, cam)
              for it, cam in zip(capa, lp.dimensionamento.camadas, strict=False)]
    if lp.estribos_do_shaft:                     # CT.10 (D-2546)
        pior = max(lp.estribos_do_shaft, key=lambda f: max(f.estribo.asw_calc, f.estribo.asw_min) / f.estribo.asw_adotada)
        blocos = []
        for f in lp.estribos_do_shaft:
            e, eixo = f.estribo, "y" if f.direcao == "x" else "x"
            u0, u1 = sorted((e.inicio, e.fim))
            blocos.append(_verificacao_do_estribo(f"{eixo} = {_br(f.coords[0])} m, de {_br(u0)} a {_br(u1)} m", e,
                                                  detalhe=e.ok and f is not pior))
        saida.append(me.Secao(f"{lp.nome}: estribos junto do shaft", blocos))
    return saida


def _verificacao_do_estribo(nome: str, e, combinacao: str = "", detalhe: bool = False) -> me.Verificacao:
    """O trecho com VSd > VRd1 armado com o estribo `e` (`nervurada.EstriboNervura`): a armadura transversal necessária × a adotada."""
    return me.Verificacao(
        nome, max(e.asw_calc, e.asw_min), e.asw_adotada, "cm²/m", f"{NORMA}, 19.4.2, 17.4.2.2 e 17.4.1.1.1", _situacao(e.ok),
        combinacao=combinacao, expressao="Asw,ef/s ≥ máx(Asw,calc/s; Asw,mín/s)",
        calculo=(f"VSd = {_tf(e.vsd)} tf > VRd1 = {_tf(e.vrd1)} tf; VRd2 = {_tf(e.vrd2)} tf; Vc = {_tf(e.vc)} tf; fywd = "
                 f"{_br(e.fywd, 0)} MPa; {e.linhas * e.ramos} ramo(s) Ø{_phi(e.phi)} c/{_br(e.s * 100, 0)} = "
                 f"{_br(e.asw_adotada)} cm²/m"), detalhe=detalhe)


COLUNAS_NERVURAS = ("Nervura", "Md (tf·m)", "As,calc (cm²)", "As,mín (cm²)", "Arranjo", "As,ef (cm²)",
                    "VSd (tf)", "VRd1 (tf)")


def _nervurada(lp, itens) -> list[me.Secao]:
    nd = lp.nervurada
    saida = []
    # D-2558: na unidirecional com furo ou capitel há faixas maciças também na direção das nervuras: uma tabela à parte
    grupos = [(d, [n for n in nd.nervuras[d] if bool(n.faixa) is faixa]) for d in nd.ordem for faixa in (False, True)]
    for d, ns in grupos:
        outra = "y" if d == "x" else "x"
        if not ns:
            continue

        def armada(n):                 # VSd > VRd1 com estribos: vale a verificação deles (19.4.2), não a da 19.4.1
            return n.estribos if n.v > n.vrd1 + 1e-9 else []

        def taxa(n):
            cortante = max((max(e.asw_calc, e.asw_min) / max(e.asw_adotada, 1e-9) for e in armada(n)),
                           default=n.v / max(n.vrd1, 1e-9))
            return max(n.as_necessaria / max(n.arranjo.area, 1e-9), cortante)
        pior = max(ns, key=taxa)
        blocos: list = []
        linhas = []
        for n in ns:
            a = n.arranjo
            ok_a = a.area >= n.as_necessaria - 1e-9
            ok_v = n.v <= n.vrd1 + 1e-9 or (bool(armada(n)) and all(e.ok for e in armada(n)))
            nome = f"{outra} = {_br(n.coord)} m" + (f", {n.trecho}" if n.trecho else "")
            blocos.append(me.Verificacao(
                f"{n.rotulo} {nome}: armadura", n.as_necessaria, a.area, "cm²", f"{NORMA}, 17.2.2 e 17.3.5.2.1",
                _situacao(ok_a), combinacao=n.combinacao, expressao="As,ef ≥ máx(As,calc; As,mín)",
                calculo=(f"Md = {_tf(n.md)} tf·m (b = {_br(n.largura)} m); d = {_br(n.d * 100, 1)} cm; As,calc = "
                         f"{_br(n.as_calc, 3)} cm²; As,mín = {_br(n.as_min, 3)} cm²; {a.n} Ø{_phi(a.phi)} = "
                         f"{_br(a.area, 3)} cm² {'≥' if ok_a else '<'} {_br(n.as_necessaria, 3)} cm²"),
                detalhe=ok_a and ok_v and n is not pior))
            for e in armada(n):
                u0, u1 = sorted((e.inicio, e.fim))
                blocos.append(_verificacao_do_estribo(f"{n.rotulo} {nome}: estribos de {_br(u0)} a {_br(u1)} m", e, n.combinacao,
                                                      detalhe=ok_a and ok_v and n is not pior))
            if not armada(n):
                blocos.append(me.Verificacao(
                    f"{n.rotulo} {nome}: cortante", n.v / KN_POR_TF, n.vrd1 / KN_POR_TF, "tf", f"{NORMA}, 19.4.1 e 13.2.4.2",
                    _situacao(ok_v), combinacao=n.combinacao, expressao="VSd ≤ VRd1",
                    calculo=f"VSd = {_tf(n.v)} tf {'≤' if ok_v else '>'} VRd1 = {_tf(n.vrd1)} tf",
                    detalhe=ok_a and ok_v and n is not pior))
            linhas.append([nome, _tf(n.md), _br(n.as_calc, 3), _br(n.as_min, 3), f"{a.n} Ø{_phi(a.phi)}",
                           _br(a.area, 3), _tf(n.v), _tf(n.vrd1)])
        blocos.append(me.Tabela(COLUNAS_NERVURAS, linhas, completo=True))
        blocos += [me.Aviso(me.limpar(str(x))) for n in ns for x in n.avisos]
        blocos += [me.Paragrafo(f"{n.rotulo} {outra} = {_br(n.coord)} m: barras de cima junto do furo, Md = {_tf(n.md_neg)} tf·m, "
                                f"{n.negativo.n} Ø{_phi(n.negativo.phi)} = {_br(n.negativo.area, 3)} cm²", completo=True)
                   for n in ns if n.negativo is not None]
        s = nd.secoes.get(d)
        larguras = sorted({round(n.faixa * 100, 1) for n in ns})
        titulo = (f"Faixas maciças em {d} (b = {' / '.join(_br(b, 1) for b in larguras)} cm, "
                  f"h = {_br(lp.painel.h * 100, 0)} cm)") if ns[0].faixa else (
            f"Nervuras em {d} ({'retângulo' if nd.unidirecional else 'seção T'}: "
            f"bw = {_br(s.bw * 100, 1)} cm, h = {_br(s.h * 100, 0)} cm)")
        saida.append(me.Secao(titulo, blocos))
    n_nerv = sum(len(nd.nervuras[d]) for d in nd.ordem)
    capa = [it for it in itens[1 + n_nerv:] if it.papel != "mesa"]
    saida += [_secao_da_camada(it, cam)
              for it, cam in zip(capa, lp.dimensionamento.camadas, strict=False)]
    saida += [me.Secao(it.titulo, [me.Aviso(me.limpar(x[7:])) if x.startswith("aviso: ") else me.Paragrafo(x, completo=True)
                                   for x in it.linhas]) for it in itens if it.papel == "região maciça"]
    md = getattr(nd, "mesa_dim", None)
    if md is not None:
        mesa = next((it for it in itens if it.papel == "mesa"), None)
        blocos = [me.Paragrafo(x, completo=True) for x in (mesa.linhas if mesa else []) if not x.startswith("aviso: ")]
        blocos.append(me.Verificacao(
            "Tela da mesa", None, None, "", f"{NORMA}, 17.2.2 e Tabela 19.1", _situacao(md.ok),
            calculo=(f"As = {_br(md.as_calc)} cm²/m; As,mín = {_br(md.as_min)} cm²/m; tela adotada "
                     f"{md.tela or '—'}")))
        blocos += [me.Aviso(me.limpar(str(x))) for x in md.avisos]
        saida.append(me.Secao("Armadura de mesa (tela soldada)", blocos))
    return saida


def _alveolar(lp) -> me.Secao:
    """PRE.8b: a sobrecarga de cada grupo de painéis iguais contra a da tabela do fabricante."""
    from estructo.modelo.pecas_alveolares import kgf, texto_do_apoio, textos_da_concentrada
    from estructo.unidades import KN_POR_TF
    v, grupos = lp.alveolar, {}
    for p in v.paineis:
        grupos.setdefault((round(p.vao, 3), round(p.sobrecarga, 3), p.motivo, p.apoio_curto, round(p.concentradas, 3)), []).append(p)
    blocos = [me.Paragrafo(f"Laje de {_br(lp.altura_alveolar * 100, 1)} cm, {len(v.paineis)} painéis biapoiados, armação: {v.armacao}. A "
                           "sobrecarga não inclui o peso do painel nem da capa.")]
    for lista in grupos.values():
        p = lista[0]
        nome = f"Sobrecarga em {len(lista)} {'painéis' if len(lista) > 1 else 'painel'}, vão de {_br(p.vao)} m"
        if p.motivo:
            blocos.append(me.Verificacao(nome, None, None, "", "tabela do fabricante", me.NAO_VERIFICADO, observacao=p.motivo))
            continue
        em_kgf = 1000.0 / KN_POR_TF
        alem = "" if p.limite is not None else f"a tabela vai até {_br(p.vao_maximo)} m"
        alem = "; ".join(x for x in (alem, *textos_da_concentrada(p)[:1]) if x)
        conta = ""
        if p.concentradas > 0 and p.limite:
            conta = (f"{kgf(p.sobrecarga)} / {kgf(p.limite)} kgf/m² = {_br(p.sobrecarga / p.limite)}, com {kgf(p.concentradas)} kgf/m² de paredes "
                     f"e cargas concentradas, {'sem repartir' if p.sem_repartir else 'repartidas pela NBR 14861:2022, 8.5.2'}")
        blocos.append(me.Verificacao(nome, p.sobrecarga * em_kgf, (p.limite or 0.0) * em_kgf, "kgf/m²", "tabela do fabricante; vão pela "
                                     f"{NORMA}, 14.6.2.4", _situacao(p.ok), calculo=conta, observacao=alem))
    # os avisos saem em todos os níveis do memorial; a observação do que atende, só no completo
    avisos = [t for p in v.paineis for t in (*textos_da_concentrada(p)[1:], *([texto_do_apoio(p)] if p.apoio_curto else ()))]
    return me.Secao("Painéis alveolares", blocos + [me.Aviso(t[:1].upper() + t[1:] + ".") for t in dict.fromkeys(avisos)])


def _do_pi(lp) -> list[me.Secao]:
    """PRE.23: as verificações de cada peça da laje."""
    from estructo.lajes import paineis_pi as lpi
    secoes = []
    for peca in lp.pi.pecas:
        meus = [p for p in lp.pi.paineis if p.peca is peca]
        motivos = list(dict.fromkeys(p.motivo for p in meus if p.motivo))
        titulo = f"Painel π {peca.nome} ({len(meus)} na laje)"
        blocos = [me.Verificacao("Painel", None, None, "", "D-3345", me.NAO_VERIFICADO, observacao=m) for m in motivos]
        if peca.falha:
            blocos.append(me.Aviso(f"Não atende: {peca.falha}."))
        elif peca.armado is not None and any(not p.motivo for p in meus):
            d = peca.armado.dados
            blocos.append(me.Paragrafo(f"Vão de {_br(d.vao)} m, apoio de {_br(d.apoio * 100, 1)} cm, laje de {_br(lp.altura_alveolar * 100, 1)} cm "
                                       "com a capa. " + ". ".join(f"{onde}: {o_que}" for onde, o_que in lpi.armadura(peca.armado)) + "."))
            blocos += [me.Verificacao(c.nome, c.solicitante, c.resistente, c.unidade, ORIGEM_DO_PI, _situacao(c.ok), observacao=c.obs)
                       for c in peca.armado.conferencias]
            if peca.contraflecha > 0.0:
                blocos.append(me.Aviso(f"Contraflecha de {_br(peca.contraflecha * 100, 1)} cm na fôrma."))
        secoes.append(me.Secao(titulo, blocos))
    return secoes


def memoria_da_laje(lp, pavimento_id: str = "", pavimento: str = "", vizinhas: dict | None = None) -> me.Memoria:
    nome = f"Laje {lp.nome}" + (f" ({pavimento})" if pavimento else "")
    m = me.Memoria(lp.laje_id, nome, CATEGORIA, pavimento_id)
    if getattr(lp, "alveolar", None) is not None and lp.alveolar.paineis:
        m.secoes.append(_alveolar(lp))
        m.pendencias += sorted({f"painel não verificado: {p.motivo}" for p in lp.alveolar.paineis if p.motivo})
        return m
    if getattr(lp, "pi", None) is not None and lp.pi.paineis:
        m.secoes += _do_pi(lp)
        m.pendencias += sorted({f"painel não verificado: {p.motivo}" for p in lp.pi.paineis if p.motivo})
        return m
    if lp.dimensionamento is None:
        motivo = texto_do_motor(str(lp.erro or "sem dimensionamento"))
        m.secoes.append(me.Secao("Dimensionamento", [me.Verificacao(
            "Dimensionamento da laje", None, None, "", NORMA, me.NAO_VERIFICADO, observacao=motivo)]))
        m.pendencias.append(f"laje não dimensionada: {motivo}")
        return m
    itens = ml.memoria_laje(lp, vizinhas)
    m.secoes.append(me.Secao(itens[0].titulo.split(": ", 1)[-1].capitalize(),
                             [me.Paragrafo(x) for x in itens[0].linhas]))
    if getattr(lp, "trelicada", None) is not None:
        m.secoes += _trelicada(lp, itens)
    elif getattr(lp, "nervurada", None) is not None:
        m.secoes += _nervurada(lp, itens)
    elif getattr(lp, "passiva_rpus", None) is not None:
        m.secoes += _protendida(lp)
    else:
        m.secoes += _macica(lp, itens)
    m.secoes[0].blocos += [me.Aviso(texto_do_motor(str(a), True)) for a in lp.avisos]
    return m


def memorias_do_processamento(edificio, procs: dict) -> list[me.Memoria]:
    """As memórias das lajes de cada pavimento ({pavimento_id: ProcessamentoLajes}), de cima para baixo e na ordem
    natural dos nomes."""
    from estructo.desenho.montagem import chave_natural
    nomes = {p.id: p.nome for p in edificio.pavimentos}
    ordem = [p.id for p in sorted(edificio.pavimentos, key=lambda p: p.cota, reverse=True)]
    saida = []
    for pid in ordem:
        pl = (procs or {}).get(pid)
        if pl is None:
            continue
        for lp in sorted(pl.lajes.values(), key=lambda x: chave_natural(x.nome)):
            saida.append(memoria_da_laje(lp, pid, nomes.get(pid, ""), pl.lajes))
    return saida
